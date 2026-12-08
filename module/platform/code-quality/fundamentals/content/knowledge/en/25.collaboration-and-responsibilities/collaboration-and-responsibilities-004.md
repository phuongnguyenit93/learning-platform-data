# Sharing Vocabulary, Good Examples, and Lessons from Failures

Within a development team, the same phrase can mean different things to different people. Product says “order is paid” as soon as the payment gateway accepts the request; accounting calls it “collected” only after transactions reconcile; developers set status `PAID` immediately upon receiving a callback. One day, revenue reports include transactions that were never finally settled. Bugs do not always begin with a complex algorithm. They can begin with **a single term understood inconsistently**.

Teams can also explain a rule verbally across meetings without leaving clear examples for newcomers to apply. When a failure occurs, people patch the visible line of code without sharing the conditions that allowed the bug to happen. Months later, the same class of failure returns in another module.

Software quality depends on many people sharing and upholding common contracts. In the **Collaboration and Responsibilities** chapter of **CODE_QUALITY_FUNDAMENTALS**, this lesson focuses on sharing **vocabulary, good examples, and lessons from failures**. This supports the module’s goal: understanding the attributes that determine whether source code is **reliable, understandable, and changeable**.

Shared knowledge is not merely documentation to read. It must appear consistently across variable names, APIs, tests, examples, operational procedures, and team communication. When failures occur, teams must turn lessons learned into verifiable changes so others do not repeat the same painful discovery.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why a shared vocabulary reduces misunderstandings across business, code, and operations.
2. Build a concise glossary with definitions, examples, boundaries, and term owners.
3. Bring ubiquitous language into type names, methods, states, APIs, and tests.
4. Write good examples suitable for learning, reviews, and contract verification.
5. Distinguish illustrative examples from examples verified by executable code or tests.
6. Turn bugs and incidents into lessons with systemic causes, concrete actions, and completion evidence.
7. Share knowledge without blaming individuals or exposing sensitive data.
8. Establish feedback loops so glossaries, examples, and runbooks stay aligned with the live system.

## 1. Why Does a Team Need a Shared Vocabulary?

A system spans many layers: product, business operations, APIs, domain models, databases, reports, tests, and runtime operations. If each layer invents different names, readers constantly translate meanings:

| Term in One Place | Term Elsewhere | Risk |
| --- | --- | --- |
| “Order paid” | `paymentStatus = SUCCESS` | Confusing an accepted request with settled funds. |
| “New customer” | `createdAt within 30 days` | Differs from customers who have never placed an order. |
| “Cancel order” | `status = CANCELLED` | Unclear whether refunds, inventory release, or shipping cancellation occur. |
| “Remaining balance” | `balance` | Could mean amount owed, wallet balance, or remaining credit limit. |
| “Order completed” | `status = COMPLETED` | Unclear whether packing, delivery, or financial reconciliation finished. |

The problem is not forcing everyone to utter the exact same string in every context. The problem is ensuring **every concept has a clear definition and explicit boundaries against nearby terms**.

### Which Costs Does Shared Language Reduce?

- **Communication cost:** fewer repeated “what does this mean?” questions across pull requests.
- **Code-reading cost:** type and method names express concepts business stakeholders recognize.
- **Integration cost:** services, APIs, and events avoid reusing the same word for distinct states.
- **Testing cost:** tests are named after business rules and pinpoint the exact behavior protected.
- **Onboarding cost:** newcomers have a reliable place to look up terms, examples, and prior decisions.
- **Incident cost:** the team describes failures using states and conditions everyone interprets identically.

Shared vocabulary alone does not guarantee correctness. It creates the foundation where specs, code, and tests refer to the same reality.

## 2. Building a Small, Usable Glossary

A **Glossary** is a team-agreed catalog of terms. It does not need to start as a massive document. A short table covering terms that frequently cause confusion delivers immediate value.

### What Should Each Entry Contain?

