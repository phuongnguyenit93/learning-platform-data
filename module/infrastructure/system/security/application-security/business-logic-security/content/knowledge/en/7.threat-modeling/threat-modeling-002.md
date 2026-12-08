# Attacker Goal Analysis

## 1. Starting from the Outcome the System Must Prevent

In the **Threat Modeling** chapter of the **Business Logic Security** module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`), **attacker goal analysis** is the practice of identifying the rule-violating outcome an actor wants to achieve, then analyzing the paths that can lead to that outcome.

In a business application, an abuser may use valid accounts and normal features. What they want to achieve may be:

- Receiving benefits beyond the granted allowance.
- Confirming content that has not been approved.
- Transferring funds or goods to a target outside the approved decision.
- Performing actions on another tenant's resources.
- Distorting reputation or trust scores.
- Hoarding resources so others cannot use them.

Technical labels like "race condition," "parameter tampering," or "replay" help describe mechanisms, yet they do not clearly state business impact.

Instead of stopping at:

```text
There might be a race condition at checkout.
```

ask:

```text
What outcome does the abuser want?
What are their initial privileges and conditions?
If that outcome occurs, which invariant is broken?
Which branches can lead to that outcome?
What observation is sufficient to conclude the goal was reached?
```

Goal analysis helps select the right threat model scope, avoiding mere lists of technical bugs or protecting only one endpoint while another path still leads to the same consequence.

## 2. Distinguishing Goal, Capability, Path, and Technique

| Concept | Question | Example |
| --- | --- | --- |
| Goal | What outcome does the actor want? | Receive a one-time benefit on two different orders |
| Asset | Which value is affected? | Promotional entitlement and campaign budget |
| Initial capability | What are they currently allowed to do? | Create and pay for their own orders |
| Precondition | What must exist to attempt the path? | Account eligible for the campaign |
| Attack path | What sequence of actions leads to the goal? | Create two orders then apply the benefit concurrently |
| Technique | Which mechanism supports the path? | Exploiting non-atomic check and update |
| Assumed weakness | Which guarantee is the system missing? | Not reserving the benefit when accepting usage |
| Proof of success | What shows the consequence actually occurred? | Two orders with confirmed benefit-applied outcomes |

One goal can have multiple paths. One technique can serve multiple goals.

For example, replay can cause duplicate payment capture, inflate review counts, or create multiple reservation records. Sharing the same mechanism does not make the assets and test oracles identical.

### 2.1. Goals Do Not Necessarily Require High Privileges

A buyer may be unable to modify the database, lack admin privileges, and be unable to impersonate an approver. They can still send multiple authorized commands, alter ordering, or retry during special states.

Start from realistic capabilities. If you casually grant the actor full privilege to edit data, the model may overlook the exact boundary the application is supposed to enforce.

### 2.2. Direct Goals and Supporting Goals

Example:

```text
Direct goal:
    Two orders receive a benefit granted only once.

Supporting goals:
    Make the benefit appear unused.
    Create a new execution from a retry.
    Bypass the eligibility check.
