# Collecting Real-World Examples

## 1. Why Collect Real-World Examples?

During business domain discovery, real-world examples serve as concrete evidence of how work actually takes place. A description like "the system needs to apply flexible promotions" states a general wish, but it does not explain which promotions apply, which data is checked, who has decision-making authority, or what happens when multiple conditions appear together. A case that has actually occurred lets the team see the decisions and rules hidden behind that description.

Real-world examples help a Domain-Specific Language (DSL) development team:

- Understand work in concrete context, including actors, goals, data, and outcomes.
- Capture the exact wording used by business experts.
- Uncover rules, exceptions, limits, and cases that do not yet have a consistent handling approach.
- Distinguish what commonly happens from what is merely assumed or written in documentation.
- Identify what users need to express using the DSL.
- Test whether a proposed model or syntax can describe real work.

The more concrete the example, the easier the discussion is to verify. Instead of asking "How does the promotion program work?", ask the person in charge to walk through a recent order that received a discount: what tier the customer belonged to, what products were in the cart, what code was entered, how the system evaluated conditions, what the outcome was, and why.

Collecting examples does not mean copying all raw data into design documents. The goal is to understand the structure and rules of the work. Keep only the information needed for analysis, record the source and context clearly, and protect personal data or sensitive business information.

## 2. What Is a Real-World Example?

A real-world example is an evidence-backed record of a specific business situation that has occurred or is being processed. It needs enough information for others to understand the context, trace the decisions, and verify the outcome.

A valuable example usually answers these questions:

1. **Context:** Where, when, and in what situation did the work occur?
2. **Goal:** What outcome did the participants want to achieve?
3. **Actors:** Who executed, approved, or received the result?
4. **Inputs:** What information was used to make the decision?
5. **Progression:** In what order did the actions and decisions take place?
6. **Rules:** Why was an option accepted or rejected?
7. **Outcome:** How did states, data, or subsequent work change?
8. **Exceptions:** Were there missing data, boundary conditions, conflicts, or manual handling?
9. **Evidence:** Did the information come from observation, records, a system, or someone's account?

A generic story is not a sufficiently detailed example. For instance, "the customer got a discount for being a loyal member" does not tell you which membership tier qualifies, whether order value is calculated before or after discounts, or whether there is a maximum discount cap. You need to ask follow-up questions to turn the account into an analyzable case.

### 2.1 Distinguishing Examples, Rules, and Hypotheses

These three kinds of information need to be recorded separately:

| Information Type | Meaning | Example |
|---|---|---|
| Observed example | A specific case with a source or verifier | Order A received a 10% discount on date X |
| Confirmed rule | A policy or condition confirmed by an authorized person | Orders from 2,000,000 VND upward qualify |
| Hypothesis to verify | A tentative explanation by the team | Perhaps the system evaluates the threshold on the pre-discount total |

A case that happened can show what the system did, but it does not by itself prove that the behavior matches current policy. The system might contain a bug, historical data might be outdated, or an employee might have handled an exception manually. Therefore, record both what was observed and the explanation confirmed by the business owner.

Similarly, an illustrative example created by the development team is useful for explaining a model, but it must not be recorded as real-world evidence. Always clearly mark which examples come from actual operations and which are purely illustrative.

## 3. Determining Which Kinds of Examples to Collect

If the team collects only successful and most common cases, it will miss most of the important rules. A DSL often must express boundary conditions, rejected cases, conflicts, and exceptions as well.

Make a list of scenario categories before interviewing or observing:

| Example Category | Purpose | Prompting Question |
|---|---|---|
| Typical case | Understand the everyday workflow | How is a normal case processed from start to finish? |
| Successful case | Identify conditions that produce a valid outcome | Which conditions were satisfied? |
| Rejected case | Learn exclusion rules and error reasons | What recent case was not accepted? Why? |
| Boundary case | Determine limits and comparison operators | What happens when a value equals the threshold exactly? |
| Exception case | Understand handling when normal flow does not apply | When data is missing or an error occurs, what do staff do? |
| Conflict case | Uncover priority order and rule coordination | If two policies both match, how is one chosen? |
| Change case | Understand temporal validity and history | If a policy changes mid-way, how are older transactions handled? |
| Cross-domain case | Identify boundaries and dependencies | Which data or decisions come from another department? |
| Rare but critical case | Detect high-impact risks | Are there uncommon situations that cause significant damage? |

