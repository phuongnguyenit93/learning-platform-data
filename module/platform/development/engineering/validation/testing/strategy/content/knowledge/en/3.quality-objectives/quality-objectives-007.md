# Aligning on Sources for Expected Results and Requirement Interpreters

A test case can only be concluded as pass or fail when the team knows **which result is considered correct** and **who has the authority to interpret the meaning of the requirement**. If these two things are unclear, testers may write very detailed test cases yet still draw wrong conclusions: actual results differ from what the test author assumed, while the underlying business rule was never aligned upon.

Therefore, before testing an important requirement, the team needs to agree on three things: which documents or data serve as the basis, which source confirms expected results for each situation, and who is responsible for interpreting or approving when multiple interpretations exist. This is part of a risk-based testing strategy and a prerequisite for test results to be traceable, discussable, and usable in release decisions.

## 1. Why Align on Confirmation Sources?

Software requirements are often expressed through natural language, business rules, diagrams, API contracts, data tables, or quality standards. Phrases like "refund quickly," "valid user," "eligible order," or "the system responds in a reasonable time" do not specify the exact conditions, boundaries, and outcomes to verify.

Even when a requirement looks clear, different roles can interpret it differently. Business stakeholders may mean "within seven days" in calendar days; developers may interpret it as seven 24-hour periods; finance may count from confirmed delivery time. If the team does not align on interpretation beforehand, each party will judge results by its own standard.

Aligning on confirmation sources helps:

- Test authors and result evaluators use the same reference basis.
- Detect missing, ambiguous, or contradictory requirements before they become implementation bugs.
- Distinguish product defects from differences in requirement interpretation.
- Establish traceability from quality objectives to requirements, test cases, and evidence.
- Identify the right people to involve when clarifying or changing rules.
- Prevent the software's current behavior from accidentally becoming the sole standard of correctness.

Aligning on sources does not mean all requirements must reside in a single document. A product may have multiple authoritative sources for different topics. What must be agreed upon is which source governs each requirement, which version applies, and who holds approval authority when sources conflict.

## 2. Distinguishing Test Basis, Test Oracle, and Requirement Interpreter

These three concepts are related but not synonymous.

### 2.1. Test Basis

The **test basis** is the body of information used to analyze, design, and execute tests. The basis may include:

- Product requirements, user stories, and acceptance criteria.
- Approved business rules, policies, and workflows.
- UI designs, flow diagrams, data models, and architecture specs.
- API specifications, event contracts, and integration agreements.
- Quality objectives, SLOs, technical standards, and security requirements.
- Legal regulations, contract terms, and applicable standards.
- Past defects, user feedback, and relevant operational data.

The test basis helps determine **what needs to be checked** and what scope is relevant. A document is only a valid basis when the team knows its approval status, applicable scope, and version.

### 2.2. Source for Expected Results (Test Oracle)

A **test oracle** is the source of information or method used to decide whether an observed outcome matches the required outcome. An oracle can be an approved document, a golden dataset, a formula, an interface contract, a system invariant, or a grounded comparison method.

Examples:

- A pricing table and rounding rules approved by the business owner used to verify totals.
- A published API contract used to verify response schemas and error codes.
- A verified reference dataset used to cross-check data import or migration outcomes.
- The rule "one transaction ID may only be recorded once" used as an invariant to test idempotency.
- An agreed SLO used to evaluate response times under specified load conditions.

An oracle does not have to be a single person or document. For some problems, teams must combine multiple sources or use a verifiable property instead of a fixed output value.

### 2.3. Requirement Interpreter and Decision Authority

The **requirement interpreter** is someone with the right domain knowledge to clarify meaning, context, rules, and exceptions. The **decision authority** is the person or role responsible for approving the final interpretation when choices or conflicts arise.

These two responsibilities may sit with the same person, though not always. A business specialist can explain the reconciliation workflow; a product owner can decide acceptable product behavior; compliance can confirm how a control requirement applies. Testers need to know who advises and who approves.

| Component | Question Answered | Example |
|---|---|---|
| Test basis | What information guides test design? | Requirements, rules, API contracts |
| Confirmation source (oracle) | How do we know whether the result is right? | Approved formulas, reference data, invariants |
| Interpreter | Who understands and clarifies the requirement? | Business specialist, BA, architect |
| Decision authority | Who approves the interpretation during disagreement? | Business or product owner, authorized stakeholder |

One person may hold multiple roles. Even so, teams should note which role is being exercised to avoid confusing subject-matter advice with approval authority.

## 3. Common Sources for Determining Expected Results

The appropriate source depends on the type of requirement and risk under test. The table below suggests common sources and which roles to consult for clarification.

