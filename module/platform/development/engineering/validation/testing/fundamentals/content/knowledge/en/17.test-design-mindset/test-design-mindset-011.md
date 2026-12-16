# Bounding Test Counts with Justified Representatives Instead of Arbitrary Data

> **Learning Objectives:** After this lesson, learners can (1) explain why testing cannot try every value and every combination in many problems; (2) distinguish justified representative selection from choosing a few random or convenient values; (3) partition inputs into equivalence classes and choose representatives for each class; (4) use boundary value analysis to select failure-revealing border points; (5) combine conditions using decision tables, pairwise, and combinatorial techniques where suitable; (6) prioritize cases by risk, frequency, and detectability; (7) document rationale for selecting and excluding cases for reviewability; and (8) recognize when reducing test counts sacrifices crucial evidence, requiring deeper or un-sampled testing.

This lesson belongs to the **Test Design Mindset** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing *error – defect – failure* and *verification – validation*, test levels, and test types through test case design, data/environment preparation, manual vs. automated testing, defect logging, and risk-based coverage evaluation. This lesson focuses on a practical challenge: when input values or combinations grow too large, **how do you pick fewer cases where every case has a clear justification and still preserves essential evidence?**

## 1. Why Can't We Test Every Piece of Data?

A feature typically receives many inputs:
- quantities;
- monetary amounts;
- dates and times;
- states;
- user types;
- permissions;
- languages;
- configuration;
- linked records;
- states of the system or external services.

Even a single 32-bit integer field holds billions of values. An 8-field form with just 5 options per field yields 390,625 combinations. Add roles, browsers, network conditions, and historical records, and combinations explode.

Testing the entire input domain exhaustively is usually infeasible in time, cost, data, environment, and result readability. Yet slashing test counts by picking a few random values fails to produce trustworthy evidence. Convenient numbers like 1, 2, 3 or "one ordinary user" can miss the exact spots where defects hide: boundaries, special states, combined conditions, or unusual data.

The goal of test design is **selecting a justified representative set grounded in behavioral models and risk**. Every chosen case should answer:
- Which data class, condition, or combination does it represent?
- Why might that class/combination behave differently?
- Which rule or risk does it check?
- If this case were dropped, what evidence would be lost?
- Does another case already cover the same objective without redundant effort?

### 1.1. Fewer Cases Is Not a Standalone Goal

A smaller test suite is not automatically better. Dropping important cases just to hit a neat count shrinks coverage and lets severe defects slip through.

A high-quality test set balances:
- **Representativeness:** every key class or condition has evidence.
- **Defect detectability:** cases can expose relevant defects.
- **Independence:** expected results and data rest on clear bases.
- **Efficiency:** avoids uselessly repeating cases sharing identical objectives.
- **Maintainability:** selection rationale is understandable and updatable when rules shift.

### 1.2. Arbitrary Selection vs. Justified Selection Example

Requirement: customers may hold at most 5 active bookings.

Arbitrary selection:
- check customer with 1 booking;
- check customer with 2 bookings;
- check customer with 3 bookings.

All three sit below the limit and miss a `>` vs. `>=` bug at the boundary.

Justified selection:
- 4 bookings: still permitted to create the 5th booking;
- 5 bookings: limit reached, must reject the 6th booking;
- 6 bookings: over-limit data (if such state can exist via migration or legacy data), system must handle per policy;
- 0 bookings: checks initial state and zero-booking branch.

These values were chosen because they probe below, at, and above the boundary alongside the initial state. If the data domain forbids 6 bookings from existing, the 6-booking case can become an invalid-data test or be excluded with explicit rationale.

## 2. Modeling Input Domains Before Choosing Data

You cannot choose strong representatives without first understanding valid domains and rules. Start by identifying:
- data types and value domains;
- required vs. optional values;
- min/max limits;
- formats and units;
- cross-field constraints;
- pre- and post-operation states;
- exceptions and invalid values;
- behavior when data is missing, null, or malformed.

### 2.1. Distinguishing Syntactic vs. Business Domains

**Syntactic domain** determines whether input matches type or format rules. **Business domain** determines whether input is permitted by product rules.

Example phone number field:
- Syntax: string matching an accepted phone pattern.
- Business: number in a supported country, not blocked, eligible for this account.

