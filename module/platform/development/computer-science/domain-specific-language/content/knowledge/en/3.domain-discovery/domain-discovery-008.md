# Validating with Domain Experts

## Why Validate the Domain with Experts?

When building a domain-specific language (DSL), the development team must translate its understanding of a field into concepts, rules, syntax, and semantics that tools can process. Existing documentation, data models, and internal discussions provide much information, yet they do not always fully reflect how the work actually takes place.

A **domain expert** is someone with deep knowledge and experience in the field the DSL supports. They may be business staff, operations specialists, accountants, engineers, analysts, compliance specialists, or frequent decision-makers in the process. Validating with experts is the process of bringing the development team's understanding, models, and examples back to people who know the field intimately for review, confirmation, and adjustment.

This activity helps answer core questions:

- Has the team accurately understood the concepts and terms used by people in the domain?
- Do objects, roles, states, and relationships in the model reflect actual work?
- Are there unrecorded conditions, exceptions, and limits in business rules?
- Can DSL examples accurately express situations experts encounter in practice?
- Does the tool's interpretation match the DSL author's intent?

Without validation, the team may produce a language with valid syntax and stable program execution that nevertheless models the business incorrectly. Such discrepancies are often hard to catch through code inspection or technical testing alone, because the system can faithfully execute a rule that was misunderstood from the start.

## Who Should Participate in Validation?

One person does not always understand the entire domain. In many organizations, knowledge is distributed across different departments and roles. Therefore, select participants appropriate to each part of the model and workflow.

Groups commonly needed for review include:

- **Frontline practitioners:** describe actual steps, tools currently used, common situations, and exception handling.
- **Business owners:** explain goals, policies, decision criteria, and desired organizational outcomes.
- **Approvers or managers:** confirm authority, limits, accountability, and cases requiring approval.
- **Compliance, legal, or control experts:** clarify mandatory regulations, audit trails, segregation of duties, and non-negotiable constraints.
- **Operations or support staff:** provide information on real incidents, recovery procedures, exception handling, and monitoring requirements.
- **Intended DSL users:** evaluate whether expressions are readable, clear enough, and suited to the authors' skill level.

The development team also needs a session facilitator, a decision recorder, and someone who understands DSL architecture to turn feedback into concrete changes. Multiple roles may be shared by team members, provided responsibilities are clearly assigned.

### Mapping Experts by Topic

Before organizing validation sessions, build a table mapping which topics need confirmation and who holds the appropriate knowledge:

| Topic to Confirm | Appropriate Participants | Content to Clarify |
|---|---|---|
| Terminology and concepts | Business specialists, frequent users | Naming, definitions, synonyms, and usage scope |
| Workflows | Frontline practitioners, process managers | Sequence, start conditions, outcomes, and exceptions |
| Policies and limits | Business owners, control teams | Eligibility conditions, permissions, thresholds, and prohibited cases |
| Data and units | Data specialists, accountants, or domain engineers | Field meanings, units of measure, precision, and data sources |
| Operations and recovery | Operations and support staff | Common errors, manual workarounds, retries, and recovery |
| DSL usability | Intended users, domain developers | Readability, authoring ergonomics, error messages, and tooling support |

Mapping prevents asking only a senior executive and treating their opinion as representative of every activity. Someone authorized to approve policy may not know day-to-day operational details; conversely, someone executing the workflow may not know legal restrictions or enterprise-level policies.

## Preparing Content Before Validation Sessions

An effective session needs clear goals and materials concrete enough for experts to react to. Do not simply show a massive diagram or term list and ask generally whether the model is correct.

The development team should prepare:

1. **Domain scope:** describe the work the DSL will support and what lies out of scope.
2. **Glossary:** list canonical terms, tentative definitions, near-synonyms, and open questions.
3. **Conceptual model:** show key objects, roles, relationships, states, and attributes.
4. **Process descriptions:** record steps, conditions, decision branches, and outcomes.
5. **Business rules:** state conditions, exceptions, limits, permissions, and consequences.
6. **Anonymized real-world examples:** select typical cases, boundary cases, and failure cases.
7. **Prototype DSL expressions:** translate several requirements into proposed syntax for experts to read and interpret.
8. **List of unresolved questions:** explicitly state uncertainties, current assumptions, and decisions needing expert confirmation.