| Requirement Type | Common Confirmation Sources | Appropriate Interpreter or Approver |
|---|---|---|
| Business rules and functional flows | Approved processes, policies, acceptance criteria, approved business examples | Business Owner, Product Owner, domain SME |
| Inter-service communication | API specs, schemas, consumer-provider contracts, event conventions | API owner, architect, provider and consumer service teams |
| Data and transformations | Data dictionaries, schemas, mapping rules, constraints, golden datasets | Data owner, data specialist, business owner |
| Calculations and pricing | Formulas, parameter tables, rounding rules, verified example sets | Business owner, finance, domain specialist |
| Performance and reliability | SLOs/SLAs, load models, recovery targets, operational requirements | Product owner, architect, SRE or operations |
| Security and privacy | Security policies, permission models, control requirements, applicable standards | Security, privacy, compliance owner, or control lead |
| Experience and accessibility | Approved UX flows, design principles, accessibility criteria, user research | UX, accessibility specialist, product owner, user representatives |
| Compatibility and legacy behavior | Supported platform matrix, compatibility commitments, approved reference versions | Product owner, architect, operations team |

A source can be helpful without being authoritative. For example, a production screenshot shows what the system currently displays, but it does not prove that display complies with current policy. Similarly, existing source code shows how the system is currently implemented, but it does not automatically confirm that is the required behavior.

When using a reference source, record at least the source name, owner, version or effective date, applicable scope, and approval status. If sensitive data is involved, use only datasets permitted for the test environment and purpose.

## 4. Identifying the Right Requirement Interpreter

Do not assume the requirement author, developer, or tester always has the authority to answer every question. Select the person based on the subject needing clarification.

| Role | Typical Responsibilities When Clarifying Requirements |
|---|---|
| Product Owner or product lead | Clarifies product goals, priorities, acceptable behavior, and product decisions among options. |
| Business Owner or Subject-Matter Expert (SME) | Explains terminology, workflows, rules, exceptions, and business impacts. |
| Business Analyst (BA) | Gathers, analyzes, structures requirements; bridges stakeholders and logs decisions. BAs often assist clarification while approval depends on governance model. |
| Architect or Service/API Owner | Explains component boundaries, contracts, dependencies, failure states, and technical limits. |
| Data Owner | Confirms field definitions, authoritative data sources, quality, access permissions, and transformation rules. |
| Security, Privacy, and Compliance | Explains specialized controls, obligations, and required evidence within assigned scope. |
| UX or Accessibility Specialist | Clarifies UI behavior, interactive states, copy, accessibility, and user needs. |
| Operations or SRE | Clarifies operational targets, monitoring, recovery, alert thresholds, and incident scenarios. |
| Developer | Explains technical design and current behavior, notes implementation limits, and proposes feasible options. |
| Tester or QA | Surfaces ambiguities, analyzes risks, proposes scenarios, and checks testability of requirements. |

Testers are responsible for proactively asking questions and flagging when expected results cannot yet be determined. They can propose phrasing or examples for stakeholders to review, but should not invent product rules without confirmation from an authorized owner.

For requirements spanning multiple specialties, designate one person responsible for finalizing the decision while inviting relevant experts to provide input. This avoids situations where each team answers one part but nobody takes ownership of the final interpretation.

## 5. Process for Aligning on Sources and Interpretation

Apply the following process for new requirements, major changes, or areas with frequent bugs and disputes.

### Step 1: Identify Requirements and Risks Needing Clarification

Connect requirements to quality objectives, users, business flows, and consequences of wrong outcomes. Break large requirements into testable rules or behaviors. Prioritize points affecting money, data, access permissions, safety, compliance, or service continuity.

### Step 2: Locate Current Sources and Establish Authority

Locate effective documents, contracts, data, or standards. Confirm owner, version, effective date, and scope. If multiple sources exist, explicitly state which source governs each part of the requirement.

Do not treat drafts, verbal discussions, or current software behavior as final authority without confirmation from an authorized owner. Verbal chats help build quick understanding, but decisions affecting testing must be recorded where the team can access them.

### Step 3: Designate Interpreters and Approvers

Record the role responsible for answering questions, the approval role, and backups when primary contacts are unavailable. For specialized topics, identify corresponding consulting experts. If no owner exists, treat that as a gap to resolve before concluding tests.

### Step 4: Clarify with Examples and Edge Cases

Ask concrete questions instead of just asking "is this requirement clear?" Use sample inputs, expected outputs, and exception scenarios to surface differing interpretations.

Helpful questions include:

- What conditions trigger the behavior or prohibit it from occurring?
- What is the exact outcome, including data state and side effects?
- How are boundary values, null values, invalid data, and duplicates handled?
- What time zone do time rules use, calendar vs. business days, and when does the clock start?
- If a dependent service fails to respond or responds twice, what must the system do?
- Which permissions does a user hold in each state? Are there exceptions or special roles?
- Where are rounding rules, currencies, units, and precision defined?
- When two policies or sources appear to conflict, who holds authority to decide?

