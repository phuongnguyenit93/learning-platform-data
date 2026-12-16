# Data, State, and Environment Triggering Erroneous Behavior

## 1. Objective: Understanding Why Bugs Appear Only Under Certain Conditions

Some bugs baffle testers: on the same feature, tester A gets **Pass**, tester B gets **Fail**; it happened yesterday morning, today it cannot be reproduced; the API returns the right data on a developer’s machine yet fails on staging. This does not mean the bug “disappeared on its own”. Software behavior also depends on **input data**, **accumulated state**, and **execution environment** at the moment of the operation.

In the **Defects and Failures** chapter of module **VALIDATION_TESTING_FUNDAMENTALS**, we extend the foundation from *error, defect, failure* to test case design, data/environment preparation, manual or automated execution, defect reporting, and risk-based testing evaluation. This lesson focuses on a practical question: **Which conditions trigger a defect to produce observable erroneous behavior?**

After this lesson, you will be able to:

1. Explain why a **defect** can exist for a long time yet cause a **failure** only under specific conditions.
2. Analyze separately three groups of conditions: **data**, **state/action history**, and **environment/configuration**.
3. Use equivalence partitioning, boundary values, state tables, decision tables, and combinatorial testing to find trigger conditions.
4. Design test cases with **preconditions**, data, action sequence, environment, and **expected result** clear enough to repeat.
5. Reproduce failures, narrow down minimal conditions, collect evidence, and separate product bugs from test-setup errors.
6. Prioritize testing high-risk combinations without exhaustively testing every value or every environment.

> **Running scenario (hypothetical for learning):** An ordering application allows applying promo code **SAVE10** for 10% off eligible item subtotal, capped at 100,000 VND, when the item subtotal is **500,000 VND or more**. Shipping fee does not count toward the threshold; an order cannot apply the same code twice. These rules are an **illustrative specification**, not a default policy of any real e-commerce system.

## 2. From Latent Defect to Observable Erroneous Behavior

### 2.1. Error, defect, and failure are related but not identical

| Concept | Nature | Example |
| --- | --- | --- |
| **Error (human mistake)** | A wrong decision, action, or reasoning during analysis, design, coding, or operations | Developer misunderstands “item subtotal” as “item subtotal plus shipping fee” |
| **Defect (flaw, bug)** | Error already embedded in an artifact, such as requirements, design, source code, or configuration | Code condition uses `subtotal + shipping >= 500000` to check the threshold |
| **Failure (wrong runtime behavior)** | Actual result deviates from the defined right behavior | Cart with 490,000 VND items and 20,000 VND shipping still gets a 49,000 VND discount |

A defect **does not necessarily manifest on every run**. For a cart with 600,000 VND in items, both the right logic and the faulty logic above deem it eligible. Only when the item subtotal is below 500,000 VND yet items plus shipping reaches the threshold does the flaw become observable.

One can visualize the chain generating erroneous behavior:

~~~mermaid
flowchart TD
    A["Mistake in analysis/design/coding"] --> B["Defect exists in product"]
    B --> C{"Do runtime conditions trigger defect?"}
    C -- "No" --> D["Run may still produce right output"]
    C -- "Yes" --> E["Produces erroneous intermediate state"]
    E --> F{"Does discrepancy reach observed output?"}
    F -- "No / masked" --> G["Failure not yet visible at observation surface"]
    F -- "Yes" --> H["Failure: result deviates from requirement"]
~~~

The diagram highlights three points:

- **Activation**: execution flow must pass through the defective part under suitable conditions.
- **Propagation**: the internal discrepancy must affect output, stored data, state, or behavior observable by the tester.
- **Observation**: the test must have a suitable **oracle** and checkpoint; if you inspect only the “Success” message without checking the monetary amount, a billing failure can still be missed.

In practice, configuration or infrastructure incidents also occur; one cannot blame every failure on a line of code. Causality must be investigated, not assumed merely because two events happened close together.

### 2.2. Same input does not guarantee same result

A helpful mental model:

\[
\text{ObservedResult}=F(\text{Input},\text{InitialState},\text{ActionSequence},\text{Environment},\text{Timing})
\]

Where:

- **Input:** entered values, requests, files, data records.
- **InitialState:** system state before starting, including stored data and caches.
- **ActionSequence:** order of operations, retry counts, navigation, or login steps.
- **Environment:** application version, configuration, OS, browser, network, dependent services.
- **Timing:** timestamps, gaps between actions, background jobs, scheduling, and concurrency.