Materials should indicate the status of each item, such as *confirmed*, *proposed*, *unclear*, or *conflicting opinions*. That way, participants do not mistake a development team assumption for an organizationally approved rule.

## Methods for Eliciting and Validating Knowledge

No single technique fits every domain. Combine interviews, observation, workshops, document review, and scenario walkthroughs to obtain a complete picture.

### Expert Interviews

Interviews help uncover how experts think, make decisions, and handle situations. Questions should connect to concrete work rather than asking only for abstract definitions.

For example, instead of asking "What is a valid order?", ask:

- Walk me through the last time you processed an order.
- What information do you check before confirming?
- What cases cause an order to be rejected or require extra data?
- When a customer modifies a request after payment, how is it handled?
- Are there cases where the normal rule is not applied?

Scenario-based questions help experts recall specific conditions and exceptions. Interviewers should follow up on rationale, input data, outcomes, and accountable roles at each step.

### Observing Actual Work

Observation lets the team see actions and decisions that may never appear in documentation. Practitioners sometimes omit describing habitual steps, such as checking another screen, asking a colleague, or handling things manually when the system falls short.

When observing, record:

- The event or request initiating the work.
- Data and tools used by the practitioner.
- Main steps and decision branches.
- Information checked that is not shown on forms.
- Cases requiring pauses, escalation, or off-system handling.
- Final outcome and how it is verified.

Observation must comply with organizational rules on privacy, security, and data access. Examples used in DSL documentation should be anonymized or replaced with synthetic data whenever personal information or business secrets appear.

### Joint Modeling Workshops

Workshops bring multiple roles together to build or review a model. The team can use concept cards, diagrams, state tables, or on-screen examples so everyone can point out discrepancies.

A useful technique is asking each participant to describe the same process from their perspective, then comparing descriptions. Differences can reveal an unclear rule, a term used in multiple senses, or an undefined responsibility boundary.

The facilitator should encourage dissenting views and record reasons. The goal is not rapid consensus, but surfacing differences that impact the model and how the DSL operates.

### Reviewing Existing Documents and Data

Contracts, forms, standard operating procedures, spreadsheets, reports, internal guides, incident logs, and legacy system configurations all provide evidence of terms and rules. However, documents can be outdated or reflect legacy implementations rather than current policy.

When using documents, ask who created them, when they were updated, what scope they cover, and who has confirmation authority. Comparing documentation with actual practice exposes gaps between written rules and daily operations.

### Scenario Walkthroughs and Concrete Examples

A model is usually easier to validate when placed in a concrete scenario. Pick one normal case, one exception case, and one invalid case. Ask experts to describe inputs, decisions, outcomes, and rationale.

Example with a refund workflow:

- An order has been paid and one item arrived damaged.
- An order was created but funds have not yet been captured.
- A partial refund was issued earlier and the user submits another request.
- The requester lacks permission to approve refunds.

Through these scenarios, the team can determine whether the term "refund" includes voiding an uncaptured transaction, how remaining refundable amounts are computed, and who has authority to act.

## Validating from Terminology to Business Rules

Validation should occur across multiple levels. A term may sound reasonable yet remain too vague to become a DSL element. Progress from definitions, relationships, and lifecycles to conditions and consequences.

### Confirming Definitions and Term Usage

For each important term, ask experts to:

- Explain it in their own words.
- Provide an example within the term's scope.
- Name a similar case that does not belong within scope.
- Identify alternative words currently used interchangeably.
- Clarify whether the term means something else in another department or context.

For instance, if the term is "active customer", ask for exact criteria—whether it means an unlocked account, a recent login, or a transaction within a given period. These interpretations cannot be treated as automatically interchangeable.

### Confirming Relationships Between Concepts

A domain model typically contains relationships such as a customer has many orders, an order has many order lines, a payment ties to an obligation, or a delivery trip has many stops.

Confirm:

- How many other objects can one object link to?
- Is the relationship mandatory or optional?
- When an object is deleted, how are related objects handled?
- Does the relationship change by state or over time?
- Are there exceptions that alter the normal rule?

These answers shape data types, reference structures, operations, and validation checks in the DSL.

