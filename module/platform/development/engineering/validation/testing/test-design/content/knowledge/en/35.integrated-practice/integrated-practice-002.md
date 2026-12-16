# Converting Discount or Authorization Policies into Decision Tables

In **VALIDATION_TESTING_TEST_DESIGN**, many business outcomes depend simultaneously on several conditions. Whether an order receives a discount may depend on membership tier, order value, coupon validity, product category, and promotion stacking rules. Whether a user can read or modify a resource may depend on identity, role, tenant, object-level permissions, and resource state. When writing tests sentence by sentence from prose, teams easily miss condition combinations, create inconsistent expectations, or repeat tests without increasing coverage.

A decision table turns a policy into testable conditions and actions. Each column represents a rule: a combination of conditions and the corresponding outcome. The table reveals missing branches, overlapping rules, impossible conditions, and conflicting outcomes before test cases are written.

This lesson walks through converting a discount policy or authorization policy into a decision table, deriving test cases, selecting representative data, and maintaining traceability. Examples use a discount policy and an access policy to illustrate the same method across two business domains.

After this lesson, learners can:

- Break prose policies into conditions, values, and actions.
- Identify meaningful rules and condition combinations.
- Use Yes/No, specific values, and don't care markers properly.
- Detect missing, overlapping, conflicting, or impossible rules.
- Reduce a table while preserving coverage of important decisions.
- Convert each rule into a test case with preconditions, inputs, actions, and expected results.
- Select boundary data and data that distinguishes rules.
- Test precedence and exclusion conditions.
- Apply decision tables to discounts and authorization.
- Link policies, rules, risks, test cases, and evidence.

## 1. When Should You Use a Decision Table?

Decision tables fit when an outcome depends on multiple conditions combined together. They are especially useful for policies containing phrasing like "if A and B, unless C, except when D...".

### Discount Policy Example

- VIP members get 10% off.
- Standard members get 5% off.
- Non-members receive no tier discount.
- Orders must meet a minimum threshold to qualify for promotions.
- Some products are excluded.
- Coupons may have their own conditions and stacking rules.

Testing only a VIP order may miss defects when a coupon is expired, the order is below the threshold, or a product belongs to an excluded group.

### Authorization Policy Example

- Only authenticated users may access resources.
- Users must have a permission appropriate to the action.
- The resource must belong to an allowed tenant or scope.
- Some resource states permit read-only access.
- Admins may have broader permissions within their tenant, but do not implicitly gain cross-tenant access.

A test checking only role may miss object-level authorization bugs or tenant isolation failures.

### Signs You Should Build a Decision Table

- Two or more business conditions influence the outcome.
- Conditions can combine in multiple ways.
- Exceptions or precedence rules exist.
- The team struggles to enumerate all branches in prose.
- Existing tests have inconsistent expectations.
- You need to prove every rule has representative tests.

If there is only one simple condition with two outcomes, a few direct tests may suffice. Do not build a complex table for a rule with no combinations.

## 2. Components of a Decision Table

A decision table typically has four parts:

1. Conditions: factors affecting the decision.
2. Condition entries: the value of each condition within each rule.
3. Actions: outcomes the system must perform.
4. Rule: a column combining condition entries and specifying actions.

### Structural Example

| Component | Rule 1 | Rule 2 | Rule 3 |
|---|---|---|---|
| Condition A | Yes | Yes | No |
| Condition B | Yes | No | — |
| Action X | Execute | No | No |
| Action Y | No | Execute | Execute |

