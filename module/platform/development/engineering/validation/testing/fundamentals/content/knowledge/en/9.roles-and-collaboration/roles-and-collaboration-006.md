# Collaborating to Clarify Requirements Before Writing Code and Test Cases

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why clarifying requirements is a collaborative responsibility across product, business analysis, development, testing, and related roles.
2. Identify who provides context, who decides business rules, who evaluates technical feasibility, and who verifies behavior.
3. Run a short conversation using **Three Amigos** or **Example Mapping** to uncover examples, exceptions, and open questions.
4. Translate user stories into verifiable requirements, rules, acceptance criteria, and test cases.
5. Document decisions, owners, and unresolved points to prevent differing interpretations among team members.
6. Maintain feedback throughout development, testing, and requirement changes.

## 1. Why Clarify Requirements Together?

A software requirement usually passes through many hands before becoming behavior visible to users. The feature proposer describes the goal; the analyst interprets the workflow; the developer turns rules into code; the tester creates scenarios to verify; operations cares about deployability and observability. Each role views the product from a different angle.

If roles work sequentially with little interaction, a short sentence can be interpreted in multiple ways. For example:

> "Guests can hold event seats for 10 minutes to complete checkout."

Critical unanswered questions:

- Are the 10 minutes counted from opening the page, selecting seats, or when the server creates the reservation?
- If the guest pays right as the timer expires, which transaction takes precedence?
- When payment succeeds but the response is lost, does the system create a second ticket when the guest retries?
- Does a held seat reduce available inventory for other guests?
- If the guest leaves the page or closes the browser, when is the seat released?
- Who has authority to decide refund or hold-extension policies?

Developers might pick a reasonable implementation that differs from product expectations. Testers might write a test case that is completely right under their own interpretation, yet neither produces what users actually need. Fix costs typically rise when misunderstandings are only uncovered after code, UI, data, and documentation depend on them.

Clarifying requirements before writing code and test cases helps the team:

- Catch ambiguous wording, incomplete rule conditions, and undecided exceptions.
- Align on observable behavior toward which both development and testing work.
- Uncover early risks in data, integration, security, usability, and operations.
- Reduce rework, assumption-based debates, and defects caused by team members understanding things differently.
- Create a decision trail for accurate updates when requirements change.

Clarifying requirements is not a meeting solely for QA. Testers bring questions on verifiability; developers bring questions on state and technical limits; product owners decide value and business rules; other roles supply needed context.

## 2. Who Needs to Participate and Own What?

Not every project has separate job titles for everything. One person may hold multiple roles; what matters is that **responsibilities and decision-making authority are clear**.

| Role | Contribution When Clarifying Requirements | Typical Questions Brought |
| --- | --- | --- |
| **Product Owner / Product Lead** | Defines goals, priorities, user value, and decides product rules. | What problem needs solving? What behavior is acceptable? Which exceptions are policy? |
| **Business Analyst (BA)** | Elicits current workflows, terminology, actors, rules, and step dependencies. | Where does the flow start and end? What data is required? What are the edge cases? |
| **Developer** | Evaluates feasibility, architecture, state, APIs, data, transactions, and technical impact. | Can concurrent contention happen? Which dependent systems are affected? |
| **Tester / QA Engineer** | Asks critical questions, spots boundary branches, defines oracles, observability, and test risks. | How do we know it's right? On failure, what must the state be? Can it be reproduced and measured? |
| **UX/UI Designer** | Clarifies interaction flows, copy, UI states, accessibility, and user expectations. | What do users see? Do they understand the timer, errors, and next steps? |
| **Operations / SRE / Ops Support** | Defines deployability, monitoring, incident handling, logging, and customer support needs. | How do we detect errors? Can data be recovered? What if a dependency goes down? |
| **Security / Privacy / Domain Specialists** | Adds requirements for access rights, data, regulations, and industry constraints when needed. | Who is allowed to do what? Which data is sensitive? What obligations or limits must be met? |

### 2.1. Distinguishing Contributors, Decision-Makers, and Verifiers

A conversation can have many opinions while still keeping clear who decides. For instance:

- QA can point out that "10 minutes" has at least three ways to measure; QA does not unilaterally decide extension policies.
- Developers can warn that seat holds and payments need anti-duplicate-ticket safeguards; developers propose technical options without altering business policy on their own.
- UX can show users fail to notice remaining time; product owners decide desired behavior and copy after weighing goals.
- Operations can state logging and alerting needs; the team agrees on observability to aid support and operations.

When disagreements occur, record the **issue**, **options**, **impact**, **decision-maker**, and **decision deadline**. Do not turn a technical suggestion or testing opinion into a product requirement without confirmation from someone with authority.

## 3. End-to-End Scenario: Event Ticket Reservation and Purchase

We will use a hypothetical event ticketing platform for practice. The rules below are examples agreed upon by the product team in this lesson, not universal policy for all ticketing platforms.

### 3.1. Goal and User Story

**Product goal:** help attendees select tickets, have enough time to complete payment, and receive clear confirmation, while never overselling issued tickets.

**User story:**

> As an attendee, I want to hold a ticket briefly during checkout so I have a chance to finish payment without re-selecting while entering payment details.

The story tells who, what, and why. It is not yet sufficient for implementation or testing. The team must clarify expiration policy, inventory, payment, request retries, and notifications.

### 3.2. Rules Agreed Upon for This Example

| Code | Rule |
| --- | --- |
| BR-01 | Each reservation applies to one ticket type and a quantity from 1 to 4. |
| BR-02 | Hold duration is **10 minutes from the moment the server successfully creates the reservation**. |
| BR-03 | Tickets validly held or sold cannot be allocated to another transaction; total sold and validly held tickets must not exceed issued inventory. |
| BR-04 | Accept payment only when the server has received and verified a success notification from the provider **before the expiration timestamp**. At or after expiration is rejected. If the customer was debited yet the notification arrived late, the transaction must be reconciled and handled via the agreed refund workflow. |
| BR-05 | Resending the same reservation creation request with the same **request_id** does not create an additional hold. |
| BR-06 | When a hold expires without successful payment, tickets are released for others to buy. |
| BR-07 | Upon successful purchase, the system creates exactly one order/ticket per confirmed quantity and returns a confirmation code to the attendee. |

BR-04 uses the timestamp when the server receives and verifies the notification as the decision point. Exactly at expiration is already too late. If the provider collected funds yet the notification arrived past expiration, that is a reconciliation/refund scenario needing a separate workflow. In a real system, the team must confirm integration contracts, timezones, and authoritative time sources before using this rule as an oracle.

### 3.3. Assumptions That Must Be Brought to Light

From the original story, team members may carry differing assumptions:

| Question | Common Implicit Assumption | What Needs Agreement |
| --- | --- | --- |
| When do the 10 minutes start? | When the customer clicks the button. | The server starts counting upon successfully recording the hold per BR-02. |
| Can multiple tickets be held? | Any arbitrary quantity can be held. | Each hold is 1 to 4 tickets per BR-01. |
| Can others see held tickets? | Tickets remain purchasable since unpaid. | Validly held tickets are temporarily unavailable to other transactions per BR-03. |
| What if provider charged money but webhook arrived late? | Customer still gets the ticket since they paid. | BR-04 rejects expired holds; the team must define reconciliation/refund workflows and customer messaging. |
| What if the customer clicks twice? | Two holds are created. | Same **request_id** creates only one hold per BR-05. |
| What if the timer expires unpaid? | Seats stay held until staff clears them. | Released per BR-06. |

Writing assumptions down lets everyone look at the same problem. An unconfirmed assumption must be marked as an open question, never silently turned into a requirement.

## 4. How to Run a Requirement Clarification Session

A clarification session (refinement or discovery) does not need to drag on if participants prepare questions and a decision-maker attends. The goal is to turn a fairly vague idea into scope that can be discussed, estimated, and verified.

### 4.1. Preparing Before the Discussion

The proposer or BA prepares:

- The story or current problem description.
- User goals and why the feature is needed.
- Current workflow, if any, and pain points.
- Terminology, data objects, and involved roles.
- Known documents, mockups, APIs, or rules.
- Open questions and decisions needing authorized input.