### Step 5: Document Expected Results as Verifiable Criteria

Express requirements in terms of observable conditions and outcomes. Depending on context, outcomes may include:

- Return values, displayed text, or status codes.
- Record states before and after the operation.
- Emitted events, sent notifications, or effects on dependent systems.
- Granted or denied access permissions.
- Response times, throughput, recoverability, or resource limits.
- Logs, audit trails, and evidence to retain.

Acceptance criteria should cover both normal behavior and critical cases when data or dependencies misbehave. Whenever outcomes can be expressed via decision tables, state diagrams, or sample datasets, use those formats to reduce ambiguity.

### Step 6: Confirm the Oracle and Maintain Traceability

Link each requirement or criterion to its confirmation source, accountable owner, and test cases. Record decisions in the requirements management tool or agreed team documentation. Log date, version, approver, and remaining assumptions.

### Step 7: Update When Requirements Change

When policies, contracts, data, or designs change, re-evaluate test oracles and dependent test cases. Notify relevant roles of changes; avoid letting test cases continue asserting expected results from an outdated version.

## 6. Handling Ambiguous Requirements or Conflicting Sources

When sources disagree, do not pick the most convenient source or treat current software behavior as the answer. Log the issue and seek an authoritative decision.

A controlled handling approach:

1. Quote conflicting statements verbatim along with sources, versions, and affected requirements.
2. Assess the risk of proceeding with testing or releasing under each interpretation.
3. Identify owners of each source and who holds authority to approve the final rule.
4. Present options with concrete examples, showing the impact of each option.
5. Record the decision, rationale, effective date, and documents or test cases needing updates.
6. If a decision cannot be reached immediately, document temporary assumptions, risk acceptor, and resolution deadline before the relevant release milestone.

Example: the requirement document states login sessions expire after 30 minutes of inactivity, while current configuration sets 60 minutes. This could be a configuration bug, an undocumented policy change, or an environment difference. The tester must log the conflict, ask the security or product owner, and confirm the approved value per environment. Do not change the expected result to 60 minutes merely because the system currently behaves that way.

When no single deterministic output exists, testing can still proceed using several techniques:

- **Invariants:** verify properties that must always hold, such as total debited amounts never exceeding allowed limits or a transaction being recorded only once.
- **Metamorphic testing:** verify relationships across multiple runs when no oracle exists for individual outputs. For example, reordering input records must not change an aggregate sum if business rules specify order independence.
- **Differential testing:** compare multiple implementations or verified reference versions, investigating every discrepancy rather than assuming one result is right.
- **Golden datasets:** cross-check against expert-verified, version-controlled input/output datasets.
- **Expert evaluation or exploratory testing:** apply domain judgment to uncover issues and gather evidence, then document limitations and confidence levels.

These methods help when oracles are incomplete; they do not replace business decisions or mandatory approvals. For high risks, resolve oracle gaps before issuing release conclusions.

## 7. Practical Example: Confirming Order Refund Rules

Suppose a product has the requirement: "Customers receive a refund within seven days if the order is eligible." This sentence is insufficient to write expected results because many questions remain:

- Are the seven days counted from order placement, shipment, or confirmed delivery?
- Are those calendar days or business days? Which time zone applies?
- Can a partially used order receive a partial refund?
- How are shipping fees, discount codes, and loyalty points handled?
- Is a refund accepted immediately or only after payment provider confirmation?
- If the customer submits twice or provider callbacks arrive repeatedly, are two refunds created?
- When do order status and customer notifications change?

### 7.1. Identifying Sources and Accountable Owners

| Item Needing Confirmation | Confirmation Source | Interpreter or Approver |
|---|---|---|
| Seven-day eligibility and start timestamp | Approved return policy | Sales business owner or product owner |
| Refund amount and discount handling | Pricing rules, promotion policy, and financial guidelines | Finance and business specialist |
| Refund API statuses | Payment provider API contract | Payment integration owner |
| Permission to request refunds | Permission matrix and security policy | Security and product owners |
| Notifications and displayed statuses | UX flows and acceptance criteria | UX and product owner |

The team can invite multiple experts to share input, while explicitly identifying who approves the refund policy and who confirms the integration contract.

### 7.2. Translating Interpretation into Test Outcomes

Once stakeholders confirm the rules, the team can document examples as follows:

| Scenario | Condition | Expected Result | Confirmation Source |
|---|---|---|---|
| Refund within window | Order is eligible and request falls within approved window | Create refund request with calculated amount per rules; record pending status | Refund policy and financial rules |
| Outside window | Request arrives past expiration cutoff | Reject with agreed code/reason; create no refund | Return policy |
| Partial refund | Only part of the items are eligible | Calculate amount per approved discount and fee proration rules | Financial rules |
| Duplicate submission | Same request resent due to timeout | Create no duplicate refund; return or reference original request outcome | API contract and idempotency rules |
| Provider declines | Provider returns failed status | Do not mark completed; store error and allow follow-up handling per policy | API contract and operational workflow |

This table can become an official expected result only after exact values, calculations, timing, and statuses are confirmed by authorized owners. Empty cells must be clarified before tests serve as acceptance evidence.

### 7.3. Tracing Decisions

For each case, the team links the requirement ID, policy version, acceptance criteria, oracle source, approver, test data, and run results. When the refund policy changes, the team can immediately locate which cases need review.

## 8. Recording Agreements for Team Use

A short yet complete record reduces repeated questions and avoids memory-based debates. The template below can live in the requirements system or project docs:

| Information Field | Content to Record |
|---|---|
| Requirement / criterion ID | Stable identifier for traceability |
| Requirement statement | Behavior or quality attribute to verify |
| Basis source | Document name, internal link, version, and effective date |
| Confirmation source (oracle) | Rule, formula, data, contract, or comparison method |
| Interpreter | Role or person providing domain expertise |
| Approver | Role authorized to finalize interpretation |
| Expected result | Observable values, states, effects, and exceptions |
| Linked artifacts | Test cases, test data, automated tests, or evidence |
| Assumptions and limits | Unconfirmed items, uncovered scope, and residual risks |
| Decision version | Date, confirmer, and change conditions |

Not every requirement needs a long standalone record like the table above. For simple requirements, fields can reside inside acceptance criteria or test management tools. For critical requirements, complex dependencies, or compliance-impacting items, document thoroughly enough for auditing and traceability.

## 9. Common Pitfalls

- **Using current behavior as the source of truth:** software may contain bugs or outdated policies. Use implementation as an oracle only when its behavior is confirmed and approved as a reference standard.
- **Assuming the requirement author is always the decision maker:** authors may aggregate information without holding authority to lock every rule. Identify the decision owner.
- **Asking only after test cases fail:** fixing requirements or data that late can delay the project. Clarify ambiguities during analysis and test design.
- **Recording only happy-path outcomes:** omitting exceptions, access permissions, boundary values, error states, and side effects leaves the oracle incomplete.
- **Neglecting source versioning:** test cases may validate against an old policy after the product changed. Log versions and effective dates of reference bases.
- **Allowing multiple people to issue conflicting decisions:** assign one final approval role per subject area.
- **Treating verbal chats as permanent decisions:** record conclusions where the team can find them and link them to requirements and test cases.
- **Guessing when no oracle exists:** if no basis exists, log the gap, assumptions, and owner responsible for resolving it; never quietly turn guesses into expected results.

## 10. Checklist Before Using Test Results

Before concluding a requirement has been verified, check:

- [ ] Requirements and test scope are clear, with stable IDs or traceability links.
- [ ] The test basis is current, with an identified owner and version.
- [ ] Expected-result confirmation sources are assigned for critical scenarios.
- [ ] Requirement interpreters and approval authorities are identified.
- [ ] Terms, conditions, boundary values, exceptions, and side effects are clarified.
- [ ] Expected results are observable and verifiable via concrete data or evidence.
- [ ] Conflicts across sources are resolved or logged with an owner and resolution deadline.
- [ ] Assumptions, limits, and residual risks are made explicit.
- [ ] Test cases and test data link to the right requirement and oracle versions.
- [ ] A mechanism exists to update artifacts when sources or rules change.

## 11. Relationship Between Requirements, Oracles, and Evidence

The process of aligning on confirmation sources can be visualized as follows:

~~~mermaid
flowchart TD
    A["Requirements and quality objectives"]
    B["Test basis<br/>Documents, rules, contracts, data"]
    C["Subject-matter interpreter"]
    D["Approval authority"]
    E["Result confirmation source<br/>Oracle and acceptance criteria"]
    F["Test cases and test data"]
    G["Actual results and evidence"]
    H["Evaluation: pass, fail, or needs clarification"]
    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    G --> H
    H -. "Ambiguity or conflict detected" .-> C
    H -. "Update criteria and sources" .-> E
~~~

Test results hold value when anyone can trace evidence back to which requirement the team verified, on what source it relied, who confirmed the interpretation, and why the conclusion was reached. When confirmation sources and interpretation responsibilities are aligned early, teams reduce unnecessary debates, spot requirement gaps sooner, and make well-founded quality decisions.
