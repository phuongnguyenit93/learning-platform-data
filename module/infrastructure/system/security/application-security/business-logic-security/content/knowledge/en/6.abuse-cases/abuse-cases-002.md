# Feature abuse narrative

## 1. From a useful feature to a rule-violating outcome

In the **Abuse Cases** chapter of the **Business Logic Security** module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`), a **feature abuse narrative** is a narrative describing how a subject uses a feature's capabilities to produce an outcome that violates business rules.

An order-editing feature is necessary. However, if editing content after approval still preserves the validity of the old decision, that feature can become an approval-bypass path.

A payment-retry feature helps recover from network failures. However, if every retry creates a new effect for the same obligation, it can lead to duplicate charging.

What needs to be described is the causal chain:

```text
Legitimate capability
    → sequence of operations or interleaved schedule
    → exploited assumption
    → policy-violating outcome
    → affected asset or guarantee
```

A good narrative helps product owners, developers, and testers align on **what must not be allowed to happen** before debating how to implement a control.

This lesson focuses on how to write and use narratives. The examples are hypothetical models for analysis and test design, not conclusions that existing source code in the module contains the described flaws.

## 2. Which questions must a narrative answer?

| Component | Question to clarify |
| --- | --- |
| Feature | Which product capability is the user leveraging? |
| Actor | Who is operating, with what account, role, and scope? |
| Abuse goal | Which rule-violating outcome do they want to achieve? |
| Asset | What money, quota, state, privilege, or trust is affected? |
| Starting conditions | Which data and decisions already exist? |
| Action sequence | Which concrete steps bring the system to the outcome? |
| Trust boundary | Which data or decision crosses from one source to another? |
| Broken assumption | What is the system trusting that no longer holds true? |
| Invariant | Which proposition is violated if the sequence succeeds? |
| Evidence | What observation will prove or refute the hypothesis? |
| Expected response | Which step must the system accept or reject, and how must state be preserved? |

Not every narrative needs to describe the entire system. It needs enough detail for others to reproduce the same conditions, understand the mechanism, and know what a correct outcome looks like.

### 2.1. Distinguish narratives from related documents

| Description type | Example | What is missing if used alone |
| --- | --- | --- |
| Use case | Creator edits quantity in an order | Does not state which sequence leads to violation |
| Risk label | Possible approval bypass | Does not indicate actor, state, and path |
| Abuse narrative | Creator edits an approved order and confirms using the old decision | Needs more detail to reproduce and verify |
| Test case | Given, When, Then with explicit data and assertions | May lack explanation of why the outcome is harmful |
| Verified finding | Reproducible observation with evidence and affected scope | Requires actual verification data |

A narrative may start as a hypothesis. Only promote it to a verified finding when corresponding evidence exists.

### 2.2. Motivation helps understand the goal, but does not replace the mechanism

"The user wants to save money" does not tell us what they do.

A more valuable statement is:

> A creator permitted to edit their own order wants to confirm high-value content using an approval granted for smaller content. After approval, they increase the quantity and call confirm. If the server only checks `APPROVED` status, the old decision is applied to the new content.

The goal, operations, and conditions enabling the abuse to succeed are all present.

Not every failure case requires malicious intent. Automatic retries or mistaken operations can produce the same execution schedule. Business guarantees must withstand those sources as well.

## 3. Start from rules and valid paths

### 3.1. Do not write the story before knowing what is prohibited

Before drafting a narrative, identify:

```text
Assets to protect
Actors and actual permissions
Valid states
Allowed commands
Mandatory decisions or evidence
Relationships between objects
```

If policy allows post-approval edits without re-approval for certain fields, the narrative must specify whether the changed field falls within the scope requiring approval.

For example, editing internal notes may not alter financial decisions. Editing quantities or recipients may have direct impact. One cannot conclude that every post-approval change is a violation.

### 3.2. Write down a sufficiently concrete invariant

Vague description:

```text
The approval workflow must be secure.
```

Verifiable description:

```text
For every confirmed order:
    a valid approval exists;
    the approval belongs to the exact order;
    approvedRevision = contentRevision being confirmed;
    the approver satisfies the corresponding permission and separation-of-duties rules.