A string can be syntactically valid yet business-invalid. Tests must select representatives for both classes.

### 2.2. Identifying Influencing Conditions and States

Example booking:
- whether the user is logged in;
- permission to book on behalf of others;
- slot open vs. full;
- booking cancelled or active;
- pending payment transaction;
- provider responds vs. times out;
- whether the user reached the active-booking limit.

Never select field values purely in isolation. Behavior often depends on states and relationships among conditions.

### 2.3. Using the Test Basis to Define Domains

Sources include:
- requirements and acceptance criteria;
- API schemas/contracts;
- decision tables;
- state machines;
- policies and regulations;
- verified historical data;
- past defects/incidents;
- approved technical limits and configs.

When the test basis conflicts or stays ambiguous, log questions and confirm before deciding whether a value is valid or invalid.

## 3. Equivalence Partitioning

**Equivalence partitioning** divides an input domain into groups whose values are expected to share similar behavior relative to the test objective. Instead of testing every value, pick one or more representatives from each class.

Classes are not fixed attributes of a field; they depend on rules and test objectives.

### 3.1. Age Field Example

Requirement: users aged 18 to 65 may register for the service.

Partitions:

| Class | Range | Expected behavior | Initial representative |
|---|---|---|---:|
| E1 | Age under 18 | Reject | 16 |
| E2 | From 18 to 65 | Accept | 30 |
| E3 | Age over 65 | Reject | 70 |
| E4 | Non-numeric / unparseable DOB | Validation error | "abc" |
| E5 | Missing / null value | Handle per required rule | null |

Value 30 represents the valid class; trying 30, 31, 32... is unnecessary if those values share identical behavior under this rule. Still, the valid class needs boundary tests to check 18 and 65.

### 3.2. Valid and Invalid Classes

Avoid creating one giant "invalid" bucket. Different invalid inputs can trigger distinct handling paths:
- below min;
- above max;
- wrong type;
- wrong format;
- missing field;
- null;
- not found in catalog;
- unauthorized;
- disallowed state.

For instance, an API may return 400 for syntax errors, 422 for business rule violations, and 403 for missing permissions. Lumping all invalid cases into one class misses error-mapping and access-control defects.

### 3.3. Equivalence Classes Depend on the Objective

For calculating fees, two distinct accounts can be equivalent if they share customer tier, region, and state. For checking authorization, two accounts in different tenants are not equivalent.

Therefore ask: **equivalent with respect to which behavior?** Never partition purely by superficial similarity.

### 3.4. When One Class Needs Multiple Representatives

A broad class can harbor sub-cases with differing risks:
- class start vs. middle;
- common values vs. extreme values;
- legacy data vs. new data;
- different locales;
- cache states;
- different roles or tenants.

Pick extra representatives when there is evidence parts of the class are non-uniform, or when defect history clusters bugs in a specific region.

## 4. Boundary Value Analysis

Defects cluster at borders because code uses wrong operators, rounds wrongly, mismatches units, or mishandles transition states.

**Boundary Value Analysis (BVA)** selects values at and immediately around domain limits.

### 4.1. Age Range 18 to 65 Example

Points to examine:
- 17: just below min;
- 18: exact min;
- 19: just above min;
- 64: just below max;
- 65: exact max;
- 66: just above max.

| Value | Role | Expected |
|---:|---|---|
| 17 | min - 1 | Reject |
| 18 | min | Accept |
| 19 | min + 1 | Accept |
| 64 | max - 1 | Accept |
| 65 | max | Accept |
| 66 | max + 1 | Reject |

This is a standard two-sided boundary check. For decimals, dates/times, or non-trivial intervals, confirm smallest valid unit and comparison rules before choosing "just below" or "just above."

### 4.2. Boundaries Go Beyond Min and Max

Borders can include:
- expiration dates;
- effective start instants;
- free-shipping thresholds;
- max retry counts;
- max items in cart;
- string lengths;
- file sizes;
- connection limits;
- page counts;
- state transition from pending to expired.

For instance, a coupon expires at 00:00 UTC on July 1. Tests should check:
- 1 ms before expiration;
- exact expiration instant;
- 1 ms after expiration.

Expected results depend on policy: expired at that instant or valid through end of day. Without explicit timezone and semantics, expected outcomes cannot be finalized.

