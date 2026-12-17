# What is Separation of Duties?

Imagine an internal payment system that allows the same employee to **create a transfer request, approve that request, and execute the transfer order**. Even if this employee has a valid account, signed in with multi-factor authentication, and the application has no obvious coding bugs, the system still carries risk: one person can create and self-validate a fraudulent transaction, or a compromised account can control the entire workflow.

**Separation of duties (SoD)** is a design principle that **divides potentially conflicting or high-privilege steps within the same workflow among appropriate independent principals or roles**, so that no single principal can unilaterally complete an entire sensitive action. SoD helps prevent misconduct, reduces the likelihood of fraud, limits damage when an identity is compromised, and increases the chance of catching mistakes.

Within the *Secure Design Principles* module, SoD works alongside **least privilege, secure defaults, defense in depth, and fail-secure error handling**. To design SoD effectively, you must identify **trust boundaries** between the requester, reviewer, execution service, and data; reduce paths that can bypass approval; and assess risks starting at the architecture phase.

## 1. Why is separation of duties needed?

A sensitive workflow typically consists of multiple distinct steps. For example, a refund workflow:

1. A support agent **proposes** a refund for an order.
2. An authorized person **reviews and approves** the amount, reason, and evidence.
3. A payment service **executes** the refund strictly according to the approved details.
4. A team with independent responsibilities **reconciles or audits** the transaction.

If one principal can create, approve, execute, and delete transaction traces, technical authentication layers alone are not enough to protect the workflow.

SoD provides several distinct benefits:

| Goal | How does SoD help? | Example |
| --- | --- | --- |
| Prevent fraud | Prevents the beneficiary or requester from self-validating the request | The creator of a disbursement order cannot approve that same order |
| Reduce accidental errors | A second person reviews a high-impact decision | Another engineer reviews firewall configuration changes |
| Limit blast radius if an account is compromised | One exposed account lacks enough privilege to complete the full action chain | Losing a requester account is not enough to deploy to production |
| Improve traceability | Each step is bound to a separate identity and evidence | Audit who created, who approved, and who executed a change |
| Establish accountability | Separate owners are accountable for proposing, approving, operating, and auditing | Product owner approves scope; operations team executes |

**Important limitation:** SoD does not guarantee that fraud cannot happen. Two people may collude, one person may control multiple accounts, or an overly broad administrative account may bypass controls. Therefore, SoD must be combined with identity verification, least privilege, permission lifecycle management, technical controls, and auditing.

## 2. How does SoD differ from least privilege and dual control?

These three concepts are related but not synonymous.

- **Least privilege:** each principal has only the permissions required to complete its task. For example, a support agent has `refund.request` without `refund.execute`.
- **Separation of duties:** steps with **conflict of interest or risk** cannot be self-completed by the same principal within a controlled workflow. For example, the request creator cannot approve that same request.
- **Dual control / two-person rule:** a sensitive operation requires the participation or approval of two independent people according to defined rules. This is one way to implement SoD where consensus is required.

Two different identities in logs are not enough to prove two independent people if the same person can use both accounts. Conversely, a small organization may allow one person to hold both the *creator* and *approver* roles for **different transactions**, while prohibiting that person from approving a transaction they created. This leads to two important SoD models.

### 2.1. Static separation of duties (SSD)

**SSD** prevents a principal from being simultaneously assigned roles or permission groups defined as conflicting, even before any specific transaction exists.

Examples:

- A person granted the `payment_admin` role cannot simultaneously hold the `payment_auditor` role authorized to certify the validity of those same administrative changes.
- A production operations identity does not simultaneously hold permissions to modify audit policies and delete audit logs.
- A person with permission to configure approval rules cannot unilaterally grant themselves approval authority beyond limits.

SSD is typically enforced during **role assignment, IAM, and identity management processes**. Its advantage is preventing conflicting permission combinations from the start; its disadvantage is reduced flexibility if multiple people need to rotate across valid duties.

### 2.2. Dynamic separation of duties (DSD)

**DSD** allows one person to hold multiple roles, but prohibits **using conflicting permissions within the same specific transaction, session, or business scope**.

Examples:

- Lan can create a refund request for order A and approve a request created by a colleague for order B.
- Lan **cannot approve the very request she created**, even though her account holds both `refund.request` and `refund.approve` permissions.

DSD requires checking state data such as `createdBy`, `approvedBy`, resource, tenant, approved content, and current context. Merely checking "does the account have the approver role?" misses this principle.

| Criterion | Static SoD | Dynamic SoD |
| --- | --- | --- |
| Enforcement point | At role/permission assignment | At execution of a specific business step |
| Question | "May one person hold both of these permissions simultaneously?" | "May this person perform this step on this transaction?" |
| Example | Do not simultaneously assign conflicting admin and audit permissions | Do not self-approve a request you created |
| Advantage | Reduces dangerous permission combinations at the source | Flexible when users handle multiple duties |
| Remaining risks | Workflow bugs; multiple identities belonging to one person | Missing creator data, bypass via secondary endpoints, post-approval transaction modification |

SSD and DSD can be used together: forbid certain particularly conflicting permissions at the IAM level while continuing to prohibit self-approval at the transaction level.

## 3. "Independence" must be defined according to actual risk

An SoD design easily fails when two differently named steps are **still under the same control**.

Flawed example:

```text
Request creator: account-A
Approver:        account-B
Both accounts are controlled by the same employee
=> Two accounts exist, but the required independence does not
```

Dimensions of independence to consider:

1. **Human identity:** are the creator and approver two distinct eligible individuals? Are there shared accounts or impersonation mechanisms that obscure distinction?
2. **Permissions and roles:** does the approver have approval authority for the exact transaction type, tenant, amount, and environment? Can the creator elevate their own approval permissions?
3. **Authentication source:** is `approvedBy` recorded from a trusted server-side principal, or can a client/queue submit an arbitrary string?
4. **Infrastructure control:** can the creator modify execution code, workflows, IAM policies, or approval data to bypass the approval step?
5. **Evidence control:** can the approver view sufficient immutable source data to evaluate, or only content that the creator can alter after approval?
6. **Auditability:** can approval logs be altered or deleted without leaving a trace?

Not every workflow requires two different departments. The degree of independence must be determined by **threats and consequences**, rather than just counting signatures. Where fraud via multiple accounts belonging to the same person is possible, the system needs identity governance and real-person correlation policies, while avoiding naive inference from email addresses or display names.

## 4. End-to-end example: maker–checker in a payment system

The **maker–checker** model consists of a *maker* who creates or proposes a request and an independent *checker* who reviews and approves it. Afterward, an execution component acts strictly on the approved decision.

A payment request may contain:

```json
{
  "requestId": "pay_8412",
  "tenantId": "org_A",
  "beneficiaryId": "vendor_17",
  "amountMinor": 1250000,
  "currency": "VND",
  "purpose": "Thanh toán hóa đơn tháng 11",
  "status": "PENDING_APPROVAL",
  "createdBy": "user_101",
  "version": 1
}
```

`amountMinor` uses the smallest currency unit or a consistently defined monetary unit across the system; for VND, integer amounts can be stored according to business rules. Data must be validated on the server before writing. Fields such as `tenantId`, `status`, and `createdBy` must be obtained or verified from a trusted source, never accepting client-supplied values directly.

### 4.1. Controlled flow

```mermaid
flowchart TD
    U[Maker creates request] --> V{Valid data and creation permissions?}
    V -->|No| X[Reject]
    V -->|Yes| P[Freeze content pending approval]
    P --> C[Checker inspects content and evidence]
    C --> A{Authorized and different from creator?}
    A -->|No| X
    A -->|Yes| B{Content intact and within limits?}
    B -->|No| X
    B -->|Yes| D[Record approval decision]
    D --> E[Worker verifies decision is still valid]
    E -->|Valid| F[Execute with scoped permissions]
    E -->|Invalid| X
    F --> G[Reconciliation and audit]
```

The key point is **independence on the same transaction object**, not merely "two actions in the UI".

### 4.2. Business rules to design upfront

