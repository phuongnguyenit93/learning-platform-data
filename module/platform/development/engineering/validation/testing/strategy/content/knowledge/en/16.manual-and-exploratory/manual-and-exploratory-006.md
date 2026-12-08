# Selecting Collaboration Pairs Across Development, Testing, and Business

Within the **VALIDATION_TESTING_STRATEGY** module, manual and exploratory testing are more effective when the person who understands how the product is built, the quality specialist, and the person who understands the business domain share their perspectives. One person may spot a logic or technical issue; another may notice an unclear user expectation; a third may know operational conditions or business rules unfamiliar to the other two.

**Pair collaboration** is an approach where two roles work together on a testing goal or an issue needing clarification. Pairs can include development–testing, testing–business, or development–business. When a question requires all three perspectives simultaneously, the team can hold a three-way collaboration session, commonly called Three Amigos. Choosing the right pair depends on the goal, type of uncertainty, risk, and decision to be made.

It is not always necessary to invite everyone into one session. Selecting the right people keeps the conversation focused, produces evidence quickly, and prevents one role from guessing on behalf of another. This lesson explains how to choose collaboration pairs, assign roles, run sessions, and convert outcomes into traceable testing actions.

## 1. Purpose of pair collaboration

### 1.1. Why collaborate?

A software requirement typically contains three layers of understanding:

- **Business:** what problem needs to be solved, which rules apply, and what outcome delivers value to users or the organization.
- **Development:** how the solution is built, how components interact, and where technical boundaries lie.
- **Testing:** what could go wrong, what evidence needs to be observed, and how to verify behavior across multiple conditions.

If only one role analyzes the problem, gaps can emerge. A business specialist may describe the goal without stating every technical scenario. A developer may implement the description accurately while the description misses real-world exceptions. A tester may design many cases without knowing which rules are mandatory and which are mere assumptions.

Collaboration lets these perspectives complement each other as soon as an issue surfaces, before misunderstandings turn into code, data, or test criteria.

### 1.2. Expected outcomes

A good collaboration session should produce one or more concrete outcomes:

- Shared understanding of goals and business rules.
- Clarified preconditions, actions, outcomes, and exceptions.
- Identified assumptions, open questions, and authorized owners to answer them.
- Discovered risks or failure paths that one role alone might miss.
- Selected appropriate data, environments, and evidence.
- Designed or executed targeted checks.
- Identified defects to fix, decisions needing approval, or next steps.

Do not hold a session just to “take a look together” without defining the question to answer. If the goal is clarifying rules, the output should be a decision or assigned question. If the goal is exploratory testing, the output should include observations, evidence, risks, and discovered issues.

### 1.3. Pair collaboration does not replace domain accountability

Working together as a pair does not mean every decision is settled by vote. Each role retains its proper responsibility:

- The authorized business owner confirms rules, priorities, and desired outcomes.
- The developer explains design, technical behavior, and implementation options.
- The tester evaluates testability, designs exploration, assesses risk, and checks evidence quality.

If no authorized owner is present in the session, the group can record a temporary working understanding but should not treat it as an official rule.

## 2. Pair types and when to choose them

### 2.1. Development–testing pair

The Developer–Tester pair fits when you need to understand technical behavior, find defects in a change, or check component interactions.

Choose this pair when:

- A bug is hard to reproduce or requires tracing data paths.
- A change involves many branches, states, or asynchronous processing.
- A build or prototype needs quick verification.
- The tester needs to understand technical limits to focus exploration.
- The developer needs feedback on observability, error handling, and testability.
- A bug was fixed and reproduction conditions plus post-fix behavior need joint confirmation.

Example: The tester notices an order-creation request could be resubmitted after a timeout. The developer explains the idempotency mechanism and processing states; the tester proposes resending the same request ID, sending concurrent requests, and checking the final transaction count. The pair runs checks together, inspects logs, and defines needed evidence.