QA and developers should read ahead to note questions. QA can flag boundary conditions, error paths, and oracle sources; developers inspect states, dependencies, and integration risks. UX prepares flows or copy if the change affects interaction.

### 4.2. A Focused 30–45 Minute Agenda

| Reference Duration | Activity | Expected Output |
| --- | --- | --- |
| 5 min | Restate the problem, users, and goal | Shared understanding of why the feature is needed. |
| 5–10 min | Walk through main flow and terminology | Agreed scope and actors. |
| 10–15 min | Explore rules, examples, exceptions, and boundaries | List of conditions and questions. |
| 5–10 min | Discuss feasibility, data, dependencies, testability | Risks and observation points. |
| 5 min | Lock decisions, owners, and next actions | Acceptance criteria, open questions, owners, and deadlines. |

This is a suggestion, not a rigid timebox. A requirement with heavy dependencies or security constraints may warrant a dedicated session with appropriate specialists.

### 4.3. Questions That Help the Team Clarify

**About goals and scope**

- Who are the users, and what do they want to accomplish?
- What is in scope this time, and what is deferred?
- How do we know the feature delivers desired value?

**About rules and data**

- What conditions allow or reject an action?
- How are minimum, maximum, exact boundary, and empty values handled?
- Which states count as valid? Who has permission to change them?
- When two actions happen concurrently, which rule governs?

**About errors and exceptions**

- What if a dependent service times out, errors, or responds slowly?
- If a user resends a request, does the system produce duplicate effects?
- If a transaction succeeds yet notification fails, which state is the authoritative source?

**About testing and observability**

- What evidence suffices to confirm correct behavior?
- Can it be observed via UI, API, logs, events, or persisted data?
- Which test data and environments need preparation?
- Which conditions need manual, automated, or user-assisted testing?

Not every question needs asking for every story. Choose questions based on risk and unclear areas of the requirement.

## 5. Three Amigos: Three Perspectives Building Examples Together

**Three Amigos** is a conversation involving three common perspectives: product/business, development, and testing. The name does not restrict projects to strictly three people; BA, UX, Operations, or domain specialists can join when needed.

- **Product/Business perspective:** goals, policies, and user-needed outcomes.
- **Development perspective:** how the system represents state, data, transactions, and dependencies.
- **Testing perspective:** scenarios, boundary branches, oracles, evidence, and how discrepancies are caught.

### 5.1. Example Conversation

**Story:** "Attendees hold tickets for 10 minutes to check out."

| Role | Question / Input | Value Added |
| --- | --- | --- |
| Product Owner | "When do the 10 minutes start? I want guests to get a full 10 minutes after the system confirms the hold." | Clarifies start timestamp and experience goal. |
| Developer | "If two people try holding the last ticket, we must avoid allocating the same ticket. We need to define when a hold counts as recorded." | Clarifies atomicity and transaction state. |
| Tester | "If the provider charged money but the webhook only arrives after the hold expired, how does the system handle and notify?" | Uncovers integration failure, reconciliation, and customer experience scenarios. |
| UX Designer | "Do guests need a countdown timer and a warning before expiration?" | Clarifies information users need to act. |
| Operations | "If the ticket-release job lags, how do we detect and handle it?" | Adds monitoring and recovery requirements. |

The outcome is not one person answering every question immediately. The team categorizes:

- Decided: BR-02, BR-03, BR-05, BR-06.
- Needs confirmation from product owner and payment lead: exact cutoff rule for accepting transactions at the expiration boundary.
- Needs UX proposal: copy and display for remaining time.
- Needs developer/Operations design and evaluation: monitoring the release job, handling webhooks, and spotting inconsistent transactions.

### 5.2. Benefits and Limits

Three Amigos helps each side uncover the others' blind spots. Testers often spot failure scenarios unmentioned in feature descriptions; developers catch conditions unsustainable under current designs; product leads eliminate scenarios misaligned with policy.

Still, a good conversation does not automatically replace formal decisions. If rules affect pricing, payments, privacy, or legal obligations, involve authorized decision-makers and proper confirmation sources. Record unresolved questions and owners.