| Element | Question to Answer |
| --- | --- |
| **Canonical name** | Which term will the team use in discussions and docs? |
| **Definition** | What does this concept mean precisely? |
| **Boundaries** | How does it differ from closely related terms? |
| **Valid example** | Which concrete scenario illustrates the concept? |
| **Counter-example** | Which confusing case does *not* belong to this concept? |
| **Code/API representation** | Which type, field, enum, or event corresponds to it? |
| **Source/owner** | Who confirms the meaning and which doc is authoritative? |
| **Status/version** | Since when is it valid, and does it replace an older term? |

### Example Glossary for a Payment Flow

| Canonical Term | Definition | Not Synonymous With |
| --- | --- | --- |
| **Payment request accepted** | Provider accepted the payment processing request. | Funds have been collected. |
| **Payment authorized** | Provider confirmed funds can be held or permitted under contract. | Transaction has been captured. |
| **Payment captured** | Funds have been captured under provider workflow. | Funds reconciled in bank account. |
| **Settlement reconciled** | Transaction record matched against settlement data per accounting workflow. | Simply receiving a success callback. |
| **Refund requested** | System sent or recorded a refund request. | Refund has completed. |
| **Refund completed** | Refund outcome confirmed per provider contract and internal workflow. | Simply initiating a refund request. |

This is an **illustrative vocabulary**. Real state names and definitions must match your provider, product contract, and accounting process. If a provider uses `settled` with a different meaning, record that explicitly instead of imposing a generic definition.

### Glossaries Need Boundaries, Not Just Synonyms

A definition like “payment captured = payment succeeded” is too vague. Readers need to know:

- Which event confirms the state?
- Can it be reversed?
- Which states precede and follow it?
- Who is the authoritative source of truth?
- How are duplicate or late callbacks handled?

A term with clear boundaries helps API authors pick accurate names, reviewers catch semantic mistakes, and operators read logs correctly.

### Avoid Forcing One Model Across Modules When Concepts Truly Differ

In a large system, the word “customer” may mean:

- A shopper in the sales context.
- A contract holder in the billing context.
- A login account in the identity context.

These concepts are related, yet they are not necessarily the same entity or lifecycle. When a term carries distinct meanings across bounded contexts, the glossary should specify **usage scope** rather than forcing a single global model.

## 3. Bringing Shared Language Into Code

A glossary only helps if it shapes how the team names things and designs APIs. If docs speak of `RefundRequested` while code only has `DONE`, `FAILED`, and `PENDING` without stating what is pending, ambiguity persists.

### Use Names That Express Concepts

Too generic:

```java
boolean processPayment(Order order);
```

This name hides whether the method creates a request, authorizes, captures, or reconciles. Returning `boolean` also collapses distinct outcomes.

Clearer under a concrete contract:

```java
PaymentAuthorization authorizePayment(PaymentRequest request);
```

Or if the method truly captures funds:

```java
CaptureResult captureAuthorizedPayment(AuthorizationId authorizationId);
```

Do not copy example names mechanically. **The verb in a method name must reflect its actual side effect and completion point.** A method that only dispatches a request must never be named as if the final outcome were already confirmed.

### Java 17: Representing States with Meaningful Types

Illustrative model of payment stages:

```java
public enum PaymentStatus {
    REQUESTED,
    AUTHORIZED,
    CAPTURED,
    SETTLEMENT_RECONCILED,
    DECLINED,
    CANCELLED
}
```

This enum is a **simplified model**. Real systems may need extra states, intermediate states, refund states, or a separation between internal and provider states. Avoid stuffing every workflow into one enum when lifecycles and owners differ.

Dedicated ID types prevent swapping raw strings by mistake:

```java
public record PaymentId(String value) {
    public PaymentId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Payment ID is required");
        }
    }
}

public record AuthorizationId(String value) {
    public AuthorizationId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Authorization ID is required");
        }
    }
}
```

`PaymentId` and `AuthorizationId` cannot be swapped just because both wrap a `String`. Types enforce terminology right at the compiler boundary.

### Keep Code Names Aligned with the Glossary

If the glossary distinguishes `RefundRequested` from `RefundCompleted`, code must not map both to `REFUNDED`. When compatibility requires keeping an old API name, use an explicit adapter or mapping and document why. Never silently redefine an existing field.

## 4. Good Examples Are Part of Shared Knowledge