### 2.2. Testing–business pair

The Tester–Business pair fits when business expectations must be translated into observable behavior or exception cases need clarification.

Choose this pair when:

- Requirements contain vague terms like “valid”, “on time”, or “eligible”.
- Multiple policies or roles apply.
- Outcomes need confirmation in boundary or exception cases.
- Differences exist between documented processes and how staff actually operate.
- Journeys need prioritization by customer or operational impact.
- You need to confirm which failures are business defects versus allowed behavior.

Example: A tester and business specialist review appointment cancellation. They walk through examples before 24 hours, at exactly 24 hours, under 24 hours, already-started appointments, and staff-booked appointments to determine cancellation rules, fee refunds, and slot release. The tester turns the outcomes into criteria and scenarios.

### 2.3. Development–business pair

The Developer–Business pair fits when clarifying feasibility, implementation approach, or the impact of a rule on workflows and data.

Choose this pair when:

- A business rule is hard to implement or open to multiple technical interpretations.
- Impact of a change on legacy data needs assessment.
- Constraints exist from integrated systems or platforms.
- Behavior must be defined when external services are slow or unavailable.
- State or event representations need alignment.
- A design decision could alter user experience or policy.

Example: A business specialist requests partial refunds. The developer and business specialist clarify how eligible amounts are calculated, how multiple partial refunds work, and how to handle ambiguous responses from the payment provider. The tester can join afterward to turn the rules into tests.

### 2.4. Three-way collaboration session (Three Amigos)

Three Amigos is a working session where representatives from development, testing, and business jointly review a requirement or user story. Each role brings its own perspective to surface differences before implementation or acceptance.

Choose a three-way session when:

- A change carries high business or technical risk.
- Rules, architecture, and verification methods depend on one another.
- Roles currently hold differing interpretations.
- A decision affects multiple teams or multiple systems.
- Acceptance criteria must be aligned before development.
- A decision impacts release readiness.

You do not need a Three Amigos session for every minor change. A pair can resolve specialized questions and record the result. If a decision turns out to need the missing perspective, invite the appropriate role.

### 2.5. Quick selection guide

| Goal or issue | Right pair to start with | When to expand |
|---|---|---|
| Clarifying business rules and exceptions | Tester–Business | Add Developer if rules affect solution design or data |
| Reproducing technical defects | Developer–Tester | Add Business if consequences or rules need evaluation |
| Confirming requirement feasibility | Developer–Business | Add Tester to determine how to verify |
| Designing tests for high-risk changes | Three Amigos | Invite security, data, or ops specialists if needed |
| Exploring unclear behavior | Developer–Tester or Tester–Business | Expand when business or architectural assumptions emerge |
| Confirming acceptance criteria | Tester–Business | Add Developer if implementation constraints apply |
| Assessing data change impact | Developer–Business | Add Tester to plan regression and reconciliation checks |

This table is a starting guide. Choose people based on actual capability and decision authority, not job titles alone.

## 3. Choosing pairs based on goal, uncertainty, and risk

### 3.1. Define the question to answer first

Before inviting participants, write down a concrete question:

- “Under what conditions can a customer cancel an order?”
- “After a timeout, how do we know whether the transaction was processed?”
- “What outcome proves inventory is not deducted twice?”
- “Which reports are affected by this status change?”
- “Can a keyboard-only user complete the form?”

The question reveals what knowledge is needed and helps select the right pair. If the question spans both policy and technical details, a Three Amigos session or two sequential sessions may be needed.

### 3.2. Classifying points of uncertainty

| Uncertainty type | Example | Roles needed |
|---|---|---|
| Business | Unclear refund policy | Person who understands and can confirm business policy, plus Tester |
| Technical | Unclear whether timeout can occur after server processing | Developer plus Tester |
| Two-party interaction | Unclear which state provider and consumer agree on | Developer, Tester, and business or integration owner |
| User experience | Unclear whether error message helps user recover | Tester plus user or business representative |
| Operations | Unclear who handles transactions stuck in unknown state | Business, Developer, and operations representative |
| Security or compliance | Unclear which data may be written to logs | Domain specialist plus Developer and Tester |

