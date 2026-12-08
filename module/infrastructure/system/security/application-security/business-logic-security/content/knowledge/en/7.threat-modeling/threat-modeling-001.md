# Defining Business Threat Model Scope

## 1. Scope Determines What Gets Analyzed

**Business threat model scope** defines the slice of operations to be analyzed: the outcomes to protect, associated assets, actors, processing flows, trust boundaries, timeframe, and dependencies.

A useful scope helps the project team answer:

- Which decisions and assets are being protected?
- Who can affect them, and through which entry paths?
- Which rules must hold under data tampering, step skipping, request replay, or concurrency?
- Which parts are analyzed directly, and which rely on a contract or assumption that requires verification?
- How far do the model's conclusions apply, and when must it be updated?

Saying "a threat model for the payment service" is usually not clear enough. It can miss support APIs, webhooks, reconciliation jobs, or replay tools, even though all of those paths modify the same sum of money.

Conversely, "analyzing every risk across the entire enterprise" can be too broad to yield concrete design and testing decisions. You need to select a slice that is manageable yet still covers the paths capable of breaking that slice's rules.

This lesson belongs to the **Threat Modeling** chapter of the **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY** module. The focus is on establishing scope so that business invariants, state machines, object-level authorization, transactions, and idempotency can be analyzed accurately afterward.

## 2. The Role of Scope in Threat Modeling

### 2.1. Scope Is the Foundation, Not the Whole Model