### 4.3. One-Dimensional vs. Multi-Dimensional BVA

Two-value BVA typically checks at the boundary and just outside. Three-value BVA adds a point just inside. Terminology varies across literature; document the exact point set you apply.

When multiple variables exist—such as subtotal and coupon usage count—do not assume checking each variable's boundaries alone suffices. Interactions between two boundaries can expose defects. Use decision tables or target high-risk combinations.

### 4.4. Borders of Discrete and Continuous Data

- Integers: `min-1`, `min`, `min+1` are usually straightforward.
- Decimals: confirm precision/scale and smallest accepted increment.
- Dates: before, on, and after date per timezone.
- Strings: max length, Unicode characters, byte length, and normalization.
- Files: byte limits, not just character counts.
- Percentages: 0%, 100%, out-of-range values, and rounding mode.

For example, a 10-character Unicode string can occupy more than 10 bytes. If an API enforces byte limits, testing 10 ASCII characters does not represent the Unicode case.

## 5. Combining Equivalence Partitioning and Boundary Values

Both techniques complement each other:
- equivalence partitioning lowers value counts by grouping similar behavior;
- BVA targets failure-prone points along class borders.

Suggested workflow:
1. Identify valid/invalid domains.
2. Split into classes with distinct behavior.
3. Pick representatives per class.
4. Locate boundaries of each class.
5. Add points just before, at, and after each border in the right unit.
6. Check high-risk combined conditions.
7. Document which classes are covered and which are not.

Example product quantity 1 to 20:
- valid class: 1..20;
- invalid below min: less than 1;
- invalid above max: greater than 20;
- valid representative: 10;
- boundary points: 0, 1, 2, 19, 20, 21;
- missing, null, or wrong-type data checked separately if the contract can receive them.

Testing only 10 without 1 and 20 misses boundary defects. Testing only boundaries without a mid-class value can miss defects inside the valid class if internal logic branches differently.

## 6. Decision Tables for Multi-Condition Rules

When outcomes depend on multiple conditions, decision tables highlight meaningful combinations and prevent arbitrary data choices.

### 6.1. Coupon Application Example

Rules:
- coupon unexpired;
- customer has remaining uses;
- order meets threshold;
- product not excluded.

Only when all conditions hold is the coupon applied.

| Rule | Unexpired | Uses left | Meets threshold | Eligible product | Expected |
|---|---|---|---|---|---|
| R1 | Yes | Yes | Yes | Yes | Apply |
| R2 | No | Yes | Yes | Yes | Reject |
| R3 | Yes | No | Yes | Yes | Reject |
| R4 | Yes | Yes | No | Yes | Reject |
| R5 | Yes | Yes | Yes | No | Reject |

This representative rule set isolates each condition independently while holding others true. It does not yet cover all interactions or simultaneous multi-failure combinations.

### 6.2. When to Test Multiple Failing Conditions Together?

If requirements specify error-message precedence, test cases where multiple conditions fail at once. For instance, an expired coupon on an under-threshold order: which error must return? If the contract does not dictate priority, confirming rejection with zero side effects may suffice.

Do not auto-generate every combination if many produce identical behavior. Yet when validation order matters, each precedence branch may merit its own test.

### 6.3. Decision Tables Uncover Missing Requirements

Filling out cells often reveals open questions:
- If the customer exhausted uses and the coupon expired, which message wins?
- If a product is excluded yet the order meets the threshold, does the coupon apply?
- What happens if customer data is missing?

Tables do more than generate tests; they refine requirements.

## 7. Reducing Combinations with Pairwise and Combinatorial Testing

With many parameters, combinations multiply across choices. **Combinatorial testing** picks a smaller subset covering interactions up to a chosen strength.

### 7.1. What Is Pairwise Testing?

**Pairwise testing** designs a test set such that every pair of values across every pair of parameters appears at least once.

Example form:
- Browser: Chrome, Firefox, Safari;
- Role: Admin, Member;
- Locale: vi, en;
- Payment: Card, Wallet.

Exhaustive testing requires 24 combinations. Pairwise yields a much smaller set covering every value pair between any two parameters. Yet pairwise does not guarantee catching every defect; it targets pairwise interactions and can miss bugs requiring three or more simultaneous conditions.

