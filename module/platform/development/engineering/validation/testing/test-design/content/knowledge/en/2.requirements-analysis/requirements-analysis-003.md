# Identifying Business Rules, Constraints, and Assumptions

Requirements analysis is the foundational step of **VALIDATION_TESTING_TEST_DESIGN**. Its purpose is to transform requirements and business rules into test cases with clear inputs, expected results, and traceability. Before choosing equivalence partitioning, boundary value analysis, decision tables, state transitions, or risk-based testing, test designers must understand exactly what the system must decide, under what conditions, and within which limits.

The **Requirements Analysis** chapter focuses on distinguishing three types of information often intertwined in documentation: business rules, constraints, and assumptions. Confusing them can lead a team to miss exception cases, turn guesswork into acceptance criteria, or write ungrounded test cases.

After this lesson, learners can:

- Separate business rules, constraints, and assumptions from requirement descriptions.
- Identify conditions, input data, outcomes, exceptions, and precedence of a rule.
- Record ambiguities, contradictions, and questions requiring confirmation.
- Link each rule to its source requirement and corresponding test cases.

## 1. Distinguishing Business Rules, Constraints, and Assumptions

These three concepts are related but answer different questions.

| Information Type | Question to Answer | Example |
|---|---|---|
| Business rule | What decision or processing must the system perform when a condition occurs? | Gold-tier members receive a 10% discount on item value, capped at 100,000 VND. |
| Constraint | What condition restricts behavior, data, or workflows? | An order may apply at most one promo code. |
| Assumption | What is the team temporarily treating as true without confirmed source backing? | The team temporarily assumes membership tier is evaluated at checkout time. |

### Business Rules

Business rules reflect an organization's policies, decisions, or operational logic. A rule can usually be expressed in the form:

**When** condition A is satisfied, **then** the system performs action B and produces outcome C; if exception D occurs, apply handling E.

A well-defined rule should specify:

- The subject or entity affected.
- Trigger conditions and the data used to evaluate them.
- Required actions or outcomes.
- Exceptions, precedence, and handling when conditions are not met.

Example: "When a customer has Gold tier, the system discounts 10% of the item value in the order, but the discount amount shall not exceed 100,000 VND." This sentence states the condition (Gold tier), calculation base (item value), and cap (maximum discount).

### Constraints

Constraints place limits or mandatory conditions on data, users, timing, workflows, or integrations. Common groups include:

- **Value domain:** quantity must be a positive integer; end date cannot precede start date.
- **Limits:** maximum amount, retry count, file size, or records per request.
- **Role conditions:** only users with appropriate permissions may approve or view data.
- **Sequencing:** an order must be confirmed before shipping; an unpaid transaction cannot be refunded.
- **Timing:** requests must be submitted before a cutoff; timestamps follow a specified time zone.
- **Data interaction:** total allocations must not exceed budget; product code must exist before creating an order line.

Constraints may originate from business policy, contracts, legal regulations, or technical limits. When documenting them, record source and scope so a limitation of the current system is not mistaken for long-term business policy.

### Assumptions

An assumption is something the team temporarily accepts to keep analyzing or designing when sufficient evidence is lacking. Assumptions do not automatically become approved requirements.

Example: a document states "orders are processed same day" without specifying business days versus calendar days, or time zone. If the team silently picks business days in local time without recording it, test cases will reflect the team's guesswork.

Each assumption needs specific content, rationale, a confirmation owner, impact if wrong, and confirmation status. Once confirmed, promote it to a sourced requirement or constraint. If refuted, re-evaluate affected test cases.

## 2. Finding Sources and Preserving Requirement Traceability

Rules can be scattered across multiple sources:

- Requirement documents, user stories, and acceptance criteria.
- Business workflows, flowcharts, and operational policies.
- API contracts, integration specs, and data models.
- Regulations, terms of service, and compliance documents.
- Meeting notes with product owners, business analysts, or operations staff.
- Current system behavior and production data, when used as evidence to clarify requirements.

Do not rely solely on screen labels or current software behavior to infer intended policy. Current behavior may be a defect or unapproved legacy behavior. If two sources differ, record both and ask an authorized owner to confirm which source or version applies.