This is an **analytical model**, not a guarantee that outcomes are always strictly deterministic. Concurrent threads, latency, and external services can produce different results even when visible parameters appear identical; in such cases, add observation signals and control variables.

## 3. First Condition Group: Data Triggering Erroneous Behavior

Data is the most visible part of a test case, yet is often under-specified. “Almost similar” data may traverse a different branch and keep the bug hidden.

### 3.1. Data characteristics to examine

| Characteristic | Testing question | Example |
| --- | --- | --- |
| **Valid domain** | Is the value inside or outside the permitted range? | Item quantity 1, 0, -1, or above limit |
| **Boundary values** | At what point does the rule change behavior? | 499,999, 500,000, 500,001 VND |
| **Type and format** | Does input match expected type, separators, and structure? | Integer 500000, string `"500000"`, `null`, JSON missing field |
| **Length and size** | Do very short/long values cause issues? | Empty recipient name, 256 chars, special characters |
| **Special values** | Are empty, absent, 0, and whitespace distinguished? | `""`, `null`, omitted field, `0` |
| **Field combinations** | Values valid individually yet failing together? | Subtotal 490,000 + shipping 20,000 not eligible |
| **Data relationships** | Are keys, IDs, and record links valid? | Promo code exists but does not belong to active campaign |
| **Temporal data** | What are validity windows, time zones, and processing time? | Code expires at 00:00 Vietnam time |
| **Historical data** | Records edited, imported, or created by an older version? | Old orders missing a field always present in new builds |
| **Encoding/locale** | How does the system handle Unicode, Vietnamese diacritics, and locale? | Name “Đặng”, combining chars, decimal separators |

Not every “unusual” input must be accepted. What must be verified is that **the system behaves according to contract**: accepts, converts in a controlled way, or rejects with an appropriate outcome without corrupting data.

### 3.2. Equivalence partitioning and boundary values

With a 500,000 VND item subtotal threshold:

- **Partition A — Ineligible:** item subtotal under 500,000 VND.
- **Partition B — Eligible:** item subtotal 500,000 VND or above.
- **Key boundaries:** just below, right at, and just above the threshold.

| Test ID | Item subtotal (VND) | Shipping fee (VND) | Expected when SAVE10 valid | Risk to detect |
| --- | ---: | ---: | ---: | --- |
| D-01 | 499,999 | 0 | No discount | Wrong `>=` / `>` condition |
| D-02 | 500,000 | 0 | 50,000 discount | Error right at threshold |
| D-03 | 500,001 | 0 | 50,000 discount if floored to VND | Wrong calculation and rounding |
| D-04 | 490,000 | 20,000 | No discount | Wrongly counting shipping fee into threshold |
| D-05 | 1,000,000 | 0 | 100,000 discount | Error right at cap |
| D-06 | 1,200,000 | 0 | 100,000 discount | Unbounded discount cap |

Case D-04 is especially valuable: it separates **right logic** from the defect using the wrong total. With an item subtotal of 600,000 VND, that defect would stay hidden. That is why data must be selected for **trigger conditions**, not merely creating “one valid order”.

### 3.3. A threshold calculation bug illustrated in code

The code below **intentionally contains a defect** for illustration. Real software requires its own specification and function signatures:

~~~python
def eligible_for_save10(subtotal_vnd: int, shipping_vnd: int) -> bool:
    # WRONG: includes shipping fee in item subtotal threshold.
    return subtotal_vnd + shipping_vnd >= 500_000
~~~

Test capable of catching the defect:

~~~python
def test_shipping_does_not_make_cart_eligible():
    actual = eligible_for_save10(
        subtotal_vnd=490_000,
        shipping_vnd=20_000,
    )
    assert actual is False  # Per spec: count item subtotal only.
~~~

With the buggy function above, the actual result is `True`, so the assertion fails. Replacing input with `subtotal_vnd=600_000`, `shipping_vnd=20_000` lets the test Pass even though the defect persists. A test only has detection value if **the data forces the system through the erroneous behavior**.

### 3.4. Beware of sanitized or transformed data

Many systems include input-processing layers: trimming whitespace, normalizing codes, shifting time zones, parsing numbers. An API test sending `"500000"` as a string might be validly coerced into a number, or rejected for wrong type; right behavior depends on the **API contract**. Testers should confirm:

1. What does the contract state about types, value ranges, and missing data?
2. Is data after normalization still equivalent to the intended test input?
3. Are results checked **after** parsing/validation, or only via UI banners?
4. Is invalid data rejected before mutating state?

Skipping checks on normalization steps easily leads to false conclusions about trigger conditions.

## 4. Second Condition Group: State and Action History

Current input data alone does not tell the whole story. An identical request can be processed differently because prior actions altered system state.

### 4.1. State resides across multiple layers

| State layer | Example | Risk |
| --- | --- | --- |
| **UI / client** | Entered code, disabled button, cart in local state | UI displays stale data after user edits cart |
| **Session and permissions** | Logged in, user role, expired token | User logs out yet background job uses stale session |
| **Server** | Order in Draft, Confirmed, Paid, Cancelled state | Reapplying promo after order is finalized or paid |
| **Database** | Code usage count, inventory, record version | Repeated requests create two records or lose updates |
| **Cache / queue** | Cached amount, pending messages | Reading stale total or processing same event multiple times |
| **External service** | Payment Pending, Succeeded, Failed | Payment succeeded yet ordering service has not recorded it |

State can be **hidden** from the tester. For instance, the UI shows “Code not applied”, while the server already recorded one application. The next click can trigger a double-stacking defect or an unexpected rejection.

### 4.2. State model for a discount code

Suppose each order has three illustrative states:

~~~mermaid
stateDiagram-v2
    [*] --> ChuaAp
    ChuaAp --> DaAp: Apply valid SAVE10
    ChuaAp --> ChuaAp: Invalid code or below threshold
    DaAp --> DaAp: Resend same action / no extra discount
    DaAp --> DaHuy: Remove code per rules
    DaHuy --> DaAp: Reapply if permitted
~~~

This diagram is only an example. A real product might disallow removing a code, disallow reapplying, or allow multiple codes simultaneously; finalize rules before writing oracles.

**Trigger conditions can lie in state transitions**, for instance:

- First code application: **Not applied → Applied**; right result.
- User refreshes page and resends request: **Applied → Applied**; system fails if it discounts again.
- User edits item quantity after applying code: amount must recalculate per cart-update rules; if cache is stale, discount can be wrong.
- User checks out right as a background job expires the code: outcome must follow the confirmed **validity evaluation timestamp** rule.

To catch such defects, setting `code=SAVE10` and `subtotal=500000` is not enough; you must describe **initial state and action sequence**.

### 4.3. Execution sequences to think about

| Action sequence | Same data? | Different state? | Detection capability |
| --- | --- | --- | --- |
| Open fresh cart → apply code once | Yes | Not applied | Basic flow |
| Apply code → apply code again | Yes | Applied | Stacking bug |
| Apply code → reload page → reapply | Yes | Client may lose state while server keeps it | Client/server desync bug |
| Apply code → change item qty → recheck price | Code same, total changes | Cache may be stale | Missing recalculation bug |
| Apply code → checkout → Back button → resubmit | Request may repeat | Order already finalized | State transition bug |
| Send two apply-code requests nearly simultaneously | Yes | Both requests read initial state | Race condition, duplicate update |

Two “nearly simultaneous” requests are not equivalent to clicking twice sequentially. If the system processes asynchronously, both requests may read “not applied” before either writes “applied”. This is specifically required to test **atomicity**, **idempotency**, and duplicate-request handling.

### 4.4. State leakage between test cases

A test may Pass in isolation yet Fail when run after another test due to **state leakage**:

- Test A creates a code and applies it to an order; Test B reuses that order without resetting.
- Test A toggles a feature flag; Test B assumes the flag is off.
- Test A populates cache; Test B sees an old total.
- Test A shifts a simulated clock without restoring it.
- Test A writes the same test email/account, causing Test B to hit duplicate data.

Ways to reduce interference: use reproducible fixtures, test isolation keys or unique IDs, reset state through supported mechanisms, declare initial state explicitly, and implement reliable cleanup. Do not “fix” failures by dropping the preceding test if the underlying issue is shared data or broken state handling.

## 5. Third Condition Group: Execution Environment

A defect can show up on staging yet stay hidden locally due to **different configuration or infrastructure**. Conversely, there may be no functional defect at all: a misconfigured test environment causes tests to fail. Testers must distinguish them with evidence.