### 7.2. When Does Pairwise Fit?

- Many configuration parameters with finite choices.
- Interaction risk is primarily pairwise.
- Exhaustive testing is not mandatory.
- Invalid combinations and constraints can be identified.
- Goal is reducing case counts while retaining purposeful interaction coverage.

For example, a browser × role × locale matrix can start with pairwise, then add targeted cases for high-risk browser/role/locale triples.

### 7.3. When Pairwise Is Insufficient

Raise interaction strength when:
- defect history depends on three or more parameters;
- sensitive security states are involved;
- parameters couple tightly;
- specific combinations carry severe impact;
- regulations or contracts mandate specific combinations.

Options include:
- 3-way or t-way testing;
- decision tables for business logic;
- exhaustive testing over small domains;
- risk-based tests;
- exploratory testing supplements.

### 7.4. Constraints and Invalid Combinations

Suppose the system specifies:
- Wallet works only on mobile;
- Safari lacks an internal extension;
- Guest role cannot use corporate payment methods.

Do not test impossible combinations and log product failures. Document constraints, exclude invalid combinations from generators, and test the constraints themselves when in scope.

### 7.5. Verifying Pairwise Coverage

A small table that looks diverse may not cover every pair. When applying pairwise:
1. List all parameters and every level per parameter.
2. Document constraints disqualifying invalid combinations.
3. Use a covering-array algorithm or tool to generate the set.
4. Verify all valid value pairs actually appear.
5. Save generator config and coverage verification results.
6. Supplement high-risk combinations not guaranteed by pairwise.

Never claim pairwise coverage merely because test counts shrank or rows look varied.

## 8. Choosing Representatives by Risk

Partitioning and combinatorial methods reduce case counts systematically. Risk analysis decides which classes or combinations need extra testing.

Consider:
- defect likelihood;
- impact if defect occurs;
- number of affected users or transactions;
- detectability before reaching users;
- recoverability;
- security, legal, or contractual obligations;
- defect history;
- complexity and dependency count.

### 8.1. Prioritization Example

An appointment-booking API accepts:
- date;
- doctor;
- time slot;
- tenant;
- payment method;
- locale.

High risks:
- two users booking the same slot concurrently;
- tenant A user accessing tenant B's schedule;
- payment timeout causing duplicate transactions;
- timezone day-shift booking the wrong date.

Lower risk might be a minor label misformatted in a rare locale, depending on product impact.

Thus, even when pairwise covers parameter pairs, the team adds concurrency tests for slots, tenant isolation, and timeout/idempotency. Pairwise never replaces risk-based tests.

### 8.2. Test Selection Rationale Matrix

| Risk | Selected representative / case | Why needed |
|---|---|---|
| Duplicate booking | Multiple requests targeting same slot | Checks concurrency invariant |
| Wrong timezone | Instants near midnight and DST if supported | Date/time boundaries |
| Limit exceeded | Values `limit-1`, `limit`, `limit+1` | Operator and boundary bugs |
| Wrong tenant access | User A accesses B's data | Data isolation |
| Provider timeout | Response arrives after timeout and retry | Unknown state, duplicates |
| Locale | Supported locales differing in sorting/format | Locale-dependent behavior |

Recording rationale helps reviewers see why each test exists and helps the team adapt when risks change.

## 9. Using Historical Data and Defects to Pick Representatives

Real usage data and past defects signal where testing matters.

### 9.1. Usage Frequency

Frequently used flows carry high impact when broken. Yet do not test only high-traffic paths; rare but critical flows like refunds, account recovery, or permission management can carry severe consequences.

### 9.2. Real Data Distributions

Analytics or logs help reveal:
- common values;
- size distributions;
- device types;
- locales;
- states;
- error rates;
- peak traffic windows.

Use data to pick representative values while safeguarding PII, secrets, and sensitive data. Aggregate, anonymize, or synthesize test datasets.

### 9.3. Defect History

If prior bugs clustered around:
- exact threshold values;
- Unicode inputs;
- repeated requests;
- timeout states;
- multi-tenant accounts;
- legacy multi-year records;

then ensure those areas stay represented in the suite. Fixed defects should yield suitable regression cases rather than living only in reports.

### 9.4. Avoiding Data Bias

