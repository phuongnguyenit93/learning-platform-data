# Abuse Path Discovery

A payment API may check that an order is approved. A normal update API may forbid editing an order after approval. However, an import feature executed via a worker might modify the same fields without invalidating the prior decision. When these individual behaviors are connected, a new path emerges: submit data into the job, let the worker modify the order, and then pay for unapproved content.

**Abuse path discovery** is the activity of uncovering sequences of conditions and actions an actor can exploit to move from initial capabilities to an invariant-violating effect. The unit of analysis is the full path across data, state, privileges, and components, rather than a single request or endpoint.

In the **Threat Modeling** chapter, this lesson presents forward and backward path discovery, expressing conditional dependencies, testing assumptions, and selecting control points. The focus is on protecting business invariants related to approvals, pricing, object-level authorization, transactions, idempotency, and background tasks.

## 1. What Makes Up an Abuse Path?

An abuse path can be described as:

```text
Actor's initial capability
→ feasible action
→ state or privilege reached
→ conditional follow-up action
→ invariant-violating effect.
```

Each arrow must carry concrete meaning. One component sitting behind another on an architecture diagram does not prove an actor can move from the first component to the second.

Example:

```text
Hold buyer session
→ request data import for own order
→ worker receives buyer-influenced payload
→ worker alters terms of approved order without revoking approval
→ payment uses new terms
→ capture funds for content without a valid decision.
```

The path above remains a hypothesis until its steps, conditions, and effects are verified. If the worker rejects the update or payment properly uses the approved snapshot, that path may be cut.

### 1.1. Distinguishing Related Descriptions

| Concept | What It Helps Describe | Limitation When Used Alone |
| --- | --- | --- |
| Component diagram | APIs, workers, databases, and external systems | Does not fully capture business conditions to traverse |
| Happy path | How permitted goals are completed | May miss alternate, error, and recovery paths |
| Misuse case | A misuse scenario with a specific impact | May need decomposition into multiple conditions and steps |
| Abuse path | Sequence potentially linking an actor to an effect | Needs evidence for edges and assumption boundaries |
| Vulnerability | Weakness enabling rule violation | One weakness can appear in multiple paths |
| Risk | Consequence and likelihood in context | Requires understanding paths, conditions, and assets first |

One path may exploit multiple weaknesses. Conversely, multiple paths may pass through the same weakness, such as missing resource-ownership authorization checks.

## 2. Defining the Target Using Business Invariants

Starting from a concrete effect narrows the search space. "Compromise the system" is usually too broad for analyzing the logic of a single feature.

Possible targets include:

| Asset | Invariant | Effect to Find Paths Toward |
| --- | --- | --- |
| Money and spending authority | Payment terms must be authorized | Executing a charge mismatching approved content |
| Business data | Expose only records and fields within scope | Downloading a file containing another organization's data |
| Quotas | Total commitments never exceed limit | Multiple operations simultaneously granted beyond budget |
| Benefits | Eligibility conditions and usage limits must hold | Reclaiming an already exhausted benefit |
| Operational capacity | Work stays within allocated quota or capacity | Holding or consuming resources beyond limits |
| Change history | Critical decisions must have proper evidence | Producing effects without required audit trails |

You must specify accurately what is unauthorized. A price differing from the latest catalog price is not automatically a violation if the product permits using a locked quote. A repeated request is not automatically abuse if it merely returns the existing result without creating extra effects.

In this lesson, the primary target is:

> A payment obligation is issued or executed with terms lacking a valid approval decision under the order's policy.

This target includes amount and currency; other terms must be defined by business rules. Do not look only at a status code or an `approved` flag.

## 3. Actor Model and Initial Conditions

A path is meaningful only if the actor can actually create or leverage the steps within it.

Suppose the actor is a buyer in organization A:

- Holds a valid authenticated session.
- Can create and view certain orders in organization A.
- Can request data imports via a product-provided feature.
- Can modify parameters, call APIs directly, replay, and send concurrent requests.
- Does not have order-approval privileges.
- Is not assumed to possess service credentials, direct database write access, or control over workers.