### 5.1. Environment dimensions worth recording

| Environment dimension | Example variation | Erroneous behavior potentially triggered |
| --- | --- | --- |
| **Build and version** | Different commit, release, migration, API version | Two environments effectively run different logic |
| **Feature flags / config** | Discount threshold, feature toggles, rounding config | Same input yet logic follows different rules |
| **OS / runtime** | JDK/Python/Node version, system libraries | Numeric math, time handling, or dependency compatibility |
| **Browser / device** | Chrome, Safari, WebView, screen sizes | Unresponsive button, unsubmitted form, UI caching |
| **Locale / time zone** | `vi-VN`, `en-US`, `Asia/Ho_Chi_Minh`, UTC | Wrong currency parsing, code expires at wrong time |
| **Database** | Schema/migrations, collation, isolation level, seed data | Queries pick wrong records, lost updates |
| **Network** | High latency, packet loss, timeouts, offline/online | Retries, duplicate sends, stuck pending states |
| **Load and concurrency** | Multiple concurrent users | Race conditions, queue bottlenecks, resource limits |
| **Dependent services** | Sandbox vs. production have different API contracts or responses | Mishandled errors, payloads, timeouts |
| **Permissions and config secrets** | Account permissions, tokens, expired certificates | Auth failures, failed service calls |

**Just because a bug appears only on staging does not make it an “environment bug”.** Compare against requirements and supported configurations. If the product is committed to run properly on staging/production yet works only locally, that is still a product or deployment-process defect.

### 5.2. Time-zone example: one instant, two representations

Suppose the confirmed requirement states a promo code **expires at 00:00 on 01/01/2027 Vietnam time (UTC+07:00)**. That instant corresponds to:

\[
\text{2027-01-01 00:00 +07:00} = \text{2026-12-31 17:00 UTC}
\]

| Test timestamp (Vietnam time) | Expected |
| --- | --- |
| 31/12/2026 23:59:59 | Still valid |
| 01/01/2027 00:00:00 | Expired |
| 01/01/2027 00:00:01 | Expired |

If code compares datetimes **without time-zone awareness** and implicitly treats values as UTC, the bug may appear only around the day boundary. Tests run at noon the day before can easily Pass.

For meaningful reproduction, record the **absolute timestamp**, time zone, how expiry is stored in the database, server time, clock-sync assumptions, and how time is set/frozen in the test environment. Never mutate a shared system clock arbitrarily, as that interferes with other tests.

### 5.3. Slow network example: timing as a trigger variable

In a checkout flow:

1. User clicks **Pay**.
2. Server sends request to gateway, but response arrives slowly.
3. User clicks again or client auto-retries.
4. Without deduplication controls, multiple transactions or orders may be created.

On a fast local connection, step 3 rarely happens. To test this scenario, simulate **controlled latency and faults**, then observe request IDs, idempotency keys, server-side transactions, and final state. Simply seeing two spinners is insufficient to prove duplicate transactions occurred.

Experiments inducing network faults, clock shifts, or load should run in **authorized environments**, using test data and reliable recovery procedures.

## 6. Interaction Among Data, State, and Environment

The hardest bugs lie not in one isolated factor, but in their **combinations**.

For example, a promo-stacking defect appears only when:

- **Data:** code SAVE10 is valid, cart meets threshold.
- **State:** code has already been applied to the order.
- **Action sequence:** client sends two requests with the same content.
- **Environment/timing:** slow network causes two requests to arrive close enough to both read stale state.

Changing one factor may stop the failure from appearing. That is why “I tried it on my machine and it works” does not refute a bug report with clear reproduction steps.

### 6.1. Illustrative trigger-condition matrix

| ID | Subtotal | Prior state | Action | Environment | Expected |
| --- | ---: | --- | --- | --- | --- |
| C-01 | 500,000 | Not applied | Apply once | Stable network | 50,000 VND discount |
| C-02 | 500,000 | Applied | Reapply sequentially | Stable network | Total discount remains 50,000 VND |
| C-03 | 500,000 | Not applied | Send two requests nearly simultaneously | Controlled network delay | Only one discount recorded |
| C-04 | 490,000 | Not applied | Apply SAVE10 | Shipping 20,000 VND | No discount |
| C-05 | 500,000 | Not applied | Apply at exact code expiry moment | Clock frozen at finalized expiry | No discount |
| C-06 | 500,000 | Applied | Reload, reapply | Browser clears UI state | Total discount remains 50,000 VND |

