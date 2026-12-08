# Emergency action definition — Defining emergency actions in business operations

## 1. What is an emergency action?

In the **Emergency Actions** chapter, an emergency action is a **business command defined and authorized under a dedicated policy**, used when rapid intervention is needed to limit damage or sustain an essential function. This command may shorten or replace a step in the normal flow, but it must still have a clear actor, scope, execution conditions, effect, and audit trail.

For example, when detecting that the system is generating duplicate fulfillment orders, the on-call operator may be permitted to pause accepting new fulfillment orders at a specific warehouse without waiting for two prior approvals. The policy can defer the second confirmation step to post-execution review, while still requiring actor authentication, verification of the exact warehouse, recording of a reason, and persistence of a single effect.

Emergency status cannot be defined merely by a `emergency=true` flag, an `ADMIN` role name, or a reason input field. If those inputs disable all checks, the system has created a business logic bypass that users can actively exploit.

This lesson focuses on the executable definition of an emergency action, within the scope of protecting business invariants, state machines, object-level authorization, transactions, idempotency, and logic attack testing. The policies and time limits in the examples are hypothetical for software design purposes.

After this lesson, learners can:

- Distinguish emergency actions from administrative operations and emergency access grant mechanisms.
- Accurately describe trigger conditions, scope, and permitted exceptions.
- Identify invariants that must still hold when an approval flow exception applies.
- Separate emergency authority duration from the lifetime of the business effect.
- Design the lifecycle, atomic execution, deduplication, and post-execution review.
- Construct test scenarios to prevent turning an exception into permanent privilege.

## 2. Distinguishing easily confused concepts

| Concept | Role | Example |
| --- | --- | --- |
| Normal administrative operation | Perform work under regular permissions and procedures | Update configuration within an approved change |
| Emergency action | Create a specific business effect under an incident policy | Pause new fulfillment orders for a warehouse generating duplicate orders |
| Emergency access grant, often called break-glass access | Grant a restricted permission to handle an incident when special conditions are met | Grant the on-call operator permission to use the pause command within a short window |
| Operational kill switch | Technical mechanism to enable or disable a behavior | A gate that stops accepting new fulfillment orders |
| Incident response process | Coordinate detection, intervention, recovery, and evaluation | Confirm the incident, stop generation, handle duplicate orders, reopen under control |

An emergency action may use pre-existing on-call permissions without granting additional break-glass access. Conversely, being granted emergency access does not mean being allowed to perform all administrative actions. An operational switch is only one way to implement an effect; it does not describe who may turn it on, when it may be turned on, or when it may be reopened.

These distinctions help avoid overly broad designs such as “when an incident is open, all checks are bypassed”. Incident status is only one input to the policy, and does not automatically become a source of unlimited authority.

## 3. What components does a complete definition need?

A useful definition must be clear enough for the backend to decide whether to allow or deny, and for a later reviewer to explain that decision.

| Component | Content to specify |
| --- | --- |
| Identifier and version | Which action, and which policy version applies |
| Purpose | Which damage or risk must be blocked, and what the desired outcome is |
| Trigger conditions | Which incident status, object type, and signals qualify |
| Authorized actor | Who has permission to trigger or use it; whether additional authentication assurance is required |
| Object scope | Specific tenant, warehouse, project, resource, or object set |
| Preconditions | Which state and data must still be valid at the execution point |
| Permitted exception | Exactly which check or step is replaced or deferred |
| Protected invariants | Conditions that must not be violated when creating the effect |
| Effect | Specific data change or state transition, including its boundaries |
| Authority lifetime | From what time to what time an authorized user may initiate new actions |
| Duplication and contention | How to handle retries, concurrent actors, and conflicting commands |
| Audit and post-execution review | What evidence must be stored, who evaluates it, and how findings are handled |
| Recovery | Conditions and authority to execute follow-up actions or reopen |

Do not simply write “approval may be skipped in an emergency”. State it explicitly, for example: “an eligible on-call operator may pause accepting new fulfillment orders at an affected warehouse; only the second pre-execution approval step is deferred to post-execution review; no permission is granted to cancel already executed orders or modify inventory figures”.

The reason and incident ID aid traceability but do not by themselves prove the caller is authorized. The backend must verify that the incident exists, belongs to the appropriate scope, is in a state recognized by policy, and has a valid relationship to the target object.