## 6. Example Mapping: Using Examples to Discover Rules and Open Questions

**Example Mapping** is a technique using cards or notes to break a story into:

- **Story:** what the user wants to do.
- **Rules:** governing rules.
- **Examples:** concrete examples illustrating rules.
- **Questions:** unanswered questions.

### 6.1. Applying It to Ticket Reservation

**Story:** Attendees hold tickets briefly to complete payment.

| Group | Content |
| --- | --- |
| **Rule BR-01** | One hold covers 1 to 4 tickets. |
| Example | Holding 1 or 4 tickets is accepted if enough tickets remain. |
| Example | Holding 0 or 5 tickets is rejected; no hold created. |
| **Rule BR-02** | Hold is valid for 10 minutes from successful server creation. |
| Example | Created at 10:00:00, expires at 10:10:00 per server clock. |
| **Rule BR-03** | Validly held or sold tickets cannot be granted to another transaction. |
| Example | Only 1 ticket left; two guests concurrently request a hold; at most one succeeds. |
| **Rule BR-05** | Resending with the same request ID creates no new hold. |
| Example | First attempt recorded but response lost; resending same ID returns original result. |
| **Question** | If the provider collected funds yet webhook arrives after 10:10:00, who handles reconciliation and refund? |
| **Question** | If payment notifications arrive repeatedly or with an invalid signature, how does the system log and alert? |

### 6.2. When to Pause for Clarification

If a story spawns too many question cards, the team can:

- Split the story along independently completable flows or rules.
- Invite the right decision-maker or dependency specialist into the conversation.
- Clarify terminology and data before debating implementation details.
- Record a provisional decision if organizational policy permits, along with owner, deadline, and revisit conditions.

Do not write acceptance criteria that feign precision while key questions remain undecided. Clear open questions with assigned owners are a valid output of refinement.

## 7. Translating Discussions into Acceptance Criteria

Acceptance criteria describe the conditions a feature must meet to be accepted. Criteria should be specific, observable, tied to rules, and avoid unnecessary coupling to a single implementation.

### 7.1. Criteria for a Successful Hold

~~~gherkin
Feature: Hold event tickets for checkout

Scenario: Hold one ticket when tickets are available
  Given the event is open for sale
  And at least one ticket is neither sold nor validly held
  And the attendee is authenticated
  When the attendee requests to hold 1 ticket
  Then the system creates exactly one reservation
  And the reservation expires 10 minutes from successful server recording
  And that ticket cannot be allocated to another transaction during the valid hold period
~~~

### 7.2. Criteria for Invalid Quantities

~~~gherkin
Scenario Outline: Reject out-of-range ticket quantities
  Given the attendee is authenticated
  When the attendee requests to hold <quantity> tickets
  Then the system rejects the request
  And creates no new reservation

Examples:
  | quantity |
  | 0        |
  | 5        |
  | -1       |
~~~

### 7.3. Criteria for Request Retries

~~~gherkin
Scenario: Resend same request after losing response
  Given a ticket hold request with request_id REQ-100 was recorded by the server
  And the first response did not reach the browser
  When the browser resends the request with request_id REQ-100
  Then the system returns the outcome of the original request
  And does not create an additional reservation
~~~

Gherkin is one structured way to express examples; BDD tooling is not mandatory. If a team writes criteria in tables or prose, keep context, action, and outcome clear.

## 8. From Criteria to Test Cases: Who Contributes Which Part?

Acceptance criteria are the shared anchor, yet each role can contribute to different parts:

| Test Case Component | Primary Contributor | Who Needs to Confirm |
| --- | --- | --- |
| Goal and story link | Product/BA | Product Owner or requirement owner |
| Rules and expected results | Product/BA, tester | Person with policy decision authority |
| Preconditions and data | Tester, developer, BA | Data/environment manager when needed |
| Action steps and observation points | Tester, UX, developer | Team agrees on proof method |
| API, logs, persisted state | Developer, tester, Operations | System owner and access governance |
| Risk and priority level | Product, tester, engineering, ops | Person accountable for risk decisions |