### Confirming States and State Transitions

State names should be tied to entry conditions, exit conditions, and valid actions. State transition tables work well for expert review:

| Current State | Event or Action | Next State | Condition to Confirm |
|---|---|---|---|
| `DRAFT` | Submit order | `SUBMITTED` | Required fields are complete |
| `SUBMITTED` | Accept order | `CONFIRMED` | Order satisfies sales policy |
| `CONFIRMED` | Record payment | `PAID` | Payment confirmed successfully |
| `CONFIRMED` | Cancel order | `CANCELLED` | No blocking condition against cancellation exists |
| `PAID` | Complete delivery | `DELIVERED` | Valid delivery confirmation exists |

The table above is only an initial example. Experts must confirm actual states, events, and conditions. Additional states such as pending, failed, partially refunded, partially delivered, or disputed may exist. Clarify which transitions are prohibited and how out-of-order events are handled.

### Confirming Conditions, Exceptions, and Limits

A business rule needs clear applicability conditions and consequences. For example, "an order qualifies for free shipping" must be clarified by region, product category, order value, customer tier, weight, or active promotion.

For each rule, ask:

- Which conditions must hold simultaneously, and which require only one to hold?
- Are boundary values accepted? For example, total equal to the minimum threshold.
- If data is missing, how is it handled?
- Does the rule have exceptions by role, time, region, or transaction type?
- If two rules apply and produce conflicting outcomes, which rule takes precedence?
- Who has authority to modify or override automated outcomes?

Do not turn a general descriptive sentence into a DSL expression before these conditions are pinned down.

## Validating DSL Expressions with Experts

Once an initial domain model and rules exist, the team can draft prototype DSL expressions. This is a vital validation step because experts see how the language is meant to be used, rather than viewing only conceptual diagrams.

### Asking Experts to Interpret Expressions

Give experts a DSL snippet to read and ask what they think the system will do. Compare their interpretation with the designer's intent. If experts read it differently, determine whether the cause lies in naming, structure, operators, scope, or missing context.

Hypothetical DSL example:

```text
RULE "Free shipping"
WHEN order.total >= 1000000
  AND customer.segment IS "VIP"
THEN shipment.fee = 0
```

Experts might ask: is `order.total` calculated before or after discounts? Does it include tax? Is `VIP` checked at order placement or at delivery time? If an order has multiple packages, are all free or only the first? Is `shipment.fee` the fee per shipment or total shipping fee for the order?

These questions show that even a concise expression can hide implicit assumptions. The team must clarify semantics, add needed terms or conditions, and record decisions in the specification.

### Asking Experts to Author or Revise Examples

Have experts describe a scenario in their own words, then jointly translate it into the DSL. You can also present existing expressions and ask them to point out confusing parts or places that fail to reflect actual practice.

When domain users can propose expressions themselves without constantly asking what keywords mean, that signals the vocabulary aligns closely with their mental model. If they repeatedly have to re-explain verbally because syntax misleads them, revisit the expression design.

### Validating Both Valid and Invalid Cases

Do not present only happy-path examples. Experts must confirm how the DSL responds when:

- A required field is missing.
- A value falls outside allowed limits.
- An object is not in a state permitting the operation.
- The user lacks permission to perform the action.
- Two conflicting rules fire simultaneously.
- Data arrives late, duplicated, or out of order.

Error messages also need understandable domain terminology. For instance, "Cannot issue refund because requested amount exceeds collected amount" is far more helpful than a message saying only "Validation failed".

## An Iterative Validation Process

Domain validation should not be a single sign-off meeting at the end of a project. As the model and DSL evolve, new assumptions surface and earlier feedback may need re-examination.

A practical loop can include:

1. **State hypotheses:** write down how the team currently understands a term, workflow, or rule.
2. **Prepare evidence:** gather related documents, examples, diagrams, or DSL expressions.
3. **Discuss with the right experts:** ask scenario-based questions and request explanations of rationale.
4. **Record feedback:** distinguish confirmed items, items needing revision, unclear items, and conflicting opinions.
5. **Update model and DSL:** revise definitions, relationships, rules, syntax, or error messages as needed.
6. **Add confirmed examples to the test suite:** use anonymized real cases as baseline reference examples.
7. **Re-confirm changes:** present the updated version so experts verify the intended meaning is preserved.