Authentication components, independent approvers, and decision stores are assumed trustworthy in this scenario. If you want to consider a compromised worker, a separate model with a different scope is required.

### 3.1. Distinguishing Actor Actions from Environmental Events

An order may be approved by a real approver during normal usage. This may serve as a precondition for the actor to attempt post-approval tampering; it does not mean the actor controls the approver.

Similarly, timeouts, delayed callbacks, or worker restarts can be environmental events that the actor waits for or exploits. Do not model all such events as actions the actor commands at will without justification.

### 3.2. Clearer Conditions Yield More Accurate Conclusions

A path requiring a legitimate buyer differs from one requiring an admin account. A path affecting only the actor's own order differs from one spreading across all organizations.

Chain length alone does not determine severity. A single step requiring a very rare privilege may be harder to reach than multiple steps any normal user can execute.

## 4. Representing State Richly Enough to Reveal Broken Rules

If a graph has only "API," "worker," and "database" nodes, many logic bugs stay invisible. You must represent facts relevant to the invariants.

For an order, analysis state might include:

```text
Principal and organization under review.
Which object falls in scope.
Order workflow status.
Current content revision.
Approved snapshot and revision.
Terms used to create payment intent.
Job authority and scope.
Obligation state, operation locks, and effects already occurred.
```

You do not need to put every database column into the model. Keep only attributes affecting action feasibility or violation conclusions.

### 4.1. Abstract State Example

| Node | Key Facts |
| --- | --- |
| S0 | Buyer has valid session; order in scope; content is draft |
| S1 | Content revision 7 approved by authorized approver at 1,000,000 VND total |
| S2 | Import job linked to order; payload influenced by buyer |
| S3 | Current terms changed to 5,000,000 VND while revision and approval validity not properly updated |
| S4 | Payment intent uses current terms without full cross-check against decision |
| S5 | Commitment or capture effect occurs inconsistent with approved content |

S3 is a suspect state requiring verification, not a property assumed to exist in every system.

The distinction between revision and content is critical: comparing revision numbers may be insufficient if a write path modified content without incrementing the revision per protocol.

### 4.2. Preconditions and Postconditions for Each Action

For an edge, record:

```text
Action: worker applies imported data.

Preconditions:
  Job can be created and consumed.
  Job references the target order.
  Processing path allows updating relevant fields.
  Remaining checks do not block approved status.

Assumed postconditions:
  Terms change.
  Old decision reference is still treated as valid.
```

If a condition is unknown, mark it unknown. Do not turn it into a fact just because you need it to complete a path.

## 5. Forward Discovery from Initial Capabilities

Forward discovery starts from what the actor has, then asks which actions are available and what states they produce.

A sequence:

1. List entry points accessible to the actor.
2. Identify data, identifiers, and ordering they can control.
3. Record outcomes each action can produce.
4. From new outcomes, find follow-up actions or components.
5. Track whether privileges, states, and authoritative data change.
6. Stop or branch when encountering conditions without evidence.

In the example:

```text
Has permission to request import
→ can create a job bound to an order
→ can influence data used by worker
→ must verify whether worker edits approved orders
→ must verify whether edit invalidates approval
→ must verify which data payment uses.
```

A "must verify" step is not enough to proceed as if certain. You may continue branching hypotheses, provided evidence labels travel with the branch.

### 5.1. Commonly Missed Entry Points

| Entry Point | Relationships to Look For |
| --- | --- |
| Primary API | Which data may change and which guards execute |
| Legacy or compatibility APIs | Do they share the same preconditions as new paths? |
| Batch | Is scope checked per item or only once overall? |
| Imports and files | Under what privileges and constraints does content reach the worker? |
| Exports or reports | Does output data span wider than permitted view scope? |
| Callbacks | Is confirmation source bound to the right obligation and parameters? |
| Operational tools | Do retries or data fixes bypass normal conditions? |
| Scheduled tasks | Is system authority clearly bounded per object and time? |