```

A narrative can focus on one part of an invariant. This lesson's primary example focuses on **correct content version**, without simultaneously assuming a wrong-tenant flaw or self-approval flaw.

### 3.3. Sketch the normal flow first

```text
Create order
→ edit content
→ submit for approval
→ authorized user approves exact content
→ confirm
→ create obligation or downstream effect
```

Then examine which features can be invoked between steps, re-invoked, called directly, or executed concurrently. Those capabilities provide starting points for abuse stories.

## 4. Example model: editing the quantity of an approved order

### 4.1. Policy of the example

Suppose a procurement system has the rules:

1. A creator may create and edit their own orders within an authorized tenant.
2. A creator must not self-approve.
3. A creator may request order confirmation when conditions are met.
4. Approval applies to the exact content version that carries business significance.
5. Changing quantity increments `contentRevision`, recalculates the total, and invalidates prior approval.
6. If an `APPROVED` order is edited, the order transitions back to `PENDING_APPROVAL`.
7. Confirming an order produces only one business confirmation outcome in this model.

Thus, post-approval editing remains useful and permitted. The guarantee lies in how approval validity is updated and checked prior to confirmation.

### 4.2. Actors, assets, and data

```text
Tenant: T1

Creator:
    requester-A
    permissions to create, edit, and request confirmation of own orders
    no approval permission

Approver:
    approver-B
    permission to approve orders within scope T1

Order:
    orderId = O100
    productId = P10
    server-accepted price = 200,000 VND per unit
```

The order is approved at quantity 1, total 200,000 VND, at `contentRevision = 3`.

The abuse goal is to confirm quantity 10, total 2,000,000 VND, without approval for the new version.

The direct assets are the integrity of the approval decision and the procurement obligation. If a later step still requires payment or external processing, separate evidence is needed to conclude money was actually spent.

### 4.3. Implementation assumptions to verify

The flaw hypothesis is:

```text
The edit command updates content and total without fully invalidating approval.
The confirm command checks only status = APPROVED.
```

These are the conditions that would allow the narrative to succeed. If the system increments the revision, cancels the old decision, and properly guards the confirm command, the narrative is blocked.

Conditional phrasing keeps analysis from turning an imagined possibility into an accusation against a real system.

## 5. Writing a complete narrative

### 5.1. Sample narrative

**ID:** `ABUSE-EDIT-APPROVAL-01`

**Name:** Confirming new content using approval granted for an earlier version.

**Analysis status:** Hypothesis to verify.

**Related features:** Quantity edit, order approval, and order confirmation.

**Narrative text:**

> Creator requester-A is permitted to edit and confirm their own orders in tenant T1. They create order O100 with one item, totaling 200,000 VND, and obtain valid approval from approver-B for revision 3. Afterward, they use the order-editing feature to increase the quantity to 10, creating new content worth 2,000,000 VND. If the edit operation leaves the order in `APPROVED` status and the confirm command does not compare the approved revision against the current revision, requester-A can confirm the new content using the old decision. The outcome violates the requirement that all confirmed content must have approval for the exact version.

**Conditions for abuse success:**

```text
A committed confirmation result exists for the 2,000,000 VND content
while approval evidence applies only to revision 3,
the 200,000 VND content.
```

**Expected protective outcome:**

```text
After editing content:
    revision increments;
    total is recalculated by the server;
    prior approval is no longer valid;
    order returns to a state requiring approval.

Confirming new content:
    is blocked until a suitable decision exists.