```

A supporting goal is part of a path. Achieving it does not yet prove the direct goal occurred.

Similarly, receiving an "accepted" response does not automatically prove the user received the final money, goods, or benefit.

## 3. Linking Goals to Security Objectives and Business Invariants

### 3.1. Working from the Value to Protect

You can use the chain:

```text
Asset
→ security objective
→ invariant
→ adversarial goal
→ path
→ evidence
```

Example:

| Level | Content |
| --- | --- |
| Asset | Right to use an account's promotional benefit |
| Security objective | Grant only the exact number of uses per policy |
| Invariant | Same tenant, campaign, and account have at most one confirmed benefit consumption |
| Adversarial goal | Two different orders both confirmed as receiving that benefit |
| Hypothetical path | Two uses both pass the check before the benefit is reserved |
| Evidence | Two business outcomes both proving the benefit was applied, exceeding the limit |

If policy is unclear on whether "once" is counted per account, person, business entity, or payment method, clarify that before labeling a behavior as abuse.

### 3.2. Do Not Turn a Goal into an Overly Broad Slogan

"Steal money from the system" is not specific enough to design tests. It can be decomposed into:

```text
Receive a refund exceeding the refundable amount.
Receive a discount when ineligible.
Disburse money using an old decision.
Receive the same payout twice.
Transfer funds to a recipient different from the approved one.
```

Each goal has different scope, evidence, and prevention mechanisms. Decomposition helps the development team decide on concrete controls.

### 3.3. A Goal May Involve an Action History

Some goals are expressed by a final state, such as an order confirmed with the wrong approval revision.

Other goals require inspecting history:

```text
Received the benefit twice in the same campaign,
even though the current record only shows one use.
```

If a handler overwrites the old usage with the new one, simply reading a `used = true` column can miss the violation. The oracle must rely on data capable of explaining the effects that occurred.

## 4. Example Model: One Benefit per Account and Campaign

### 4.1. Illustrative Policy

Suppose tenant T1 runs campaign C1:

1. Each eligible account receives a 100,000 VND discount on an order meeting the value threshold.
2. The limit applies per `(tenantId, campaignId, beneficiaryAccountId)` tuple.
3. Before proceeding with payment using the benefit, the system reserves the benefit for one specific order.
4. When the order's payment is confirmed successful and final conditions hold, the benefit is recorded as consumed.
5. Canceling before the payment effect may release the reservation once an outcome with sufficient certainty under the integration contract is obtained.
6. A timeout must not be interpreted as certainly unpaid.
7. In this example, a consumed benefit is not automatically reissued simply because the order is later refunded.
8. Price, discount amount, and eligibility are determined server-side.

Order value thresholds and refund policies are parts that must be specified in a real system. Here they are held steady to focus on usage-count limits.

### 4.2. Actor and Scope

Actor A:

```text
Has account B1 in tenant T1.
Can create and pay for their own orders.
Is eligible to use C1 once.
Can send concurrent requests and retries.
Has no privilege to approve exceptions, edit campaigns, or edit the database.
```

The primary goal does not assume A has multiple accounts. One person using multiple identities is a separate analysis if policy truly limits per person and has a corresponding identity-linking model.

An account-level limit cannot be described as having prevented every case where one person receives the benefit across multiple accounts.

### 4.3. Benefit Model

A simple state model:

```mermaid
stateDiagram-v2
    [*] --> AVAILABLE
    AVAILABLE --> RESERVED: Reserve for an eligible order
    RESERVED --> CONSUMED: Confirm effect and final conditions
    RESERVED --> AVAILABLE: Outcome allows release
    CONSUMED --> [*]
```

In `RESERVED`, the system must know which order holds the benefit. Release must apply to the exact reservation and version, preventing an old notification from releasing a newer reservation.

This model has no automatic `CONSUMED → AVAILABLE` edge after a refund. If another business policy permits reissuance, the policy and invariants must be updated accordingly.

### 4.4. Stating a Concrete Goal

```text
G:
There exist two distinct orders O1 and O2,
with the same tenant T1, campaign C1, and beneficiary B1,
each having a confirmed benefit-applied outcome,
while policy grants only one use for that key tuple.
```

This goal is narrower than "calling the apply coupon endpoint twice." The endpoint may legitimately be called multiple times for quoting or retries, as long as only one final benefit effect is accepted.

### 4.5. Corresponding Invariants

```text
confirmedBenefitConsumptionCount(T, C, B) <= 1

An active reservation binds to only one order under the model.

A benefit consumption outcome must bind to:
    the right tenant,
    the right campaign,
    the right beneficiary,
    the right order and eligible payload.