The symbol "—" means the condition does not affect that rule (don't care). It does not mean missing data or an unknown value.

Each column should answer: which conditions must be true, which must be false, which have no effect, which actions must occur, and which actions are forbidden. If a column cannot be translated into a clear business sentence, review how conditions were split or how the table was reduced.

### Distinguishing Condition and Action

"User has role ADMIN" is an input condition. "Allow update" is an action/decision. Do not place desired outcomes into the condition section, as doing so begs the conclusion.

## 3. Converting Prose Policies into Conditions

Before building the table, break policy sentences into evaluable clauses.

### Step 1: Identify the Final Decision

State the decision to be made in one sentence:

- Should a discount be applied?
- What is the discount rate?
- Is the action allowed?
- Can the resource be read, created, updated, or deleted?
- Is additional approval required?

If a policy produces multiple independent outcomes, multiple action rows or multiple linked decision tables may be needed.

### Step 2: Extract Conditions

Example: "Apply member discount if the account is active, the order meets the threshold, and the product is not excluded."

Conditions:

- Is a member?
- Is the account active?
- Does the order meet the threshold?
- Is the product excluded?

### Step 3: Define Value Domains

| Condition | Possible Values |
|---|---|
| Membership tier | VIP, STANDARD, NONE |
| Account active | Yes, No |
| Order meets threshold | Yes, No |
| Product excluded | Yes, No |

Do not force Yes/No on a condition with three or more states if doing so loses business distinctions.

### Step 4: Identify Actions

Examples: apply 10% discount, apply 5% discount, apply no discount, reject request, require approval, or allow read but deny update.

### Step 5: Record Assumptions and Open Questions

If the policy does not clarify whether a coupon stacks with a member discount, do not pick a calculation method yourself. Record it as a point to confirm. A good decision table exposes ambiguities instead of hiding them behind assumptions.

## 4. Rules for Writing Good Conditions

Conditions should be semantically independent, have clear value domains, and be evaluable before the action executes.

### Avoid Compound Conditions

Do not use a single condition "valid user" if it bundles:

- Authenticated.
- Active account.
- Appropriate role.
- Resource-level permission.
- Belongs to the right tenant.

Splitting into separate conditions reveals exactly which rule drives the outcome and which tests are missing.

### Avoid Redundant Conditions

"User is logged in" and "token is valid" may be related but are not necessarily equivalent. A valid token is authentication proof; logged-in state may also involve session, revocation, or context. Merge them only when policy defines them as the same predicate.

### Use Observable Conditions

"Good customer" is too vague. Replace it with verifiable attributes such as LoyaltyTier = GOLD, AccountStatus = ACTIVE, or RiskScore below an approved threshold. Do not invent numeric thresholds if the policy has not defined them.

### Distinguish State and Event

"Payment captured" is a confirmed state or result. "Received PaymentCaptured callback" is an event. The two concepts can differ if callbacks arrive duplicated or out of order. Choose the right condition type per policy.

## 5. Building the Full Decision Table Before Reducing

With n Boolean conditions, the theoretical number of combinations is 2^n. If conditions are multi-valued, the number of combinations is the product of each condition's value count. Not all combinations are valid, but the initial table helps uncover unexamined cases.

### Two-Condition Example

Policy: allow update only when user is authenticated and has EDIT permission.

| Condition | Rule 1 | Rule 2 | Rule 3 | Rule 4 |
|---|---|---|---|---|
| Authenticated? | Yes | Yes | No | No |
| Has EDIT permission? | Yes | No | Yes | No |
| Allow update? | Yes | No | No | No |

The table lists all four combinations. It shows that both authentication and permission are required.

### Impossible Conditions

If a combination cannot exist under the model, document the reason. For instance, if the system cannot grant permissions to an unauthenticated principal, the combination "unauthenticated yet has valid permission context" may not be a product-creatable state. Even so, you may still need tests sending forged claims to verify the server does not trust client-supplied data.

Do not omit a combination merely because it is rare; there must be a model or architectural basis.

### Classifying Combinations

- Valid: can occur in the system.
- Invalid by model: prevented by data constraints or state model.
- Adversarial input: intentionally forged data to test boundaries.
- Unknown: insufficient information.

Unknown combinations must be clarified or tracked as assumptions; never treat them as invalid automatically.

## 6. Reducing the Table via Don't Care and Rule Grouping

After listing combinations, equivalent columns can be collapsed. Reduction improves readability and helps derive representative tests, but must never hide influential conditions.

### Don't Care

If a condition does not affect a rule's outcome, use "—".

Example: when the user is unauthenticated, the decision is always DENY regardless of role claims:

| Condition | Rule 1 |
|---|---|
| Authenticated? | No |
| Has EDIT role? | — |
| Has object permission? | — |
| Decision | DENY |

This means the remaining conditions do not alter the outcome in this rule. A test can pick a representative, while still verifying separately if needed that the server does not trust forged client claims.

### Merging Equivalent Rules

If two combinations differ in only one condition and produce the same action, they can be merged with don't care when that condition truly has no effect:

| Condition | Rule A | Rule B | Merged Rule |
|---|---|---|---|
| Authenticated? | Yes | Yes | Yes |
| EDIT role? | Yes | No | — |
| Object permission? | No | No | No |
| Decision | DENY | DENY | DENY |

### When Not to Merge

Do not merge if audit events, error codes, response contracts, or side effects differ; if the condition affects risk; or if a specific security control must be proven. Unauthenticated and authenticated-but-forbidden are both denied, yet separate tests may be needed because authentication failure and authorization failure are two distinct boundaries.

## 7. Detecting Overlapping and Conflicting Rules

A policy can have multiple rules matching the same input. If actions differ, the outcome will depend on evaluation order or implementation.

### Rule Overlap

Example:
- Rule A: VIP gets 10% off.
- Rule B: Valid coupon gets 15% off.
- Policy does not clarify whether they stack or which rule takes precedence.

A VIP order with a valid coupon matches both rules. The policy has not determined the outcome.

### Rule Conflict

If the same combination of conditions leads to Rule A = ALLOW and Rule B = DENY, this is a conflict that must be resolved. Do not use row ordering in the table to silently pick an outcome if the policy has not defined precedence.

### Review Questions

- Are the rules mutually exclusive?
- Can a single input match multiple rules?
- If multiple rules match, which rule takes precedence?
- Should any actions stack?
- Is there a default rule when no rule matches?
- Is there any rule that can never match due to contradictory conditions?

### Default Rule

For sensitive decisions, define default behavior explicitly. Authorization typically uses default deny: if no allow rule matches, deny. For discounts, the default may be no promotion applied. The default must come from policy and appear in the table.

## 8. Complete Example: Decision Table for a Discount Policy

Suppose the business owner has confirmed the following policy:

- VIP members can receive a 10% discount.
- STANDARD members can receive a 5% discount.
- Non-members receive no tier discount.
- The account must be ACTIVE.
- The order must have a subtotal of 500,000 or more.
- Excluded products do not receive member discounts.
- No coupons are in scope for this example.

### Identifying Conditions

| Code | Condition | Values |
|---|---|---|
| C1 | Membership tier | VIP, STANDARD, NONE |
| C2 | Account ACTIVE? | Yes, No |
| C3 | Subtotal reaches 500,000? | Yes, No |
| C4 | Contains excluded product? | Yes, No |

### Identifying Actions

- A1: apply 10% discount.
- A2: apply 5% discount.
- A3: do not apply member discount.
- A4: reject operation if account is not ACTIVE, per the example's contract assumption.

If in real business logic inactive customers can still browse prices but cannot check out, separate "compute display price" from "allow order placement." Do not use one action to conflate two different decisions.

### Decision Table

| Condition / Action | R1 | R2 | R3 | R4 | R5 | R6 |
|---|---|---|---|---|---|---|
| C1: Membership tier | VIP | VIP | STANDARD | STANDARD | NONE | — |
| C2: Account ACTIVE? | Yes | Yes | Yes | Yes | Yes | No |
| C3: Subtotal meets threshold? | Yes | No | Yes | No | Yes/No | — |
| C4: Excluded product? | No | — | No | — | — | — |
| A1: 10% discount | Yes | No | No | No | No | No |
| A2: 5% discount | No | No | Yes | No | No | No |
| A3: No member discount | No | Yes | No | Yes | Yes | — |
| A4: Reject operation | No | No | No | No | No | Yes |

In the table, rules use "—" when a condition does not affect the decision. Column R6 is the inactive rule. Values in the table are illustrative; confirm actual policy before use.

### Selecting Test Data

| Test ID | Tier | ACTIVE | Subtotal | Excluded Product? | Expected |
|---|---|---|---:|---|---|
| TC-DISC-01 | VIP | Yes | 600,000 | No | 10% discount |
| TC-DISC-02 | VIP | Yes | 499,999 | No | No discount |
| TC-DISC-03 | STANDARD | Yes | 600,000 | No | 5% discount |
| TC-DISC-04 | STANDARD | Yes | 499,999 | No | No discount |
| TC-DISC-05 | NONE | Yes | 600,000 | No | No discount |
| TC-DISC-06 | VIP | Yes | 600,000 | Yes | No member discount |
| TC-DISC-07 | VIP | No | 600,000 | No | Rejected per policy |

### Boundary Checks

For the 500,000 threshold:
- 499,999: below threshold.
- 500,000: exact threshold.
- 500,001: above threshold.

TC-DISC-01 with 600,000 does not prove the "500,000 or more" condition. A test at the exact 500,000 boundary is needed.

### Detailed Expected Results

Do not assert only the discount rate. You may need to verify:
- Discount amount is calculated accurately.
- Subtotal is not altered.
- Total after discount follows rounding rules.
- Two discount tiers are not applied simultaneously if policy forbids stacking.
- Inactive account does not create an order if the action rejects checkout.

If the policy involves tax, coupons, or rounding, those are related rules that should be modeled separately or added intentionally as conditions/actions.

## 9. Complete Example: Decision Table for Authorization

Suppose the policy is:

- Principal must be authenticated.
- A user can read a resource if the resource belongs to their tenant and they have READ permission.
- A user can update a resource if the resource belongs to their tenant, they have EDIT permission, and the resource state is DRAFT.
- An ADMIN within a tenant can read and update resources in that tenant.
- No cross-tenant access.
- Default DENY.

### Identifying Conditions

| Code | Condition | Values |
|---|---|---|
| C1 | Principal authenticated? | Yes, No |
| C2 | Resource in same tenant? | Yes, No |
| C3 | Has READ permission? | Yes, No |
| C4 | Has EDIT permission? | Yes, No |
| C5 | Actor is ADMIN in tenant? | Yes, No |
| C6 | Resource state is DRAFT? | Yes, No |
| C7 | Action | READ, UPDATE |

Action is an input chosen for a single evaluation; two separate tables can be built for READ and UPDATE so outcomes are not mixed.

### Decision Table for READ

| Condition / Action | R1 | R2 | R3 | R4 |
|---|---|---|---|---|
| C1: Authenticated? | No | Yes | Yes | Yes |
| C2: Same tenant? | — | No | Yes | Yes |
| C3: READ permission? | — | — | Yes | No |
| C5: Tenant ADMIN? | — | — | — | Yes |
| A1: ALLOW READ | No | No | Yes | Yes |
| A2: DENY | Yes | Yes | No | No |

R4 represents a tenant admin being able to read per policy. You must verify that an admin in a different tenant is still denied, because admin privileges do not cross tenant boundaries.

### Decision Table for UPDATE

| Condition / Action | U1 | U2 | U3 | U4 | U5 |
|---|---|---|---|---|---|
| C1: Authenticated? | No | Yes | Yes | Yes | Yes |
| C2: Same tenant? | — | No | Yes | Yes | Yes |
| C4: EDIT permission? | — | — | Yes | No | — |
| C5: Tenant ADMIN? | — | — | — | — | Yes |
| C6: Resource DRAFT? | — | — | Yes | — | Yes |
| A1: ALLOW UPDATE | No | No | Yes | No | Yes |
| A2: DENY | Yes | Yes | No | Yes | No |

This table must be verified against detailed policy: if admins must still obey the DRAFT state, U5 is right; if admins have an exception to edit other states, add a dedicated rule and test. Never infer admin permissions from the role name.

### Representative Test Suite

| Test ID | Actor/Context | Resource | Action | Expected |
|---|---|---|---|---|
| TC-AUTH-01 | Unauthenticated | Any | READ | DENY |
| TC-AUTH-02 | Tenant A user, has READ | Tenant B resource | READ | DENY |
| TC-AUTH-03 | Tenant A user, has READ | Resource A | READ | ALLOW |
| TC-AUTH-04 | Tenant A user, no EDIT | Resource A in DRAFT | UPDATE | DENY |
| TC-AUTH-05 | Tenant A user, has EDIT | Resource A in DRAFT | UPDATE | ALLOW |
| TC-AUTH-06 | Tenant A user, has EDIT | Resource A not in DRAFT | UPDATE | DENY |
| TC-AUTH-07 | Tenant A admin | Tenant B resource | READ/UPDATE | DENY |

### Checking Beyond the Response

For every DENY case, verify:
- No unauthorized resource content is returned.
- No data is modified.
- No business event is emitted.
- Audit logs record the right principal, resource, action, and outcome if policy requires.

For ALLOW, verify only in-scope resources are accessed and only the authorized action is performed.

## 10. Converting Rules into Test Cases Using Arrange, Act, Assert

Each rule is turned into an executable test case or data row.

### Arrange

Prepare actor, role, tenant, or membership; resource and state; inputs and boundary values; policy/configuration version; and dependencies if applicable.

### Act

Execute a single decision: calculate discount, apply coupon, read resource, update resource, or send the corresponding request/command.

### Assert

Verify the decision or response, discount value or granted permission, persisted state, events and side effects, forbidden behaviors, and audit evidence if required.

### Test Case Template

~~~text
Test ID:
Policy ID:
Rule ID:
Requirement / Risk ID:

Arrange:
- Actor and context:
- Resource/order state:
- Condition values:
- Input:

Act:
- Operation:

Assert:
- Decision:
- Expected response/result:
- Expected state:
- Expected side effects:
- Forbidden side effects:
- Audit evidence:

Cleanup:
~~~

## 11. From Decision Table to Minimum Test Suite

The goal is to pick tests representing the rules to protect while keeping tests for boundaries and special risks.

### Rule Coverage

Rule coverage requires each rule to have at least one executed test. If a table has six valid rules, prove all six are tested or explain how a parameterized test with multiple data rows covers them.

### Condition Coverage

Condition coverage checks that each condition takes on its important values. For example, authenticated must have both Yes and No; same tenant must have both Yes and No.

Condition coverage alone does not guarantee all combinations are tested. A suite can touch both Yes/No of every condition while missing an interaction between two conditions.

### Rule/Decision Coverage

Every rule column should be executed at least once. For high-risk policies, both positive and negative rules should be tested.

### Boundary Coverage

Decision tables often use categorical conditions such as "meets threshold." Add tests just below, exactly at, and just above the threshold to verify the predicate is evaluated accurately.

### Pairwise and Risk Combinations

When there are many conditions, combinations grow rapidly. Pairwise or risk-based selection can reduce test count, but never replace tests for critical business rules, omit combinations that caused incidents, drop conflict/precedence combinations, or use pairwise to claim all rules were tested.

If a policy has a critical three-condition interaction, test that exact combination even if pairwise does not select it.

### One Rule May Need Multiple Tests

A rule "subtotal >= 500,000" may require at least three boundary tests. Rule coverage is one dimension; boundary coverage is another. Do not confuse a test at 600,000 with testing the threshold.

## 12. Detecting Incomplete or Inconsistent Rules

Decision tables help catch policy issues before tests are implemented.

### Missing Rules

A combination has no column or matches no rule. Determine whether it is a valid combination lacking a decision, an impossible state, a default-rule case, or a missing condition in the model.

### Overlapping Rules

An input matches multiple rules. If actions match, they can be collapsed after verification. If actions differ, precedence or policy clarification is required.

### Contradictory Rules

The same combination of conditions leads to two opposite actions. For example, the same user, resource, tenant, and action yielding both ALLOW and DENY.

### Impossible Rules

A rule's conditions contradict themselves, such as AccountStatus = ACTIVE and AccountStatus = LOCKED simultaneously, Subtotal < 500,000 and Subtotal >= 500,000, or a resource belonging to two tenants in a single-owner-tenant model.

This may be a miswritten rule or an intentional corruption-state test to construct. Document the intent clearly.

### Default Behavior

If no rule matches, you must know what the system does. For authorization, default deny is usually the safe rule; for discounts, default no discount may be the policy. Confirm against an authoritative source.

## 13. Testing Precedence and Exceptions

Some policies have general rules and special rules. The table must show precedence or exclusion conditions.

For example:
- General rule: users with EDIT can update DRAFT resources.
- Special rule: LOCKED resources cannot be updated by regular users.
- More specific rule: compliance officers may read LOCKED resources but not edit them.

Without clear ordering or scope, a user might match both a general allow rule and a special deny rule.

This can be expressed by adding exclusion conditions to the general rule, explicitly marking priority/precedence, separating decision tables by action type, or using default deny and listing only allow cases.

Precedence tests should include:
- Matching only the general rule.
- Matching only the special rule.
- Simultaneously satisfying both the general rule and the exception.
- Nearly satisfying the exception condition without triggering it.

Expectations must confirm which rule wins and why.

## 14. Verifying Data and Fixtures for Each Rule

An accurate table can still yield weak tests if fixtures fail to represent conditions accurately.

### Data Must Make Conditions Explicit

Example tenant test:
- Principal belongs to tenant A.
- Resource belongs to tenant B.
- READ permission is granted to principal in tenant A.
- No cross-tenant exception exists.

Do not just create two different IDs and assume they belong to two different tenants. Fixtures must represent tenant relationships explicitly.

### Checking Boundary Data

For subtotal:
- Use amounts with explicit units and scale.
- Specify currency.
- Specify whether tax/discount is calculated before or after the threshold.
- Verify rounding.
- Avoid floating-point if the domain uses decimal or integer minor units.

### State Data

For authorization, resource state must be created via factories or fixtures with explicit state. Never reuse an object mutated by another test.

### Minimal Fixtures

Each test needs only the relevant actor, resource, and policy conditions. Small fixtures make rules easier to read and reduce coupling.

## 15. Verifying Expected Results and Side Effects

Decision tables typically show the primary decision, yet tests must check ensuing effects.

### For Discounts

Verify discount rate, discount amount, subtotal, total after discount, rounding per currency policy, and no duplicate promotions applied. If checkout is rejected, verify no order is created or illegally transitioned.

### For Authorization

Verify ALLOW or DENY per policy, response per API contract, no out-of-scope data disclosure, no resource mutation on DENY, no events emitted or side-effecting dependencies called illegally, and accurate audit records if required.

A request returning 403 while still modifying data is a bug. A request returning 200 with a wrong discount amount is also a bug. Assertions must track business outcomes and relevant persistence evidence.

## 16. Controlled Minimization of Tables and Test Suites

Full tables can grow large. Reduce them using don't care, rule grouping, or splitting into smaller tables while preserving decisions.

### Splitting Independent Decisions

If a workflow has two decisions—whether the user has access and, if so, whether they can edit—split into two linked decision tables. Avoid a giant table deciding authentication, authorization, validation, and business state together when those decisions have separate oracles.

### Merging Equivalent Rules

Merge only when differing conditions truly have no effect, actions and side effects are identical, no boundary or risk coverage is lost, and the merge is explainable via don't care.

### Keeping Unique Tests

Do not remove a test if it is the sole case protecting a role or tenant boundary, boundary value, exception/precedence rule, historical defect, or critical side effect.

### Evaluating Coverage Before and After

Record counts of rules, condition values, boundaries, risks, and side effects checked before/after minimization. Fewer tests do not automatically prove a better suite.

## 17. Common Mistakes

| Mistake | Consequence | How to Improve |
|---|---|---|
| Bundling multiple ideas into one condition | Unclear which rule decides | Split conditions by predicate |
| Using Yes/No for multi-state conditions | Loses business distinctions | Enumerate actual value domains |
| Skipping unimagined combinations | Missing rules or default behavior | Build full table before reducing |
| Using don't care arbitrarily | Hides risky branches | Prove the condition has no effect |
| Not defining precedence | Overlapping rules depend on implementation order | Specify priority or clarify policy |
| Testing only one allow rule | Misses default deny and negative cases | Test allow, deny, and exceptions |
| Asserting only status code | Misses wrong data or side effects | Check state, amount, events, and audit |
| Ignoring boundaries | Threshold defects go undetected | Test below, at, and above boundaries |
| Using fixtures without explicit relationships | Tenant/ownership tests are unreliable | Model relationships clearly in fixtures |
| Treating pairwise as full coverage | Misses important combined rules | Retain tests for known interactions and risks |
| Minimizing only to shrink test count | Loses independent evidence | Evaluate coverage delta |
| Using implementation as source of expectations | May replicate the same bug in the test oracle | Use confirmed policy |

## 18. Decision Table and Test Case Templates

### Decision Table Template

| Conditions / Actions | R1 | R2 | R3 |
|---|---|---|---|
| C1: First condition | Yes | No | — |
| C2: Second condition | Yes | — | No |
| C3: Third condition | No | Yes | — |
| A1: First action | Yes | No | No |
| A2: Second action | No | Yes | Yes |

### Rule Description Template

~~~text
Policy ID:
Rule ID:
Source/version:
Decision:

Conditions:
- C1:
- C2:
- C3:

Condition values:
- C1:
- C2:
- C3:

Action:
- A1:
- A2:

Precedence:
Default behavior:
Exceptions:
Assumptions/questions:
~~~

### Test Case Template

~~~text
Test ID:
Policy ID:
Rule ID:
Requirement / Risk ID:

Arrange:
- Actor and context:
- Resource/order state:
- Condition values:
- Fixture:

Act:
- Operation:

Assert:
- Decision:
- Expected response/result:
- Expected persisted state:
- Expected side effects:
- Forbidden side effects:
- Audit/evidence:

Boundary/variant rationale:
Cleanup:
~~~

### Traceability Matrix

| Policy | Rule | Test ID | Coverage Dimension | Evidence |
|---|---|---|---|---|
| DISC-POLICY-01 | VIP + active + threshold + eligible product | TC-DISC-01 | Rule/positive | Discount amount and order total |
| DISC-POLICY-01 | Below threshold | TC-DISC-02 | Boundary/negative | No discount |
| DISC-POLICY-01 | Excluded product | TC-DISC-06 | Exception | Discount not applied |
| AUTH-POLICY-01 | Same tenant + READ permission | TC-AUTH-03 | Allow rule | Response and resource data |
| AUTH-POLICY-01 | Cross tenant | TC-AUTH-02 | Deny/security risk | No disclosure or state change |
| AUTH-POLICY-01 | Unauthenticated | TC-AUTH-01 | Authentication boundary | Deny and no side effect |

IDs are illustrative examples. In real projects, link to actively managed policy, requirement, risk, and test IDs.

## 19. Workflow for Converting Policies into Decision Tables and Tests

1. **Select the decision:** identify the business outcome to compute or authorize.
2. **Lock the authoritative source:** obtain confirmed policy, requirements, and version.
3. **Extract conditions:** turn prose into evaluable predicates.
4. **Define value domains:** Yes/No, enums, numeric ranges, or states.
5. **Define actions:** allowed outcomes, rejections, and side effects.
6. **Enumerate combinations:** build the full table before reducing.
7. **Check validity:** mark valid, impossible, adversarial, or unknown.
8. **Find overlaps/conflicts:** identify overlapping rules, precedence, and defaults.
9. **Reduce with justification:** apply don't care and merge equivalent rules.
10. **Select test data:** represent each rule, condition value, boundary, and risk.
11. **Write test cases:** Arrange, Act, Assert with concrete expectations.
12. **Verify side effects:** state, persistence, events, audit, and forbidden behavior.
13. **Trace:** link policy, rule, requirement, risk, test, and evidence.
14. **Review coverage:** confirm no rules or boundaries were lost during minimization.

## 20. Pre-Completion Checklist

- [ ] Decision under test is clearly described.
- [ ] Authoritative policy and version are identified.
- [ ] Conditions are decomposed into independent, observable predicates.
- [ ] Value domains for each condition are completely enumerated.
- [ ] Multi-state conditions are not forced into misleading Booleans.
- [ ] Actions and forbidden effects are specified.
- [ ] Table contains necessary rules and clear default behavior.
- [ ] Impossible combinations have documented rationale.
- [ ] Unknown combinations are clarified or tracked as assumptions.
- [ ] Rule overlaps, conflicts, and precedence are resolved.
- [ ] Don't care is used only when the condition truly has no effect.
- [ ] Every important rule has representative tests.
- [ ] Condition coverage and boundary coverage are considered separately.
- [ ] High-risk interactions are tested.
- [ ] Fixtures accurately represent actor, resource, tenant, and state.
- [ ] Expected results verify both response and business outcomes.
- [ ] Side effects, persistence, and audit are verified where required.
- [ ] Tests carry Policy ID, Rule ID, Requirement ID, Risk ID, and Test ID.
- [ ] Reduction has not eliminated independent evidence.

## Conclusion

Decision tables turn multi-condition policies into reviewable and testable rules. Start from the decision to be made, extract predicates, define value domains and actions, and enumerate combinations before reducing. Checking for missing rules, overlaps, conflicts, precedence, and default behavior uncovers ambiguities before tests are written. When each rule becomes a test with proper fixtures, concrete expectations, boundaries, and side effects, teams can prove discount or authorization policies are enforced consistently and traceably.