This cycle can repeat for small slices of the domain. Stable concepts can be confirmed early; complex or debated rules should be tracked until an appropriate decision is reached.

## Recording Decisions and Managing Differing Opinions

Not every question has an immediate single answer. Experts may offer differing views because they work in different departments, regions, process versions, or contexts. Never pick one view simply because it is easier to implement.

For each unresolved issue, record:

- The question or concept under debate.
- Proposed interpretations and representing individuals/groups.
- Evidence or examples supporting each interpretation.
- The scope where each interpretation applies.
- The person or role with decision-making authority.
- Final decision, rationale, and effective date.
- Impact on the model, DSL expressions, data, and tests.

If differing interpretations are each valid within their own scope, the solution may be splitting domain contexts or representing them as separate concepts. If the organization requires a single unified rule, the authorized business owner must decide and confirm the policy. The development team should not settle business disputes by picking the most convenient data structure.

A short decision record can take the form:

```text
Issue: Timing for determining customer tier for promotions
Interpretations: Tier at order placement / tier at payment
Scope: Online promotion program
Decision: Use tier at the time the order is confirmed
Rationale: Keeps discount rate stable throughout order processing
DSL impact: Promotion rule references customer.segmentAtConfirmation
Confirmed by: Program business owner
```

This is an illustrative example of recording a decision; actual details must be confirmed by the organization.

## Turning Feedback into Specifications and Tests

Expert input carries lasting value only when turned into artifacts usable by the development team and tooling. Do not leave decisions trapped in meeting notes or one team member's memory.

Depending on the type of feedback, update one or more of the following assets:

| Feedback from Experts | Where to Update |
|---|---|
| Inaccurate name or definition | Domain glossary |
| Missing object or relationship | Conceptual model or data model |
| Workflow has unmodeled branches or states | Process diagrams and state models |
| New condition or limit | Business rule specification |
| Misleading expression | DSL syntax, semantics, or examples |
| New valid or invalid case | Reference example set and test suite |
| Permission or audit requirement | Role model, policies, and operational spec |

Every critical rule should have illustrative inputs, expected outcomes, and rationale. Confirmed examples can become acceptance tests or specification tests. When the DSL runtime changes, these tests catch regressions where technical behavior drifts from domain rules.

For example, a refund rule can be documented as cases:

| Case | Condition | Expected Outcome |
|---|---|---|
| Valid partial refund | Funds captured, requested amount less than remaining refundable amount | Accept request |
| Exceeds remaining amount | Requested amount exceeds remaining refundable amount | Reject and state reason |
| Funds not captured | Payment not yet recorded as captured | Do not create refund transaction |
| Insufficient permission | Requester lacks create or approve permission | Reject per authorization policy |

Specific outcomes must be confirmed by experts, especially the distinction between rejecting a request, routing to an approval queue, and allowing manual handling.

## Assessing Domain Model Readiness

You do not need to wait until every single domain detail is known before continuing DSL design. However, distinguish confirmed parts from remaining assumptions and understand the risk of each open point.

A topic can be considered ready enough to move into detailed design when:

- Core terms have clear definitions and usage contexts.
- Appropriate representatives have reviewed the model and key examples.
- Primary relationships, states, and rules are confirmed or have an assigned decision owner.
- Significant exception cases have been identified with planned handling.
- Sample DSL expressions are interpreted by experts as intended.
- Differing opinions, assumptions, and unresolved issues are documented.
- Examples or acceptance criteria exist to verify runtime behavior.

This is not a bureaucratic checklist. For high-risk domains such as payments, healthcare, or regulatory compliance, confirmation and evidence standards must be stricter. For a narrow-scope internal tool, the team can accept controlled assumptions and refine them through usage.

## Common Mistakes When Validating with Experts

### Only Asking Experts to Approve an Existing Model

If you simply show a finished model and ask "Is this right?", experts often miss hidden assumptions or tend to agree with the development team's phrasing. Let them walk through scenarios, describe workflows themselves, and interpret examples in their own terms.

### Working with Only One Representative

One individual may have deep experience yet fail to represent all roles and cases. Identify stakeholder groups and validate overlapping or contested areas with multiple appropriate people.