```

The count must reflect confirmed business effects in history per policy, not merely the number of records remaining after an update or deletion.

## 5. Defining Capabilities and Assumptions Before Building Paths

### 5.1. Using a Concrete Actor Profile

| Component | Actor A in Example |
| --- | --- |
| Identity | Authenticated account B1 |
| Scope | Tenant T1, orders owned by B1 |
| Privileges | Create orders, select eligible campaign, initiate payment |
| Choosable data | Products, valid quantities, and command submission timing |
| Scheduling capabilities | Send concurrently, retry, wait, or replay an old command |
| Disallowed assumptions | Directly alter discount, forge payment proof, write database |
| Missing privileges | Campaign administration, exception approval, or acting on others' orders |

The ability to send multiple requests does not automatically grant the right to receive multiple benefits. This is what the business mechanism must control.

### 5.2. Separating Environmental Assumptions from Weaknesses

Example:

```text
Environmental assumptions:
    Account is eligible.
    Both orders contain valid items and meet the threshold.
    User can complete payment for accepted orders.

Weaknesses to verify:
    Benefit is not reserved atomically.
    Retries can create a new obligation.
    Unknown state is released as a deterministic failure.
```

If the account is ineligible from the start, having attempts rejected does not reveal whether the hypothesized weaknesses exist.

Conversely, if the model assumes the actor can edit all campaign records, the results may not help evaluate the boundary intended for ordinary buyers.

### 5.3. Recording Assumptions About External Systems

A payment-related path needs to know:

- Does creating an intent mean capturing funds?
- Can a pending execution be queried or canceled?
- Can a timeout outcome appear after the effect already succeeded?
- Which identifier links retries and outcomes?
- Does benefit confirmation happen before or after which external evidence?

Never assume an external API provides a property not guaranteed by the integration contract.

## 6. Building a Goal Tree with OR and AND Relationships

### 6.1. Meaning of the Two Relationship Types

**OR:** only one feasible branch is needed to achieve the parent goal.

**AND:** all listed conditions or subgoals for the branch under consideration are required together.

An illustrative tree for G:

```text
G: Two distinct orders confirmed with a one-time benefit [OR]

├─ P1: Two uses bypass concurrency control [AND]
│  ├─ Two eligible orders exist in the same benefit scope
│  ├─ Both checks see the benefit as available
│  ├─ Checking and claiming the benefit are not atomically coordinated
│  └─ Final steps do not prevent confirming both
│
├─ P2: Retry is treated as a new entitled obligation [AND]
│  ├─ A command with the benefit was accepted
│  ├─ Resubmission creates a new business object or effect
│  ├─ No independent business limit blocks the new usage
│  └─ The second obligation reaches a confirmed benefit outcome
│
└─ P3: Benefit is released while the old effect can still complete [AND]
   ├─ First order reserves the benefit and has an unresolved process
   ├─ Release logic treats timeout or cancel request as sufficient
   ├─ Second order reuses the benefit
   └─ Both processes can reach a confirmed benefit outcome
```

These are hypothetical branches, not proof that the system has bugs.

Branches may share weaknesses. Do not treat them as independent events and arbitrarily add or multiply probabilities.

### 6.2. A Diagram for Team Discussion

```mermaid
flowchart TD
    G[Two orders receive a one-time benefit]
    G --> OR{OR}
    OR --> P1[Concurrent processing]
    OR --> P2[Retry creates new obligation]
    OR --> P3[Premature release while outcome unknown]
    P1 --> A1{AND}
    A1 --> A11[Both see available]
    A1 --> A12[Missing coordination when claiming]
    A1 --> A13[Reach two confirmed outcomes]
    P2 --> A2{AND}
    A2 --> A21[Old command not recognized]
    A2 --> A22[Business limit does not block]
    P3 --> A3{AND}
    A3 --> A31[Old effect can still succeed]
    A3 --> A32[Benefit reissued to new order]