For BR-03, for example, the tester may propose the scenario of two guests competing for the last ticket. The developer points out inventory state must be checked at transaction commit time. The Product Owner confirms only one guest gets the ticket. Operations adds how to detect negative inventory or stuck holds. The result is a test case capturing both business expectations and technical observation points.

## 9. Definition of Ready and Definition of Done

Some teams use a **Definition of Ready (DoR)** to describe minimum conditions before pulling a story into development, and a **Definition of Done (DoD)** to describe completion conditions. These are team agreements, not rigid formulas for every organization.

### 9.1. Example Definition of Ready

A story may be considered ready when:

- Goal and target users are clear.
- Scope and non-scope are stated.
- Key terms and rules are defined.
- Acceptance criteria are verifiable, including primary examples and notable error paths.
- Open questions have owners and resolution paths; no blocking questions remain.
- Key dependencies, data, and technical risks are identified.
- There is a way to verify or observe behavior after deployment.

DoR does not mean every implementation detail is decided upfront. The aim is sufficient clarity for the team to begin responsibly; finer details can continue emerging during development.

### 9.2. Example Definition of Done

A story may be considered done only when:

- Behavior satisfies agreed acceptance criteria.
- Relevant tests across applicable layers ran with recorded results.
- Impacting defects are resolved or have explicit risk-acceptance decisions.
- Required documentation, logs, monitoring, and operational support notes are updated.
- Changes do not break related flows within defined regression scope.
- Results and evidence are linked to the corresponding story/build.

Do not turn DoR/DoD into bureaucratic checklists ticked off superficially. If a condition does not fit a work type, the team should state why and agree on an alternative evaluation.

## 10. Handling Disagreements and Unanswered Questions

Disagreements are normal during requirement clarification. What matters is whether the team resolves them with facts and accountable decisions rather than guesswork.

### 10.1. Classifying Disagreements

- **Goal disagreement:** the team has not aligned on what problem users need solved.
- **Policy disagreement:** two interpretations of a rule, e.g., ticket hold duration.
- **Feasibility disagreement:** a requirement may conflict with system limits or dependencies.
- **Evidence disagreement:** the team disagrees on what suffices to confirm behavior.
- **Priority disagreement:** competing risks and values within limited time.

### 10.2. Resolution Approach

1. Frame the question as a concrete sentence, avoiding vague words like "fast," "safe," or "right."
2. Present options with examples and observable consequences.
3. Identify who holds decision authority: product owner, system owner, domain specialist, or risk owner.
4. Record the decision, rationale, approver, timestamp, and affected requirements/test cases.
5. If undecided, log the open question, owner, and deadline; mark the story not ready if the question blocks core behavior.

For example, regarding payments at the 10-minute boundary, the team might present two policy options:

- Accept if the provider's confirmed transaction timestamp occurred before or at expiration, even if the webhook arrives afterward.
- Accept only if our server receives and verifies the payment notice before expiration; if the customer was charged yet the notice arrived late, trigger reconciliation/refund.

Both options produce different outcomes. In this lesson's illustrative rule set, BR-04 chooses the second option. The Product Owner and payment lead must confirm the policy and reconciliation workflow; developers and testers evaluate feasibility, timestamp recording, and test cases. Never let each group quietly pick a different option.

## 11. Sustaining Collaboration Throughout the Development Lifecycle

Clarifying requirements does not end once a story enters a sprint. New information can surface during development, integration, testing, or user observation.

### 11.1. Before Development

- Read the story together and confirm goals.
- Clarify terms, rules, examples, and exceptions.
- Define acceptance criteria and verification methods.
- Record open questions, risks, and decision-makers.

### 11.2. During Development

- Developers speak up immediately upon spotting conflicting or infeasible requirements.
- Testers review changes and prepare data, test cases, environments, or scripts.
- UX checks flows and copy across loading, success, failure, and expired states.
- Product Owner/BA confirms whenever a technical choice alters user behavior.

Do not wait until the end of the sprint to report that an acceptance criterion has two interpretations. An early question is usually easier to resolve than a post-integration defect.

### 11.3. During Testing and Pre-Release