Row C-03 requires knowing the **server state read/write checkpoint**; row C-05 requires specifying the **exact validity cutoff**. Each case has a complete oracle only once the corresponding rules are confirmed.

### 6.2. Why not test every combination?

Suppose there are 6 subtotal values × 3 code states × 4 action types × 3 network configs × 2 time zones = **432 combinations**. Adding browsers, login states, and builds multiplies case count rapidly.

A grounded selection strategy:

1. **Prioritize high risks:** wrong money, data loss, data exposure, irreversible actions.
2. **Pick a baseline case:** one run with normal data and environment.
3. **Vary one factor deliberately:** find boundaries and differing conditions.
4. **Combine suspected interacting factors:** e.g., applied code × retry × slow network.
5. **Use pairwise or constrained combinations** when many independent options may interact; add dedicated cases for 3-way or higher-order logic when evidence/risk warrants it.
6. **Document uncovered areas:** do not cite a high test count as proof every state was tested.

Pairwise guarantees every **pair of values from two factors** appears in the generated set if designed properly with constraints respected; it **does not guarantee** catching bugs appearing only when three or more factors combine.

## 7. From Trigger Conditions to Executable Test Cases

A reproducible test case must state **initial state, concrete data, environment, action sequence, expected result, and observation point**.

### 7.1. Test case template for multi-condition scenarios

| Field | Question to answer |
| --- | --- |
| **ID / Risk / Requirement** | Which rule or risk does this case trace to? |
| **Build and environment** | Which version, feature flags, DB/locale/network? |
| **Preconditions** | Cart, code, account, order state, cache, current permissions? |
| **Test data** | Concrete values; data source and reset method? |
| **Steps / Timing** | Action sequence; any waits, retries, or concurrency? |
| **Expected result / Oracle** | Right result per which doc; check UI, API, or DB? |
| **Actual / Evidence** | Actual outcome, timestamp, request ID, logs, screenshots? |
| **Postconditions / Cleanup** | Post-test state and how to return environment to baseline? |
| **Result** | Pass, Fail, Blocked, Not Run per defined criteria |

Before running, leave **Actual** blank; never write your own assumptions as actual evidence.

### 7.2. Sample test case: stacking after reload

**TC-STATE-REAPPLY-01 — Do not double-discount when code is applied and user reloads**

- **Illustrative requirement:** An order must not receive a discount twice from the same code SAVE10.
- **Environment:** staging-test, build recorded; single test account; no other discounts.
- **Data:** order with item subtotal 500,000 VND, shipping fee 20,000 VND; code SAVE10 valid; order initially has no code applied.
- **Preconditions:** server-side code state is **Not applied**, DB/cart reset; authorized access to view discount amount and order state via API or permitted logs.
- **Step 1:** Open cart and confirm item subtotal is 500,000 VND.
- **Step 2:** Apply SAVE10 once; record discount amount and order ID.
- **Step 3:** Reload the page; do not create a new order.
- **Step 4:** Attempt to apply the same code again via the product-supported UI/API flow.
- **Step 5:** Inspect total discount and final state in both the UI and the authoritative data source.
- **Expected:** only **one** discount of 50,000 VND is recorded; total payable, absent other charges, is **470,000 VND** (500,000 + 20,000 − 50,000). The second attempt’s response may be “already applied” or an idempotent response depending on spec; discount must not increase.
- **Postcondition:** clean up data/mark test order per safe procedure.
- **Status at design time:** **Not Run**.

A separate test case must be created for **two concurrent requests**. Passing TC-STATE-REAPPLY-01 tells us only that the system handles sequential flows with reload; it does not prove safety against *race conditions*.

## 8. Reproducing and Isolating Failures

“Cannot reproduce” is usually a sign of **missing condition details**, not proof that the original failure was unreal.

### 8.1. Systematic reproduction process