If a question involves legal, security, or organizational policy decisions, involve the responsible specialist. Do not ask an ordinary pair to guess on their behalf.

### 3.3. Prioritizing by risk

Collaborate early when:

- Consequences of failure could be severe.
- Rules have many exceptions or interpretations.
- Changes affect data, money, access permissions, or core journeys.
- Multiple systems or teams share responsibility.
- Defects are hard to detect or hard to recover from.
- Late fixes will be expensive.

A minor display bug can be handled by a Tester–Developer pair. A change affecting billing, refunds, and reconciliation should be clarified with business before implementation; a Three Amigos session often helps all sides agree on criteria and evidence.

### 3.4. Choosing people with the right knowledge and decision authority

Not everyone holding a “Business” title can confirm policy. Not every Developer understands related integration systems. Choose people who:

- Have direct experience with the workflow or component.
- Can explain their information sources and knowledge limits.
- Have decision authority or know who does.
- Can participate in follow-up actions.
- Are willing to review evidence and update their understanding.

If the right person cannot attend, explicitly record who must confirm later and what cannot yet be concluded.

## 4. Preparing the collaboration session

### 4.1. Defining goal and scope

A good invitation should state:

- Topic or change under review.
- Question or decision to resolve.
- Scope: which requirements, journeys, defects, or versions.
- Expected session outcome.
- Required roles.
- Expected duration.
- Documents, data, or environments to prepare.

Example: “Let’s verify retry rules for payment requests after timeouts. The goal is to align on idempotency behavior, states when outcomes are unknown, and evidence to inspect. Prepare the API contract, one test transaction ID, and integration environment logs.”

### 4.2. Preparing documents and evidence

Depending on the goal, prepare:

- Current requirements and acceptance criteria.
- Business examples or anonymized data.
- Flow diagrams and related components.
- Defect descriptions, reproduction steps, and logs.
- Application version and environment.
- Provisioned test datasets or test accounts.
- Observability tools such as logs, traces, API clients, or browsers.
- List of assumptions and open questions.

Do not prepare every conceivable document. Bring only what supports the session's question. If a key confirmation source is missing, note the limitation upfront.

### 4.3. Assigning roles in the session

These roles can be used:

- **Driver:** operates tools, runs actions, or records content.
- **Navigator:** observes, asks questions, suggests scenarios, and tracks the goal.
- **Business voice:** explains rules, actors, and business consequences.
- **Facilitator:** keeps discussion on track and ensures questions are recorded.

In a two-person pair, one person may both drive and take notes; rotate so both engage actively in thinking. In a Three Amigos session, facilitation can rotate or be held by one dedicated person. Avoid letting one person operate continuously while others watch passively.

### 4.4. Agreeing on how to record notes

Before starting, agree on where to capture:

- Agreed rules.
- Examples and expected outcomes.
- Assumptions and open questions.
- Discovered defects or risks.
- Evidence and reference links.
- Action owners and due dates.

Notes should be concise yet clear enough for non-attendees to understand outcomes and continue work.

## 5. Working effectively during the collaboration session

### 5.1. Start with the goal and current understanding

Begin by stating the business goal, change, or defect to review. Each participant shares what they know and what remains uncertain. Do not start by debating solutions or clicking through tools before aligning on the question.

Useful opening questions:

- What is being requested or observed?
- What outcome does the user want to achieve?
- What is already confirmed?
- What is currently an assumption?
- What decision needs to be made in this session?

### 5.2. Explore examples from multiple perspectives

Pick a concrete scenario and examine it from each angle:

- Business: is this scenario realistic, which rule applies, and what are the consequences if wrong?
- Developer: which components process it, and where do data and states change?
- Tester: which conditions could break behavior, what evidence can be observed, and which branches need checking?

Example with a refund request:

- Business states policies for full and partial refunds.
- Developer explains how original transactions, refund transactions, and processing states are stored.
- Tester asks about two concurrent refund requests, timeouts, retries, and maximum refundable totals.

From there, the group defines rules, scenarios, and points needing further confirmation.

### 5.3. Using questioning techniques

Helpful questions:

- “What happens if…?”
- “Are there cases where this rule does not apply?”
- “How do we know the operation is complete?”
- “If no response arrives, which state is considered valid?”
- “Which data source is authoritative?”
- “Who is authorized to perform this action?”
- “What must never change when the operation fails?”
- “What evidence would convince someone else that the result is right?”

Questions should be neutral and aimed at understanding. Avoid leading questions designed to make others confirm a preconceived assumption.

### 5.4. Experimenting and observing when appropriate

If the goal is exploring behavior, the pair can run a controlled experiment:

1. Define the question and hypothesis.
2. Prepare data and environment.
3. Record initial state.
4. Perform one action or variation.
5. Observe responses and side effects.
6. Save evidence.
7. Compare against rules or expectations.
8. Record conclusions and next questions.

Change only one primary factor at a time when isolating a cause. For experiments that can create transactions, send notifications, or alter data, use authorized environments and accounts.

### 5.5. Wrap up before ending

At session close, review:

- What was agreed.
- What remains unagreed or lacks sufficient evidence.
- Defects and risks uncovered.
- Next actions, owners, and due dates.
- Tests to add or rerun.
- Which decisions require approval from an authorized owner.

Do not end with “we discussed it” unless everyone knows who does what next.

## 6. Example: selecting pairs for a discount requirement

Suppose the product adds discount codes by customer tier. Codes can be limited by time, usage count, and order value.

### 6.1. When a Tester–Business pair is needed

Initial question: “Which customer tiers are eligible to apply the code?”

The tester and business specialist clarify:

- At what point is the customer's tier determined?
- If the customer's tier changes after adding the code to the cart, is the price recalculated?
- Can the code stack with other promotions?
- If the code expires while the customer is checking out, how is it handled?
- Are limits per customer, per order, or campaign-wide?

The output is confirmed rules and reference examples for writing acceptance criteria.

### 6.2. When a Developer–Tester pair is needed

Once rules are clear, the developer and tester check how pricing calculation is invoked in cart, order, and checkout. Together they check:

- Does submitting the same code twice apply the discount twice?
- Do two concurrent requests applying the code exceed usage limits?
- Does the total in the payment request match the order?
- When the promotion service times out, does the order keep a consistent state?

The pair can create test data, run APIs, and inspect records to uncover technical issues.

### 6.3. When Three Amigos is needed

If the change touches pricing, inventory, payments, and reporting, a Three Amigos session aligns the entire outcome:

- Business confirms rules and financial consequences.
- Developer explains data sources, calculations, and integration flows.
- Tester proposes test cases, risks, and evidence.

Outputs may include a condition matrix, acceptance criteria, test list, and questions requiring confirmation from the finance owner.

## 7. Collaboration in exploratory testing

### 7.1. When to do pair exploratory testing?

Pair exploratory testing is useful when:

- Product behavior is not yet fully documented.
- A defect is hard to reproduce or only appears in a specific sequence of actions.
- A new feature needs rapid exploration.
- Multiple interpretations of expected outcomes exist.
- Both user-facing behavior and technical logs need simultaneous observation.
- One participant needs to learn the system or understand the business domain.

One person drives interactions while the other observes and asks questions. After a set interval, they swap roles to avoid bias and help both understand the full journey.

### 7.2. Using a charter to stay focused

A charter is a concise exploration target, which can include:

- **Goal:** what to investigate.
- **Scope:** features, journeys, or components.
- **Risks:** what could go wrong.
- **Data:** conditions to prepare.
- **Boundaries:** allowed environments and actions.
- **Duration:** exploration time window.
- **Expected outputs:** notes, evidence, and questions.

Example charter:

> Explore how the shopping cart applies and retains discount codes when customers change quantities, log in, or experience slow checkout. Focus on order totals, code usage counts, and order states. Use test accounts; do not create real transactions. Record cases where totals change unexpectedly along with correlation IDs.

### 7.3. Recording session notes

During the session, log in a structured format:

| Timestamp | Action / data | Observation | Hypothesis or question |
|---|---|---|---|
| 10:02 | Add discount code to cart | Total decreases correctly | Need to confirm code expiration window |
| 10:05 | Increase item quantity | Total recalculates, code remains visible | Is discount cap per order or per item? |
| 10:08 | Submit checkout then simulate timeout | UI stays in waiting state | Need to query status before retrying |
| 10:12 | Reload cart | Discount code is gone | State may not be persisted durably |

Keep observations separate from hypotheses. “Code disappeared after reload” is an observation; “backend does not persist the code” is a hypothesis requiring verification.

### 7.4. Concluding the exploratory session

Classify outcomes:

- Reproduced defect with evidence.
- Unexpected behavior needing business clarification.
- Risk that cannot yet be tested in the current environment.
- Confirmed or refuted hypotheses.
- Regression tests to add.
- Questions to route to owners.

Do not convert every observation straight into a defect. It may be intentional design, an environment limit, or an unclear requirement. Triage before filing bugs.

## 8. Collaborating from refinement through post-fix verification

Pair collaboration can be used at multiple stages of the development lifecycle.

### 8.1. Before development

Tester–Business or Three Amigos jointly clarify:

- Goals and actors.
- Rules and examples.
- Acceptance criteria.
- Error branches and exceptions.
- Risks and required evidence.

Outcomes reduce rework caused by misunderstandings after implementation.

### 8.2. During development

Developer–Tester can jointly:

- Review changes and execution paths.
- Design test data.
- Check observability.
- Run checks in the dev environment.
- Catch defects early and refine testing approaches.

Business can join whenever a question about rules or priorities arises.

### 8.3. When a defect is found

Developer–Tester jointly reproduce and pinpoint the cause. Business joins if impact or expected behavior needs confirmation. Record:

- Reproduction conditions.
- Actual and expected behavior.
- Blast radius.
- Known cause or hypotheses.
- Post-fix confirmation tests.
- Regression behaviors to check.

### 8.4. Before acceptance or release

Three Amigos or the appropriate group reviews:

- Whether critical criteria have supporting evidence.
- How open defects affect users or business operations.
- Whether any risks remain untested.
- Whether environment limits or mocked dependencies exist.
- Who has authority to accept residual risk.
- Which conditions need monitoring post-release.

Collaboration does not replace an authorized release decision. It supplies the information and evidence to ground that decision.

## 9. Skills and principles for effective collaboration

### 9.1. Listen and clarify before concluding

Each role has its own vocabulary and perspective. Ask for concrete examples whenever a term can carry multiple meanings. Summarize what you heard to confirm shared understanding.

### 9.2. Focus on the problem, not blame

When uncovering a defect, focus on conditions, data, design, and evidence. Avoid tying bugs to personal competence. The goal is understanding the system and improving ways of working.

### 9.3. Rotate driving and observing

In pair testing, the driver should not dominate the entire session. The observer should actively propose variations, ask about state, and record evidence. Rotating reveals blind spots and spreads understanding.

### 9.4. Respect authority and knowledge boundaries

Developers do not unilaterally set business policy; testers do not invent acceptance criteria; business does not assume technical limits without verification. When the right specialist is absent, log the question and route it to the proper person.

### 9.5. Keep sessions short and goal-oriented