- **Creation permission:** the maker may only create requests for tenants and funding sources they are authorized for, under valid conditions.
- **Approval permission:** the checker has the `payment.approve` permission within the appropriate tenant, transaction type, and limits.
- **No self-approval:** the checker's principal must represent a person independent of the creator; policies may require resolving the underlying human identity when delegation or impersonation exists.
- **What is approved is what gets executed:** beneficiary, amount, currency, funding source, and conditions must be locked or bound to an immutable version/digest.
- **Strict states:** only the `PENDING_APPROVAL` state may be approved; a request cannot be approved or executed multiple times outside defined rules.
- **Execution permission:** the worker only picks up and executes validly approved requests; it must not accept a self-declared `approved: true` payload to skip verification.
- **Tracking and revocation:** record audit logs for creator, approver, timestamp, version, and outcome; provide cancellation or revocation before execution according to policy.

### 4.3. States preserving SoD invariants

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Pending: Maker submits valid request
    Pending --> Rejected: Checker rejects
    Pending --> Approved: Independent checker approves
    Pending --> Cancelled: Cancelled by authorized party
    Approved --> Executing: Worker claims valid job
    Executing --> Completed: Partner confirms
    Executing --> NeedsReconciliation: Uncertain outcome
    NeedsReconciliation --> Completed: Reconciliation confirms completed
    NeedsReconciliation --> Failed: Reconciliation confirms failed
    Approved --> Cancelled: Cancelled before execution per policy
```

Transitions from `Approved` to `Executing` must enforce state control and duplicate-execution prevention. If the payment partner times out, **do not assume the transaction was not executed and retry indefinitely**. Idempotency keys, reconciliation, and appropriate consistency mechanisms are required.

If the maker modifies the amount after the checker approves, the approval must be invalidated or remain bound to the old version, never automatically applying to the new amount. This is a core requirement to prevent "approve one thing, execute another".

## 5. Enforce SoD in the backend, not only in the UI

A common mistake is hiding the "Approve" button from the maker in the UI while the API still allows the maker to call `POST /payments/:id/approve` directly. Another mistake is only comparing `req.body.approvedBy !== req.body.createdBy`: both values can be controlled by the client.

The TypeScript example below is **pseudocode illustrating a security contract**; authentication, policy, transaction, and audit components must be implemented and tested according to the actual platform:

```ts
async function approvePayment(req, res) {
  const reviewer = requireAuthenticatedPrincipal(req);
  const paymentId = parsePaymentId(req.params.id);
  if (!paymentId) return res.sendStatus(400);

  const result = await paymentService.approveAtomically({
    paymentId,
    reviewer,
    evaluate: async (payment, tx) => {
      // payment must be read from a trusted data store,
      // within the same transaction/appropriate concurrency control.
      if (payment.status !== "PENDING_APPROVAL") {
        return { allow: false, reason: "INVALID_STATE" };
      }

      // Compare the underlying real human identity per policy;
      // do not compare display names or client-sent IDs.
      if (sameHumanPrincipal(reviewer, payment.createdBy)) {
        return { allow: false, reason: "SELF_APPROVAL" };
      }

      const decision = await policy.can({
        principal: reviewer,
        action: "payment.approve",
        resource: payment,
        context: {
          tenantId: payment.tenantId,
          amountMinor: payment.amountMinor,
          currency: payment.currency
        }
      });

      if (decision !== true) {
        return { allow: false, reason: "NOT_AUTHORIZED" };
      }

      // Record APPROVED bound to an immutable version or digest
      // and audit using the designed atomic/durable mechanism.
      return { allow: true };
    }
  });

  if (!result.approved) return res.sendStatus(result.httpStatus);
  return res.status(200).json({ status: "APPROVED" });
}
```

In this example:

1. `requireAuthenticatedPrincipal` obtains the server-verified identity rather than trusting role headers from the Internet.
2. `sameHumanPrincipal` requires trusted identity data. If the system supports delegated/impersonated accounts, it must evaluate the controlling human; comparing account ID strings alone is insufficient.
3. `paymentService.approveAtomically` is an abstract contract: the implementation must lock/check the version, evaluate conditions consistently, and persist the decision durably, preventing two concurrent requests from approving improperly.
4. The approval policy must evaluate **tenant, limits, relationship to the transaction, payment type, and other conditions** per specification. Being a different person from the creator does not automatically mean being authorized.
5. When the policy service times out or returns an indeterminate status, the outcome must be **do not approve**. Operational error responses may differ from permission-denied rejections, but must never fall through to allow.
6. Audit must record the real actor, request ID, content version, and decision. Do not let business APIs record `approvedBy` from client input.

This example illustrates architecture rather than standalone runnable code; real implementations must define transaction boundaries, race condition controls, authorization across other APIs, and error handling policies.

## 6. SoD must extend to execution and storage

If the approval API is protected but the worker accepts a message containing `approved: true` and transfers money directly, developers have created a **bypass path**. If the database allows the request-creation service to update `status` to `APPROVED` without checks, the approval step can also be skipped.

Responsibilities can be layered as follows:

| Layer | Required protection | Risk if missing? |
| --- | --- | --- |
| **Edge** | Authenticate inbound routes per architecture, rate limit, prevent arbitrary exposure of admin endpoints | Strangers or forged requests can reach sensitive functions |
| **Request creation service** | Verify creator, creation permission, and tenant scope; persist pending-approval state | Unauthorized requests created or creator sets status directly |
| **Approval service** | Check checker, independence rules, limits, and content version | Self-approval, approval exceeding limits, post-approval tampering |
| **Execution service** | Only process validly approved records, verify immutable data and idempotency | Forged messages or duplicate processing leading to unauthorized transactions |
| **Database / storage** | Separate roles per operation, proper state/transaction constraints, protect audit records | One broad credential directly alters status, history, or source data |
| **Operations / CI-CD** | Permissions to edit policies, workflow code, and run production managed accordingly | Creator bypasses SoD by modifying the system itself |

SoD relies on a **trusted source of decisions**. If all services share a super-privileged database account capable of altering both approvals and audits, business controls weaken if any service is compromised. Separating technical roles and applying least-privilege IAM/DB permissions limits blast radius; however, DB restrictions must be tested against each service's actual access.

### Trust boundary diagram

```mermaid
sequenceDiagram
    participant M as Maker
    participant A as API
    participant DB as Data Store
    participant C as Checker
    participant W as Worker
    participant P as Payment Partner
    M->>A: Create request with authenticated identity
    A->>DB: Save Pending and server-side createdBy
    C->>A: Request approval
    A->>DB: Read record + version + createdBy
    A->>A: Check approver != creator, authorized
    A->>DB: Atomically record approval by version
    DB-->>W: Approved job
    W->>DB: Verify approved record is still valid
    W->>P: Send order using scoped credential + idempotency
    P-->>W: Result
    W->>DB: Reconcile status, save audit