A threat modeling process typically needs to clarify what system is under consideration, what can go wrong, how to handle it, and how to evaluate the results. The [Threat Modeling Manifesto](https://www.threatmodelingmanifesto.org/) presents these four questions along with an iterative approach across manageable slices.

Scope primarily helps establish a shared understanding of **what is being analyzed**. Only after that does the project team identify threats, choose mitigations, and verify controls.

A scope document alone is not enough to conclude that a system is secure. Likewise, a list of threats does not prove that controls have been implemented or are working properly.

### 2.2. Distinguishing Related Concepts

| Concept | Question Answered | Example |
|---|---|---|
| Model scope | Which part are we analyzing and under what assumptions? | Refund flow from intake through reconciliation |
| Trust boundary | Where does data or privilege change trust level? | Webhook from a provider entering the application |
| Transaction boundary | Which changes commit or roll back together? | Reserving budget and creating a request in one database |
| Team ownership scope | Which team operates or modifies which component? | The orders team does not own the payment gateway |
| Test scope | Where is this check executed and what does it verify? | Testing the consumer with duplicate messages in a test environment |

These concepts are related but not identical. Not owning the provider's code does not mean you can ignore the integration interface. Likewise, a local transaction does not cover money already transferred in an external system.

### 2.3. Starting from Business Outcomes

For business logic security, write down the objective that can be broken:

> Only refund the authorized amount, for the right transaction, following an authorized decision; retries must not generate additional refunds, and ambiguous outcomes must be resolved.

This objective shows that authorization, amount, approval, refund destination, repeatability, and outcome lifecycle all need to be examined. Listing only controllers, databases, and message brokers will not sufficiently expose those requirements.

OWASP recommends analyzing from the business process and writing down the invariants to protect, alongside the technical perspective. See the [OWASP Business Logic Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html#threat-model-from-the-business-process).

## 3. Dimensions Required in Scope

| Scope Dimension | Content to Clarify |
|---|---|
| Objectives | Correct outcomes and consequences to prevent |
| Assets | Money, inventory, privileges, data, quotas, or processing capacity |
| Rules | Preconditions/postconditions, invariants, and state transition conditions |
| Actors | Users, staff, admins, services, and external parties |
| Impact capabilities | Modifying parameters, replaying, reordering, concurrent submission, or misusing valid privileges |
| Lifecycle | Start, end, pending states, and recovery |
| Entry/exit paths | APIs, UI, webhooks, queues, batches, jobs, and operational tools |
| Authoritative data | Source of values, permissions, owners, and outcome evidence |
| Trust boundaries | Points where identity, data, or privileges must be verified |
| Environment and variants | Version under review, access channels, configuration, tenants, and providers |
| Dependencies/assumptions | What is relied upon from other parties and how it is confirmed |
| Responsibilities | Business decision-maker, technical implementer, evidence verifier |
| Completion criteria | Conditions sufficient to start analysis and how coverage is evaluated |

It is not necessary to create a lengthy document for every change. The level of detail must be sufficient for stakeholders to share the same understanding of behavior and avoid accidentally leaving a critical impact path out of scope.

## 4. Running Example: Refunding a Captured Order

### 4.1. Illustrative Model

Consider a commerce application with a refund flow:

- A customer with permissions on an order or a scoped support agent can create a refund request.
- Another authorized approver must approve it.
- Funds are refunded back to the original payment reference.
- Multiple partial refunds are allowed, provided their total does not exceed the refundable amount.
- When a request is accepted, the system reserves the corresponding refund budget.
- A worker dispatches the command to the provider.
- Webhooks and a reconciliation job update the outcome.

In this example, orders and refunds use VND with no currency conversion. The monetary formula below uses a simplified model without chargebacks or complex adjustment entries.

This is a hypothetical architecture and policy for learning how to define scope, not a description of a system tested in production.

### 4.2. Objectives and Assets

| Asset | Value to Protect | Consequence If Compromised |
|---|---|---|
| Refundable amount | No over-refunding or misdirected payouts | Financial loss and reconciliation liability |
| Reserved budget | No double-claiming or indefinite lockup | Over-refunding or blocking valid requests |
| Approval decision | Right person, payload, and version | Executing an unapproved command |
| Order authorization | Right customer and tenant | Data exposure or acting on someone else's asset |
| Execution identity | Same business operation must not run again | Duplicate refund |
| Outcome record | Reflects what is actually known | Incorrect display, wrong compensation, or hidden discrepancies |

### 4.3. Invariants Defining the Scope to Cover

- **INV-01 — Correct target:** the caller only reads or acts on orders within their corresponding authorization scope.
- **INV-02 — Monetary limit:** succeeded refunds plus remaining reserved budget do not exceed the order's refundable amount.
- **INV-03 — Valid approval:** only payload approved by the proper authority and at the matching version is executed.
- **INV-04 — Separation of duties:** the requester cannot self-approve under the illustrative policy.
- **INV-05 — No duplicate execution:** an execution decision with a stable identity does not create an additional refund when reprocessed.
- **INV-06 — Evidence-backed outcome:** success is recorded only when evidence matches the transaction, recipient, amount, currency, and accepted status.
- **INV-07 — Preserved recoverability:** unknown states and associated reserved budgets remain discoverable, reconcilable, and actionable under policy.

In the simplified amount model:

```text
refundAvailable = refundableBase - refundedSucceeded - refundReserved

refundedSucceeded >= 0
refundReserved >= 0
refundAvailable >= 0
```

You must define which states contribute to `refundReserved`. Do not forget items awaiting approval, awaiting execution, or with unknown outcomes if they still occupy budget.

If the real model includes chargebacks, wallets, promotional credits, or multiple currencies, the ledger quantities and scope must be redefined; do not blindly apply this formula while ignoring related obligations.

## 5. Choosing Start Points, End Points, and Branches

### 5.1. Scope Along Business Time

**Start point:** the system receives a refund intent for an order that already has payment collection data, before accepting an authorized caller and before reserving budget.

**End point of a branch:** the request is validly rejected/canceled or reaches a determined execution outcome, along with the corresponding budget and record updates.

**Ambiguous branch:** a refund in `UNKNOWN` status is not considered business-complete. Scope must include the clarification process, ownership, and evidence required to close it out.

Do not end the scope at HTTP 200, when enqueuing a message, or when the provider merely reports "accepted." Those moments may only be intermediate steps.

### 5.2. Branches Required in the Example

| Branch | Reason to Examine |
|---|---|
| Create valid request | Establishes permissions, amount, and budget |
| Reject or cancel | Releases budget once and prevents future execution |
| Approve | Binds authority to specific content |
| Edit content | Prevents reusing an old approval for a new amount/destination |
| Execution succeeded | Updates ledger quantities and evidence |
| Deterministic failure | Handles budget per policy, avoids reviving old commands |
| Timeout or lost response | Distinguishes unknown from unexecuted |
| Duplicate/late webhook | Prevents duplicate updates and side effects |
| Reconciliation | Resolves discrepancies with the external system |
| Operational intervention | Prevents state-fixing tools from bypassing rules |

### 5.3. State Framework for Finalizing Scope

```mermaid
stateDiagram-v2
    [*] --> PENDING_APPROVAL: Accept request and reserve budget
    PENDING_APPROVAL --> APPROVED: Approve exact content
    PENDING_APPROVAL --> REJECTED: Reject
    APPROVED --> EXECUTION_PENDING: Claim execution right
    EXECUTION_PENDING --> SUCCEEDED: Verify success
    EXECUTION_PENDING --> FAILED: Confirm failure
    EXECUTION_PENDING --> UNKNOWN: Ambiguous outcome
    UNKNOWN --> SUCCEEDED: Reconcile
    UNKNOWN --> FAILED: Reconcile
```

This diagram is simplified and does not represent every cancellation and expiration branch. It helps raise scoping questions: who transitions each state, where the evidence resides, how budget changes, and which paths could skip steps.

A diagram showing only the happy path often hides where retries, budget releases, and operational tasks can break invariants.

## 6. Identifying Actors and Impact Capabilities

### 6.1. Do Not Model Only External "Malicious" Users

| Actor | Privilege or Capability to Examine | Abuse Goal or Related Failure |
|---|---|---|
| Legitimate customer | Submit requests for orders in their scope | Claim excess money, submit competing requests, or swap target |
| Unauthorized user | Call endpoints directly, tamper IDs and parameters | Read data or trigger actions on another order |
| Support agent | Act on behalf of customer per grant/policy | Exceed granted scope or omit request justification |
| Approver | Approve within limits | Self-approve, approve wrong content, or misuse authority on wrong target |
| Admin/Operations | Replay, edit config, handle exceptions | Re-execute or erase audit trails |
| Worker/service | Consume messages and call payment gateway | Use service privileges on unapproved content |
| Provider | Accept commands, return responses and events | Delayed, duplicate, out-of-order, or semantically mismatched outcomes |

A legitimate user may intentionally exploit well-formed features. A normal network error can also trigger retries resembling replay behavior. Both are relevant if they can break the same invariant.

You must state the capability level under consideration. For example, the model may consider someone holding valid support credentials, without detailing how the identity provider itself could be compromised. That does not mean support privileges need no boundaries.

### 6.2. Distinguishing Capabilities from Assumed Outcomes

"The attacker can modify `amountVnd` in the request" is a capability commonly available on the client side. "The attacker can modify the ledger directly" is a much stronger assumption.

If you mix these two levels without stating it explicitly, the project team may:

- Overlook simple abuse because they focus too heavily on full database compromise.
- Conclude defense is impossible because they assumed the attacker controls every component.
- Treat internal staff as completely trustworthy and omit object-level authorization.

Write capabilities specifically enough to construct action sequences and evaluate controls.

## 7. Covering Entry Paths, Exit Paths, and Trust Boundaries

### 7.1. Entry Path Table for the Example

| ID | Entry Path | Decision or Asset Affected |
|---|---|---|
| EP-01 | Customer API to create/view/cancel request | Order authorization, amount, and budget |
| EP-02 | Support API to create request on behalf of customer | Grant, target customer, and actual actor |
| EP-03 | Approval API | Authority, payload, and separation of duties |
| EP-04 | Payment webhook | Outcome evidence and status |
| EP-05 | Refund execution consumer | Approved decision and duplicate side-effect prevention |
| EP-06 | Reconciliation job | Resolution for unknown items, evidence-based discrepancy fixes |
| EP-07 | Operational replay/exception-handling tool | Execution identity, state, and audit |

This list describes the illustrative model. When applying it to a real project, cross-check actual routes, consumers, schedules, and tools; never assume a service name alone represents every path.

Legacy APIs, mobile channels, or internal scripts that still mutate the same data must be included or have their relationship to another model documented. A "deprecated" label does not automatically stop a route from having an effect.

Exit paths matter too: commands sent to the provider, events sent to accounting systems, and data sent to audit logs can create side effects or downstream obligations.

### 7.2. Scope and Dependency Diagram

```mermaid
flowchart LR
    C["Customer"] --> API
    S["Support Agent"] --> API
    A["Approver"] --> API
    I["Identity Service"] -. "Identity evidence" .-> API

    subgraph M["Refund Business Scope Under Analysis"]
        API["Customer, Support, and Approval APIs"]
        U["Policy, State, and Budget"]
        D[("Requests, Ledger, and Idempotency")]
        W["Outbox and Worker"]
        H["Webhook Handler"]
        R["Reconciliation Job"]
        L[("Audit")]

        API --> U
        U --> D
        U --> W
        U --> L
        H --> U
        R --> U
    end

    W --> P["Payment Provider"]
    P --> H
    R --> P
    O["Operational Tools"] --> U
```

The outer box represents the analysis boundary; it does not assert that all components inside share the same trust level or transaction. This is a simplified logical diagram, not a complete depiction of every deployment connection.

The identity service and payment provider sit outside the implementation details analyzed deeply, yet data and privileges crossing the interfaces with them still belong to the model's questions.

OWASP describes using diagrams or equivalent representations to clarify data flows, data stores, actors, and trust boundaries. See the [OWASP Threat Modeling Cheat Sheet, System Modeling section](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html#system-modeling).

### 7.3. Boundaries to Inspect in the Example

| Boundary | What Must Be Verified |
|---|---|
| Client → API | Identity, object-level authorization; client data is merely a proposal |
| Support → customer resource | Actual actor, grant, tenant, target object, and action |
| Identity service → application | Evidence is issued and accepted for the right purpose |
| Producer → consumer | Message origin, authorization context, and link to an accepted record |
| Application → provider | Right transaction, amount, currency, execution identity |
| Provider → webhook | Notification source, deduplication, and semantic matching |
| Operational tool → business data | Exception privileges, state preconditions, and audit trail |

A trust boundary does not necessarily coincide with a network hop. It appears wherever the trust basis or usable privileges change. Conversely, not every call between two classes creates a new trust domain.

### 7.4. Time and Concurrency Are Another Dimension to Cover

A data flow diagram does not automatically show two requests reading the same stale budget. Add time-based scenarios:

```text
Remaining refundable amount: 1,000,000 VND.

A: checks that enough remains to refund 1,000,000.
B: checks that enough remains to refund 1,000,000.
A and B: both accept the request if proper coordination is missing.
```

Scope must include accepting requests and reserving budget under concurrency, not merely validating the data type of the amount.

Similarly, consider privilege revocation between read and write, content modification after approval, workers restarting mid-flight, and responses lost after side effects. These are consistency and lifecycle dimensions; do not dismiss them generically as "network errors" and push them out of scope.

## 8. Deciding What Is In Scope and Out of Scope

### 8.1. Decision Table Must Include Rationale

| Item | Handling in Example | Rationale and Remaining Obligation |
|---|---|---|
| Order authorization, support grant | Direct analysis | Decides who can affect money |
| Reserving/releasing refund budget | Direct analysis | Protects total amount under concurrency or reprocessing |
| Approval and execution payload | Direct analysis | Blocks step skipping and post-approval tampering |
| Retries, webhooks, and reconciliation | Direct analysis | Final outcome depends on these paths |
| Confirmation UI | Examine meaning and displayed data | Backend must still enforce; never treat UI as the sole barrier |
| IdP internal login protocol | Not deeply analyzed in this model | Must have an identity-evidence contract and application-side checks |
| Payment gateway internals | Internal implementation not analyzed | Still analyze API contract, idempotency, and outcome verification |
| Original payment capture flow | Dependency model | Examine ledger source, ownership, and meaning of input amounts |
| Physical goods inspection process | Outside example implementation | If required for refund eligibility, must identify authoritative eligibility state source |
| Payroll or unrelated business lines | Out of scope | Outside chosen objectives and decision chain |

"Not deeply analyzed" does not mean "zero risk" or "that party is infallible." It means this model addresses the interface and assumptions, while internal details carry a separate assessment responsibility.

### 8.2. Putting Something Out of Scope Is Not Risk Acceptance

There are four distinct decisions:

- A part unrelated to the chosen objectives.
- A related part evaluated in another model.
- An assumption requiring verification before concluding.
- A risk formally accepted by an authorized party.

Never write "out of scope" as a substitute for risk acceptance without identifying the impact and accountable owner.

For example, dropping the reconciliation job because the current team does not own it would break coverage of INV-07. The right approach is to analyze the cross-team contract and responsibilities, or open a linked assessment slice.

### 8.3. Do Not Cut Across an Invariant

If an invariant states "the same decision never refunds twice," the scope must inspect all paths capable of dispatching commands: primary worker, retries, manual replay, and any other invocation paths.

Each path may be analyzed in separate sections, but there must be a connecting point and someone verifying the overall rule. You cannot evaluate only the primary worker and conclude for the entire business process.

## 9. Managing Assumptions and Unconfirmed Questions

### 9.1. Writing Assumptions as Verifiable Statements

| ID | Assumption or Question | Verification Needed | Consequence If False |
|---|---|---|---|
| ASM-01 | Input ledger accurately reflects captured amounts per order/tenant | Data contract and relationship check evidence | Miscalculates refundable base |
| ASM-02 | Provider supports deduplication within appropriate scope and window | Integration docs and behavioral testing | Retries may create new refunds |
| ASM-03 | Identity and support scope are verified server-side | AuthN/AuthZ design and testing | Wrong customer or tenant affected |
| ASM-04 | All budget-reservation paths use the same consistent mechanism | Write-path audit and concurrency testing | Total requests exceed allowed amount |
| ASM-05 | An owner handles UNKNOWN items | Runbook, queryable data, and operational evidence | Money/budget stuck or double-processed |
| Q-01 | Are any legacy APIs or tools still writing the same data? | Deployment inventory and owner confirmation | Missed control-bypass path |

These rows are examples of items to confirm, not proof that they hold in a real system.

Each item should have an owner, status, and completion criteria. Never turn an open question into a "true assumption" just to close a document.

### 9.2. Separating Facts, Hypotheses, and Proposals

| Information Type | Phrasing |
|---|---|
| Evidenced behavior | "Path X currently reserves budget and creates the request in the same transaction per evidence Y." |
| Assumption needing confirmation | "The model relies on condition Z; insufficient evidence so far." |
| Threat scenario | "If two paths read the same stale snapshot, they may over-reserve budget." |
| Planned control | "Will use conditional updates or equivalent coordination at the acceptance point." |
| Verified control | "Test T observed the invariant held under the described conditions." |

A plausible scenario is not yet a confirmed defect finding. Likewise, a note saying "uses a transaction" does not prove the right rows or required isolation level are handled.

## 10. A Starter Scope Template

The following table summarizes the refund model described above. IDs and roles are illustrative; they do not represent a completed assessment.

| Field | Sample Content |
|---|---|
| ID and version | `TM-REFUND-EXAMPLE/v1` |
| Decision to support | Design and verify partial refunds without over-refunding, broken auth, or duplicate execution |
| Flow | Request intake → reserve budget → approve → execute → outcome/reconciliation |
| Time scope | From before accepting privileges and payload until outcome and budget are resolved; includes unknown branch |
| Assets | Refundable funds, reserved budget, approval decisions, order authorization, and outcome evidence |
| Actors | Customer, unauthorized caller, support, approver, ops, worker, and provider |
| Entry paths | EP-01 through EP-07; must confirm legacy channels or other write paths in the actual system |
| Rules | INV-01 through INV-07 from this lesson |
| Direct analysis | Object authorization, grants, state transitions, budget, command identity, and event handling |
| Dependencies | Identity, payment capture ledger, provider contract, and refund eligibility conditions |
| Outside detailed implementation | IdP internals, payment gateway internals, physical inspection, and unrelated workflows |
| Assumed variants | VND, partial refunds, independent approval, no FX or chargebacks in the illustrative formula |
| Open questions | ASM-01 through ASM-05, Q-01; status must be updated with evidence |
| Responsibilities | Business owner, backend, payment integration, support, QA, and ops confirm their respective parts |
| Next outputs required | Threat scenarios, mitigation decisions, design/test evidence, and residual risks |

A scope document should also record the date, design baseline, and participants in real-world practice. The "baseline" must identify the specific policies and contracts under review, not just an application name.

You can maintain an overview model and split deep-dive slices for budget, support authorization, or payment integration. Each slice must reference the same assets, invariants, and interfaces to avoid losing cohesion.

## 11. Linking Scope to Threats, Controls, and Verification

### 11.1. Initial Traceability Table

The table below lists expected analysis and verification directions for the example; it does not assert that bugs exist or that tests have run in any project.

| Scenario | Scope Slice and Invariant | Control Direction to Evaluate | Evidence to Seek |
|---|---|---|---|
| TH-01: swap ID to another user's order | EP-01/02, INV-01 | Object-level and tenant authorization in use case/data path | Out-of-scope requests neither read nor mutate target |
| TH-02: alter amount after approval | EP-03/05, INV-03 | Bind approval to content version and verify before execution | Modified payload cannot use prior decision |
| TH-03: two requests claim the last funds simultaneously | EP-01/02, INV-02 | Atomic budget reservation over the right scope | Total accepted budget does not exceed allowed limit |
| TH-04: retry or replay becomes a new refund | EP-05/07, INV-05 | Stable execution identity, idempotency, and state | Multiple technical calls still correspond to one business effect |
| TH-05: mismatched webhook accepted as success | EP-04, INV-06 | Source verification and transaction, amount, recipient matching | Cannot transition to succeeded from semantically wrong evidence |
| TH-06: budget reserved then stalled indefinitely | EP-01/02/06, INV-07 | Limits, request lifecycle, and pending-handling workflow | Reservations are found and handled properly; unknown items are not arbitrarily released |
| TH-07: support uses grant for another customer | EP-02, INV-01/04 | Grant scope and staff identity source | Wrong customer/order blocked; audit retains actual actor |
| TH-08: ops tool bypasses preconditions | EP-07, INV-03/05/06 | Exception privileges, state machine, and audit trail | Replay/status edits do not silently violate invariants |

This table helps detect scope gaps. If TH-04 cannot be evaluated because "ops tools are not examined," revisit the cutoff point. If TH-06 ends at the HTTP request, add the pending-resolution lifecycle.

One invariant may be protected by multiple mechanisms. Conversely, one mechanism may serve multiple invariants; do not force a strict one-to-one mapping.

### 11.2. Write an Action Sequence Instead of Just a Bug Category Name

Example TH-04:

```text
Goal:
- Cause a single 1,000,000 VND refund decision to be executed twice.

Conditions considered:
- Order has a large enough base that two refunds do not exceed total.
- Decision R has been approved for a single execution.

Possible sequence:
1. Worker dispatches R and provider executes it.
2. Response is lost; local state remains unresolved.
3. Operator replays using a new provider identifier.
4. Provider treats it as a separate request and refunds again.

Threatened invariant:
- INV-05, even though total refunded amount has not exceeded the order base.

Required in scope:
- Worker, ambiguous outcomes, replay tool, and deduplication contract.
```

Capping total money alone is not enough to prevent executing the same decision twice. Scope must cover both decision semantics and aggregate quantities.

### 11.3. Verification Criteria Must Observe Business Effects

Example for TH-03:

```text
Given:
- Remaining refundable amount is 1,000,000 VND.
- Two independent requests each ask for 800,000 VND.

When:
- Both acceptance paths genuinely execute concurrently.

Observed outcome required:
- Both requests cannot simultaneously reserve the full 800,000 VND.
- Total refunded and reserved budget remains within limit.
- Rejected request leaves no orphaned reservation.
```

If the contract forbids automatically reducing a requested amount, the system must not silently change one request to 200,000 VND just to make the sum valid without handling content confirmation.

The TH-04 example must observe the number of logical refunds accepted by the provider, not just the number of HTTP calls. Network retries may generate multiple calls yet still result in only one refund if the deduplication protocol is used correctly.

### 11.4. Distinguishing Scope Selection from Prioritization

An entry path may belong in scope yet be analyzed later within a work cycle. Explicitly record the priority, owner, and unverified portions.

Do not use "low priority" as a synonym for "cannot cause risk." Conversely, do not assign highly precise scores before having data on asset value, actor capability, or control effectiveness.

When prioritizing, consider business impact, accessibility, repeatability/amplification, required privileges, and difficulty of detection. Criteria should reflect context rather than simply counting endpoints.

## 12. Checking Whether Scope Is Sufficient for Analysis

### 12.1. Useful Check Questions

- For each invariant, which paths can mutate the related data?
- Are any admin paths, batches, consumers, or legacy APIs being overlooked?
- Does the model consider legitimate users acting dishonestly?
- Does every critical value have a clear source and accountable party?
- Does scope consider retries, concurrent operations, cancellations, and late outcomes?
- Are error branches followed until budget and obligations are resolved?
- Does every out-of-scope item have a rationale, contract, or linked model?
- Which assumptions lack evidence, and who will clarify them?
- Can verification tests be written for the business outcomes to protect?
- Do planned conclusions stay within the described variants and environment?

These questions assess the quality of scoping. They do not prove the system passed all tests or has zero remaining threats.

### 12.2. Participants Who Help Catch Bad Cutoffs

| Role | What to Clarify in the Example |
|---|---|
| Business/Product Owner | Refund eligibility, limits, separation of duties, and consequences to prevent |
| Java Backend | Use-case entry points, where policies execute, transactions, and constraints |
| Payment Integration | Response/webhook semantics, identifiers, and deduplication window |
| Support | Acting on behalf of customers, grant basis, and exception paths |
| QA | Oracles, observable data, how to create concurrency and mid-flight failures |
| Operations | Replay, reconciliation, recovery, and real tasks outside the UI |
| Security | Challenging assumptions, authorization boundaries, and multi-step sequence abuse |

In a small team, one person may wear multiple hats. What matters is that perspectives and responsibilities are represented, not headcount.

### 12.3. Mapping to a Java Application

A single flow may traverse controllers, application services, domain policies, repositories, consumers, schedulers, and gateways. Scope must follow the business decision across all those components.

A deployed service does not necessarily map one-to-one to a single piece of the model. A monolith still has multiple actors and authorization boundaries; a microservice flow can still be analyzed as a single business process with multiple transaction boundaries.

The scope document should help implementers pinpoint where authorization is checked, where budget is claimed, where state transitions occur, and where side effects are produced. It does not yet replace the detailed design of each mechanism.

## 13. When Should Scope Be Reopened?

| Change | Why Re-review Is Needed |
|---|---|
| Adding unauthenticated customer or partner channels | Changes identity evidence and entry paths |
| Allowing support to edit more fields or assist other tenants | Changes object authorization and delegation scope |
| Auto-approving a group of requests | Changes INV-03/04 conditions and decision-making principal |
| Adding currencies, wallets, or chargebacks | Changes ledger quantities, monetary base, and reconciliation |
| Changing provider or idempotency policy | Changes retry and unknown-outcome assumptions |
| Adding jobs, consumers, or replay tools | Adds paths that produce side effects |
| Changing caching/replica mechanisms for permissions or balances | Changes freshness of decision data |
| Splitting services or databases | Changes transaction boundaries and coordination |
| Real incident invalidating an assumption | Old conclusions may no longer apply |

Policy changes may be valid, but invariants and evidence must be updated rather than continuing to rely on old conclusions.

Track model versions, what changed, affected assumptions, and scenarios requiring re-evaluation. Maintain traceability among scope, design, and verification so you know which parts remain substantiated after changes.

## 14. Common Mistakes When Finalizing Scope

| Practice | Consequence | How to Clarify |
|---|---|---|
| Listing only service names | Hides decisions and assets to protect | Write objectives, invariants, and lifecycle |
| Following only UI flows | Misses direct APIs, jobs, and tools | List every path changing the same data/side effects |
| Stopping at queue enqueue | Misses duplicates, timeouts, and final outcomes | Follow through to obligation resolution and reconciliation |
| Treating internal parties as unconditionally trusted | Misses abused staff or service privileges | Describe actors, scope, and authorization basis |
| Excluding hard parts owned by another team | Cuts across cross-system invariants | Document contracts and coordination responsibilities |
| Treating "out of scope" as risk acceptance | No accountable risk decision | Separate scope, assumptions, and risk decisions |
| Picking tools/taxonomies before understanding flow | Generic lists hard to tie to impact | Lock down assets and behavior, then apply appropriate techniques |
| Treating a clean scanner run as a full model | Lacks rule context and action sequences | Use scenarios and business oracles |
| Marking assumptions true without verification | Conclusions rest on unverified ground | Record status, owner, and verification criteria |

A methodology like STRIDE can help prompt threat questions after understanding the system. Classification labels alone neither define business scope completely nor replace invariants.

## 15. References

- [OWASP Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html) — system modeling, threat identification, mitigation, and validation.
- [OWASP Threat Modeling Project](https://owasp.org/projects/threat-modeling-project) — resources on threat modeling practices.
- [OWASP Business Logic Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html) — analyzing from business processes and invariants.
- [Threat Modeling Manifesto](https://www.threatmodelingmanifesto.org/) — core questions, collaboration, and keeping models current with change.

The refund flow, INV/EP/ASM/TH IDs, and scope template in this lesson are illustrative. When applying them, replace them with your actual system's policies, architecture, deployment variants, and real evidence.