Production data can skew toward:
- major customers;
- one country;
- one device class;
- peak hours;
- recent records;
- power-user behavior.

Testing only common data misses edge users still covered by the contract. Blend typical data, boundaries, exceptions, and controlled synthetic data.

## 10. When Should You Not Reduce Case Counts?

Certain areas are unsuitable for aggressive sampling:
- legal or audit mandates requiring specific evidence;
- payments, finance, or high-impact authorization;
- strict data invariants;
- small input domains cheap to test exhaustively;
- defects known to trigger only on specific combinations;
- algorithms with small state spaces yet high risk;
- destructive migrations or irreversible operations;
- mandatory safety or security controls.

In such cases:
- run exhaustive tests on finite domains;
- raise interaction strength from pairwise to t-way;
- apply formal methods or model-based testing where suitable;
- add independent reviews;
- verify across multiple environments;
- require explicit risk sign-off.

**Reducing case counts must never drop mandatory checks or hide unacceptable risks.**

### 10.1. Example Where Exhaustive Makes Sense

A parser handles a state enum with exactly 6 values, each having one clear transition. Testing all 6 values can be cheaper than designing sampling rules. Never apply pairwise or pick one representative when the entire domain is small and critical.

### 10.2. Example Requiring Higher Interaction Strength

An authorization system has:
- 4 roles;
- 3 tenant types;
- 5 resource states;
- 3 operations.

Total combinations equal 180. If a bug occurs only when role Support exports an archived resource belonging to another tenant, pairwise might skip that exact combo. Define specific security rules and add targeted cases; some subsets may warrant exhaustive testing.

## 11. Documenting Rationale for Selected and Excluded Cases

A compact test set must explain why chosen representatives suffice for stated objectives.

### 11.1. What to Document

- test basis and version;
- input domains;
- equivalence classes;
- selected representatives and rationale;
- tested boundaries;
- combinations/interaction strength;
- covered risks;
- excluded cases and reasons;
- assumptions or constraints;
- untested gaps;
- reviewer/approver;
- review cadence/triggers.

### 11.2. Rationale Example

~~~text
Feature: Active booking limit
Rule: A customer may hold at most 5 active bookings

Equivalence classes:
- 0..4 bookings: eligible to create booking
- 5 bookings: limit reached
- >5 bookings: out-of-domain data, handle per policy
- missing/wrong-type count: validation/data integrity

Selected values:
- 0: initial state
- 4: just below limit
- 5: exact limit
- 6: over-limit data
- null: missing value if reachable via API/storage

Rationale:
- 4/5 verify operators and limits
- 0 checks initial-user flow
- 6 checks resilience against legacy/corrupt data
- null checks validation or integrity

Not selected:
- 1, 2, 3: same behavioral class as 4 for the limit goal;
  no known distinct branches or risks.

Open risk:
- Concurrency with multiple requests creating bookings needs separate testing.
~~~

The justification for omitting 1, 2, 3 holds only if no other rules distinguish them. If pricing tiers, permissions, or quotas vary per tier, re-partition accordingly.

### 11.3. Keep Rationale Updated

When requirements change the limit from 5 to 8, revisit classes and representatives. Do not keep stale rationale merely because tests pass. Outdated rationale creates an illusion of completeness while drifting away from the contract.

## 12. Combining Techniques to Build a Lean, Justified Suite

No single technique fits every problem. A combined workflow:

1. **Read test basis:** identify behaviors, domains, limits, and exceptions.
2. **Equivalence partitioning:** group inputs sharing expected behavior.
3. **Add BVA:** select values hugging borders.
4. **Decision tables:** map interacting conditions producing distinct outcomes.
5. **Pairwise/t-way:** shrink independent parameter combinations where suitable.
6. **Risk-based selection:** add high-impact, defect-history, and rare-but-critical cases.
7. **Exhaustive when feasible:** do not sample small domains or mandatory checks.
8. **Review rationale:** confirm no class or risk fell through the cracks.
9. **Persist test set and traceability:** know what every case represents.
10. **Update from defects:** add regression cases whenever missed classes or combinations appear.

### 12.1. Selection Flow Diagram