A good example shows others **how to apply a rule in a concrete case**. It should be small enough to digest while including context and expected results.

### What Should an Example Include?

1. **Goal:** which rule does this example illustrate?
2. **Preconditions:** what are the initial data, state, and assumptions?
3. **Action:** which API or operation is invoked?
4. **Expected outcome:** which state, value, or side effect must occur?
5. **Counter-example:** which case must *not* behave like the example?
6. **Source:** which contract, test, or decision backs it?
7. **Scope/version:** which versions does it still apply to?

Saying “call this endpoint to refund” is insufficient. A good example clarifies whether it **requests a refund** or **confirms refund completion**.

### Clear vs. Misleading Examples

**Ambiguous:**

```java
paymentService.process(order);
assertTrue(order.isPaid());
```

It is unclear whether `process` authorized, captured, or only sent a request, or where `isPaid` is updated.

**Clearer contract:**

```java
PaymentAuthorization authorization =
        paymentService.authorize(new PaymentRequest(order.id()));

assertEquals(PaymentStatus.AUTHORIZED, authorization.status());
```

This example makes the action and asserted state explicit. Docs should still specify whether authorization places a hold, when it expires, and what the next capture step is.

### Examples Should Also State What Must Not Happen

Good examples typically include negative cases:

- When authorization is declined, the order is not marked captured.
- When a duplicate callback arrives, the same payment is not recorded twice.
- When a refund is only requested, reports do not deduct it as a completed refund.
- When the provider times out, the system does not guess success or failure before verifying state.

What “must not happen” often guards subtler semantic boundaries than a single happy-path snippet.

## 5. Turning Examples Into Runnable Tests

Examples in docs speed up learning, yet if they drift from implementation they mislead readers. For critical rules, turn examples into **runnable tests or automated contract examples**.

### Illustrative Java Model

```java
public enum RefundStatus {
    REQUESTED,
    COMPLETED,
    FAILED
}

public record RefundResult(
        String refundId,
        RefundStatus status) {}

interface RefundGateway {
    RefundResult requestRefund(String paymentReference, long amountMinor);
}

final class RefundService {
    private final RefundGateway gateway;

    RefundService(RefundGateway gateway) {
        this.gateway = gateway;
    }

    RefundResult requestRefund(String paymentReference, long amountMinor) {
        if (paymentReference == null || paymentReference.isBlank()) {
            throw new IllegalArgumentException(
                    "Payment reference is required");
        }
        if (amountMinor <= 0) {
            throw new IllegalArgumentException(
                    "Refund amount must be positive");
        }
        return gateway.requestRefund(paymentReference, amountMinor);
    }
}
```

In this model, `requestRefund` returns the status confirmed by the gateway. If the gateway returns `REQUESTED`, the service must not promote it to `COMPLETED` merely because no exception was thrown.