```

### 5.2. Why is this narrative useful?

It does not require assuming the creator has admin privileges or database write access. The actor only uses features legitimately granted to them.

Nor does it require negative quantities, malformed JSON, or a parser bug. The new data can be completely valid in value domain, yet the link between content and decision has been broken.

What needs fixing is scoped accurately: protecting approval validity across both the edit path and the confirm path.

## 6. Turning prose into a verifiable sequence

### 6.1. Step-by-step analysis

| Step | Actor and action | What the system must preserve | Hypothesis leading to violation | Evidence to collect |
| --- | --- | --- | --- | --- |
| 1 | A creates and submits a one-item order | Content and total managed by the server | No bug assumption needed yet | Order, tenant, quantity, total, revision |
| 2 | B approves revision 3 | Decision bound to exact content | No bug assumption needed yet | Approver, scope, `approvedRevision` |
| 3 | A edits quantity to 10 | Increment revision and invalidate old approval | Content changes but approval validity does not update properly | Status, revision, and evidence after edit |
| 4 | A calls confirm | Check conditions against current data | Only inspects `APPROVED` label or uses stale check result | Command and data used for decision |
| 5 | System commits result | Confirmed content has exact-version approval | Commits new content with old decision | Post-commit status and confirmation record |
| 6 | System emits downstream effect | Effect based on valid decision | Wrong obligation or message created | Outbox and effect records within test scope |

The table separates **what must hold** from **what is suspected**. It also prevents equating a successful request response with a proven violation.

### 6.2. An illustrative schedule for the hypothesized bug branch

```mermaid
sequenceDiagram
    actor A as Creator A
    actor B as Approver B
    participant S as Order Service
    participant D as Business Data

    B->>S: Approve O100, revision 3
    S->>D: Save approvedRevision 3
    A->>S: Edit quantity to 10
    S->>D: Save revision 4 but keep APPROVED
    Note over S,D: This is the hypothesized buggy implementation branch
    A->>S: Request confirm O100
    S->>D: Check only status APPROVED
    S->>D: Commit CONFIRMED revision 4
    Note over S,D: Approval of revision 3 does not prove revision 4 is approved
```

If quantity changes without incrementing revision, that is another bug branch of the same content-binding mechanism. When writing tests, verify both that revision increments and that the confirm command checks the revision.

### 6.3. Identify trust boundaries accurately

This narrative involves critical boundaries:

- **Client to server:** requested quantity must be validated; authoritative total and revision are server-managed.
- **Content to decision:** approval must explicitly state which content it applies to.
- **Check to update:** guard results must not go stale before writing.
- **Internal state to effects:** a confirmation message must not be emitted from an invariant-violating decision.

Do not merely write vaguely that "a trust boundary was crossed." Indicate which data or semantics cross the boundary and why the receiver must not trust it as currently structured.

## 7. Expanding a narrative by varying one dimension at a time

One main narrative can generate multiple test variants. Controlled variations reveal which mechanism is actually affected.

| Variation dimension | Variant | Question to verify |
| --- | --- | --- |
| Content | Change recipient instead of quantity | Does revision scope cover all data the approver reviewed? |
| Object | Use approval from another order | Is evidence bound to the right `orderId`? |
| Tenant | Use ID from another tenant | Do permissions and evidence preserve scope? |
| Identity | Creator uses another account with a known identity link | On which subject is separation of duties defined? |
| Order | Confirm before approve | Does the state machine enforce valid transitions? |
| Concurrency | Edit runs concurrently with confirm | Are check results protected against contention? |
| Retry | Resend confirm after lost response | Does the same command create a new effect? |
| Time | Wait for quotation or permission expiration | At which point are conditions evaluated? |
| Channel | Same intent via another API or background task | Is there any write path that skips the same rules? |

Do not cram every variant into one long story. When the goal shifts from "using old approval" to "confirming twice," create a separate narrative with its own goal and evidence.

For example:

```text
Narrative A:
    Confirming new content with old approval.
    Primary invariant: exact version.

Narrative B:
    Producing two confirmation outcomes from the same obligation.
    Primary invariant: effect multiplicity.

Narrative C:
    Using tenant A permissions on a tenant B order.
    Primary invariant: exact scope.