For every extracted item, store at minimum:

| Field | Content to Record |
|---|---|
| ID | Unique identifier, such as BR-01, CON-01, or ASM-01. |
| Original text | Verbatim phrasing or excerpt with sufficient context. |
| Testable statement | Short, atomic, verifiable formulation. |
| Source | Document name, requirement ID, link, section, or meeting minutes. |
| Version | Document version or decision date. |
| Owner | Person or role authorized to confirm the rule. |
| Status | Confirmed, needs clarification, assumed, superseded, or deprecated. |

Stable IDs link rules to test cases, execution results, and defects. When requirements change, the team can locate which tests need review.

## 3. Process for Identifying and Decomposing Rules

### Step 1: Read the Requirement in Business Context

Before splitting sentences, identify the workflow goal, participants, data entities, and start/end points. A sentence like "confirm valid order" is unclear without knowing who confirms, what state the order is in, and which criteria define "valid".

Read surrounding context before and after the requirement sentence to catch terms defined elsewhere, dependent conditions, and exceptions. Record undefined terms rather than guessing their meaning.

### Step 2: Split Requirements into Atomic Statements

A sentence containing multiple conditions or outcomes should be split into smaller rules that can be verified independently. Keep links to the source sentence so context is preserved.

For example, "Gold customers receive 10% off, up to 100,000 VND, excluding shipping fees" can be split into:

1. Gold customers receive a 10% discount on item value.
2. The maximum discount amount is 100,000 VND.
3. Shipping fees are excluded from the discount calculation base.

Decomposition lets each rule be tested individually while still allowing combined testing when rules affect the same outcome.

### Step 3: Identify Conditions and Outcomes

For each rule, extract the following elements:

- **Inputs:** data fields, values, roles, states, or events involved.
- **Conditions:** comparisons, compound conditions, exclusions, and timing conditions.
- **Outcomes:** returned values, new states, allowed actions, or error messages.
- **Exceptions:** missing data, invalid data, duplicates, expiration, or unavailable dependencies.
- **Precedence:** which rule wins when multiple rules apply together.

Pay close attention to boundary and logical phrasing such as "at least", "more than", "not exceeding", "before", "after", "and", "or", and "unless". For instance, "not exceeding 100,000" includes 100,000 itself; "less than 100,000" does not.

### Step 4: Identify Limits and Data Domains

Determine data types, valid ranges, minimum/maximum values, units, precision, formats, nullability, and default values. For dates and times, clarify time zones, start/end boundaries, and handling at the exact boundary timestamp.

Beyond single fields, inspect cross-field relationships. For instance, delivery date must follow order date; approved quantity cannot exceed requested quantity; the sum of allocations must equal total budget.

### Step 5: Identify Exceptions and Rule Interactions

Ask questions about scenarios outside the normal flow:

- What happens when data is missing or invalid?
- Are there exemptions by role, customer type, region, or time?
- If two rules both apply but yield different results, which takes precedence?
- If an operation is resubmitted, how are duplicates handled?
- If state changes during processing, which point-in-time state does the system use?

Do not infer error behavior solely from happy-path descriptions. Log a question whenever documentation leaves error handling unspecified.

### Step 6: Label Uncertainties and Confirm

Classify each unclear point as a question, contradiction, or assumption. Send focused questions with context: quote the requirement, describe the scenario, list plausible interpretations, and explain testing impact. Record the answer along with the confirming person and source version.

### Step 7: Check Completeness and Traceability

Verify that each rule has a clear source, conditions, outcomes, and status. Ensure open questions have assigned owners. When transitioning to test case design, each important rule must have corresponding tests or a documented reason why it cannot yet be tested.

## 4. Example: Analyzing an Order Discount Policy

Suppose the team receives an illustrative rule set for an online store:

- Gold-tier customers receive a 10% discount on item value, capped at 100,000 VND; other tiers do not receive this member discount.
- Shipping fees are excluded from the base amount used to calculate the discount.
- Each order may apply only one promo code. If the user enters a second code, the system rejects the new code and keeps the previously applied code.