### JUnit 5: Protecting the Difference Between Requested and Completed

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class RefundServiceTest {
    @Test
    void keepsRequestedStatusWhenGatewayHasNotCompletedRefund() {
        RefundGateway gateway = (paymentReference, amountMinor) ->
                new RefundResult("RF-42", RefundStatus.REQUESTED);
        RefundService service = new RefundService(gateway);

        RefundResult result = service.requestRefund("PAY-42", 5_000L);

        assertEquals("RF-42", result.refundId());
        assertEquals(RefundStatus.REQUESTED, result.status());
    }

    @Test
    void preservesCompletedStatusWhenGatewayConfirmsCompletion() {
        RefundGateway gateway = (paymentReference, amountMinor) ->
                new RefundResult("RF-43", RefundStatus.COMPLETED);
        RefundService service = new RefundService(gateway);

        RefundResult result = service.requestRefund("PAY-43", 5_000L);

        assertEquals(RefundStatus.COMPLETED, result.status());
    }

    @Test
    void rejectsInvalidAmountBeforeCallingGateway() {
        java.util.concurrent.atomic.AtomicInteger calls =
                new java.util.concurrent.atomic.AtomicInteger();
        RefundGateway gateway = (paymentReference, amountMinor) -> {
            calls.incrementAndGet();
            return new RefundResult("RF-44", RefundStatus.REQUESTED);
        };
        RefundService service = new RefundService(gateway);

        assertThrows(IllegalArgumentException.class,
                () -> service.requestRefund("PAY-44", 0L));
        assertEquals(0, calls.get());
    }
}
```

These tests are **illustrative examples of an assumed contract**; they do not prove a live gateway conforms to a provider’s API. The adapter needs separate contract/integration tests for status mapping, timeouts, retries, and callbacks. When doc examples come from tests, name the test class or command so readers can verify them.

### Runnable Examples Should Avoid Uncontrolled Environment Dependencies

- Do not rely on wall-clock current time if results depend on dates; inject `Clock` or use fixed timestamps.
- Do not include production data or secrets in examples.
- Do not call live billable APIs in documentation snippets.
- Do not rely on test execution order or leftover database rows.
- Do not omit required imports, setup, or assumptions if readers are expected to copy, paste, and run it.

If a snippet is pseudocode, label it clearly. A block that looks like complete Java yet lacks dependencies or invokes nonexistent APIs wastes reader time and erodes trust in the docs.

## 6. Sharing Lessons from Failures Without Personal Blame

When an incident happens, the natural instinct may be to find whoever wrote the buggy line. Yet concluding “that person forgot to check” misses the systemic conditions that made the failure easy to trigger:

- Ambiguous status names.
- Contracts silent on duplicate callbacks.
- Tests checking only that a request was sent, not the final state.
- Runbooks omitting transaction reconciliation steps.
- Alerts failing to distinguish refund requested from refund completed.
- Reviews lacking an owner to verify semantics.

**Blameless learning** focuses on systemic conditions, information available when decisions were made, and guardrails that can be strengthened. That does not mean ignoring accountability. Corrective actions still need owners, deadlines, and verification; it simply avoids turning incidents into character judgments.

### Questions to Ask After a Failure

1. What did users or the system observe?
2. What was the actual impact: data, money, access control, downtime?
3. Which events occurred and in what order?
4. Which conditions triggered the failure?
5. Why did existing tests, reviews, alerts, or processes fail to catch it earlier?
6. What information and tools did responders/authors have at the time?
7. What contributing factors existed: terminology, APIs, data, dependencies, config, load, communication?
8. What change makes recurrence less likely or detection easier?
9. How will we verify actions are complete and effective?

Not every incident warrants a lengthy report. Analysis depth should match the impact and learning potential.

## 7. Example Lesson: Confusing “Refund Requested” with “Refund Completed”

Suppose a legacy service did:

```java
RefundResult result = gateway.requestRefund(paymentRef, amountMinor);
if (result != null) {
    order.markRefunded();
}
```

The provider may return `REQUESTED` while the refund is still pending. Yet the code treats any non-null response as complete. Internal reports deduct revenue immediately; operators see `REFUNDED` and assume funds were returned.

### Incident Analysis

| Perspective | Finding |
| --- | --- |
| **Behavior** | Order transitioned to refunded immediately upon receiving any response. |
| **Provider contract** | Responses carry requested, completed, or failed statuses. |
| **Vocabulary** | `requestRefund` was treated as a completed operation. |
| **Testing** | Tests checked only that the gateway was called and returned non-null. |
| **Observability** | Dashboard displayed only a single `REFUNDED` status. |
| **Operations** | Runbook did not distinguish pending requests from settled refunds. |

This is not merely a wrong `if` condition. It is a combined gap across language, contracts, tests, reporting, and operational procedures.

### Actions to Prevent Recurrence

- Define `RefundRequested`, `RefundCompleted`, and `RefundFailed` separately in the glossary.
- Enforce explicit mapping from provider statuses to domain statuses.
- Mark an order refunded only upon contractual completion evidence.
- Add tests for every status, duplicate callbacks, and late callbacks.
- Update APIs/reports to represent pending states.
- Update the refund reconciliation runbook.
- Add metrics for refunds pending past threshold with matching alerts.

### Fixing Code Around Agreed Language

```java
final class RefundWorkflow {
    void applyGatewayResult(Order order, RefundResult result) {
        switch (result.status()) {
            case REQUESTED -> order.markRefundPending();
            case COMPLETED -> order.markRefunded();
            case FAILED -> order.markRefundFailed();
        }
    }
}
```

This illustrative snippet assumes `Order` exposes corresponding transition methods and enforces valid state changes per contract. It omits callback signature verification, idempotency, and concurrency, which must be designed and tested separately.

The key point is that status names in code now align with the glossary, tests, and dashboards. Readers no longer guess whether `markRefunded()` means “request sent” or “confirmation received.”

## 8. Turning Failures Into Verifiable Learning Actions

A lesson from failure only has lasting value when it produces **concrete changes in the system or workflow**. “Be more careful next time” is not a verifiable action.

### Lesson Record Template

| Field | Required Content |
| --- | --- |
| **Event** | What happened, when, and scope of impact. |
| **Impact** | Which users, data, services, or goals were affected. |
| **Trigger conditions** | Inputs, states, load, versions, or event sequence. |
| **Proximate cause** | Direct mechanism that produced the failure. |
| **Contributing factors** | Ambiguous contracts, missing tests, weak observability, unclear ownership. |
| **What helped detect/recover** | Alerts, logs, rollback, reconciliation, responders. |
| **Actions** | Changes to code, tests, glossary, APIs, dashboards, or runbooks. |
| **Owner and deadline** | Accountable person and target date. |
| **Completion criteria** | Which test, metric, or drill proves the change works. |

### Converting Findings Into Layered Safeguards

Example for the refund bug:

| Finding | Action | Completion Evidence |
| --- | --- | --- |
| Two states were conflated. | Update glossary and domain enum. | API, code, and test names share definitions. |
| Tests did not cover `requested`. | Add JUnit tests for requested/completed/failed. | Test fails if requested is marked completed. |
| Dashboard merged states. | Add separate pending state. | Dashboard distinguishes pending from completed. |
| Runbook omitted reconciliation. | Write and drill pending-refund procedure. | Drill succeeds in a safe environment. |
| Callbacks can arrive twice. | Add idempotency control. | Test confirms duplicate callbacks cause no second side effect. |

You do not need a separate ticket for every row if actions group logically. Yet every outcome needs **an owner and verification criteria**, not just notes in meeting minutes.

## 9. Types of Knowledge Worth Sharing

No single document format fits every kind of knowledge. Place information where the people who need it will look.

| Knowledge Type | What Should It Contain? | Example |
| --- | --- | --- |
| **Glossary** | Definitions, boundaries, canonical names, owners. | Requested differs from completed. |
| **API/Domain contract** | Inputs, outputs, states, errors, compatibility. | Refund request may return pending. |
| **Executable example** | Runnable code/test snippets, versions, assumptions. | JUnit test for duplicate callbacks. |
| **ADR** | Context, options, trade-offs, consequences. | Why refund state is confirmed via webhook. |
| **Runbook** | Investigation, mitigation, and recovery steps. | Reconciling overdue pending refunds. |
| **Post-incident review** | Timeline, impact, conditions, learning actions. | Incident collapsing pending into completed. |
| **Onboarding guide** | How to run, test, debug, and find owners. | Getting started with the payment module. |
| **FAQ / troubleshooting** | Recurring questions and verification steps. | Why payment request accepted is not captured. |

### Choose Authoritative Sources

If the same definition is copied into a wiki, README, API spec, and onboarding slides, the copies will quickly diverge. Pick **one authoritative source** per type of information and link to it elsewhere:

- API schema is the source for wire contract structure.
- Glossary is the source for business term definitions.
- ADRs are the source for architectural decision rationale.
- Tests are executable evidence for verified behavior.
- Runbooks are the current operational instructions.

Do not treat tests as a complete substitute for documentation: tests show outcomes, not business rationale. Likewise, documentation does not replace tests: prose alone never proves code behaves correctly.

## 10. Sharing Good Examples During Daily Work

Good examples should be captured close to where knowledge is uncovered, not deferred until the team finds time for a grand handbook.

### In Pull Requests

- Use test names that state business rules.
- Include small input/output examples for easily misunderstood cases.
- Link to the glossary or contract when changing states or APIs.
- Mark clearly which examples are illustrative vs. verified behavior.
- If a pattern will be reused, extract an owned helper or template.

### In Reviews and Design

- When terminology is disputed, update definitions before spreading new names.
- When choosing between two designs, record trade-offs and review triggers.
- Ask for examples of valid inputs, invalid inputs, and boundary cases.
- Avoid turning one module’s example into a universal rule when contexts differ.

### In Onboarding

An onboarding example should cover:

1. How to build and test one module.
2. One small business flow from API to domain and adapter.
3. A glossary of key terms.
4. Representative tests and how to run them.
5. How to locate owners, runbooks, and related ADRs.
6. One common failure and how to investigate safely.

Newcomers need to learn **how to reason and verify**, not just copy snippets.

## 11. Managing Changes to Vocabulary and Examples

Shared vocabulary is not static. Products evolve, providers change APIs, accounting processes change, or one old concept splits into two new ones.

When changing a definition:

1. Record the old name, new name, and reason for change.
2. Identify every API, field, event, database table, and report using the old name.
3. Distinguish renaming with identical semantics from semantic changes.
4. Introduce adapters or versioned contracts if needed.
5. Update affected glossaries, code examples, tests, and runbooks.
6. Record effective dates and support windows for legacy terms/APIs.

### Example: Splitting “Paid” Into Specific States

If `PAID` previously covered both authorized and captured payments, do not merely rename the enum. You must:

- Check whether historical data can distinguish the two states.
- Identify how legacy reports interpret `PAID`.
- Define mappings from provider statuses.
- Plan a migration if persisted state lacks enough detail.
- Avoid guessing historical states without evidence.

**Changing vocabulary can be a data and contract change**, not just a text edit in code.

### Documentation Examples Need Versions and Assumptions

A good guide states:

```text
Applies to: Payment API v2
Domain model: payment-status model v3
Provider adapter: version verified in current release
Assumptions: webhook signature verified before invoking workflow
Out of scope: settlement/reconciliation flow
```

Version and scope notes keep readers from applying an example valid in one context to an incompatible context.

## 12. Responsibility for Maintaining Shared Knowledge

Knowledge maintenance is not solely the job of a technical writer or one senior engineer. Any change can alter part of the team’s shared understanding.

| Role | Contribution |
| --- | --- |
| **Product/domain owner** | Confirms business definitions and exception cases. |
| **Developer** | Uses consistent vocabulary across code, tests, and API adapters. |
| **Reviewer** | Catches ambiguous names, wrong examples, and unclear contracts. |
| **QA/test engineer** | Turns rules into scenarios, counter-examples, and executable tests. |
| **Operations/SRE** | Updates states, metrics, runbooks, and operational lessons. |
| **Module owner** | Maintains glossaries, ADRs, and examples within module scope. |
| **Technical writer/enablement** | Supports structure, discoverability, and documentation consistency. |

One person may hold multiple roles, yet **every critical knowledge source needs a clear owner**. Otherwise everyone assumes someone else will update it.

### Building a Lightweight Feedback Loop

After each change or incident, ask:

- Was any term interpreted differently?
- Did any example go stale or lack a counter-example?
- Should a test be added to preserve the lesson?
- Were any runbooks or ADRs affected?
- Who owns the update and when will it be finished?

You do not need a large meeting for every change. A PR checklist item or a step in incident reviews is enough to start.

## 13. Measuring Whether Knowledge Sharing Works

Shared understanding cannot be captured completely by one number, yet several signals help spot gaps:

| Signal | What It May Indicate | Caveat |
| --- | --- | --- |
| Review comments repeatedly asking for definitions. | Unclear terms or contracts. | Not every question implies bad docs. |
| Same bug class appearing across modules. | Lesson not shared or guardrails missing. | Check whether root causes match or only symptoms. |
| Onboarding takes long to grasp the domain. | Glossaries, examples, or owners are hard to find. | May also reflect genuine product complexity. |
| Runbooks unused or inaccurate. | Operational docs are stale. | Test via drills rather than counting page views. |
| Doc examples fail to run. | Knowledge drifted from implementation or omits assumptions. | Pseudocode examples remain valid if clearly labeled. |
| Repeat incidents decline. | Learning actions may be effective. | Control for traffic, change volume, and detection. |
| Regression tests exist for past bugs. | Lessons turned into automated guards. | Test count alone does not measure assertion strength. |

### Prioritize Quality Over Page Count

A 20-term glossary with clear definitions, owners, and consistent usage in code is far more valuable than 200 unmaintained wiki pages. One small test for pending refunds prevents recurrence better than a long postmortem saying “be careful.”

Evaluate **discoverability, accuracy, usage, and verifiability** of knowledge—not page counts or view counts.

## 14. Protecting Sensitive Information When Sharing Failures and Examples

Sharing lessons does not mean exposing raw incident data publicly.

Never include in examples or shared docs:

- API tokens, passwords, private keys, session cookies.
- Customer identifiers or unnecessary personal data.
- Real payment card data, account numbers, or sensitive records.
- Full raw logs containing headers, payloads, or secrets.
- Unpatched exploit details if disclosure increases risk.

Instead:

- Use synthetic data with representative shape.
- Mask or scrub sensitive fields.
- Store full evidence in access-controlled systems and link by reference.
- Share technical lessons at an appropriate level per vulnerability disclosure policy.
- Document reproduction constraints so readers never mistake examples for production data.

Lessons can be shared broadly without exposing full payloads or affected users’ identities.

## 15. Workflow for Turning a Bug Into Shared Knowledge

```mermaid
flowchart TD
    A["Detect bug / incident"] --> B["Record behavior and impact"]
    B --> C["Identify related contracts and vocabulary"]
    C --> D["Find trigger conditions and contributing factors"]
    D --> E["Fix cause and add tests"]
    E --> F["Update glossary / examples / runbook / ADR"]
    F --> G["Assign owner and completion criteria"]
    G --> H["Review effectiveness after change"]
    H --> I["Share with modules/teams facing similar risks"]