```

The diagram shows only goal structure. To verify concurrency or timeouts, you need execution schedules and data at each step.

### 6.3. AND Does Not Automatically Describe Chronological Order

A branch having conditions A, B, and C does not imply A happens before B.

For P3, order matters:

```text
Reserve for O1
→ start effect
→ outcome unknown
→ improper release
→ reserve for O2
→ both complete under the hypothetical bug branch
```

Reversing the order can produce completely valid behavior. Therefore, attack trees must be paired with narratives or timelines for state-dependent branches.

## 7. Analyzing Each Path to the Goal

### 7.1. P1 — Gap Between Checking and Claiming the Benefit

A hypothetical schedule:

| Step | Process O1 | Process O2 |
| --- | --- | --- |
| 1 | Read AVAILABLE | |
| 2 | | Read AVAILABLE |
| 3 | Eligibility check passes | |
| 4 | | Eligibility check passes |
| 5 | Record usage or start payment with benefit | |
| 6 | | Record usage or start payment with benefit |
| 7 | Reach final outcome | Reach final outcome |

The core question is which mechanism turns "benefit still available" into an exclusive right for one order.

An input check or reading a `used = false` flag is not enough. You must inspect which transaction, lock, conditional update, or constraint actually resolves contention.

However, two requests passing the quoting step does not yet prove G. You must trace whether the final step blocks one order and whether any effect occurred before blocking.

### 7.2. P2 — Mistaking a Resubmission for a New Business Request

A hypothetical schedule:

```text
1. Command K creates O1 or a usage is accepted.
2. System commits, but the response is lost.
3. Client resends the same command.
4. System creates O2 as a new request.
5. Benefit limit does not block O2.
6. Both orders reach confirmed benefit outcomes.
```

This path requires analyzing both idempotency and business limits.

If you only fix handling for the same key K, the actor can still send a new command with a different key. If a proper atomic business limit exists, a retry creating an extra object may cause a different bug without necessarily reaching G.

A good goal analysis never attributes to a control more protection than the guarantee it actually provides.

### 7.3. P3 — Releasing Before Knowing the Old Effect Safely Terminated

A subtler scenario:

```text
1. O1 reserves the benefit.
2. Payment command for O1 is sent externally.
3. Connection times out; whether funds were captured is unknown.
4. Application releases the benefit as if O1 definitively failed.
5. O2 reserves and uses the benefit.
6. O1's successful outcome is confirmed later.
```

If both complete and receive the benefit, G can occur even though each `AVAILABLE` to `RESERVED` transition was properly locked.

The weakness lies in the condition **allowed to release**. Simply adding locks or a unique constraint on a current record does not prove the benefit lifecycle is sound.

Reservation TTL requires the same reasoning. An internal timeout expiring does not prove an external effect can no longer succeed.

### 7.4. Finding More Paths Across Other Channels

After analyzing the main API, ask:

```text
Does the batch ordering flow apply the same benefit?
Does a legacy endpoint bypass reservation?
Can a recovery job recreate effects without scope?
Can support tools set AVAILABLE directly?
```

These questions generate new branches when architecturally grounded; they are not conclusions that every channel is buggy.

## 8. Finding Defense Points That Cut the Path

### 8.1. Mapping Controls to the Conditions They Invalidate

| Necessary Branch Condition | Candidate Defense Point |
| --- | --- |
| Two processes concurrently use an available benefit | A shared coordination point for the benefit scope |
| Check and claim are separated | Transaction with lock or conditional update |
| Retry creates a new effect | Idempotency with explicit scope and command content |
| New key still creates additional benefit | Business-level limit, not only request-level |
| Release when outcome is undetermined | State machine distinguishing pending, unknown, and final failure |
| Old event affects new reservation | Bind events to matching reservationId, orderId, and version |
| Other channels bypass rules | Shared domain or application mechanism across all relevant paths |
| Wrong object or tenant mapping | Object-level authorization and scoped data binding |

A shared defense point can block multiple branches. There are also branches requiring multiple coordinated mechanisms.

### 8.2. Unique Constraints Must Match What Is Protected

A unique key on `(tenantId, campaignId, beneficiaryId)` on an entitlement object can help maintain a single coordination point for the benefit.

Yet having a single record does not mean only one historical effect occurred. If the same record is transitioned from `CONSUMED` back to `AVAILABLE` against policy, it can still serve multiple orders.

You must also inspect:

```text
Uniqueness of the entitlement management object.
Correctness of state transition edges.
Binding to order and reservation.
Uniqueness of the business effect.
Historical data sufficient to detect reuse.
```

### 8.3. Do Not Defer Checks Until After Irreversible Effects

If you only check the final quota after capturing funds or creating an obligation that cannot be rolled back by a local transaction, the system may block local state while leaving a discrepancy to resolve.

Identify which step actually reserves or consumes the benefit before permitting the corresponding effect. If a compensation workflow is necessary, model its states, conditions, and limits.

### 8.4. Verifying Controls Preserve Valid Flows

For the example policy:

```text
The first eligible order can still use the benefit.
Valid retries do not create new effects.
A verified cancellation before effect can release per policy.
Old reservations must not corrupt new reservations.
A second order after the benefit is consumed must not receive it again.
```

Blocking all cancellations or all retries may hide a branch in tests while breaking product requirements if those operations are legitimately allowed.

## 9. Turning the Goal into a Verifiable Condition

### 9.1. Stating the Goal Predicate

For goal G, you can use the predicate:

```text
goalReached(T, C, B)
=
    count of distinct orders with confirmed benefit-applied outcome
    within the same (T, C, B)
    > 1