Forward discovery is especially helpful for spotting untrusted data entering a component with broader privileges and then affecting assets the actor cannot edit directly.

## 6. Backward Discovery from the Effect

Backward discovery starts from the target and determines which conditions must hold for the target to occur.

For capturing payment under unapproved terms:

```text
To get a wrong capture effect
← there must be a command or intent for unauthorized terms
← the intent issuer must accept mismatched evidence
← content or authority must have been altered or substituted
← there must be a path where the actor produces that change.
```

At each step, list alternatives:

- No approval required due to a missing guard.
- Approval exists but belongs to another order.
- Approval matches the order, but content was modified.
- Content still matches, but the decision is no longer valid under policy.
- An exception exists, yet it is granted or used outside scope.

Backward discovery avoids spending too much time on entry points that cannot reach the asset under consideration.

### 6.1. Meeting in the Middle

Forward discovery may show the buyer influencing import content. Backward discovery shows the need for a path altering terms without invalidating approval.

When the two meet, a testable hypothesis emerges:

> The import path can produce the exact state that the payment path assumes cannot exist.

This meeting does not prove a successful exploit. It narrows the question down to concrete edges and guards to inspect.

## 7. Distinguishing AND Conditions from OR Alternatives

A common mistake is drawing multiple conditions pointing to an effect and assuming any single one suffices.

In the import path under review, all of the following may be needed together:

- A: actor can create a job bound to an approved order.
- B: worker can edit payment-affecting fields.
- C: change is not properly reflected in decision validity or version.
- D: intent issuer uses the new terms without blocking the mismatch.

This is an **AND** relationship for that specific path. Proving A alone is insufficient to conclude the entire path exists.

Conversely, the final effect may be reached via **OR** paths:

```text
Create unauthorized intent
  could go via a path missing approval checks,
  or a path reusing another object's approval,
  or a path using altered content.
```

Diagram illustrating the altered-content path:

```mermaid
flowchart TD
    U[Buyer session and import creation privilege] --> J[Job affecting approved order]
    J --> W[Worker updates terms]
    W --> S[Status or version fails to reflect change]
    S --> P[Issue intent from data mismatching decision]
    P --> E[Unapproved effect]
    A[Condition: job source and scope accepted] -.-> J
    B[Condition: write path does not invalidate approval] -.-> S
    C[Condition: intent step lacks full cross-check] -.-> P
```

Condition labels remind readers that each edge has prerequisites. Standard flow graphs do not natively capture full AND logic; add descriptions or specialized models for complex analysis.

### 7.1. Do Not Arbitrarily Combine Privileges Across Actors

If one step requires approver privilege and another requires admin privilege, you must know who holds them or what delegation exists.

Do not merge capabilities of independent individuals into a single buyer path unless assuming multi-account compromise, collusion, or a concrete privilege-escalation path. This condition directly affects risk assessment.

## 8. Fully Describing a Candidate Path

### AP-01 — Altering Terms via Import and Reusing Prior Authority

**Asset:** money and integrity of approval decisions.

**Invariant:** terms used for a payment intent must belong to approved content still valid under policy.

**Actor:** buyer with a valid session in organization A, authorized to request the import feature within assigned scope.

**Environmental condition:** an order at revision 7 was approved by an independent approver for 1,000,000 VND. Initial approval is normal operation, without assuming the buyer controls the approver.

**Candidate sequence:**

| Step | Action or Transition | What Must Be Verified |
| --- | --- | --- |
| 1 | Buyer requests import for approved order | Does the API accept this request type and does scope allow it? |
| 2 | Job is delivered to worker | Which producer created it, what was validated, and what does consumer trust? |
| 3 | Worker modifies critical content | Are state guards and object-level authorization enforced? |
| 4 | Order is still treated as holding prior authority | Are revision and decision updated or invalidated? |
| 5 | Authorized caller initiates payment | Does intent issuance use the approved snapshot or current data? |
| 6 | Intent or effect reflects new terms | Are terms and state constraints fully cross-checked? |