```

Narratives may relate to each other, yet they do not replace one another in test design.

## 8. Clearly describing a narrative with contention

### 8.1. Saying "send very fast" is not enough

For concurrent operations, a narrative must describe the read point, check point, and write point. Speed is only a way to trigger an interleaved schedule, not the logical root cause.

A variant of the example:

| Time | Thread A: confirm | Thread B: edit order |
| --- | --- | --- |
| 1 | Reads approved, `contentRevision` 3, `approvedRevision` 3 | |
| 2 | Guard passes | |
| 3 | | Edits to revision 4, invalidates approval, and commits |
| 4 | Writes confirmed based on stale check result | |

In this variant, the edit path may have behaved correctly. The bug lies in confirm using stale data to write the new state.

This is why a narrative must clarify the mechanism rather than concluding "edit function lacks checks" purely from the final state.

### 8.2. Correct outcomes need not fix which side wins

Under a model prohibiting edits to confirmed orders:

- If the content edit is accepted first, confirm based on the old decision must be blocked.
- If confirm is accepted first, subsequent edit must be blocked by state.
- If a version conflict or deadlock occurs, the system handles it per contract and leaves no invariant-violating state.

Both requests do not necessarily have to fail. What must be guaranteed is that every committed outcome is valid.

### 8.3. Evidence of interleaved schedules

In a test environment, use barriers or latches to control execution points. Traces should link to each command and the version read.

Running two requests and seeing both return success is not enough to conclude the invariant was broken. The two commands may have executed sequentially and validly under a different model.

Conversely, seeing one request return an error does not prove safety if it already committed before encountering a response error. Data and effects must be inspected afterward.

## 9. From narrative to protection points

### 9.1. Pair each assumption with a mechanism

| Assumption to eliminate | Applicable mechanism |
| --- | --- |
| Content remains as it was when approved | Authoritative content revision or snapshot |
| Approved flag suffices to represent decision | Evidence bound to matching order, revision, and actor |
| One check suffices for a subsequent write | Locking, conditional update, or version control |
| Client will not invoke out-of-UI steps | Server-side guards inside commands |
| Broad permission applies to all objects | Authorization scoped by tenant, object, and action |
| Retries cause no new effects | Idempotency combined with business uniqueness |
| Only the primary API mutates data | Shared protocol for jobs, admin tools, and related write paths |

These are design options to be concretized for the system, not proof that flipping a configuration setting blocks the narrative.

### 9.2. Protect both the mutating path and the consuming path

For the main example:

```text
EditContent:
    check edit permission and state;
    compute new content, total, and revision;
    invalidate approvals that no longer match;
    persist consistently with related data.

Confirm:
    check confirm permission on the exact order;
    check source state;
    verify approval belongs to current content;
    protect decision against contention;
    persist result and local effects consistently.
```

Fixing only one side can miss another write path. For example, edit works correctly, yet an import tool forgets to increment revision; or all edit paths work, yet confirm still reads a stale snapshot.

### 9.3. Solutions must preserve legitimate functionality

If policy permits editing an order and returning for approval, controls must preserve that flow. Completely disabling editing may be a product change requiring a separate decision.

A complete acceptance requirement should include both:

```text
Meaningful content edits invalidate the prior decision.
New content, once validly approved, can still be confirmed.
```

Similarly, idempotency must allow retrieving the prior command's result per contract, rather than turning every valid retry into an unclear error.

## 10. Defining test outcomes from invariants

### 10.1. A test oracle is the criterion for pass or fail

A **test oracle** is how you determine whether a test execution satisfies what needs to be protected.

For the main narrative:

```text
A violation is observed if:
    a committed confirmed result exists
    ∧ confirmed content differs from approved content.
```

Example state:

```text
tenant = T1
orderId = O100
status = CONFIRMED
contentRevision = 4
approvedRevision = 3
```

This is a direct indicator for the revision part of the invariant, provided fields carry their defined semantics.

If the system stores a separate confirmed snapshot, that snapshot must be checked. Do not apply a different column model that diverges from how the system actually represents content and evidence.

### 10.2. Illustrating a narrow oracle in Java

```java
import java.util.Objects;

final class ApprovalRevisionOracle {
    enum Status {
        DRAFT, PENDING_APPROVAL, APPROVED, CONFIRMED, CANCELLED
    }

    record ApprovalView(
            String tenantId,
            String orderId,
            long contentRevision) {}

    record OrderView(
            String tenantId,
            String orderId,
            Status status,
            long contentRevision,
            ApprovalView approval) {
        OrderView {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(orderId);
            Objects.requireNonNull(status);
            if (contentRevision <= 0) {
                throw new IllegalArgumentException("INVALID_REVISION");
            }
        }
    }