```

### Step 1 — Record Facts Before Jumping to Conclusions

Collect timeline, inputs, states, versions, and impact. Separate verified facts from hypotheses.

### Step 2 — Clarify Terms and Contracts

Check whether terms in tickets, APIs, logs, code, and conversations share the same meaning. If a state is ambiguous, confirm its definition with the owner.

### Step 3 — Identify Causes and Contributing Conditions

Examine code, tests, dependencies, configuration, observability, docs, and processes. Avoid stopping at “which line threw the error” when systemic conditions made the failure easy.

### Step 4 — Add Verifiable Safeguards

Fix code and add regression tests, contract tests, alerts, or validation as appropriate. Not every lesson requires a code change; sometimes updating a schema, runbook, or ownership boundary solves the real cause.

### Step 5 — Update Knowledge Sources

Update related glossaries, examples, ADRs, and runbooks. Maintain single authoritative sources instead of duplicating definitions without links.

### Step 6 — Verify Actions Work

Run tests, drill runbooks, or inspect post-deployment metrics. Close an action only upon evidence, not merely because a doc was written or a ticket moved to Done.

### Step 7 — Share at the Right Scope

If the lesson affects multiple modules, notify their owners and explain how it applies. Avoid sending generic “please be more careful” messages.

## 16. Common Mistakes

**Building a huge glossary up front.** Giant lists are hard to maintain and hold terms nobody looks up. Start with terms causing recurring bugs or confusion.

**Defining terms with synonyms alone.** “Captured means payment succeeded” fails to explain conditions, confirmation sources, or boundaries with settlement.

**Forcing every bounded context into one model.** Related concepts can have distinct owners and lifecycles; document scope explicitly.

**Examples lacking preconditions or expected results.** Readers copy snippets without knowing valid outcomes or boundaries.

**Unrunnable snippets presented as complete code.** Missing dependencies, imports, or fake APIs waste reader time; label pseudocode clearly.

**Tests covering only the happy path.** Lessons around duplicate callbacks, timeouts, or pending states stay unprotected.

**Blaming an individual and ending the review.** Systemic causes, missing tests, vague terms, and unclear workflows remain intact.

**Writing postmortems with no actions.** Lessons without owners, deadlines, and verification criteria rarely change anything.

**Copying docs across multiple locations.** Copies drift until nobody knows which source is authoritative.

**Letting one person hold all knowledge.** That person becomes a bottleneck; share ownership and make knowledge easy to find.

**Sharing raw logs without scrubbing.** Can leak secrets or personal data; use synthetic data in examples.

**Measuring knowledge by page count.** Lots of documentation does not mean people understand or can apply it.

## 17. Team Checklist

When adding a term, example, or lesson:

1. **Definition:** does the term have one clear meaning in its context?
2. **Boundaries:** is it distinguished from similar terms and adjacent states?
3. **Code naming:** do fields, methods, enums, and events reflect the same meaning?
4. **Examples:** are preconditions, actions, and expected outcomes clear?
5. **Counter-examples:** are confusing non-matching cases documented?
6. **Verification:** do critical examples have tests or contract checks?
7. **Authoritative source:** is the glossary, API spec, ADR, or runbook clearly designated?
8. **Version/scope:** which versions and bounded contexts does the example cover?
9. **Lesson analysis:** does it examine systemic conditions rather than blaming individuals?
10. **Actions:** does every improvement have an owner, deadline, and completion criteria?
11. **Security:** have data, logs, and examples been sanitized?
12. **Maintenance:** who will review it when code, APIs, or workflows change?

## 18. Self-Check Questions

**Question 1.** Why should `payment requested` and `payment completed` be defined separately?

*Hint:* One state describes an accepted request; the other describes a final contractual outcome. Conflating them corrupts reports, order states, or accounting.

**Question 2.** A glossary defines “refund succeeded” without stating who confirms it or whether pending states count. What is missing?

*Hint:* Authoritative confirmation source, boundaries against adjacent states, transition conditions, and examples/counter-examples.

**Question 3.** Why should code examples in documentation include expected results and version/scope?

*Hint:* Readers learn what outcome must hold, where it applies, and avoid copying an example valid in one version/context into an incompatible one.

**Question 4.** After an incident, a team records only “developer forgot to check status.” Why is that insufficient?

*Hint:* It misses contributing factors like vague glossary terms, missing contracts, tests omitting pending states, dashboards merging states, and reviews lacking evidence.

**Question 5.** When should each bounded context define its own term rather than sharing one domain type?

*Hint:* When the same word carries different meanings, ownership, lifecycles, or invariants across contexts. Document explicit mappings at integration boundaries.

**Question 6.** A lesson lists three action items with no owners. What is likely to happen?

*Hint:* Everyone assumes someone else will handle them, actions stall, and failures recur. Each needs an owner, deadline, and verification criteria.

**Question 7.** Why are JUnit tests for `RefundService` not enough to prove the real provider returns the right statuses?

*Hint:* Unit tests use a fake gateway. You still need contract/integration tests for response mapping, timeouts, callbacks, and real provider behavior.

**Question 8.** How can teams share lessons from incident logs without leaking user data?

*Hint:* Use synthetic or masked data, strip tokens/secrets, keep full evidence in access-controlled storage, and share only necessary technical details.

## Key Takeaways

- **Shared vocabulary is part of the software contract.** Clear definitions and boundaries align product, code, tests, and operations around the same concept.
- **Glossaries need owners, examples, and scope**, not just lists of synonyms; distinct bounded contexts may need separate definitions.
- **Good examples include preconditions, actions, expected results, and counter-examples.** For critical rules, turn examples into runnable tests or contract checks.
- **Lessons from failures must uncover systemic conditions**, never stop at blaming an individual.
- **Every learning action needs an owner and completion evidence.** Update code, tests, glossaries, ADRs, dashboards, or runbooks according to real causes.
- **Designate authoritative sources and keep knowledge current.** Avoid drifting copies, stale examples, or logs containing sensitive data.

**Question to ask after every misunderstanding or failure:** “Which term, example, test, or process was missing or ambiguous enough for two people to interpret it differently, and what change will help the next person recognize the exact contract from the start?”