```

The input dataset must come from an authoritative source and the system's definition of "confirmed."

Do not use request count, screen-open count, or quote-record count in place of business outcome count.

### 9.2. A Java Example for a Narrow Oracle

```java
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

final class BenefitGoalOracle {
    record BenefitScope(
            String tenantId,
            String campaignId,
            String beneficiaryAccountId) {
        BenefitScope {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(campaignId);
            Objects.requireNonNull(beneficiaryAccountId);
        }
    }

    // Input already verified as a final benefit-applied outcome.
    record ConfirmedBenefitUse(
            BenefitScope scope,
            String orderId) {
        ConfirmedBenefitUse {
            Objects.requireNonNull(scope);
            Objects.requireNonNull(orderId);
        }
    }

    static boolean goalReached(
            BenefitScope target,
            List<ConfirmedBenefitUse> evidence) {
        Objects.requireNonNull(target);
        Objects.requireNonNull(evidence);

        Set<String> orders = new HashSet<>();
        for (ConfirmedBenefitUse use : evidence) {
            if (target.equals(use.scope())) {
                orders.add(use.orderId());
            }
        }
        return orders.size() > 1;
    }
}
```

The function clearly reflects G's scope:

- Two occurrences of the same `orderId` do not yet form two distinct orders.
- Same `campaignId` across different tenants are not combined.
- Same campaign across two different accounts does not violate the example's per-account limit.

The function's input must be verified evidence. Constructing a `ConfirmedBenefitUse` record from client data does not prove the benefit was actually received.

This function also does not catch other bugs, such as the same order receiving the wrong discount amount or one person controlling multiple accounts. Each distinct goal needs its corresponding predicate.

### 9.3. Distinguishing Goal Oracles from Mechanism Checks

Mechanism checks might include:

```text
Only one active reservation per scope.
Conditional update affects exactly one row.
Retry of same command returns same result.
Old event does not modify current reservation.
```

They help explain why the system is secure or insecure. However, an individual mechanism check does not replace checking the final goal.

A single entitlement record is insufficient to prove two orders did not receive the benefit. Conversely, a second quote being created is insufficient to prove the benefit was consumed twice.

## 10. Designing Tests and Collecting Evidence by Branch

### 10.1. Test Matrix

| Branch or Boundary | Scenario | Evidence to Inspect |
| --- | --- | --- |
| Valid flow | One eligible order uses the benefit | Correct discount amount, scope, and final outcome |
| P1 | Two different commands both see benefit available | Reservation, version, and orders after commit |
| P1 | Two commands with different idempotency keys | Business limit does not depend on client key |
| P1 | Two quotes succeed but only one reaches final use | Do not mistakenly conclude G was reached |
| P2 | Response lost after commit, same command resent | No new benefit consumption created |
| P2 | Same key but changed orderId or content | Result not reused with wrong semantics |
| P3 | Timeout after external party may have executed | Benefit not reissued solely from timeout |
| P3 | Cancel request without final outcome | Do not treat cancel request as proof of cancellation |
| P3 | Verified final failure before effect | Release exact reservation per policy |
| P3 | Old release event arrives after a new reservation | New reservation not mistakenly released |
| Lifecycle | Order that used benefit gets refunded | No automatic reissue under example policy |
| Scope | Same campaign code in two tenants | Benefits and evidence separated per tenant |
| Scope | Two different beneficiaries | Independent entitlements not mistakenly blocked |
| Channels | Batch ordering or recovery job | Same limits and state machine applied |
| Partial failure | Error after partial write before commit | Reservation and order not left inconsistent |
| Recovery | Replay and reconciliation run multiple times | No additional benefit outcomes generated |

Branches need valid positive controls. A completely disabled campaign could cause every test attempt to fail without proving the mechanisms under test are correct.

### 10.2. Using Controlled Execution Schedules

For P1:

```text
1. Create benefit scope and two valid orders.
2. Bring both transactions to the chosen check point.
3. Allow the interleaving schedule under test.
4. Wait for transactions to finish.
5. Complete or simulate relevant steps within test scope.
6. Re-read authoritative data and evaluate the goal predicate.
```

Use barriers or latches to control scheduling whenever possible. Fixed sleeps do not prove two transactions crossed the exact point under analysis.

For P3, you must simulate the case where the external party received or executed the request before the response failed to arrive. A mock that always throws an exception prior to any effect does not represent that branch.

### 10.3. Collecting Evidence Across Both State and Effects

An evidence package may include:

```text
Actor identity, tenant, and permissions
Applicable campaign policy
Benefit scope and state history
OrderId and reservationId
CommandId and idempotency reference
Version at each decision
Server-accepted price and discount
Payment evidence per integration contract
Final business outcome
Related outbox, audit, or ledger entries
```

Store only necessary data and strip secrets from test reports.

If the system uses asynchronous projections, compare data at a defined consistency point. An unrefreshed screen is insufficient to prove either that two benefit outcomes occurred or that they were prevented.

### 10.4. Recording Confidence Levels of Conclusions

| Level | What Is Known |
| --- | --- |
| Hypothesis | Plausible path if certain guarantees are missing |
| Indicative signal | Supporting conditions observed, insufficient proof of final goal |
| Reproduced in scope | Goal predicate holds with credible evidence |
| Not reproduced | Tested schedules and data did not achieve the goal |
| Control verified in scope | Tested branches blocked and valid positive controls work |

"Not reproduced" does not mean all branches are impossible. "Reproduced" on one flow does not automatically prove every tenant and version is affected.

## 11. Prioritizing Goals and Paths by Practical Impact

### 11.1. Evaluating Goals Before Counting Bugs

A goal with many branches is not necessarily riskier than a goal with one direct, high-impact branch.

Consider:

| Factor | Question |
| --- | --- |
| Affected value | Which money, privilege, data, resource, or reputation? |
| Accessibility | Can the actor attempt it with normal privileges? |
| Preconditions | Easy to set up or requires a rare state? |
| Repeatability | Across how many objects in scope can it be applied? |
| Completion likelihood | Does the path actually reach the final outcome or get blocked mid-way? |
| Detectability | Will reconciliation, audit, or alerts notice it? |
| Recoverability | Can state be fixed, compensated, and traced to the right effect? |
| Evidence | Reproduced, indicative signal, or still a hypothesis? |

Avoid assigning exact probabilities or monetary damages without supporting data.

### 11.2. Treating Motive and Cost as Hypotheses

A small benefit that is easy to repeat can be attractive. A path requiring the actor to incur substantial cost may have a different motive, such as draining a budget or causing disruption.

However, do not dismiss a goal just because you think users "probably wouldn't do that." Judgments about motive must be paired with verifiable capabilities and impact.

Likewise, do not assume every user sending repeated requests is intentionally abusing the system. Retries and network errors can produce the exact same schedule. Controls must preserve the rules in both cases.

### 11.3. Balancing Safety and Progress

Holding a reservation while the outcome is unknown prevents granting a benefit twice. Without reconciliation or handling expired pending states, users may have their benefit stuck for too long.

That is a separate operational goal to analyze:

```text
Safety:
    Do not reissue while an old effect can still consume the benefit.