1. **Lock expectations:** confirm what counts as right behavior via requirements, API contract, or business owner.
2. **Preserve evidence:** capture request ID, synthetic order ID, inputs, timestamp with time zone, build, environment, and necessary logs/responses/screenshots.
3. **Recreate state:** establish matching account, order, seed data, cache, and dependency conditions.
4. **Run the exact action sequence:** preserve order, repetition counts, wait intervals, network, and login session if relevant.
5. **Compare against control cases:** vary one suspected variable, e.g., shipping fee 20,000 → 0, or second apply → single apply.
6. **Shrink to minimal conditions:** keep only factors truly needed to trigger the failure, dropping superfluous steps if evidence supports it.
7. **Record reproducibility rate:** e.g., “3/5 runs on build X, simulated 1,000 ms network delay” instead of claiming “always happens”.
8. **Hand off and verify:** file a clear defect; after fixing, *retest* the exact trigger condition, then *regression test* related flows.

For unstable bugs, record **uncontrolled variables**: background job timing, message processing order, system load, cache contents, network latency. Running multiple times estimates manifestation likelihood yet does not replace root cause analysis.

### 8.2. Minimizing the test case: which data is truly needed?

Suppose a failure happens on a cart with 10 items, multiple shipping addresses, and SAVE10. Do not blindly drag the giant cart into every run. Check:

- Shrinking to **one item** with the same subtotal: does the bug still appear?
- Removing **shipping fee**: does the bug disappear?
- Using **another code** or no code: what happens?
- Keeping data yet **resetting order state**: does outcome change?
- Keeping data and state yet switching from **delayed network** to normal network: any difference?

If the failure appears only when subtotal=490,000 and shipping=20,000, the lead points to threshold rules. If it appears only after reload and a second application, the lead points to state logic. These comparisons **suggest where to investigate**, without proving root cause on their own.

### 8.3. Illustrative bug report

Suppose in a learning environment we have this simulated observation:

| Field | Content |
| --- | --- |
| **ID** | BUG-DATA-001 |
| **Title** | SAVE10 accepted when item subtotal is 490,000 VND and shipping is 20,000 VND |
| **Requirement / test** | 500,000 threshold counts item subtotal only / D-04 |
| **Build / environment** | checkout-demo, staging-test, build and config recorded in test run |
| **Preconditions** | Fresh cart, no prior code; SAVE10 active |
| **Input** | subtotal=490000 VND; shipping=20000 VND; code=SAVE10 |
| **Steps** | Open cart → verify subtotal, shipping → enter SAVE10 → apply code |
| **Expected** | No discount; total payable is 510,000 VND absent other charges |
| **Actual (simulated)** | System discounts 49,000 VND; total becomes 461,000 VND |
| **Frequency** | Undetermined; needs rerun with reset data |
| **Evidence to attach** | UI screenshot, API response, request ID, before/after amounts, timestamp, and build |
| **Suggested severity** | High if affecting payment amounts; decide level per project convention |

The **Actual** entry in this table is a **simulated scenario for learning purposes**, not a test result run on a real product. Financial bugs should be prioritized for reproduction and verification at authoritative money-handling layers.

## 9. Avoiding Wrong Conclusions When Tests Fail

Not every Fail result is a product defect. Distinguish these cases:

| Phenomenon | Verification question | Action |
| --- | --- | --- |
| **Wrong test oracle** | Is expectation based on the right requirement version? | Clarify requirement, update test case; hold off opening product bug |
| **Wrong input data** | Do subtotal, code type, state, and permissions satisfy preconditions? | Recreate data, note discrepancy in test log |
| **Environment unavailable** | Is the service/DB disconnected? | Mark **Blocked** if target behavior cannot execute |
| **Product defect** | With valid data and environment, does actual deviate from a reliable oracle? | Log defect with evidence |
| **Flaky automated test** | Do assertions rely on timing, fragile locators, or shared data? | Investigate both test and system; avoid arbitrary sleeps |
| **Deployment misconfiguration** | Do config/migrations match requested version? | Identify config owner; log issue/defect in proper scope |
| **Intentional design difference** | Is behavior specified differently on mobile vs. desktop? | Check platform-specific requirements, not personal assumptions |

**Fail, Blocked, and Not Run differ:**

- **Fail:** Executed required conditions and observed a result **not matching** valid expectations.
- **Blocked:** Could not execute or evaluate as intended because prerequisites were unavailable.
- **Not Run:** Has not been executed; implies neither pass nor fail.

A Pass result must also be scoped strictly to the tested **data + state + environment + build**. Do not extrapolate “safe for all retries” from a single sequential double-click test.

## 10. Choosing Test Techniques Based on Trigger Condition Type