This is a practice example and does not represent the policy of a specific organization.

### Rule Catalog

| ID | Category | Verifiable Statement | Related Data |
|---|---|---|---|
| BR-01 | Business rule | Gold tier gets 10% off item value, capped at 100,000 VND; other tiers get no member discount. | Membership tier, item value |
| BR-02 | Business rule | Shipping fee is excluded from the discount calculation base. | Shipping fee, discount base |
| BR-03 | Business rule | An order keeps at most one promo code; entering a second code is rejected and the first code remains active. | Promo code list, code application state |
| CON-01 | Constraint | Member discount amount shall not exceed 100,000 VND. | Discount amount |
| ASM-01 | Assumption to confirm | Rounding rule is unspecified when 10% of item value produces fractional VND. | Item value, discount amount |

In this example, BR-01 and CON-01 are linked: the maximum cap is part of the discount calculation rule and also a constraint on the output. It can be managed as an attribute of BR-01 if the requirement management tool does not mandate separating them. What matters is that the cap is traced and tested.

### Translating Rules into Test Conditions

For BR-01, the calculation before clarifying rounding can be expressed as:

~~~text
If membership tier = Gold:
    raw discount = item value × 10%
    applied discount = minimum of raw discount and 100,000 VND
If membership tier is other:
    member discount = 0 VND
~~~

BR-02 establishes that shipping fees do not enter the calculation. Thus, when shipping fee changes while membership tier and item value stay constant, the member discount must remain unchanged. Total payable amount may still change due to the shipping fee.

### Illustrative Test Cases and Traceability Links

| Test ID | Primary Inputs | Expected Result | Traceability |
|---|---|---|---|
| TC-01 | Gold, items 500,000 VND, shipping 30,000 VND | Discount 50,000 VND; total payable 480,000 VND. | BR-01, BR-02 |
| TC-02 | Gold, items 999,990 VND, shipping 0 VND | Discount 99,999 VND. | BR-01 |
| TC-03 | Gold, items 1,000,000 VND, shipping 30,000 VND | Discount exactly 100,000 VND; total payable 930,000 VND. | BR-01, BR-02, CON-01 |
| TC-04 | Gold, items 1,000,010 VND, shipping 0 VND | Raw discount exceeds cap; applied discount is 100,000 VND. | BR-01, CON-01 |
| TC-05 | Silver tier, items 500,000 VND, shipping 30,000 VND | No member discount; total payable 530,000 VND. | BR-01 |
| TC-06 | Code A already applied, then enter code B | Code B rejected; code A remains active. | BR-03 |
| TC-07 | Gold, items 999,999 VND | Cannot finalize expected discount amount until rounding rule is confirmed. | BR-01, ASM-01 |

TC-02, TC-03, and TC-04 test just below, exactly at, and just above the threshold where 10% of item value reaches 100,000 VND. TC-07 highlights an important boundary of analysis: do not invent an expected result for a case the requirements leave unspecified.

The example also leaves open whether member discounts can stack with promo codes, and whether the member discount counts as a "promo code" under BR-03. BR-03 speaks only about entering promo codes; it is insufficient to conclude stacking policy across the two discount types. Confirm before writing test cases for that combination.

## 5. From Analyzed Rules to Test Case Design

A well-analyzed rule provides enough information for others to design and execute tests consistently. Each test case should specify:

1. **Test ID and objective:** which rule the case verifies.
2. **Preconditions:** accounts, permissions, states, or configurations required before running.
3. **Input data:** concrete values, units, and related data.
4. **Action or event:** the operation that triggers the rule.
5. **Expected result:** observable values, states, messages, or data effects.
6. **Requirement links:** rule ID, source, and version.
7. **Notes:** assumptions, dependencies, or open questions, if any.

Identifying rules also guides technique selection:

- **Equivalence partitioning:** group inputs expected to share handling, such as Gold tier versus all other tiers.
- **Boundary values:** verify just below, at, and just above limits, such as the maximum discount cap.
- **Decision tables:** verify condition combinations such as membership tier, promo code, and order status.
- **State transitions:** verify states of an order or promo code before and after an action.
- **Risk-based testing:** prioritize rules with major impact on money, access control, data integrity, or business operations.