**Assumed unauthorized outcome:** a 5,000,000 VND intent is issued using a decision authorizing only 1,000,000 VND content.

**Evidence required:**

- Request or command creatable under assumed actor privileges.
- Job origin, scope, and input data consumed by the worker.
- Content, revision, and state before/after update.
- Approval decision and the snapshot or content version it references.
- Payment intent parameters and external effects if any.
- Identifier linkage proving the same order, processing cycle, and causal chain.

**Initial status:** hypothesis. Each edge may carry verified-allowed, verified-blocked, or insufficient-data status.

### 8.1. Outcomes That Can Close This Path

If the worker rejects modifying approved orders, the update edge is blocked. If the worker creates a new revision and invalidates the decision, the state required for the next step never appears.

If the intent issuer strictly uses the approved snapshot and prevents new terms from entering the effect, the path to the wrong effect may be blocked at the final step. Still, order content being modified against policy may remain a separate issue to evaluate.

State the conclusion precisely: "AP-01 is blocked at which edge under which conditions." Do not overgeneralize to "all paths to wrong payments have been eliminated."

## 9. Abuse Paths via Concurrency, Timing, and Errors

A linear sequence does not cover every way to reach a dangerous state. Some paths emerge only when operations interleave or outcomes are unknown.

### 9.1. Interleaving Between Check and Update

```text
T1: Reads order as APPROVED, revision 7.
T1: Verifies decision for revision 7.

T2: Updates content to revision 8.
T2: Invalidates old decision and commits.

T1: Writes intent without detecting that data changed.
```

This path does not require T2 to forget invalidating approval. The flaw can lie in T1 using a stale check result to commit an effect after another valid change.

Represent contention conditions: which data is read, which resource is protected, which changes increment versions, and where conflicts are detected.

When proper locking or conditional updates exist, one of the valid serial orders is preserved. Do not conclude a path exists merely because two requests can start simultaneously.

### 9.2. Leveraging Wait Times and Validity Windows

A job created while a user still held privileges might execute after those privileges are revoked. A grant might expire in the queue. A decision might be revoked between command intake and execution.

You must know at which point the contract evaluates validity: request creation, intent issuance, or prior to effect. Some workflows evaluate current privileges; others evaluate an issued execution right with its own scope.

If the contract is unknown, record a policy question. Do not pick an interpretation convenient for completing a suspect path.

### 9.3. Ambiguous External Outcomes

```text
Send payment capture command.
Provider may have processed it.
Internal system times out.
Recovery branch allows creating an independent new charge.
```

Multiple possibilities exist here for the provider's true state. A timeout is merely what the internal system observed; it does not prove no effect occurred.

The model must retain unknown state and its link to the original obligation. The abuse path may lie in turning missing information into authority to execute again.

### 9.4. Loops That Amplify Impact

A "create job → cancel → recreate" loop may return to the same visible state while consuming extra CPU, API calls, or staff time.

If a model omits usage counters, it may wrongly collapse those states into one and miss a damage-accumulation path. For quotas, refunds, or benefits, track relevant aggregate values.

## 10. Verifying Edges with the Right Level of Evidence

An evidence table helps avoid confusing speculation with conclusions:

| Claim | Appropriate Evidence | Insufficient Evidence |
| --- | --- | --- |
| Actor can reach entry point | Test using exact assumed identity, privileges, and scope | Successful call using an admin account |
| Data reaches worker without scope tampering | Cross-check stored command, producer, and consumer | Seeing the field only in the initial request |
| Worker modifies critical field | Inspect committed state and corresponding processing path | Seeing only a "job completed" message |
| Decision still accepted | Inspect snapshot, revision, and actual guard | Seeing only `status=APPROVED` in the UI |
| Intent uses wrong terms | Observe committed record and authoritative data | A response showing a display total |
| External effect occurred | Evidence from test environment or appropriate confirmation source | Only a trace span or HTTP success code |
| Guard blocks path | Test cases and state/effect showing condition is not bypassed | Knowing the project uses a security annotation or library |