~~~mermaid
flowchart TD
  A["Read requirements and define input domains"] --> B["Many values or combinations?"]
  B -- "No" --> C["Test exhaustively if cost is reasonable"]
  B -- "Yes" --> D["Divide into equivalence classes"]
  D --> E["Choose representatives and boundary values"]
  E --> F["Multiple interacting conditions?"]
  F -- "Yes" --> G["Decision table / pairwise / t-way"]
  F -- "No" --> H["Risk review"]
  G --> H
  H --> I{"High risk or mandatory rule?"}
  I -- "Yes" --> J["Add deep or exhaustive tests"]
  I -- "No" --> K["Review rationale and coverage"]
  J --> K
  C --> K
  K --> L["Finalize test set and record untested gaps"]
~~~

## 13. End-to-End Example: Selecting Cases for Money Transfer

### 13.1. Requirements

A user can transfer money when:
- source account is active;
- available balance is sufficient;
- transfer amount is from 10,000 to 50,000,000 VND;
- recipient account is valid;
- transaction stays within daily limit;
- transaction authentication is valid.

When all conditions hold, record the transaction once and update balances accurately. If ineligible, never debit funds.

### 13.2. Partitions and Boundaries

| Condition | Representative classes / boundaries |
|---|---|
| Amount | Below 10,000; 10,000; mid-range value; 50,000,000; over 50,000,000 |
| Balance | Less than amount; equal to amount; greater than amount |
| Account | Active; locked; closed; non-existent |
| Recipient account | Valid; non-existent; locked if contract defines rule |
| Daily limit | Within limit; exact limit reached; over limit |
| Authentication | Valid; wrong; expired; missing |

### 13.3. Do Not Multiply All Combinations Blindly

Multiplying classes produces many combinations. A core suite can:
- test happy path with mid-range amount;
- test amount at min and max;
- test just outside min/max;
- test balance equal to and less than amount;
- test locked/closed accounts;
- test invalid recipient;
- test exact and exceeded daily limit;
- test wrong/expired auth;
- test retry with same idempotency key;
- test concurrent transfers drawing on the same balance.

Targeted combinations worth testing:
- balance just sufficient with amount at min;
- amount at max with daily limit remaining exact;
- locked account with valid token;
- timeout after bank recorded transaction;
- two concurrent requests from the same account.

These combinations matter because they trigger distinct behavior or high impact. Pairwise can screen general interactions, yet cannot replace mandatory financial/concurrency scenarios.

### 13.4. Goal-Oriented Test Sets Example

| Test set | Focus cases | Decision supported |
|---|---|---|
| Pre-merge fast | Happy path, min amount, invalid auth | Is build healthy enough for further testing? |
| Transfer rule regression | Min/max, balance, account state, daily limit | Are transfer rules still intact? |
| Security | Locked account, invalid/expired auth, recipient access | Are permissions and auth enforced? |
| Reliability/integration | Timeout, retry, idempotency, provider responses | Do transactions stay consistent on failure? |
| Concurrency/data integrity | Two transfers competing for same balance | Does balance never go negative or double-debit? |
| Release readiness | High-risk subset across suites above | Is evidence sufficient to release? |

### 13.5. Disclose Untested Scope Openly

For example, the team has not tested:
- all browsers;
- every locale;
- every amount value;
- every account-and-state combination;
- every provider failure mode.

Reports must state chosen sets, rationale, untested scope, and residual risk. Never claim "covered all scenarios" just because representative classes passed.

## 14. Practice Exercise: Reducing Cases for a Booking Form

### Context

A booking form has these fields:
- Age: 18–65;
- Customer type: new or existing;
- Channel: web or mobile;
- Locale: vi or en;
- Payment: card or wallet;
- Slot: open or full.

Taking the Cartesian product yields 768 combinations: 48 integer ages (18 to 65) times 2 options for each remaining field. Yet not every combination warrants its own test.

### 14.1. Tasks

1. Partition age into valid and invalid classes, adding boundary points.
2. Identify behavioral classes for open/full slot.
3. Choose cases checking new vs. existing customers.
4. Propose pairwise across channel, locale, and payment method.
5. Identify high-risk combinations to add outside pairwise.
6. Document rationale for at least three excluded values.
7. List conditions requiring exhaustive or deep testing.
8. Write a short report on coverage and untested scope.

### 14.2. Suggested Answer

**Age:** under 18, 18, mid-range representative, 65, over 65; also test missing/bad format if API accepts them.