It is not necessary to collect equal numbers across all categories. Prioritize by frequency, impact severity, rule complexity, and degree of uncertainty. A very rare case involving a large refund or policy violation can be more important than many routine cases.

### 3.1 Purposive Sampling

Purposive sampling means finding cases likely to clarify a specific question. For example:

- Pick a transaction right at the threshold to determine whether a condition uses greater-than or greater-than-or-equal.
- Pick a transaction with two valid promotions to understand priority order.
- Pick a record missing data to learn how undefined information is handled.
- Pick a case edited after approval to understand history and modification permissions.
- Pick a case routed to another department to find handoff points.

You can start with a few representative cases and add examples as new rules or contradictions emerge. The number of examples matters less than their ability to explain decisions and cover meaningful situations.

## 4. Sources for Collecting Examples

Do not rely on a single source. Each source reveals a different part of business operations.

### 4.1 Interviewing Business Experts

Interviews help clarify goals, rationales behind decisions, policies, and exceptions. Invite both day-to-day practitioners and rule owners or approvers.

Instead of asking only for general opinions, ask the interviewee to walk through a recent case:

- "Could you recount the last time you handled this case?"
- "What information was available at that time?"
- "What did you check first?"
- "Why was that step necessary?"
- "What made this case different from a normal case?"
- "If this information were missing, what would you do?"
- "Who has the authority to decide on exceptions?"
- "Is there a document or record reflecting that case?"

When participants use vague words like "eligible", "good customer", "large order", or "fast processing", ask them for concrete examples and criteria. Do not infer definitions on your own from familiar words.

### 4.2 Observing Work

Direct observation helps uncover steps practitioners might forget to mention, such as opening multiple screens, looking up a separate spreadsheet, calling to confirm, or taking manual notes.

During observation:

1. Record the start and end times of the case.
2. Record actual actions in order.
3. Record the information the practitioner views or enters.
4. Ask about reasons after the practitioner finishes a decision, avoiding constant interruption.
5. Note off-system actions and points requiring approval from someone else.
6. Confirm the notes with the practitioner.

Distinguish observed actions from explanations. For instance, "the staff member opened the membership table" is an observation; "the staff member did that because the system cannot automatically retrieve the membership tier" is an explanation that needs verification.

### 4.3 Business Records and Documents

Sources may include:

- Request forms and approval slips.
- Policies, regulations, and operating manuals.
- Spreadsheets, catalogs, and rule tables.
- Contracts and partner exchange forms.
- Transaction records, state histories, and processing logs.
- Support tickets, complaints, and incident reports.
- Training materials and staff guides.

Documents show how the process is prescribed; actual records show how work was carried out. When two sources differ, record the discrepancy and ask the policy owner. Do not assume the latest document or current system always reflects reality accurately.

### 4.4 System Logs and Data

Logs can show event sequences, before-and-after states, errors, retries, and processing timestamps. System data helps verify frequencies and find boundary cases that are hard to recall in interviews.

When using data, you need to understand:

- The business meaning of each field, status code, and timestamp.
- Which data is recorded automatically and which is user-entered.
- Whether data can be modified or corrected after an event occurs.
- Time zones, units of measurement, and rounding conventions used.
- Whether a missing record means the event did not happen or merely was not logged.

Do not read a technical value as a business rule without verification. For example, a `PENDING` status may be used for several different situations depending on the system.

### 4.5 Talking to Parties at Handoff Points

An example often involves multiple teams. Ask both the sending and receiving sides to determine:

- Who produces the data and who is responsible for its accuracy?
- What information does the receiver need to continue?
- When data is invalid, who handles it?
- Are there commitments on timing or processing order?
- Do both sides interpret statuses the same way?

These questions help identify domain boundaries and exchange contracts between contexts.

## 5. How to Elicit an Example in an Interview