```

Queues, schedulers, and operational jobs do not automatically sit inside the same trust boundary as browsers or APIs. The worker must verify job origin and state from trusted data; never treat a queue payload as sufficient proof of authorization.

## 7. Where SoD appears in software engineering

SoD is not only for accounting or monetary transactions. Many engineering workflows have conflicting permissions that must be separated.

### 7.1. Code review and production deployment

One person can author code changes; an authorized reviewer verifies impact; the CI system runs builds, tests, and policy checks; the deployment process executes using a scoped credential.

Example controls:

- Branch protection rules require an eligible reviewer **different from the change author**, when change risk requires independent review.
- Those with permission to modify CI workflows or branch protection settings cannot silently disable all gates and deploy.
- Deployment credentials only have permissions for the target application/environment; build pipelines do not by default hold organization-wide IAM policy modification permissions.
- Sensitive changes such as IAM, secrets, or network security undergo domain-appropriate review and auditing.

**Note:** a PR approved by two people is not enough if the author can still push unreviewed commits before merging. Approval must be bound to the **exact content version**, and the system must ensure rules cannot be bypassed.

### 7.2. Permission and identity management

The person proposing administrative privilege grants can differ from the approver; IAM tooling executes based on the approved request. An identity administrator should not unilaterally modify policies, grant themselves top-tier roles, use those privileges, and delete audit records.

Depending on the organization, you can apply:

- Request and approval workflows for privilege elevation.
- Time-bound privileged access (just-in-time access).
- Independent approval for permissions that can edit policies or create credentials.
- Tracking who requested, who approved, who provisioned, who used, and when access was revoked.

### 7.3. Data and configuration changes

Tasks that bulk-update order statuses, delete data, alter security configurations, or rotate encryption keys may require separate planners and reviewers. Review targets are not just code, but also **data scope, selection criteria, recovery plans, and user impact**.

### 7.4. Auditing and reconciliation

The person executing a transaction or change should not be the sole person able to certify reconciliation data and delete traces. Auditing requires appropriate read permissions, independent evidence verification, and controls over log modification/deletion. Separating log administration from generating sensitive activities increases error detection.

## 8. SoD in small systems and emergency exceptions

A small organization sometimes lacks enough staff for strict role separation. That does not mean dropping controls by default. Risk-appropriate **compensating controls** can be designed:

- Require two people only for transactions above thresholds, production changes, or privileged roles; routine actions still use least privilege.
- For lower-impact operations, allow single-person execution while mandating auditing, alerting, and independent post-hoc review.
- Use time-bound temporary permissions for on-call incident responders, accompanied by recorded justification, tickets, session logging, and subsequent review.
- Technically restrict the ability of the person performing direct operations to alter approval rules or delete audits.

**Break-glass** is a controlled emergency access process when normal approval systems are unavailable. It must restrict principals, resources, duration, justification, monitoring, and post-hoc review. Do not design an "emergency" account with unlimited permissions used routinely or without traceability.

Exception acceptance must have **clear accountability and scope**. A "Skip approval" button available to all users is a bypass path, not a proper emergency process.

## 9. Common flawed implementations

| Mistake | Why does it fail SoD? | Design-level fix |
| --- | --- | --- |
| Maker does not see Approve button in UI | API can still be called directly | Check independence, permissions, and state in the backend |
| Only checking two different roles | One person may hold both roles or two accounts | Check real principal, relationship to transaction, and provisioning rules |
| Using `approvedBy` from request | Client can spoof approver identity | Record actor from server-verified principal |
| Allow maker to edit amount after approval | Executed content no longer matches approved content | Lock record or bind approval to version/digest; edits require re-approval |
| Worker trusts `approved: true` in queue | Payload can be forged or replayed | Worker verifies against trusted record/state and execution permissions |
| Creator also manages approval policies | Can expand own permissions and bypass workflow | Separate permissions to alter policies, audits, and workflows by risk |
| Non-atomic approval and update | Race conditions produce invalid states or duplicate approvals | Transactions, version checks, idempotency, and state invariants |
| Approver lacks sufficient context | Approval becomes rubber-stamping | Provide necessary data, impact, and evidence under proper access control |
| Require two approvers for every action | Causes bottlenecks and mechanical confirmation | Classify risk; place gates only where control value is justified |
| Unaudited emergency process | High privileges exist outside oversight | Time-bound break-glass, durable logs, and independent post-hoc review |

**Design rule:** do not confuse *separating screens* with *separating execution privileges*. One principal can bypass multiple screens if the server and infrastructure do not enforce invariants.

## 10. Risk assessment when choosing duties to separate

Not every action needs a checker. For example, a user updating their personal profile bio has far less impact than changing transfer limits or deleting all production backups.

To identify steps needing SoD, the design team should evaluate:

1. **Consequence:** can the operation transfer money, export sensitive data, irreversibly delete data, alter security policies, or cause service outages?
2. **Reversibility:** can the transaction be cancelled or state restored if an error occurs? How long does it take and what permissions are required?
3. **Fraud potential:** can the executing principal benefit or conceal actions by controlling another step?
4. **Blast radius:** does an operation affect one resource, one tenant, or the entire system?
5. **Reliability of automated checks:** how much risk is already mitigated by schema validation, unit/integration tests, policy as code, or data constraints?
6. **Control cost:** number of authorized people, approval latency, 24/7 operational needs, emergency scenarios, and risk of rubber-stamping.

Example selection matrix:

| Scenario | Potentially appropriate control level | Notes |
| --- | --- | --- |
| Edit personal profile bio | Owner self-serves within allowed scope | Audit/authorization still required when sensitive data exists |
| Small refund within approved limits | Automated rules with least privilege, or checker per policy | Limits must be checked against exact transaction and actor |
| Large transfer | Maker–checker, amount limits, possibly multi-level approval | Independent approver viewing exact transfer details |
| Grant production admin privileges | Independent approval, JIT permissions, audit and revocation | Protect both policy-editing and role-granting permissions |
| Delete critical backups | Separate operation, approval, and backup protection permissions | Do not let the same identity delete primary data and all copies |

Control strength must match the **threat model and system goals**. The core principle is keeping human and machine privileges scoped to their duties, limiting the chance that one bug or one identity bypasses everything.

## 11. Testing what SoD must always hold true

An SoD model is only valuable when the system **accurately rejects prohibited cases**, even if the user holds multiple roles or calls APIs bypassing the UI.

| Test scenario | Expected outcome |
| --- | --- |
| Maker who already has approver role tries to approve own request | Rejected even though role/permission name appears valid |
| Authorized checker approves another person's request, right tenant, under limit | Succeeds and records actor, version, and timestamp |
| Checker approves transaction of another tenant or exceeding limit | Rejected; state remains unchanged |
| Maker modifies beneficiary/amount after approval | Prior approval is invalidated or modification is blocked |
| Client sends `approvedBy` set to another person's ID | Server ignores self-declared value; verifies actual actor |
| Checker and maker are two accounts controlled by the same person | Policy identifies the same principal and rejects when two independent people are required |
| Two approval requests arrive concurrently | Transaction or version check ensures consistent state, no out-of-policy approval |
| Queue contains forged `approved: true` message | Worker rejects if no real decision exists in the trusted store |
| Authorization service returns no result | Protected transaction is not automatically allowed |
| Approver permission expires or is revoked | Reject new approval requests; handle prior state per defined policy |
| Operator tries to edit status directly using an unauthorized service DB credential | DB/IAM rejects |
| Mandatory audit fails during approval | Decision is not recognized if audit cannot be guaranteed per policy |
| Attempt to use break-glass outside scope or after expiration | Rejected, logged, and alerted per policy |

### Sample acceptance criteria

```gherkin
Scenario: Cannot self-approve request
  Given employee A created transfer request P
  And A also holds a role allowing transfer approvals
  When A calls the approve API for P
  Then the API rejects
  And P remains in pending approval state
  And no transfer order is dispatched