### Reviewing Only Documentation Without Observing Practice

Official procedures can differ from how work is actually done. Combine documents with interviews, observation, and incident examples to uncover hidden steps, exceptions, and workarounds.

### Validating Only Happy-Path Cases

Normal cases rarely reveal all rules. Ask about missing data, wrong states, insufficient permissions, duplicate transactions, late events, and situations requiring manual intervention.

### Using Technical Jargon to Lead Answers

If the team asks an expert "Is this object an aggregate root?", the respondent may not understand or may answer what they think the team wants to hear. Ask about responsibilities, lifecycle, identity, and rules first; then let developers map those to technical concepts.

### Failing to Record Rationale and Verification Sources

Saving only final conclusions makes it hard to understand why a rule was chosen and whether it still holds when policies change. Record scope, evidence, verifier, and DSL impact.

### Treating Every Comment as a Request for New Syntax

Experts may suggest a convenient phrasing for a single isolated case. Not every suggestion needs to become a new keyword or language feature. Determine whether the need recurs, belongs to the domain scope, and benefits DSL users broadly.

## End-to-End Example: Validating a DSL for a Refund Workflow

Suppose a team is building a DSL for an e-commerce system and wants to support describing refund rules. The team starts with the assumption that a paid order can be refunded partially or in full.

### Step 1: Identify Who to Ask

The team invites customer support agents, accountants, refund approval managers, and payment gateway operators. Each holds a different perspective: customer request reasons, financial accounting, authority limits, and actual transaction status.

### Step 2: Gather Scenarios

The team asks each person to recount a recent refund request, including request receipt time, checked data, approval steps, and outcome. Through discussion, the team discovers cases of refunds due to product returns, price adjustments, and failed payment transactions that the system had mistakenly recorded.

### Step 3: Clarify Terminology

The team asks whether "refund" includes cancelling an uncaptured payment. Accounting distinguishes refunding from voiding a transaction; gateway operators explain that the two operations involve different statuses and timing. The team decides two separate terms are needed in the model.

### Step 4: Clarify Limits

The team presents a case where a customer already received a partial refund and requests another refund. Experts confirm the refundable amount must account for previously refunded amounts and fees that are non-refundable under policy. The team records the rule along with its confirmation source.

### Step 5: Test DSL Expressions

The team proposes a hypothetical expression:

```text
WHEN payment.status IS "CAPTURED"
  AND refund.remainingAmount >= request.amount
THEN refund.create(request)
```

Experts ask at what point `remainingAmount` is calculated and what happens when two refund requests arrive almost simultaneously. The team adds a requirement to check remaining amount atomically during transaction execution and clearly defines pending status.

### Step 6: Convert into Test Examples

The team records confirmed cases: partial refund, full refund, request exceeding remaining amount, uncaptured payment, pending transaction, and insufficient user permissions. These examples become the basis for testing the DSL runtime.

Through this example, it is clear that validating with experts does more than fix names. It clarifies concepts, workflows, rules, timing, and behaviors that must be guaranteed in the system.

## Ongoing Role of Experts After the DSL Enters Use

Validation does not end once the DSL has its first release. Real users may encounter new situations, regulations may change, and the organization may expand scope. The team should maintain feedback channels and a change review process.

When new requests arrive, determine whether each is:

- A new term or a new interpretation of an existing term.
- A new rule within the current domain scope.
- A previously unmodeled exception.
- A need belonging to a different domain context.
- An issue caused by DSL syntax, documentation, or tooling.
- A bug in how the runtime interprets an already-confirmed rule.

Every change affecting semantics should be reviewed by appropriate experts before release. Maintain specification versions, confirmed examples, and related tests so users understand how older expressions will be interpreted.

## Conclusion

Validating with experts is the bridge between business understanding and DSL design. The development team must bring terms, models, workflows, rules, and sample expressions to the right knowledgeable people so they can interpret, challenge, and confirm them using real-world situations.

The key outcomes of this activity are an evidence-grounded domain model, documented decisions, managed uncertainties, and examples usable for testing. When experts participate throughout the process, the DSL stands a strong chance of accurately reflecting how the field operates and helping users express their work in a consistent, understandable language.