An effective interview moves from concrete cases to general rules. You can follow this procedure.

### Step 1: Choose a Real Case

Ask the participant to pick a recent, clearly remembered case that can be checked in records or the system. Record an anonymized reference code if needed.

### Step 2: Identify the Trigger and Desired Outcome

Ask what triggers the work, who requests processing, and what result counts as complete. If there are multiple goals, note the primary and secondary goals.

### Step 3: Follow the Timeline

Ask the participant to recount each step in exact order. For each step, ask:

- Who performs it?
- What data or tools are used?
- What decision is made?
- Based on what conditions?
- Does it require waiting or asking for confirmation?
- To whom is the output of this step passed?

### Step 4: Probe into Decisions

Whenever the participant says "the system automatically...", "eligible", or "per policy", ask for the specific conditions and the source of the policy. If a decision depends on personal experience, record it as expert judgment or an exception rather than turning it into a universal rule.

### Step 5: Look for Variants and Exceptions

Once the main case is understood, vary each condition:

- What if the value is below or equal to the threshold?
- What if a data field is missing?
- What if two conditions conflict?
- What if an event arrives late or is resent?
- What if the user edits the request after approval?

Hypothetical questions help broaden understanding, but answers to hypothetical scenarios should be marked as assumptions until confirmed by real examples or an authorized person.

### Step 6: Verify with Evidence

Ask to view relevant documents, screens, transaction histories, or logs if permitted. Cross-check the account against evidence and note discrepancies.

### Step 7: Read Back and Confirm

Summarize the case in neutral language. Ask the participant whether the sequence, terminology, conditions, and outcomes are accurate. Record clearly who confirmed what and which parts await another person's decision.

## 6. Template for Recording an Example

Using a uniform structure makes it easier to compare multiple examples without losing context. The template below can be adapted to the domain:

| Field | Content to Record |
|---|---|
| Example ID | Internal code containing no identifying information |
| Short name | One-sentence description of the situation |
| Source | Interview, observation, document, or system log |
| Timestamp | Date or time range, obfuscated if necessary |
| Verifier | Role of the verifier, without necessarily recording a name |
| Goal | Business outcome to achieve |
| Actors | People, teams, or systems involved |
| Preconditions | State and assumptions before starting |
| Inputs | Data and units of measurement used |
| Sequence | Actions and decisions in order |
| Related rules | Applied conditions and verification source |
| Outcome | State, values, or subsequent work |
| Exceptions | Missing data, conflicts, manual handling, or errors |
| Terminology | Business terms used |
| Open questions | Unresolved questions or contradictions |
| Confidence level | Observed, backed by records, recounted only, or assumed |

An example can be recorded as a table, form, or data structure. What matters is that the same meaning is used consistently across cases.

Illustrative YAML structure example:

~~~yaml
exampleId: PROMO-CASE-014
title: "Don hang thanh vien du dieu kien"
source:
  type: "transaction_record"
  verifiedByRole: "promotion_operator"
context:
  event: "customer_submits_order"
  actor: "sales_system"
inputs:
  memberTier: "GOLD"
  cartValue:
    amount: 2500000
    currency: "VND"
  promotionCode: "GOLD10"
decisions:
  - rule: "member_tier_at_least_gold"
    result: "passed"
  - rule: "cart_value_at_least_2000000"
    result: "passed"
outcome:
  discount:
    amount: 250000
    currency: "VND"
  status: "applied"
openQuestions:
  - "Cart value is measured before or after other discounts?"
~~~

This is an illustrative structure, not data extracted from a specific enterprise. In actual records, include the evidence source, timestamp, field definitions, and verification status. Do not put real names, phone numbers, addresses, or customer IDs into shared examples.

## 7. Illustrative Collection Example in the Promotions Domain

Suppose the team is exploring a promotions management domain for a retail business. The following scenarios are **hypothetical examples to illustrate the recording method**, not conclusions about a specific company's policy. In a real project, each condition must be verified against records and rule owners.

### 7.1 Discount-Applied Case

An operator provides a verified transaction:

- Customer has Gold membership tier.
- Cart value before discount is 2,500,000 VND.
- Code `GOLD10` is entered within the campaign period.
- The outcome shows a 10% discount, equivalent to 250,000 VND.

Questions to raise:

- Is membership tier read at cart creation time or order placement time?
- Does cart value include shipping fees and taxes?
- Is the discount calculated on the whole cart or only eligible items?
- Is there a maximum discount amount cap?
- Why was the code accepted: because the code was valid, because of membership tier, or both?

You cannot conclude the full rule from a single successful transaction. More examples and policy confirmations are needed.

### 7.2 Exact-Threshold Case

Suppose a policy requires a minimum cart value of 2,000,000 VND. Find or construct a verification case with an exact value of 2,000,000 VND, then ask the rule owner which result is correct.

This case helps distinguish:

- "Greater than 2,000,000".
- "Greater than or equal to 2,000,000".

If you observe only a 2,500,000 VND order, both interpretations pass. An exact-threshold example is what distinguishes the semantics. If no real transaction exists at the boundary yet, mark this as a hypothetical test scenario, not a recorded past event.

### 7.3 Multiple Valid Promotions Case

An order may simultaneously satisfy a membership promotion and a product-category promotion. Determine:

- Can the two promotions be combined?
- If not, which promotion is chosen?
- Who configures the priority order?
- Does the system choose the largest discount or follow policy order?
- Can the user choose manually?
- Is the outcome explained in the order history?

This kind of example often exposes precedence rules that documentation describing individual campaigns in isolation fails to capture.

### 7.4 Missing Membership Data Case

Suppose the system fails to retrieve the membership tier while evaluating a code. Determine whether the system:

- Rejects the promotion immediately.
- Pauses and requests a retry lookup.
- Allows proceeding under a fallback policy.
- Routes the case to staff for manual handling.

Each option carries different business meaning and risk. Do not choose a behavior on your own just because it is easier to program. Look for real cases and ask the policy owner about the desired behavior.

### 7.5 Expiration or Policy Change Case

Find a transaction occurring near the end of a campaign or a policy modified while transactions are in flight. Determine:

- Which timestamp determines validity: cart creation, order placement, or payment?
- Which time zone is used?
- If an order was created before expiration but paid afterward, what happens?
- Are orders with previously applied discounts recalculated when the policy changes?
- Is the policy version used for the transaction stored?

Temporal cases help clarify the meaning of start dates, end dates, and change history.

## 8. From Individual Examples to Domain Rules

After collecting multiple examples, the team needs to compare them to find commonalities and differences. Do not immediately turn each case into a separate processing branch.

### 8.1 Grouping Structurally Similar Examples

You can group by:

- Business goal or outcome.
- Actor type.
- Input type.
- Decision made.
- Output state.
- Related rules or exceptions.

If examples differ in data yet share the same sequence and decision, they may be instances of a common rule. If they share the same name yet are handled differently, check whether they belong to two different contexts or two different policies.

### 8.2 Comparing Contrasting Cases

An effective technique is placing side by side two examples that differ in only one condition. For example:

| Attribute | Example A | Example B |
|---|---:|---:|
| Membership tier | Gold | Silver |
| Cart value | 2,500,000 | 2,500,000 |
| Promo code | GOLD10 | GOLD10 |
| Outcome | Applied | Rejected |

If other factors are truly identical, the difference may stem from membership tier. Still, check validity dates, product categories, code status, and hidden conditions before concluding.

### 8.3 Separating Rules, Data, and Processes

During analysis, classify the information:

- **Data:** values, membership tiers, codes, timestamps, or statuses provided.
- **Rules:** conditions determining whether a transaction is valid.
- **Process:** sequence of steps and performers.
- **Decisions:** chosen outcome at a point in the process.
- **Exceptions:** handling when normal conditions are not met.

This separation prevents designing a DSL that merely mimics the UI or interaction sequence of one specific system. UI steps may change while business rules remain the same.

### 8.4 Recording Frequency and Severity

If sufficient data is available, estimate the frequency of each situation type. At the same time, record the severity of mishandling. Do not prioritize solely by occurrence count: a rare case that causes major losses may need explicit representation in the model and strict validation.