| Suspected condition | Suitable technique | Example |
| --- | --- | --- |
| Numeric, length, or time thresholds | **Boundary value analysis** | 499,999 / 500,000 / 500,001; 1 second before/after expiry |
| Input groups sharing a rule | **Equivalence partitioning** | Valid code, invalid code, expired code |
| Multiple logical conditions combined | **Decision table** | Valid code? Meets threshold? Active? Not yet applied? |
| Output depends on action history | **State transition testing** | Not applied → Applied → Reapplied |
| Issues from order, retry, or concurrency | **Sequence/concurrency testing** | Send 2 requests with same idempotency key |
| Multiple configs/environments | **Configuration / compatibility testing** | Browser × locale × feature flag |
| Network, time, external service dependencies | **Fault injection / resilience testing** | Simulate timeout, disconnect, frozen clock |
| Unknown bug location, abnormal signs | **Exploratory testing** | Observe and deliberately vary conditions |

These techniques combine naturally. For instance, an expired-code test needs **time boundary values**, **code state**, and **time-zone environment**; a double-application test needs **state transitions** and potentially **concurrency testing**.

### 10.1. Small decision table: sufficient conditions to apply code

Assuming active code and unapplied status are additional rules of the example:

| Valid code? | Meets threshold? | Active? | Not yet applied? | Result |
| --- | --- | --- | --- | --- |
| Yes | Yes | Yes | Yes | Discount 10%, capped at 100,000 VND |
| Yes | Yes | Yes | No | Do not stack discount |
| Yes | No | Yes | Yes | No discount |
| Yes | Yes | No | Yes | No discount |
| No | Yes | Yes | Yes | No discount |

This table shows **representative cases**, not all 16 binary combinations. If conditions interact specially, complete the table and mark “don’t care” entries only with business justification.

### 10.2. Controlled automated testing

Automation pays off when you can **initialize state precisely** and **observe stable outputs**. Example API pseudo-test:

~~~python
def test_reapplying_coupon_does_not_double_discount(api, order_factory):
    # Fixture creates an independent order; initial state is well-known.
    order = order_factory(subtotal_vnd=500_000, shipping_vnd=20_000)

    first = api.apply_coupon(order.id, code="SAVE10")
    second = api.apply_coupon(order.id, code="SAVE10")
    latest = api.get_order(order.id)

    assert first.discount_vnd == 50_000
    # Second response may be idempotent or reject: depends on contract.
    assert latest.discount_vnd == 50_000
    assert latest.amount_due_vnd == 470_000
~~~

This is **illustrative code depending on hypothetical fixtures/APIs**, not runnable immediately without `api` and `order_factory`. Asserting **final state** matters more than looking solely at the second request’s message. This test still runs **sequentially**; testing race conditions requires controlled concurrent execution and verifying persisted state after both requests finish.

## 11. Designing Data and Environment for Reproducibility

### 11.1. Checklist of details to record for a run

| Category | Values to save |
| --- | --- |
| **Test/build** | Test ID, requirement ID, version/commit, run ID |
| **Data** | Subtotal, shipping, coupon, parameters affecting output; synthetic data IDs |
| **Before/after state** | Code, order, login session, cache/DB states if observable |
| **Action sequence** | Order, retry count, reload behavior, relevant background jobs |
| **Time** | ISO 8601 timestamp with offset or UTC, expiry timestamps |
| **Environment** | Local/test/staging, browser, runtime, config, flags, API version |
| **Network/dependencies** | Simulated latency, timeouts, external service response types |
| **Oracle and observations** | Expected source, actual, status, log/request ID, screenshots/videos if needed |

There is no need to dump full logs or databases into every bug report. Pick **minimal sufficient info to reproduce and analyze**, avoiding secrets, tokens, payment credentials, and real personal data. For sensitive test data, follow organizational access and storage policies.

### 11.2. Designing isolatable test data

- **Use named, versioned seeds/fixtures:** one dataset for near-threshold orders, one dataset for expired codes.
- **Keep independence:** each case receives its own account/order or verified reset.
- **Fix random factors** when reproducing, while keeping deliberate variation cases.
- **Freeze time within test scope** using simulated clocks/app control hooks; restore afterward.
- **Use mocks purposefully:** mocks force hard-to-create timeouts and responses; still run contract and real integration tests for related risks.
- **Observe at the right layer:** monetary bugs require checking amounts saved/computed in authoritative sources, not just UI screenshots.
- **State limitations:** passing with mocks does not prove behavior against every nuance of real services.