Scenario: Approval applies only to reviewed content
  Given authorized person B approved version 1 of request P
  When the amount or beneficiary of P changes to version 2
  Then approval of version 1 does not authorize executing version 2

Scenario: Worker does not trust self-declared queue data
  Given a message contains paymentId and flag approved = true
  And the data store has no valid approval decision for paymentId
  When the worker processes the message
  Then the worker does not call the payment partner
  And records an appropriate rejection event

Scenario: Do not auto-allow when policy fails
  Given the authorization check service is unresponsive
  When the checker submits an approval request
  Then the request is not approved
  And no protected change occurs
```

**Test side effects**, not just HTTP status codes. An API returning `403` after having already written `APPROVED` or called the payment partner still violates the invariant. Inspect transactions, queues, external systems, audits, and data state after every rejected case.

## 12. Process for embedding SoD into architecture decisions

A short process can be used before building systems that handle money, grant permissions, change production, or export/delete sensitive data.

### Step 1 — Map actions and assets to protect

Identify who creates requests, who approves, who executes, who reviews, and what data/permissions each step uses. Mark where content can be edited and where decisions become hard to reverse.

### Step 2 — Identify conflicting permissions

Find permission pairs or chains that, if held by the same principal, allow policy-violating actions: create–approve, approve–execute, modify–audit, grant–self-grant, edit workflow–bypass gate.

Conflicting permissions can exist **directly or indirectly**. Someone without an `approve` permission who can edit status data and approval-check code can achieve the equivalent result.

### Step 3 — Choose static SoD, dynamic SoD, or a combination

Prohibit holding conflicting permissions simultaneously at the IAM level when permanent independence is needed. Choose per-transaction checks when the same person may perform different roles on different transactions. For high-risk actions, add two-person approval or policy limits.

### Step 4 — Design trusted enforcement points

Attach independence conditions, permission limits, and states to controlled services/storage. Ensure all API routes, internal jobs, queues, migrations, and operational tools respect the invariants. Lock or verify the approved content version.

### Step 5 — Define error handling and exceptions

Missing checkers, policy failures, unrecorded audits, or expired approvals must have explicit outcomes. When authorization conditions cannot be verified, fail securely. Emergency workflows need scope, time limits, and independent post-hoc review.

### Step 6 — Test and record decisions

Create tests for self-approval, out-of-limit permissions, post-approval tampering, concurrency, forged queues, and bypass paths. Document the rationale for SoD choices, residual risks, operational costs, and owners in an ADR (*Architecture Decision Record*) or design doc.

## 13. Case studies

**Scenario A — Production deployment.** A developer can both open a PR and self-approve it, edit branch protection settings, and deploy using production credentials.

*Analysis approach:* PR-level SoD is ineffective if the same principal can disable gates. Consider protecting policies, separating workflow-editing and deployment permissions, requiring independent reviewers, scoping credentials, and auditing changes.

**Scenario B — Invoice approval.** An employee holds both accountant and manager roles due to shift rotation. The system forbids this employee from approving invoices they created, but allows them to approve invoices created by others within limits.

*Analysis approach:* this is an example of **dynamic SoD**. Verify server-side `createdBy`, approver identity, tenant, limits, and unmodified content; permissions may differ per transaction.

**Scenario C — Queue processing.** The payment creation API implemented a checker, but the background worker receives a message containing `approvedBy` and transfers money without querying the real approval state.

*Analysis approach:* the queue is a separate trust boundary. The worker must verify approval evidence from a trusted source, content version, and execution conditions; duplicate-processing protection is needed.

**Scenario D — Emergency incident.** The identity management system is unavailable, and the operations team must restore a critical service. An engineer suggests using a shared admin account without auditing.

*Analysis approach:* design break-glass with traceable identities, scoped permissions, time limits, justification, monitoring, and post-hoc review; assess the availability of control mechanisms before an incident occurs.

**Scenario E — Small startup.** Two engineers operate all services. Routine configuration changes are slowed down by a mandatory two-person approval rule.

*Analysis approach:* classify risks, move low-risk changes to automated controls and post-hoc review; reserve independent gates for permission changes, sensitive data, or high-consequence production operations. Maintain least privilege and auditing.

## 14. SoD review checklist

1. Have **conflicting steps** and assets/consequences if one person holds full control been identified?
2. Is the invariant "two different roles", "two different accounts", or genuinely **two independent principals**?
3. Are static SoD, dynamic SoD, or both used; is the rationale clear?
4. Does the system properly distinguish **creator, approver, and executor** per object and tenant?
5. Does approval authorization check limits, state conditions, and exact content version?
6. When the requester modifies data after approval, is re-approval required or execution rejected?
7. Does any endpoint, worker, queue, script, or database permission bypass SoD checks?
8. Can a participant alter policies, grant themselves roles, or delete audits to bypass controls?
9. Are approval and state-transition operations protected against race conditions and replay?
10. Do authorization, audit, or mandatory component failures result in **not executing the sensitive operation**?
11. Do temporary privilege grants and break-glass processes have appropriate time limits, monitoring, and post-hoc review?
12. Are there tests proving valid transactions still work while self-approval, wrong tenant, data tampering, and forged queue cases are rejected **with no side effects**?

## Key takeaways

- **Separation of duties** separates conflicting steps or permissions to prevent **a single principal from self-completing and self-validating a sensitive action**.
- **Static SoD** forbids holding conflicting permission combinations; **dynamic SoD** forbids using conflicting permissions on the same transaction or context.
- An Approve button or an approver role **is not enough**: **independent identity, proper permissions, exact resource, and approved content** must be verified in the backend.
- SoD goes hand-in-hand with **least privilege**, defense in depth, state invariants, auditing, fail-secure behavior, and restricting bypass paths across services, data, and operations.
- Only require additional approvers when it addresses a **specific risk**; emergency processes and compensating controls must be deliberately designed, not improvised.

When reviewing an architecture, ask: **"If one person or one account is completely compromised, can they create, approve, execute, and conceal the same sensitive change?"** If the answer is yes, that is a clear signal to separate responsibilities or add a verifiable independent barrier.