Distinguish measured statistics from participant impressions. For example, "happens about once a month based on staff experience" does not carry the same certainty as a statistical report from the system.

## 9. Detecting Contradictions and Handling Unclear Points

In practice, sources often do not fully agree. Two staff members may describe things differently; documentation may be outdated; system behavior may differ from policy.

When encountering contradictions:

1. Preserve each interpretation along with its source and timestamp.
2. Determine whether the difference is due to role, branch, time period, transaction type, or misunderstanding.
3. Look for additional relevant cases or documents.
4. Ask the person with authority over the rule.
5. Record the decision, verifier, effective date, and applicable scope.
6. If unresolved, keep the question in an open state.

Do not pick an interpretation convenient for writing a parser or implementation. If the policy genuinely has multiple variants, the DSL may need to represent different versions or contexts.

An open-questions tracking table can use the structure:

| ID | Question | Discovery Source | Approver Needed | Status |
|---|---|---|---|---|
| Q-01 | Is cart value measured before or after discounts? | Two transactions yielded different results | Promotions policy owner | Pending confirmation |
| Q-02 | Which time zone governs code expiration? | Documentation and system display differ | Campaign operations team | Verifying |
| Q-03 | Should missing membership tier reject or retry? | Interviews and system logs | Sales experience owner | Undecided |

The entries in this table are only illustrative examples. In a project, statuses and owners should be updated according to reality.

## 10. Protecting Data and Evidence Quality

Real-world examples can contain personal information, trade secrets, or operational data. Collect only what is needed for business questions.

Some practical guidelines:

- Ask permission before recording audio, taking screenshots, or extracting records per organizational policy.
- Use example IDs instead of real names, emails, phone numbers, addresses, and identifiers.
- Replace sensitive values with representative values when exact identities or figures are unnecessary.
- Preserve units, relationships, and conditions needed for analysis; do not distort meaning when anonymizing.
- Restrict access permissions and retention periods according to applicable policy.
- Record sources and verification levels so readers know where evidence comes from.
- Do not put customer data or internal secrets into public examples, external training materials, or unauthorized code repositories.

The quality of an example depends on traceability. A good record states whether it was directly observed, extracted from files, or only recounted. If the provider is unsure about a timestamp or number, record the uncertainty explicitly instead of filling in a value yourself.

## 11. Using Examples to Shape the DSL

Only after understanding examples and rules should the team try expressing them in the DSL. Every concept or syntactic construct should be grounded in real work.

### 11.1 Building Vocabulary from Business Language

Gather nouns and verbs that recur in examples. Confirm definitions with users and distinguish synonyms, near-synonyms, or context-specific terms.

Examples in the promotions domain:

- Campaign.
- Applicability condition.
- Promo code.
- Benefit.
- Validity period.
- Priority order.
- Promotion stacking.

Do not introduce a term into the DSL simply because it appears in a column or class name of the current system. Terms need stable meaning for language users.

### 11.2 Identifying Required Constructs

From the examples, determine which parts users need to declare:

- Object or policy being described.
- Input conditions.
- Actions or benefits.
- Scope and validity period.
- Priority order.
- Exceptions and combination conditions.

If a piece of information does not need to be changed by users or falls outside the domain's responsibility, it may not need to appear in the DSL. Distinguish business configuration from implementation details.

### 11.3 Checking Semantics with Examples

For each proposed construct, try expressing at least one valid case, one invalid case, and one boundary case. Ask experts whether the interpretation matches business intent.

For example, if the DSL has a condition "cart value greater than or equal to 2,000,000", determine:

- What currency unit does cart value use?
- Which components make up that value?
- Does exactly two million pass?
- How is a missing value handled?
- Is rounding applied before comparison?

An expression can parse successfully yet still be semantically wrong. Therefore, examples must test both meaning and outcomes, not merely statement form.

### 11.4 Turning Verified Examples into Test Suites

Examples confirmed by the business owner can become acceptance examples for testing the DSL and interpreter later. For each case, store:

- Input description.
- Applied rule or policy version.
- Expected outcome.
- Reason for the outcome.
- Verifier or confirmation source.