Not every rule needs every technique. Choose techniques based on condition structure, risk level, and consequences of failure. A rule with multiple combined conditions typically fits a decision table; an arithmetic limit typically requires boundary value testing.

## 6. Identifying Ambiguities and Contradictions

A seemingly clear requirement may still lack details needed to establish expected results. Watch closely for:

| Indicator | Question to Clarify |
|---|---|
| Qualitative words like "fast", "valid", "frequent", "eligible" | What is the measurable criterion or concrete condition? |
| Missing boundary operator | Is a value equal to the threshold accepted? |
| Unspecified unit or precision | Which unit applies and how are values rounded? |
| Unspecified time zone or effective moment | Which time zone applies; evaluated at creation, confirmation, or processing? |
| Missing handling for absent or invalid data | Reject, apply default value, or prompt re-entry? |
| Multiple rules affecting the same outcome | Which rule takes precedence; is stacking allowed? |
| Unspecified retries or concurrency | Are duplicate effects created or states overwritten? |

Contradictions arise when two requirements apply to the same scenario but dictate incompatible outcomes. For example, one document states an order may have only one promo code, while another permits stacking all promotions. Never silently choose the more convenient interpretation. Record the scope of conflict, sources, and versions of each statement, then ask the business owner to decide.

A helpful clarification question usually includes:

- **Context:** the workflow or scenario under review.
- **Source:** the requirement statement and relevant location.
- **Ambiguity:** which interpretation is missing or conflicting.
- **Options:** plausible alternatives, if already identified.
- **Impact:** affected test cases, data, UI, or integrations.
- **Decision owner and resolution:** who has authority to answer and where the answer is recorded.

While awaiting a decision, mark affected test cases as needing clarification or blocked. Never record an assumption-based expected result without making that status explicit.

## 7. Maintaining Traceability When Requirements Change

Traceability should run in both directions:

- Requirements to test cases: which tests cover each important rule?
- Test cases to requirements: which rule or risk was this test case created to verify?

A simple matrix can be used:

| Rule | Test Cases | Coverage Status | Notes |
|---|---|---|---|
| BR-01 | TC-01, TC-02, TC-03, TC-04, TC-05, TC-07 | Partial | TC-07 awaiting rounding confirmation. |
| BR-02 | TC-01, TC-03 | Directly verified | Can add a case varying only shipping fee. |
| BR-03 | TC-06 | Documented flow verified | Need to clarify interaction with member discount. |
| CON-01 | TC-03, TC-04 | Boundaries verified | Covers at-limit and over-limit values. |

When a requirement changes, update the rule's version or status and locate all linked test cases for reassessment. Test cases may need updated data, expected results, or preconditions. If a rule is removed, preserve historical traceability per the project's requirement management workflow rather than silently deleting links.

Meaningful coverage is measured against identified rules, conditions, exceptions, and risks. A large number of test cases does not guarantee adequate requirement testing if critical scenarios remain untested or lack clear expected results.

## 8. Pre-Test Design Checklist

- [ ] Source, version, and owner of every key rule are identified.
- [ ] Rules are broken into statements small enough to verify.
- [ ] Conditions, inputs, outcomes, and exceptions are documented.
- [ ] Data domains, limits, units, and boundary operators are clear.
- [ ] Role, timing, state, and sequencing conditions have been examined.
- [ ] Rule interactions, precedence, and potential conflicts have been checked.
- [ ] Assumptions are marked separately with owners and confirmation plans.
- [ ] Ambiguities or contradictions have logged questions and tracking status.
- [ ] Every planned test case traces back to a specific rule or risk.
- [ ] Cases lacking sufficient evidence are flagged as needing clarification rather than guessing expected results.

## Conclusion

Accurately identifying business rules, constraints, and assumptions helps test designers understand what to verify, with what data, and based on which decisions. Recording sources, decomposing conditions, clarifying exceptions, and maintaining traceability lay the foundation for selecting appropriate test techniques, achieving meaningful coverage, and reducing the risk of missing critical behavior.