- Testers share evidence, not just "pass" or "fail."
- Developers collaborate on defect analysis and reproduction when needed.
- Product Owner assesses impacts on goals and policies.
- Operations checks logs, monitoring, recovery procedures, and support readiness.
- The team identifies residual risks, untested scope, and authorized risk acceptors.

### 11.4. After Release

- Monitor user feedback and operational signals.
- Compare actual behavior against agreed assumptions and criteria.
- Add examples or regression tests when new scenarios emerge.
- Update documentation and rules when policies evolve.

Post-release feedback may reveal that initial requirements did not capture all needs. The team should treat this as input for improvement, not merely the fault of a single role.

## 12. Common Anti-Patterns

| Anti-Pattern | Consequence | How to Improve |
| --- | --- | --- |
| "BA finishes writing, then QA reads it" | Testability questions surface too late. | Testers join refinement and co-create examples. |
| "Developer interprets it alone and builds" | Policies get replaced by technical assumptions. | Confirm rules and decision-makers before changing behavior. |
| "QA owns all quality" | Other roles take less responsibility for requirements and product. | Share responsibility: product defines value, engineering builds right, testing provides evidence, operations ensures observability. |
| Writing only happy paths | Misses expirations, retries, dependency errors, and contention. | Use counter-examples, boundary values, and risk questions. |
| Criterion says "system works well" | Cannot determine PASS/FAIL. | Add measurable conditions and approved thresholds. |
| Open questions without owners | Story stalls or everyone picks their own interpretation. | Record owner, deadline, and decision needed. |
| Changing requirements via scattered chat messages | Version trail lost; tests and docs fall out of sync. | Update the requirement source and link affected artifacts. |
| Large meetings without locking decisions | Lots of talk without reducing ambiguity. | Set goals, decision-makers, notes, and follow-up actions. |

## 13. Practice Exercises

### Exercise 1 — Spotting Hidden Assumptions

Story: "Attendees can hold tickets for 10 minutes." Write at least five questions to ask before developers implement it.

**Self-check hints:** Start timestamp; maximum quantity; expiration handling; whether seats are locked from other buyers; payment at the time boundary; resending requests; closing the browser; seat-release timing.

### Exercise 2 — Three Amigos

For the question "What if payment succeeds yet the browser never receives the response?", write one contribution from each perspective: product, development, and testing.

**Self-check hints:**

- Product: customers who paid must receive their ticket or clear recovery guidance; never ask them to pay twice.
- Development: link the payment transaction to the order/hold and handle callbacks/retries safely.
- Testing: simulate a committed payment with a dropped response, resend the same request ID, and verify only one order/ticket exists.

### Exercise 3 — Example Mapping

Create one story, two rules, two examples per rule, and at least two open questions for a ticket-cancellation feature.

**Self-check hints:** Rules may cover cancellation time windows and refund methods; examples include cancelling on time, past deadline, full or partial refund; open questions include cancellation cutoff determination and refund processing time. Policy owner confirmation is required.

### Exercise 4 — Writing Acceptance Criteria

From BR-05, write a Given–When–Then criterion for resending the same **request_id** after the first response is lost.

**Self-check hints:** Given the initial request was recorded by the server and the response did not reach the browser; When the browser resends the same ID; Then the system returns the initial outcome and creates no extra reservation.

### Exercise 5 — Assigning Decisions

A developer proposes extending ticket hold time by 5 minutes when the guest clicks pay. QA worries seats stay locked too long and reduce buying chances for others. Who should participate and who decides?

**Self-check hints:** The Product Owner decides policy based on goals and impact; developers evaluate feasibility and state/inventory effects; testers analyze scenarios and evidence; UX evaluates messaging; Operations reviews monitoring and handling. Do not treat the extension proposal as an accepted requirement on its own.

## Key Takeaways

Collaborating to clarify requirements means jointly answering four questions: **What does the user need to achieve? Which rules govern behavior? Which examples prove our shared understanding? What evidence suffices to confirm outcomes?**

When product, business analysis, development, testing, and related roles contribute before writing code, the team reduces hidden assumptions and produces verifiable criteria. Record decisions, open questions, owners, and change trails clearly; that way test cases, source code, and product behavior move together toward one shared goal.