Keep verified business examples separate from hypothetical examples used for exploration. When policies change, you need to know which cases still hold, which need a new version, and which are obsolete.

## 12. Common Mistakes When Collecting Examples

### Asking Only for General Opinions

Answers like "the process is very simple" or "the system handles it automatically" do not show actual steps and conditions.

**How to improve:** ask for a walkthrough of a recent case and trace every action, decision, input, and outcome.

### Collecting Only Successful Cases

The happy path does not reveal rejection conditions, limits, or how missing data is handled.

**How to improve:** proactively seek edge cases, errors, cancellations, amendments, and conflicts.

### Leading the Answers

Asking "The system always picks the highest discount, right?" can make participants agree even if actual policy uses a different priority order.

**How to improve:** ask openly "When two promotions were both eligible, how did the system choose in the most recent case?" and verify against records.

### Confusing Current Behavior with Correct Policy

A system may contain bugs or temporary workarounds. The fact that an action happened does not prove it is permitted.

**How to improve:** cross-check behavior against effective documentation and rule owners.

### Generalizing from a Single Case

One transaction is not enough to prove a rule applies to every customer or at all times.

**How to improve:** find contrasting examples, determine the effective scope, and record confidence levels.

### Recording Data Without Context

An isolated number or status does not tell you who produced it, what unit was used, or which decision depended on it.

**How to improve:** always record goal, actors, timestamp, source, and processing sequence.

### Rushing into Syntax Design

Starting with keywords or punctuation before understanding concepts easily causes the DSL to reflect developer preferences rather than user work.

**How to improve:** use examples to align on terminology, rules, and outcomes first; then test representations.

## 13. Recommended Workflow

A collection and analysis cycle can be organized as follows:

~~~text
Define questions to investigate
          |
          v
Select participant groups and evidence sources
          |
          v
Collect concrete cases
          |
          v
Record context, inputs, decisions, outcomes
          |
          v
Cross-check sources and confirm with experts
          |
          v
Compare examples, find common patterns and exceptions
          |
          v
Document rules, terms, and open questions
          |
          v
Validate domain model against examples
          |
          v
Prototype DSL representation and gather feedback
~~~

This cycle can repeat when new scenario types emerge or when users cannot express an example with the current model. Each iteration should have specific questions, responsible owners, and items needing confirmation to avoid unfocused data collection.

## 14. Deliverables After Collection Activities

At the end of a discovery phase, the team should have reusable outputs:

| Deliverable | Content |
|---|---|
| Example catalog | Coded, categorized, and sourced scenarios |
| Case records | Context, actors, inputs, progression, rules, and outcomes |
| Coverage matrix | Typical, boundary, exception, conflict, and cross-domain categories with examples |
| Glossary | Business terms, definitions, and usage contexts |
| Rule list | Confirmed conditions, sources, and effective scope |
| Open questions list | Contradictions, hypotheses, and pending decisions |
| Acceptance example set | Confirmed cases for testing the model or DSL |
| Data source notes | Sources, timestamps, confidence levels, and usage restrictions |

These deliverables need to link to one another. For instance, a rule should point to the examples that prove or clarify it; an open question should indicate which example gave rise to it.

## 15. Self-Check Questions

1. Why is a general process description insufficient as a real-world example?
2. Distinguish an observed example, a confirmed rule, and a hypothesis.
3. Why is it necessary to collect boundary, exception, and conflict cases as well?
4. State the strengths and limitations of interviews, observation, documents, and system logs.
5. During interviews, why ask participants to recount a recent case?
6. What information should an example record store so it can be verified?
7. If system behavior differs from policy documentation, how should that information be handled?
8. Why should you not generalize a rule from a single transaction?
9. How can you protect sensitive data while retaining sufficient business meaning?
10. How can confirmed examples support DSL design and testing?

When practicing, choose a familiar process, collect at least one typical case and one exception case, and clearly record the source, context, decisions, outcome, and unconfirmed points. The goal is to produce evidence clear enough for business stakeholders and developers to jointly verify their understanding of the domain.