Break big issues into small questions. One session can focus on rules, another on technical testing. End each session with concrete conclusions and actions.

### 9.6. Record enough evidence for others to continue

Log version, environment, data, steps taken, observations, and reference IDs. Do not rely on participants' memory. Evidence should be clear enough for someone who missed the session to understand and pick up the work.

## 10. Remote work and asynchronous collaboration

### 10.1. In-person or remote sessions

Pair collaboration works in person or via screen sharing, browsers, terminals, whiteboards, and shared documents. For remote sessions:

- Confirm everyone has access to needed environments and data.
- Agree on who controls mouse, keyboard, or terminal.
- Use cursors, annotations, or reference IDs to point clearly to what is discussed.
- Record outcomes in a single shared location.
- Avoid exposing secrets or sensitive data on screen.
- Pause periodically so participants can observe and ask questions.

### 10.2. When participants cannot meet live

Asynchronous collaboration can use:

- Specific questions paired with examples and evidence.
- Documented temporary understanding marked as needing confirmation.
- Attached reproduction steps and environment details.
- Asking an authorized owner to answer one clear question.
- Summarizing decisions and requesting reconfirmation.

Avoid posting a vague comment like “please take a look” when the recipient needs context and a decision. Provide enough detail for them to respond without reconstructing the whole issue.

### 10.3. Preserving decisions and avoiding lost context

Each important conclusion should include:

- Participants and roles.
- Date, version, and scope.
- Question to resolve.
- Conclusion and rationale.
- Assumptions or limitations.
- Approver if needed.
- Next actions and deadlines.

When requirements or policies change, revisit past decisions to avoid applying outdated conclusions.

## 11. Common mistakes

1. **Choosing pairs by title instead of the question:** inviting someone lacking the right knowledge or decision authority.
2. **Inviting too many people for a small issue:** discussion loses focus and struggles to lock down actions.
3. **Only Developer and Tester on a business question:** the two guess policy without confirmation.
4. **Only Business and Tester when technical understanding is needed:** test conclusions miss system limits or dependencies.
5. **Letting one person drive everything:** the other stops actively observing and questioning.
6. **Not defining a session goal:** discussion wanders across topics without clear outputs.
7. **Turning assumptions into decisions:** failing to note who has authority to confirm.
8. **Arguing by opinion:** failing to use examples, data, or evidence to settle differences.
9. **Not recording next actions:** unresolved questions get forgotten.
10. **Treating every observation as a defect:** failing to distinguish defects, expected behavior, environment limits, and unclear requirements.
11. **Never rotating roles:** creates blind spots or single-person bottlenecks.
12. **Failing to reassess the pair when scope shifts:** the problem moves into business, security, or architecture while keeping only the original two roles.

## 12. Checklist for selecting and organizing collaboration pairs

- [ ] A specific session question or goal has been defined.
- [ ] Uncertainty has been classified as business, technical, UX, or operational.
- [ ] A pair with matching knowledge and decision authority has been selected.
- [ ] A third role or specialist is invited when questions exceed the pair's scope.
- [ ] Scope, version, environment, and duration are defined.
- [ ] Required requirements, examples, data, and evidence are prepared.
- [ ] Driver, observer, and note-taking method are agreed.
- [ ] The session focuses on concrete examples and testable questions.
- [ ] Observations are kept separate from hypotheses and conclusions.
- [ ] Business rules are confirmed by an authorized owner.
- [ ] Defects and risks have evidence, scope, and priority.
- [ ] Open questions have owners and deadlines.
- [ ] Outcomes link to acceptance criteria and related tests.
- [ ] Clear next actions exist after the session.

Selecting the right collaboration pair brings business insight, technical understanding, and testing mindset into one purposeful conversation. When each role contributes its strengths, the team clarifies rules sooner, explores risks with focus, and builds evidence reliable enough to support product acceptance decisions.