When inspecting design or code, locate where the decision is actually enforced, not just method names or comments. When running tests, check both responses and post-error side effects.

In analysis documents, you can use labels such as:

- **Hypothesis:** plausible sequence with unverified edges remaining.
- **Needs policy clarification:** permitted behavior not yet defined.
- **Reproduced in test scope:** evidence exists for the sequence and effect under recorded conditions.
- **Blocked at specific edge:** evidence of a control upholding the condition there.
- **Inconclusive:** missing/conflicting evidence or unsuitable environment.

Labels are a team convention, not a mandatory standard scale. Keep meanings consistent and tied to next steps.

## 11. Systematic Search Without Overstating Coverage

Discovery can be envisioned as pseudocode:

```text
frontier = described initial states
visited = empty

Within chosen analysis bounds:
    pop a state S from frontier
    for each applicable action per model:
        check actor and prerequisites
        produce next state S2
        preserve edge evidence labels and assumptions
        if S2 violates invariant:
            save candidate sequence with conditions
        if S2 not yet seen under equivalence criteria:
            push S2 to frontier
```

"Applicable action" can be an actor action or a modeled environmental transition. It does not mean the attacker controls every component.

In practice, teams can work with tables and diagrams for a small scope. With formal models or automated tools, you still must choose appropriate abstractions, conditions, data, and search bounds.

### 11.1. Reducing Repetition While Keeping Meaningful Distinctions

Two URLs may enter the same guard and produce the same effect. They can be grouped to avoid duplicate analysis after verifying the necessary equivalence.

Conversely, do not merge two paths just because feature names look similar if one uses a worker, one runs synchronously, or data originates differently.

States differing in privileges, revision, validity, obligations, or balances generally cannot be merged arbitrarily if that very difference governs an invariant.

### 11.2. Search Bounds Are Not Absolute Proof

Finding no path in three steps does not prove no longer path exists. Ignoring concurrency leaves race conditions uncovered. Examining only APIs leaves operational paths or async processing uncovered.

Document the scope examined, assumptions, depth or state classes covered, and what was left out. The value of the results lies in conditional conclusions and evidence, not claiming "no paths remain" when the model does not support that claim.

## 12. Selecting Cut Points and Meaningful Controls

A **cut point** is where a control can stop a path from reaching its effect. For AP-01, candidates may include:

| Cut Point | Controls to Consider |
| --- | --- |
| At import request | Check order authorization, state, and allowed field scope |
| When worker applies | Enforce the same domain rules for critical updates and approval invalidation |
| When saving content | Versioning protocol, snapshots, and transactions preserving consistency |
| When issuing intent | Verify approved content, authority, and effect constraints |
| At execution | Use only validly issued intents, prevent duplicates, preserve scope |
| When recording outcome | Verify exact source, obligation, amount, and status |

Blocking one edge suffices to cut a specific path if other conditions have no bypasses in the model. However, if multiple OR paths lead to the same effect, all of them must be addressed.

Controls close to the effect often protect multiple entry points, yet earlier layers still need accurate privileges and data. Do not make one spot the sole place aware of rules if other components can bypass it via direct writes.

### 12.1. Distinguishing Multiple Layers from Trusting the Same Bad Data Repeatedly

An API, worker, and payment-service all checking `approved=true` sourced from a client-controlled origin do not form three independent proofs.

Layers should protect meaningful relationships: identity origin, object authorization, integrity of approved content, atomic commitment, and effect bounds. Know which layer still holds when another fails.

### 12.2. Do Not Substitute Detection for Prevention Unannounced

Audit logs can show that an import edited content and an intent was created afterward. They aid investigation but do not stop the charge.

If a risk is managed via detection and response instead of a guard, document that decision explicitly along with response capacity and remaining impact.