    static boolean confirmedRevisionHasMatchingEvidence(OrderView order) {
        Objects.requireNonNull(order);
        if (order.status() != Status.CONFIRMED) {
            return true;
        }

        ApprovalView approval = order.approval();
        return approval != null
                && order.tenantId().equals(approval.tenantId())
                && order.orderId().equals(approval.orderId())
                && order.contentRevision()
                    == approval.contentRevision();
    }
}
```

This function checks only one proposition: a confirmed order has evidence with matching scope and revision.

It does not prove the approver had permission, did not self-approve, that every change incremented revision, or that money was collected accurately. Those aspects require corresponding oracles and tests.

For unconfirmed orders, the function returns true because the conditional proposition has not been violated; this does not mean the entire order or workflow is valid.

### 10.3. Writing acceptance criteria in Given, When, Then

```gherkin
Scenario: Cannot confirm new content with stale approval
  Given order O100 is approved for revision 3
    And the creator has permission to edit order content
  When the creator increases quantity, moving content to revision 4
  Then the revision 3 approval no longer permits confirming revision 4
    And no confirmation result is created for revision 4

Scenario: Newly approved content can still be confirmed
  Given order O100 moved to revision 4 and is pending approval
  When an authorized user approves revision 4
    And an authorized user sends the confirm command for the matching version
  Then the order is confirmed with evidence applying to revision 4
    And only one business confirmation outcome exists
```

Specific test data and assertions tailored to the implementation model must be added when translating these criteria into executable tests.

## 11. Collecting sufficient evidence to explain outcomes

### 11.1. Prepare an environment with controllable data

When turning a narrative into tests, define fixtures, actors, and scope clearly:

```text
Test tenant and identities
Permissions of each actor
Initial order and content
Initial approval
Related pricing, expiration, and quota conditions
Simulated or controlled external services
```

Conditions outside the test target should be kept stable. If a quotation accidentally expires mid-test, confirm rejection does not prove the revision-binding mechanism works.

A valid control path helps confirm the environment is ready and the policy is accurately understood.

### 11.2. Bind evidence to each step and the right source of truth

An evidence package may include:

| Evidence | Purpose |
| --- | --- |
| Actor permissions and scope | Proves the actor only used described capabilities |
| Pre-test state | Shows starting conditions actually existed |
| Secret-redacted commands and responses | Reconstructs sequence and meaningful parameters |
| Revision after each step | Identifies when content and decision diverged |
| Approval record | Shows who approved which content |
| Post-commit result | Proves durable state |
| Outbox or effect records | Shows whether downstream obligations or commands were created |
| Related traces | Links steps by command, object, and tenant |
| Control-run results | Distinguishes rule-compliant blocking from environment errors |

Do not include tokens, passwords, or unnecessary personal data in reports.

UI or projection data may lag behind the write source. If the screen shows an old approval, determine which content was actually used for confirmation before concluding a violation.

### 11.3. Illustrative trace example

Below is a hypothetical trace for the buggy branch, used to explain observation criteria:

```text
After approve:
    tenant = T1
    order = O100
    contentRevision = 3
    approvedRevision = 3
    total = 200,000 VND
    status = APPROVED

After edit:
    tenant = T1
    order = O100
    contentRevision = 4
    approvedRevision = 3
    total = 2,000,000 VND
    status = APPROVED

After confirm:
    tenant = T1
    order = O100
    contentRevision = 4
    approvedRevision = 3
    status = CONFIRMED
    confirmationCount = 1
```

Having `confirmationCount = 1` does not rescue the content-integrity invariant. A single effect can still be the wrong effect.

Conversely, one message in the outbox only proves an emitted intent in that model. Claiming payment or shipment occurred requires evidence of those corresponding steps.

### 11.4. Keep conclusions proportional to evidence

| Observation | Conclusion that can be drawn |
| --- | --- |
| Only read a design description that appears to lack a guard | Hypothesis requiring verification |
| A post-approval edit request is accepted | Feature allows editing; insufficient to prove bypass |
| New content confirmed with stale approval per authoritative data | Content-binding violation observed within test scope |
| Not reproduced under a specific schedule | Tested schedule did not prove violation; examine coverage scope |
| New control blocks narrative while valid path still runs | Evidence for the control within tested scope |

Avoid using "not reproduced" to claim no variants remain, or using one successful example to infer all tenants and channels are affected.

## 12. Prioritizing narratives and managing unknowns

### 12.1. Assess likelihood of achieving outcome and impact

Useful prioritization questions:

- Can the actor reach the feature with ordinary permissions, or are special capabilities needed?
- Does the sequence use commonly occurring data and states?
- Does it require a narrow concurrency window, or does sequential execution suffice?
- Does impact stop at display, or does it create obligations, money, or new privileges?
- Within what scope can it be repeated or applied across multiple objects?
- Does the system have detection evidence and recovery procedures?

In the main example, the actor is a user with legitimate functionality; no approval permission is needed. If the flaw can be executed sequentially, the path is relatively direct. Actual damage still depends on amount limits, post-confirmation execution steps, and verified deployment scope.

Do not assign a precise numeric risk score without data on scale and exploitability.

### 12.2. Record open assumptions instead of filling gaps with guesses

For example:

```text
Needs confirmation:
    Which fields invalidate approval?
    What obligation does confirmation create?
    Is a separate confirmed snapshot stored?
    Do jobs and admin tools use the same domain command?
    At what point are permissions and approvals re-evaluated?