## 4. Definition example: pausing new fulfillment orders at a warehouse

### 4.1. Context and objective

Suppose tenant T1 has warehouse W1. A confirmed incident I is generating duplicate fulfillment orders. The intervention objective is to **prevent new fulfillment decisions** for W1 in the orchestration system, so the response team can investigate and stop further damage.

The action is identified as `PAUSE_NEW_FULFILLMENT`. It does not mean recalling parcels already in transit, canceling all old orders, or adjusting shipped inventory counts. Those outcomes require separate actions and corresponding evidence.

### 4.2. Illustrative contract

```text
Policy: emergency.pause-new-fulfillment
Version: 1
Action: PAUSE_NEW_FULFILLMENT

Trigger:
  Incident is verified as generating duplicate fulfillment orders.
  Incident still permits intervention and relates to the exact warehouse.

Actor:
  On-call operator granted containment permission for that tenant and warehouse.
  Authentication session meets the level required by policy.

Scope:
  One specific tenant and one specific warehouseId.

Allowed exception:
  Second approval may be deferred to the post-execution review step.

Protected conditions:
  Do not bypass authentication, scope checks, effect uniqueness, or mandatory audit.
  Do not alter inventory or delete business evidence to execute the pause command.

Effect:
  Set the warehouse's gate for accepting new fulfillment decisions to PAUSED.

Authority lifetime:
  Intervention authority is granted for at most 10 minutes in this example.

Effect lifetime:
  The gate remains PAUSED until a valid RESUME command is executed.

Review:
  Create a post-execution review obligation and effect reference within the same execution.
```

This is an illustrative specification, not the configuration syntax of any library. A real definition must also specify how objects are verified, allowed states, and the system's concrete authentication level.

### 4.3. Authority expiration does not mean automatically reopening operations

The 10-minute authority limits the window for creating **new actions**. Once that window ends, the on-call operator cannot continue using the old grant to pause additional warehouses or execute other commands.

The created effect has its own lifecycle. If the gate automatically reopens solely because the grant expired while the incident has not been resolved, the system may resume generating duplicate orders. Therefore, the example requires an independent `RESUME_NEW_FULFILLMENT` command with its own preconditions and authority.

A system may design a temporary measure that auto-expires if business rules require it. In that case, the auto-recovery effect, safety conditions, and handling when the incident is still ongoing must be explicitly specified. Do not infer that behavior from the authority TTL.

## 5. Bounded exceptions and preserved invariants

### 5.1. Exceptions must be explicitly named

In the example, the exception is **deferring the second approval**. This is different from the following behaviors:

- Self-declaring operator permissions or tenant in the request body.
- Selecting a warehouse unrelated to the incident.
- Using the same authority to change prices, assign roles, or modify inventory.
- Skipping audit, deleting history, or turning a duplicate request into a new effect.
- Changing the incident or scope after receiving approval without re-checking.

Policy should represent exceptions using a published set of values, such as `DEFER_SECOND_APPROVAL`. Do not accept a free-form list like `skipChecks=["authorization", "audit"]` from the client.

### 5.2. Example invariants

```text
Every action has a real actor, incident, tenant, and authorized warehouse.
Only actions present in the definition and grant scope may be applied.
No new fulfillment decisions are accepted once the PAUSED gate takes effect.
Do not create two effects for the same business intent due to retries.
Every gate change can be traced back to a committed decision record.
Authority expiration or revocation is not interpreted as a command to reopen the gate.
```

Other domain data invariants also continue to apply when an action touches that domain: quantity conservation, not consuming beyond the permitted allowance, approved content matching executed content, and object-level authorization. If an adjustment operation needs to alter figures, there must be an auditable adjustment model; do not use an emergency label to write arbitrarily.

### 5.3. Emergency permission is a distinct permission, not an arbitrary union of permissions

The on-call operator might not hold the normal operational permission that the emergency action replaces. The backend must check an **explicitly granted emergency permission** for that action, rather than implicitly requiring both mechanisms or skipping all checks.

Conversely, holding a broad administrative role does not by itself prove permission to use an emergency exception. Permission to pause a warehouse also does not automatically include permission to reopen the warehouse. The scope, limits, and basis of each command must be defined separately.