**Slot:** open allows proceeding; full rejects or suggests alternatives per contract. Test two concurrent requests for the same slot if uniqueness is an invariant.

**New/existing customer:** may differ in profile handling, promos, or verification; do not merge if behavior differs. Pick at least one case per class and add boundary/risk cases if policies diverge.

**Pairwise:** apply a covering array or tool over Channel × Locale × Payment; verify every valid pair is covered and exclude unsupported combinations per confirmed constraints.

**High-risk combinations:** mobile + wallet + slot just filled; existing customer + full slot; repeated request on flaky network; locale/timezone crossing midnight; two users booking the same slot.

**Exclusion rationale:** ages 25, 26, 27 share the same mid-domain valid behavioral class if no age-specific rules exist; one representative suffices. Keep 18 and 65 because they are boundaries—never drop 18 or 65 just to shrink case counts.

**Exhaustive or deep testing:** small state enums; all mandatory permissions; slot concurrency; combinations touching payments and personal data per policy.

**Report:** state class counts, representatives, boundary points, pairwise parameters, risk-based additions, constraint exclusions, and untested scope.

### Self-Check Questions

1. Why can't we test every value in many input domains?
2. On what principle does equivalence partitioning rely?
3. Why might an "invalid" class need splitting into multiple classes?
4. What does Boundary Value Analysis add to equivalence partitioning?
5. When are decision tables helpful?
6. What does pairwise testing guarantee and not guarantee?
7. When are 3-way/t-way or exhaustive testing needed?
8. Why choose representatives by risk rather than usage frequency alone?
9. What should a test set's rationale record?
10. Why doesn't common production data represent the full contract?
11. When must test counts not be reduced?
12. When a test is excluded from a suite, what must be known?

**Answer Guidance:** (1) Values/combinations grow rapidly and cost becomes infeasible. (2) Values within a class share expected behavior for a specific objective. (3) Syntax errors, missing data, out-of-bounds, and missing permissions can trigger distinct outcomes. (4) Targets points on and near borders prone to operator/rounding bugs. (5) When outcomes depend on multiple interacting conditions needing clear rule visibility. (6) Pairwise covers all pairs across parameter pairs; does not guarantee catching 3+ condition defects. (7) When risk, defect history, or mandates require deep interactions; exhaustive when domains are small and affordable. (8) Rare failures can still carry severe impact. (9) Test basis, classes, representatives, boundaries, risks, exclusions, and untested scope. (10) Real traffic skews toward happy paths and omits exceptions/boundaries. (11) Under mandatory rules, high risk, small domains, or strict invariants. (12) Reason for exclusion and proof equivalent coverage exists elsewhere.

## 15. Checklist for Justified Representative Selection

**Before selecting**
- [ ] Test basis, version, and owner are clear?
- [ ] Valid domains, invalid domains, and inter-field rules are described?
- [ ] Syntactic vs. business domains are distinguished?
- [ ] Influencing states, permissions, and dependencies are identified?

**When selecting representatives**
- [ ] Every equivalence class has a rationale and representative value?
- [ ] Key invalid classes are separated?
- [ ] Min/max and state-transition boundaries are tested?
- [ ] Decision tables cover rules yielding distinct outcomes?
- [ ] Pairwise/t-way is applied with accurate scope and constraints?
- [ ] High-risk combinations have supplemental tests?
- [ ] Exhaustive testing is considered for small or mandatory domains?

**When reviewing and maintaining**
- [ ] Rationale exists for both selected and excluded cases?
- [ ] Coverage reports classes, boundaries, interactions, and risks explicitly?
- [ ] Untested scope and assumptions are disclosed?
- [ ] Defect history feeds updates to representatives?
- [ ] Rationale is revisited when requirements or risks change?
- [ ] Expected outcomes have independent bases and fitting evidence?

---

**Takeaway:** Do not choose test data just because it is easy to enter or script. Model input domains, split equivalence classes, check boundary values, use decision tables and pairwise/t-way for suitable interactions, and supplement with risk-based and defect-history cases. Every representative needs a reason; every excluded case needs an explanation; untested scope must be disclosed openly. When domains are small, consequences severe, or mandates apply, test deeply or exhaustively. **The goal is cutting redundancy while keeping enough evidence for sound quality decisions.**