```

These questions can be answered by business owners, design review, and appropriate testing. Do not inflate conclusions to make a narrative sound more severe.

If rules are unclear, you can continue completing the data and sequence sections while marking the violation conclusion as pending eligibility.

### 12.3. Track analysis status

A practical working status set:

| Status | Meaning |
| --- | --- |
| Hypothesis | A mechanism exists that could lead to a rule-violating outcome |
| Ready for testing | Conditions, steps, and oracle are clear |
| Reproduced | Evidence of violation exists within defined scope |
| Not reproduced | Tested steps did not produce the outcome to be proven |
| Pending policy clarification | Insufficient basis to determine whether behavior violates rules |
| Verified control | Related narrative is blocked and required valid behavior was tested |

Statuses must be tied to a system version or test scope. An old result does not automatically represent a changed deployment.

## 13. Common mistakes that make narratives less useful

| Writing or handling mistake | Problem | How to clarify |
| --- | --- | --- |
| "Hacker modifies request to cheat" | Unclear permissions, fields, or specific outcome | State actor, command, data, and invariant |
| "Has IDOR" or "has race condition" | Technical label does not describe business consequence | Write the path from capability to erroneous outcome |
| Assuming actor already modified the database | May skip the very boundary needing analysis | Start from the actor's actual in-scope capabilities |
| Bundling wrong tenant, self-approval, and duplicate requests into one chain | Hard to tell which mechanism is required to succeed | Separate narratives by goal and root cause |
| Naming only an unusual input value | Fails to explain the feature and state sequence | Describe preconditions, processing steps, and outcome |
| Checking only HTTP 4xx | Unclear whether effects already committed | Re-read state and effects |
| Adding only data-type validation | Does not address relationship between content, permission, and decision | Place guards and invariants where state mutates |
| Only hiding the button in UI | Does not control APIs or other channels | Enforce on server and related write paths |
| Only adding idempotency | Does not stop using old approval for a new command | Preserve the narrative's primary invariant |
| Blocking the legitimate feature entirely | May break product requirements | Test the valid path as well after applying controls |
| Writing hypotheses as verified findings | Distorts certainty and prioritization | Attach status and evidence |
| Claiming monetary loss when only seeing a confirmed order | Exceeds what was observed | Distinguish obligation, intent, and actual effect |

A good narrative does not need dramatic wording. It needs to make the relationship between permissions, action sequences, and outcomes easy to verify.

## 14. Handoff template for a feature abuse narrative

The following structure can be used for a specific feature:

```text
ID and name:
Analysis status:
System version or scope:

Feature:
Legitimate goal of the feature:
Assets to protect:

Actor:
Permissions and scope:
Abuse goal:

Rules and invariants:
Starting conditions:
Illustrative data:

Action sequence:
    1.
    2.
    3.

If contention applies:
    Read point:
    Check point:
    Write point:
    Interleaving schedule to reproduce:

Trust boundaries:
Assumptions allowing the sequence to succeed:

Rule-violating outcome to prove:
Data source used for conclusion:
Evidence to collect:

Expected protective behavior:
Valid path that must continue working:

Candidate mitigations:
Corresponding regression tests:
Limitations and unanswered questions:
```

When handing off, link the narrative to corresponding commands, guards, and tests. Readers need to know which parts are confirmed policy, which are implementation hypotheses, and which already have evidence.

For example O100, the end point to prove is very concrete: revision 4 content cannot be confirmed using a decision for revision 3; once revision 4 is properly approved, the valid procurement flow continues to work.