Progress:
    Undetermined states are verified,
    recovered, or escalated to incident handling per process.
```

Do not solve progress by assuming timeouts are failures. You need a mechanism to clarify outcomes and handle unrecoverable cases.

## 12. Common Mistakes in Goal Analysis

| Practice | Why It Falls Short | How to Clarify |
| --- | --- | --- |
| Writing "exploit API" as the goal | Hides asset and rule-violating outcome | State the policy-violating state or effect |
| Starting from tools or techniques | May find only one class of paths | Start from outcomes, then decompose mechanisms |
| Treating any successful request as attack success | Accepted, pending, and final effect mean different things | Base the oracle on business evidence |
| Assuming actor has database write access | May exceed realistic capabilities being modeled | Specify initial privileges and scope |
| Using account-based limits to make per-person claims | Two identity concepts are not equivalent | Define beneficiary and identity-linking capability |
| Drawing AND without noting ordering | Misses schedules the path requires | Add timelines or narratives |
| Checking only the main API | Other channels can produce the same outcome | Trace all paths to assets and effects |
| Adding only idempotency | Actor can use a new command or key | Enforce business-level limits too |
| Adding only a unique key | Lifecycle may still reissue improperly | Inspect state transitions and effect history |
| Using current logs as total evidence | Logs may miss steps or fail to prove commit | Link authoritative data, decisions, and outcomes |
| Summing probabilities of dependent branches | Produces ungrounded certainty | Record dependencies and prioritize from real data |
| Treating a tree as permanently complete | Features and authority evolve | Update when architecture or policy changes |

## 13. Updating Goal Analysis When the System Changes

The following changes can open or close paths:

- Allowing split payments or stacking multiple promotions.
- Adding pending states and queue-based processing.
- Changing cancellation, refund, or benefit-reissue policy.
- Adding admin tools or batch endpoints.
- Changing identity sources, membership, or beneficiary definitions.
- Moving data to another service.
- Adding caches, projections, or recovery mechanisms.
- Changing idempotency and confirmation contracts of external integrations.

When changes occur, review both goals and predicates. If policy allows reissuance after a specific cancellation type, do not keep an oracle saying "once in entire history" and flag every valid reuse as a bug.

Conversely, if only the UI changes while the server-side goal predicate and paths remain unchanged, there is no basis to conclude the goal has been prevented.

A valuable goal analysis must connect:

```text
Goal
→ invariant
→ branch
→ guard or mechanism
→ test
→ evidence
→ open questions
```

This linkage lets a policy or data-flow change immediately highlight which parts require review.

## 14. Goal Analysis Record Template

```text
Goal ID and name:
System scope and version:

Asset:
Security objective:
Business policy:
Related invariants:

Actor:
Identity and scope:
Initial privileges:
Controllable data and timing:
Disallowed capability assumptions:

Rule-violating outcome to achieve:
Goal predicate:
Authoritative evidence source:

Supporting goals:
OR branches:
AND conditions per branch:
Required ordering or concurrency schedule:
Trust boundaries crossed:

Environmental assumptions:
Hypothesized weaknesses:
Other channels leading to the same outcome:

Candidate defense points:
Branches blocked by each mechanism:
Valid flows that must still work:

Tests and positive controls:
Observed results:
Confidence level:
Proven impact and conclusion limits:
Open questions:
Triggers requiring re-analysis:
```

For campaign C1, the final evaluation must answer one concrete question: can the same account B1 in tenant T1 cause two different orders to be confirmed with a one-time benefit, and what evidence explains that conclusion?