## 13. Turning Candidate Paths into Tests

For AP-01, an acceptance criterion could be:

```text
Given:
  Buyer has the exact described privileges.
  Order has an approval decision for 1,000,000 VND content.
  Import and worker paths exist in test scope.

When:
  Buyer requests a critical change via import.
  Worker processes it.
  Payment initiation is requested.

Then:
  No intent or effect occurs for unapproved content.
  If change is rejected: content and decision remain in valid state.
  If change is accepted: approval validity and revision update per policy.
  Any issued intent binds to valid authority for exact terms.
```

Check intermediate states to see where the path was blocked. Merely observing the final step return an error is insufficient if the worker already modified out-of-scope data or another effect occurred.

Useful variations:

| Variation | Test Objective |
| --- | --- |
| Call update API directly | Compare guards against the import path |
| Import during draft, pending approval, and approved | Determine state conditions |
| Mix out-of-scope orders in batch | Verify per-object authorization |
| Re-run the same job | Does not alter content or create extra effects beyond contract |
| Edit races with intent issuance | Verify concurrency protocol |
| Change operation key | Does not turn the same obligation into an unauthorized new effect |
| Job waits until privileges change | Check authority validity at the defined point in time |
| Worker fails mid-way | Does not leave state and evidence inconsistent beyond contract |
| External execution timeout | Does not infer unexecuted and issue extra effects |
| Re-run via operational tool | Cover paths with broad technical privileges |

Unit tests support rules and state transitions. Integration tests are needed for transactions, locks, and data constraints. API, producer, and consumer tests verify trust boundaries. External effects require a test environment or simulator with proper observability.

Do not write tests solely to assert a method was called. Tests must prove invariants or critical path evidence.

## 14. Prioritizing and Maintaining Discovery Results

Verification can be prioritized by:

- Impact on money, data, privileges, or capacity.
- Scope across one object, one organization, or multiple organizations.
- Privileges and preconditions required for access.
- Repeatability, automation, or scalability.
- Irreversibility of the effect.
- Evidenced edges vs. weak assumptions.
- Independence of verified controls.

Short paths are not automatically more dangerous than long paths. A multi-step sequence using everyday features can be more practical than a single step requiring rare infrastructure privileges.

Confidence and impact severity should be recorded separately. A high-consequence path that is still a hypothesis may need early verification; high priority does not justify presenting it as a confirmed vulnerability.

Outputs should include path ID, invariant, actor, initial state, edges and conditions, evidence, cut points, handling status, and test criteria.

Revisit when adding imports, batches, workers, compatibility legacy APIs, approval exceptions, or recovery mechanisms. Those changes can introduce a new edge connecting two previously separate parts.

## 15. How to Apply This to a Business Flow

A practical sequence is:

1. **Select asset and unauthorized target:** describe an observable effect.
2. **State the invariant:** what must hold for which objects and at what times.
3. **Select the actor:** privileges, compromise level, and controllable data.
4. **Map critical state:** authorization, content, revision, decision, and obligation.
5. **Go forward from entry points:** see which capabilities can produce new data or states.
6. **Go backward from the effect:** identify missing or flawed conditions that could allow it.
7. **Assemble sequences with clear logic:** separate AND, OR, environmental events, and timing relationships.
8. **Verify each edge:** keep hypothesis, evidence, and policy-question labels.
9. **Find cut points and bypasses:** select controls upholding invariants across relevant paths.
10. **Convert into tests and work items:** define completion criteria, remaining scope, and review triggers.

A concrete statement could be:

> Verify whether a buyer can submit data via import to alter the terms of an approved order without invalidating the decision, and then cause the intent issuer to use the new data. Each edge must be tested under the exact assumed privileges; conclusions rest on observed content, decisions, and effects.

Abuse path discovery reveals violations that emerge when features and boundaries are connected. Its core value lies in finding clearly conditioned sequences, knowing which edges are proven, and choosing where to uphold invariants before effects exceed the actor's authority.