### 11.3. Why “rerun until Pass” is not a fix

A retry turning a test Pass may happen because timing shifted, cache state differed, or load dropped. When results fluctuate:

1. Record both Pass and Fail runs along with observed conditions.
2. Compare variables between the two runs.
3. Save evidence keyed by run ID to avoid mixing data.
4. Use reliable synchronization points (state events, responses, job completion) rather than arbitrary fixed waits.
5. If a product defect is suspected, write a test that triggers it better; if the test script is flawed, fix the fixture/assertion properly.

Retry counts do not make bugs vanish; what matters is **understanding why outcomes differed**.

## 12. Practice: From Vague Failure to Trigger Conditions

### 12.1. Scenario

A team reports:

> “Customers occasionally get discounted twice when the network is weak, yet when developers retry on their machines they don’t see it.”

Hypothetical business rule: an eligible order receives **only one** SAVE10 discount; retrying the same request must not increase the discount. The tester has staging, an order-creation API, permission to inspect final order amounts, and a network latency simulator.

**Exercise:**

1. **Classify:** Identify what is the *observed failure* versus what is only a *suspected defect*. What information is still missing to declare a root cause?
2. **Data:** Pick one subtotal meeting the threshold and compute expected discount. Pick one case below threshold to separate eligibility condition bugs.
3. **State:** Write the action sequence to test from **Not applied → Applied → Resubmit**; add a **two concurrent requests** case.
4. **Environment:** List build, network delay, account, feature flags, and dependency details to record.
5. **Test case design:** Write complete preconditions, data, steps, expected, actual (blank pre-run), evidence, and cleanup for one case.
6. **Isolation:** Propose two control tests to determine whether the failure depends on state, ordering, or network.
7. **Bug report:** Draft title, expected/actual, measurable frequency, and evidence to attach.
8. **Risk coverage:** Explain why a passing “click twice” case is insufficient to conclude safety against concurrent requests.

### 12.2. Suggested solution and self-evaluation criteria

| Question | Verifiable guide |
| --- | --- |
| **Failure** | An order records a discount larger than allowed or applies the discount twice |
| **Suspected defect** | Missing duplicate-request protection, non-atomic state update, broken cache/reconciliation; requires investigation to confirm |
| **Data** | Subtotal=500,000 VND, shipping=20,000 VND; single 50,000 VND discount |
| **Sequential actions** | Create new order → apply code → reload/resubmit → check final state |
| **Concurrent actions** | Two requests on same order with same apply intent; log request IDs, responses, and final amount |
| **Environment** | Build, config, timestamps, simulated network, API version, and initial state |
| **Oracle** | Across all supported repeat mechanisms, total order discount never exceeds one 50,000 VND deduction |
| **Remaining gaps** | Timeouts with real gateway, queue handling, recovery transactions, high load, multi-version service deployments |

An answer meets the standard when **someone else can recreate the data, re-establish state, run the same sequence/timing, and judge right from wrong using a clear expected source**. Simply writing “click multiple times to see if it breaks” lacks trigger conditions and observation points.

### 12.3. Quick check questions

1. **Why can buggy code still Pass tests?** Because tests might not trigger the defect, discrepancies might be masked, or assertions might fail to observe the real consequences.
2. **Same input giving different results—is it necessarily a random bug?** No. State, action sequence, timing, build, or environment can differ.
3. **Do sequential tests prove race-condition safety?** No. Relevant concurrent flows must be evaluated.
4. **If the API fails to run because staging lost connectivity, mark Fail or Blocked?** Usually **Blocked** for unexecutable functional tests, while logging an environment issue.
5. **Must we test every data × state × environment combination?** Infeasible in most projects; prioritize by risk, boundary values, state transitions, and key interactions, while documenting uncovered areas.

## 13. From a Failure to Methodical Testing Capability

When seeing erroneous behavior, do not stop at “it’s broken”. Ask in order:

**Which data? → Which initial state? → Which action sequence? → Which environment and time? → Expected result from where? → Which actual result observed? → If one condition changes, what changes?**

Finding trigger conditions turns a vague report into a **reproducible test case**, gives developers an investigation lead, and tells the team which risks have been checked. Still, observing no failures across executed cases **does not prove** the product is defect-free. Testing capability lies in choosing meaningful conditions, controlling state/environment, observing the right outputs, and stating the limits of your evidence clearly.
