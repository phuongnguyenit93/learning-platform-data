# Two-person rule: the two-person principle in authorization and sensitive approvals

An accounting employee creates a payment transfer request to a vendor's account. If that same employee can create the request, approve it, and have the system disburse funds without independent control, human error or fraud can become a completed transaction. Similarly, an administrator could self-grant a privileged role, self-approve data deletion, or self-modify security policies.

The **two-person rule** is a mechanism requiring a sensitive operation to have **valid participation from at least two independent humans** in defined roles and sequence before taking effect. In many systems, this takes the **maker–checker** form: one person initiates the request, and another person reviews/approves it. In other systems, the approval step itself requires **two different approvers**, and the initiator may be a third person.

**Key point:** Merely having two Approve buttons, two requests, or two user IDs does not satisfy the two-person rule. The system must verify **real identities**, **each person's permissions**, **their independence**, **the exact content approved**, **current state**, **tenant scope**, and **valid approval evidence** before execution.

This lesson belongs to the **Separation of duties** chapter, module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. The content connects the **subject – action – resource – context** model, authentication vs. authorization, scoped RBAC, ABAC, object- and tenant-level permissions, server-side enforcement, policy management, auditing, and access-control vulnerability testing.

## 1. Learning objectives

After this lesson, you can:

1. Explain the two-person rule, **four-eyes principle**, **maker–checker**, **dual authorization**, and their relationship to **separation of duties (SoD)**.
2. Distinguish **one creator + one approver** from **two independent reviewers**, avoiding miscounting participants.
3. Identify the roles of requester, reviewer, approver, executor, resource owner, auditor, and workload principal.
4. Design per-action permissions and scoped roles/tenants without trusting client-declared identities or approvals.
5. Prevent self-approval, secondary accounts of the same person, uncontrolled delegation, internal API/GraphQL bypasses, and double approvals.
6. Bind approvals to **immutable content** of the request: resource/action/tenant/payload, revision, or digest.
7. Build stateful workflows with expiration, concurrency protection, reauthorization, database transactions, and outbox.
8. Distinguish Deny from Indeterminate, and handle unavailable PDP/PIP, revoked roles, and policy version drift in a fail-closed manner.
9. Apply rules to payments, role changes, ownership transfers, data deletion, exports, batch jobs, and emergencies.
10. Design audits, operational metrics, and a test matrix verifying **no side effects** before sufficient evidence exists.

## 2. What is the two-person rule?

The two-person rule requires a designated action to complete only when **independent participation of at least two people** is satisfied. In authorization practice, it typically turns a direct action into a **multi-step workflow** with distinct permission decisions at each step.

Example for **payment:release**:

1. **Maker** creates a payout request for invoice I-101.
2. **Checker** (different from maker) verifies beneficiary, amount, documents, and policy, and approves.
3. **Executor** is an authorized service that executes the payment after conditions are re-verified.
4. Audit links request, decisions, and execution outcome.

This model has two humans **participating in business decisions**, even though the executor may be an automated workload. A workload does not count as a "second person" merely because it uses a different service account.

### 2.1. Related terms

| Term | Focus | Note |
|---|---|---|
| **Separation of duties (SoD)** | Separating responsibilities to reduce conflicts of interest | Can be role-based or per-transaction constraints |
| **Two-person rule** | At least two independent humans must participate in a sensitive action | Policy must define how people are counted |
| **Four-eyes principle** | Another pair of eyes inspects before execution | Often corresponds to maker–checker |
| **Maker–checker** | Creator and verifier/approver are separate | Maker does not self-approve own transaction |
| **Dual authorization** | Two independent authorizations per policy | May mean two reviewers, depending on spec |
| **Quorum / M-of-N** | Requires M valid approvals out of N eligible approvers | Must specify identity, scope, and deduplication |
| **Dual control** | Two people jointly controlling an operation or sensitive material | May require simultaneous presence/action, not just async approval |

There is no single default configuration for every product. Before coding, write **verifiable conditions**: who may initiate, how many reviewers are needed, whether the initiator counts, what degree of independence is required, and when approvals expire.

### 2.2. Two cases that must be clearly distinguished

| Policy | Minimum humans | Condition |
|---|---:|---|
| Maker + one checker | **2 people** | Requester R differs from reviewer A; A is authorized to approve |
| Maker + two checkers | **3 people** | R, A, B are three distinct people; A/B are authorized to approve |
| Two reviewers, requester may be one reviewer | **2 people** | A and B are distinct; requester counts only if policy allows |
| Two people co-executing an operation | **2 people** | May require concurrent authentication/presence or short-lived operation session |

**Counting rule:** If policy forbids the requester from approving, then two independent reviewer approvals **require at least three people** including the requester. Do not mistakenly call "two approvals" "two people total."

## 3. Why is the two-person rule needed?

This is a **risk control** for high-impact actions, especially where one person could cause harm or bypass controls if allowed to complete the entire workflow alone.

Examples:

- Disbursing funds, approving refunds, changing vendor bank accounts.
- Granting GlobalAdmin/TenantOwner, changing authentication configuration or authorization policies.
- Bulk data deletion, disabling audits, exporting sensitive personal information.
- Transferring ownership of a tenant or critical project.
- Changing encryption keys, rotating critical system keys, recovery operations.
- Deploying high-risk production changes under operational procedures.

The two-person rule **reduces the risk of a single individual** unilaterally creating and legitimizing an action, though it does not guarantee zero fraud. Two people can collude; devices/accounts can be compromised; reviewers can rubber-stamp approvals. It must be paired with least privilege, reviewer training, transparent evidence, monitoring, and business limits.

### 3.1. Authentication does not replace authorization

- **AuthN** answers whether the authenticated caller is U-29.
- **AuthZ** answers whether U-29 has **payment:approve** permission on request P-701 in tenant T-ALPHA.
- **SoD** answers whether U-29 is independent of the requester and previously participating approvers.

A valid token belonging to the requester is not evidence that a checker agreed. Likewise, two valid tokens do not prove two independent people if the same person owns both identities.

## 4. Running example: payout approval in multi-tenant SaaS

Suppose the system has T-ALPHA and T-BETA.

| Principal | Human identity | Role / scope |
|---|---|---|
| **U-17 / An** | Person H-17 | PaymentMaker in T-ALPHA |
| **U-29 / Binh** | Person H-29 | PaymentReviewer in T-ALPHA |
| **U-34 / Chi** | Person H-34 | PaymentReviewer in T-ALPHA |
| **U-70 / Dung** | Person H-70 | PaymentReviewer in T-BETA |
| **U-88 / An-alt** | **Also Person H-17** | An's alternate account, identified via identity linking |
| **payment-worker** | Workload, **not a person** | Executes authorized payment jobs |

Payout requests:

| Payment request | Tenant | Requester | Amount (minor units) | Payee | Status |
|---|---|---|---:|---|---|
| **PAY-101** | T-ALPHA | U-17/H-17 | 5,000,000 | Vendor V-01 | pending |
| **PAY-102** | T-ALPHA | U-17/H-17 | 50,000,000 | Vendor V-02 | pending |
| **PAY-201** | T-BETA | U-70/H-70 | 7,000,000 | Vendor V-09 | pending |

Example policy:

- Requests below **10,000,000 minor units**: maker + **one independent reviewer**.
- Requests **10,000,000 or above**: maker + **two independent reviewers**.
- Requester must not approve their own request; anyone sharing the same **humanId** as the requester also does not count.
- Reviewer must hold **payment:approve** permission in the payment's tenant, have an active membership, and not appear on conflict lists.
- Payee, amount, currency, tenant, documents, and action must **bind to the approved content**.
- Approval is invalidated if material payload changes or if revocation/policy changes exceed the freshness contract.
- Worker only disburses funds when state, approval count, and policy **are re-verified**.

Examples:

| Request/action sequence | Expected |
|---|---|
| An creates PAY-101, Binh approves | Eligible for execution after recheck |
| An creates PAY-101, An self-approves | Deny |
| An creates PAY-101, An-alt approves | Deny due to same humanId=H-17 |
| An creates PAY-102, Binh approves | Insufficient: needs second reviewer |
| An creates PAY-102, Binh and Chi approve | Eligible if both approvals remain valid |
| An creates PAY-102, Binh clicks Approve twice | Still only one valid reviewer |
| Dung (reviewer in T-BETA) approves PAY-101 | Deny due to wrong tenant |
| Payee account changed after Binh approved | Do not execute under old approval |

The numbers only illustrate risk-tiered policy selection; production must specify **currency, minor units, thresholds, conversion, and versions** so splitting or currency conversion cannot bypass rules.

## 5. The subject – action – resource – context model

An approval decision must rely on all four components:

| Component | Illustrative attributes | Meaning |
|---|---|---|
| **Subject** | reviewerUserId, humanId, enabled, roles, membership | Who is approving, are they independent and authorized? |
| **Action** | payment:approve | Action being proposed |
| **Resource** | PaymentIntent PAY-102, tenant, requester, amount, digest | Specific content and scope |
| **Context** | policyVersion, approval state, timestamp, assurance, prior approvals | Conditions for valid approval |
| **Effect** | Permit/Deny/Indeterminate | Policy outcome |
| **Enforcement** | Approval row and state transition if valid | Whether side effects occur |

A policy describing conditions:

~~~text
PERMIT payment:approve IF
  reviewer is authenticated and enabled
  AND reviewer has active membership in payment.tenantId
  AND reviewer has payment:approve in payment.tenantId
  AND reviewer.humanId != payment.requesterHumanId
  AND reviewer.humanId is not among accepted reviewerHumanIds
  AND reviewer is independent under applicable conflict rules
  AND payment.status == pending
  AND approval targets payment.currentRevision/currentDigest
  AND payment is within approval policy and reviewer limits
  AND requested tenant == verified tenant == payment.tenantId
  AND no higher-priority Deny applies
ELSE DO NOT PERMIT
~~~

**This is an illustrative policy**, not syntax of a specific engine. With two reviewers, the condition **reviewer differs from requester** must apply to **each person**, and the two reviewers must also differ from each other.

### 5.1. Function-level and resource-level permissions

The **payment:approve** permission only grants eligibility to evaluate the approval operation. It does not grant permission to approve **every payment**. The PEP/PDP must still check tenant, scope, amount, creator/requester, status, payee, and applicable policies.

The **payment:create** permission also does not grant **payment:approve** or **payment:release**. The UI showing an Approve button is never the final security decision.

### 5.2. Explicit Deny and missing attributes

If `requesterHumanId`, `reviewerHumanId`, or the latest membership is unknown due to a PIP error, the PDP **has no basis to return Permit**. Depending on design, it may return Indeterminate and the PEP denies the operation. Never permit on the grounds that "same person could not be proven."

## 6. Static SoD and Dynamic SoD

**Separation of duties** can be enforced at the role level or the transaction level.

### 6.1. Static Separation of Duties (SSD)

SSD restricts **simultaneous assignment** of conflicting roles to the same principal or the same person.

Example:

~~~text
PaymentMaker and PaymentReviewer must not be simultaneously
assigned to the same humanId in the same tenant if SSD policy requires.
~~~

This reduces conflicts from the role-administration stage. However, if a user holds maker in tenant A and reviewer in tenant B, those two roles do not necessarily conflict because their **scopes differ**.

### 6.2. Dynamic Separation of Duties (DSD)

DSD allows one person to hold multiple capabilities while **forbidding exercising conflicting capabilities on the same transaction**.

For example, a department head is granted both PaymentMaker and PaymentReviewer in T-ALPHA for operational flexibility. When the department head creates PAY-101 themselves, policy **still forbids them from approving PAY-101**. For requests created by others, they may review if all conditions are satisfied.

### 6.3. Why is DSD so important?

Merely forbidding one person from holding two roles may fail to address:

- A user having an alternate account controlled by the same person.
- A user receiving the reviewer role after initiating a request.
- A user using impersonation permissions to "approve on behalf of someone."
- Dynamic delegation or team transfers.
- One person acting via a service account or using someone else's session.

**Checking role assignments** is necessary, **but does not replace checking per-transaction identities/relationships**.

### 6.4. SSD and DSD can complement each other

| Mechanism | What it prevents | What it does not solve alone |
|---|---|---|
| SSD | Assigning conflicting maker/reviewer roles per policy | Independence across approvals on a single transaction |
| DSD | One person executing conflicting steps on the same object | Broad role conflicts or alternate accounts if identity is unlinked |
| Two-person workflow | Requires independent participation evidence before commit | Collusion, bad data, malware, compromised tokens |
| Step-up AuthN | Increases identity assurance before approval | Does not grant permissions or prove independence |
| Audit | Traces who did what and when | Does not block side effects if PEP skips policy |

## 7. "Two people" means two genuine human identities

A fundamental requirement of the two-person rule is defining **the counting unit**.

Never assume:

- Two different JWTs ⇒ two people.
- Two different user IDs ⇒ two people.
- Two different browsers/sessions ⇒ two people.
- One user + one service account ⇒ two people.
- Two approvals from the same reviewer ⇒ two people.
- One reviewer and their impersonated account ⇒ two people.

### 7.1. Canonical human identity

One way to model this:

~~~text
account U-17 -> human H-17
account U-88 -> human H-17  (alternate account)
account U-29 -> human H-29
account U-34 -> human H-34
service payment-worker -> workload W-7 (not a human)
~~~

In systems without multiple accounts or impersonation, **userId** may suffice for an approved rule. But if the real requirement is **two independent humans**, a trusted identity binding is needed: employeeId, directory person key, identity lifecycle, or appropriate assurance.

**Never infer the same person solely from name, email, or IP.** Conversely, two people in the same office may share a network. Identity linking must be governed, have error-correction mechanisms, and comply with privacy policies.

### 7.2. Impersonation and delegated approval

If a support admin is allowed to impersonate U-29, audit and PDP need to know:

- **realActorId / realHumanId**: the real person acting.
- **effectiveSubjectId**: the user being represented.
- **delegationId / impersonationReason**: evidence and scope of delegation rights.

If the real actor is the maker themselves, that approval must not count as an independent reviewer merely because `effectiveSubjectId` differs. Nor does delegation automatically waive independent-reviewer conditions.

### 7.3. Compromised reviewer accounts

The two-person rule assumes participants are genuinely independent and authenticated. For high-risk actions, MFA/step-up, device assurance, or action-bound approval signing may be required. This **does not replace** scoped permissions or independence checks, but reduces account-takeover risk.

## 8. Architecture: PEP, PDP, PIP, and PAP

A system can separate four responsibilities:

- **PEP (Policy Enforcement Point):** API, workflow service, worker, and database boundaries blocking requests without Permit.
- **PDP (Policy Decision Point):** evaluates maker/checker, scoped RBAC, ABAC, tenant, amount, request digest, and conflicts.
- **PIP (Policy Information Point):** source of memberships, roles, human identity bindings, workflow state, resource metadata, and revocation status.
- **PAP (Policy Administration Point):** manages policy versions, thresholds, roles, SoD rules, effective dates, and approvals of the policy itself.

~~~mermaid
flowchart TD
    A["Maker: proposes sensitive action"] --> B["API PEP: authenticate and create intent"]
    B --> C["PDP: create permission + tenant/object"]
    C --> D{"Permit?"}
    D -- "No" --> X["Do not create valid request"]
    D -- "Yes" --> E["Immutable intent with revision/digest"]
    E --> F["Checker 1: AuthN + PEP + PDP"]
    F --> G["Distinct reviewers + scope + valid approval"]
    G --> H{"Quorum met per policy?"}
    H -- "Not yet" --> E
    H -- "Yes" --> I["Execution PEP: revalidate state/versions"]
    I --> J{"Permit + conditions still hold?"}
    J -- "No" --> Y["Blocked/expired/reapproval"]
    J -- "Yes" --> K["Commit side effect + audit/outbox"]
~~~

**PDP returning Permit does not execute the action.** The PEP must ensure the approval applies to the exact request, no new state or policy invalidated it, and no alternate path (REST, GraphQL, CLI, worker) bypasses controls.

### 8.1. Trusted context never comes from the request body

Clients might send **approvedBy=U-29**, **humanId=H-29**, **isReviewed=true**, or **requiresTwoPeople=false**. Those fields **are not evidence**, because the client can alter them. The server determines the principal from AuthN and reads workflow state from a trusted database.

## 9. Standard workflow: request, review, ready, execute

A basic model:

1. **Request:** Maker initiates a sensitive action on an authorized resource, specifying target data and purpose.
2. **Freeze:** Server creates a revision/digest of the exact content to be executed.
3. **Review:** Reviewer inspects content, recognizes risk, and decides to approve/reject under their own identity.
4. **Validate independence:** Server verifies reviewer differs from maker and prior reviewers by canonical identity.
5. **Quorum:** Server counts sufficient **valid** reviewers per policy, not merely row count.
6. **Execution:** Service revalidates permissions, state, digest, resource version, and business conditions close to commit time.
7. **Audit/notify:** Records actual outcome and emits events post-commit.

No step may jump directly from **Pending** to **Executed** merely because the client submitted a self-declared approval count.

### 9.1. State diagram

~~~mermaid
stateDiagram-v2
    [*] --> Draft: Maker creates draft
    Draft --> PendingReview: Submit + freeze content
    PendingReview --> PendingReview: Valid reviewer approves, quorum not yet met
    PendingReview --> Ready: Quorum and conditions met
    PendingReview --> Rejected: Authorized reviewer rejects
    PendingReview --> Cancelled: Requester cancels per policy
    PendingReview --> Expired: Expired
    Ready --> Executing: Execution PEP revalidates
    Ready --> Cancelled: Cancel before execution if policy permits
    Ready --> Expired: Approval expired
    Executing --> Executed: Commit succeeds
    Executing --> Failed: Controlled execution failure
    Executed --> [*]
    Rejected --> [*]
    Cancelled --> [*]
    Expired --> [*]
    Failed --> [*]
~~~

The diagram is illustrative. The **Ready** state is a precondition to begin revalidation, **not permanent proof of execution authorization**. Some systems merge Ready/Executing if the entire action and approvals sit in a single transaction. For asynchronous operations, define retries and terminal states explicitly.

### 9.2. Who can cancel or edit?

- Maker may be permitted to cancel a pending request.
- Reviewer may reject per policy.
- Admin may suspend/expire a request via a separate workflow.
- **Material payload edits** after approvals exist must create a new revision and **invalidate old approvals** or require re-review per policy.
- Never allow clients to directly set state to **Ready** or **Executed**.

## 10. An approval must bind to exact content

Dangerous bug: Binh approves a **5,000,000** payment to vendor V-01, then An changes the amount to **50,000,000** or changes the bank account, yet the backend still treats the old approval as valid.

An approval must bind at least:

- **tenantId** and **intentId**;
- **specific resource/action**;
- **request revision**;
- material fields such as amount/currency/recipient/payment destination;
- **immutable request digest** or canonicalized snapshot;
- requester/initiator and policy requirements;
- approval timestamp, expiry, reviewer identity, and policy version;
- resource/attribute versions if the decision depends on them.

### 10.1. Frozen payload example

~~~json
{
  "intentId": "PAY-102",
  "tenantId": "T-ALPHA",
  "action": "payment:release",
  "requesterUserId": "U-17",
  "requesterHumanId": "H-17",
  "payment": {
    "invoiceId": "I-102",
    "currency": "VND",
    "amountMinor": 50000000,
    "beneficiaryId": "V-02",
    "beneficiaryAccountVersion": 12
  },
  "revision": 3,
  "requiredReviewerCount": 2
}
~~~

**amountMinor** here is an integer in minor units defined by the currency schema/system rules. Never use unchecked floats or amount strings interpreted arbitrarily by the client.

### 10.2. Canonicalization and digests

A digest can be generated from a **canonical** representation of material fields. In practice, specify:

1. Field names, ordering, types, Unicode, numbers, timezones, null/default handling, and serialization.
2. Which fields must be bound (especially account version, recipient, and amount).
3. How revisions increment on modification.
4. How snapshots and digests are stored on the server, never trusting client-submitted hashes.
5. How versions are compared before execution.

**A hash is not a digital signature and does not prove a reviewer approved.** It only identifies content, while approval evidence comes from a server-authenticated action stored under control or a purpose-built cryptographic signature.

### 10.3. Policy changes after approval

If a new rule raises the reviewer threshold or forbids the transaction, keeping an old approval must not automatically allow execution. Define explicit rules: re-evaluate against current policy, enforce minimum policy version, or pin policy revision per approved contract; **never use an old policy to bypass mandatory new guardrails**.

## 11. Policy design: how many reviewers and who qualifies?

An SoD policy can be defined via these condition groups:

| Condition | Example |
|---|---|
| Active subject | user.enabled=true, membership active |
| Scope | payment reviewer role in exact tenant |
| Action | payment:approve on PaymentIntent |
| Risk/threshold | payment amount, currency, classification |
| Independence | reviewerHumanId differs from requesterHumanId |
| Unique reviewers | Each humanId counts at most once |
| Delegation | Representative does not break real independence |
| Conflict of interest | Beneficiary does not self-review if policy forbids |
| State | Intent pending, not expired |
| Revision | Approval targets current revision/digest |
| Assurance | Fresh MFA/step-up if risk requires |
| Version | PDP/PIP have sufficiently fresh policy/attributes |
| Explicit Deny | Guardrails not overridden by broad roles |

### 11.1. Computing quorum from valid approvals

For two reviewers, the right condition is not:

~~~text
count(approval_rows) >= 2
~~~

but closer to:

~~~text
eligible_approvals =
  approvals where
    decision == approved
    AND intent_revision == current_revision
    AND digest == current_digest
    AND reviewer != requester by canonical human identity
    AND reviewer identity distinct from other counted reviewers
    AND reviewer authorization/assurance meets current policy
    AND approval not revoked/expired

can_execute = eligible_approvals.count >= required_reviewer_count
              AND no higher-priority Deny
              AND resource/action/request still valid
~~~

Whether to revalidate **each reviewer at execution time** or rely on a still-valid approval authorization snapshot must be stated explicitly in policy. For high-risk actions, verifying still-valid permissions and version/freshness is usually critical; never assume old approvals remain valid forever.

### 11.2. Do not "count people" by role name

One person holding both **FinanceApprover** and **SecurityApprover** does not become two independent reviewers merely by having two roles. If policy requires one reviewer from Finance and one from Security, it needs **two different humanIds**, each holding the appropriate role for their seat.

### 11.3. Department/team-based approvals

A rule may require checkers outside the requesting team, or two independent departments. Then distinct identity is necessary **but insufficient**: check department, reporting relationships, or conflict-of-interest rules from a trusted PIP. Never trust a client-supplied department.

## 12. Data model: intent, reviewer, and execution

Illustrative PostgreSQL schema:

~~~sql
CREATE TABLE payment_intents (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  requester_user_id uuid NOT NULL,
  requester_human_id uuid NOT NULL,
  action_code text NOT NULL,
  payload_canonical jsonb NOT NULL,
  payload_digest text NOT NULL,
  revision bigint NOT NULL CHECK (revision > 0),
  resource_version bigint NOT NULL,
  required_reviewer_count integer NOT NULL
    CHECK (required_reviewer_count BETWEEN 1 AND 4),
  policy_version text NOT NULL,
  status text NOT NULL
    CHECK (status IN (
      'pending_review', 'ready', 'executing',
      'executed', 'rejected', 'cancelled', 'expired', 'failed'
    )),
  expires_at timestamptz NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  executed_at timestamptz,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE payment_approvals (
  tenant_id uuid NOT NULL,
  intent_id uuid NOT NULL,
  intent_revision bigint NOT NULL,
  reviewer_user_id uuid NOT NULL,
  reviewer_human_id uuid NOT NULL,
  reviewed_digest text NOT NULL,
  effect text NOT NULL CHECK (effect IN ('approved', 'rejected')),
  approval_policy_version text NOT NULL,
  approved_at timestamptz NOT NULL DEFAULT now(),
  revoked_at timestamptz,
  PRIMARY KEY (tenant_id, intent_id, intent_revision, reviewer_human_id),
  FOREIGN KEY (tenant_id, intent_id)
    REFERENCES payment_intents (tenant_id, id)
);

CREATE INDEX payment_approvals_intent_lookup
ON payment_approvals (tenant_id, intent_id, intent_revision);
~~~

**Schema limitations:** This is a modeling skeleton, not complete with all constraints for production deployment. The approvals primary key prevents one **reviewerHumanId** from recording two approvals on the same revision, yet:

- It does not automatically enforce reviewer ≠ requester: requires policy and transaction checks or suitable DB constraints.
- It does not verify authentic reviewerHumanId: identity binding must come from AuthN/IAM.
- It does not stop clients from using another API to modify payload or status: requires write permissions, immutable revisions, and transactions.
- It does not guarantee two valid reviewers via `COUNT` alone: the quorum evaluator must check effect, digest, version, revocation/expiry, and conflict rules.
- It does not verify role/tenant membership: requires PIP/PDP.
- It does not prevent external replays if jobs/side effects are non-idempotent.

### 12.1. Making Requester and Reviewer non-self-declared

When creating an intent, **requester_user_id** and **requester_human_id** are populated by the server from the authenticated principal and identity store. At approval time, **reviewer_user_id/reviewer_human_id** come from the current reviewer's session. Never accept approvals submitted by a client on someone else's behalf.

### 12.2. Approval relates to revision, not just payment ID

A payment may have multiple revisions. Approval for revision 2 does not automatically apply to revision 3 even though `intentId` stays the same. Changing target account or amount increments the revision and returns state to PendingReview or creates a new intent.

### 12.3. Permissions to manage approval records

Requesters should never be allowed to `DELETE payment_approvals` or `UPDATE effect/status`. Reviewers may only approve/reject/revoke through policy-enforced APIs; executors can record execution outcomes but must never fabricate approval records attributed to others.

### 12.4. Audit and transactional outbox

Write audit/outbox **in the same transaction** as state transitions considered critical decisions or side effects. Publishers dispatch events after commit, with retries/idempotency. A **PaymentReleased** event must never be published before the transaction commits successfully.

## 13. State transitions and permission checks at each step

A state machine with permitted transitions:

| Current state | Action | Next state | Permission/guardrail |
|---|---|---|---|
| PendingReview | approve | PendingReview/Ready | Independent reviewer, scope, digest, expiry |
| PendingReview | reject | Rejected | Authorized reviewer rejects |
| PendingReview | cancel | Cancelled | Requester or admin per policy |
| PendingReview | expire | Expired | Trusted scheduler/time policy |
| Ready | execute | Executing/Executed | Revalidate quorum and resource |
| Ready | revoke approval | PendingReview or blocked | Explicit revocation contract |
| Executing | commit success | Executed | Side effect actually succeeded |
| Executing | failure | Failed/retryable | Do not create fake success state |
| Executed | re-execute | Unchanged | Idempotent, no duplicate payout |

### 13.1. Never let clients set Ready directly

Payloads like this must be rejected or ignored by schema:

~~~json
{
  "intentId": "PAY-102",
  "status": "ready",
  "approvedCount": 2,
  "approvedBy": ["U-29", "U-34"],
  "force": true
}
~~~

These fields are not evidence. Only the server workflow may update state after validating trusted approval records.

### 13.2. Reject is not just a negative approval

A policy might specify that **one rejection closes the request** or require a certain number of objections. Define this explicitly. Never let code count two rows consisting of one approved and one rejected as "two approvals met."

### 13.3. Expiry and revocation

Approvals may expire separately from the intent. If a reviewer has their role revoked or a document's classification changes, policy must specify whether prior approvals remain valid. Never silently execute merely because the `Ready` state was saved earlier.

## 14. TypeScript: computing the two-person condition

The example below focuses on **real human identity**, approved content, and reviewer validity.

~~~ts
type Effect = "Permit" | "Deny" | "Indeterminate";

type Principal = {
  userId: string;
  humanId: string;       // Verified by identity service
  enabled: boolean;
};

type Intent = {
  id: string;
  tenantId: string;
  requesterUserId: string;
  requesterHumanId: string;
  revision: number;
  digest: string;
  requiredReviewerCount: number;
  policyVersion: string;
  status: "pending_review" | "ready" | "executed";
  expiresAtMs: number;
};

type Approval = {
  reviewerUserId: string;
  reviewerHumanId: string;
  revision: number;
  digest: string;
  effect: "approved" | "rejected";
  revokedAtMs: number | null;
};

type Decision = {
  effect: Effect;
  reason: string;
};

function assessReviewerIndependence(
  reviewer: Principal,
  intent: Intent,
  approvals: readonly Approval[],
  nowMs: number
): Decision {
  if (!reviewer.enabled) {
    return { effect: "Deny", reason: "REVIEWER_DISABLED" };
  }
  if (intent.status !== "pending_review") {
    return { effect: "Deny", reason: "NOT_PENDING_REVIEW" };
  }
  if (nowMs >= intent.expiresAtMs) {
    return { effect: "Deny", reason: "REQUEST_EXPIRED" };
  }
  if (reviewer.humanId === intent.requesterHumanId) {
    return { effect: "Deny", reason: "SELF_APPROVAL" };
  }

  const alreadyCounted = approvals.some(a =>
    a.reviewerHumanId === reviewer.humanId &&
    a.revision === intent.revision &&
    a.digest === intent.digest &&
    a.effect === "approved" &&
    a.revokedAtMs === null
  );
  if (alreadyCounted) {
    return { effect: "Deny", reason: "DUPLICATE_HUMAN" };
  }
  return { effect: "Permit", reason: "DISTINCT_REVIEWER" };
}

function countMatchingDistinctApprovals(
  intent: Intent,
  approvals: readonly Approval[]
): number {
  const humans = new Set<string>();

  for (const a of approvals) {
    if (a.effect !== "approved") continue;
    if (a.revokedAtMs !== null) continue;
    if (a.revision !== intent.revision) continue;
    if (a.digest !== intent.digest) continue;
    if (a.reviewerHumanId === intent.requesterHumanId) continue;
    humans.add(a.reviewerHumanId);
  }
  return humans.size;
}
~~~

**Intentional limitations:** These two functions **only check independence and trusted approval data**. They **do not grant the final Permit**; you must still verify the reviewer's scoped permissions, active membership, conflicts of interest, assurance, non-revoked approvals, and current policy. **humanId** must never come from the body and may require account-alias mapping mechanisms.

### 14.1. Do not substitute user ID count

If U-17 and U-88 share person H-17, two account IDs still represent only one person. **countMatchingDistinctApprovals** uses a Set of `humanId` to prevent double counting, but requires **trusted identity binding**; if `userId`/`humanId` are client-chosen, this logic offers zero security value.

## 15. TypeScript/Express: Approve endpoint with PEP

Assumptions:

- **requireAuthentication** verifies principal and humanId from a trusted system.
- **resolveTenantContext** verifies membership in the tenant.
- **tx.intents.lockWithinTenant** locks the intent inside the transaction.
- **authorization.decide** evaluates reviewer policy across subject/action/resource/context.
- **tx.approvals** persists the approval bound to revision/digest and unique reviewerHumanId.
- **tx.auditOutbox** records state-change trails.

~~~ts
app.post(
  "/api/tenants/:tenantKey/payment-intents/:id/approve",
  requireAuthentication,
  async (req, res) => {
    const reviewer = req.principal as Principal;
    const observed = req.body?.observedDigest;

    // Client confirms they are approving the exact content they viewed;
    // server independently verifies digest matches authoritative record.
    if (typeof observed !== "string" || observed.length > 128) {
      return res.status(422).json({ code: "INVALID_REVIEW_PAYLOAD" });
    }

    let ctx: { tenantId: string };
    try {
      ctx = await resolveTenantContext(
        reviewer, req.params.tenantKey
      );
    } catch {
      return res.status(503).json({ code: "TENANT_UNAVAILABLE" });
    }
    if (!ctx) return res.sendStatus(404);

    try {
      const result = await db.transaction(async tx => {
        const intent: Intent | null = await tx.intents.lockWithinTenant({
          tenantId: ctx.tenantId, id: req.params.id
        });
        if (!intent) return "not_found" as const;
        if (intent.digest !== observed) return "changed" as const;

        const approvals: Approval[] =
          await tx.approvals.listForRevision({
            tenantId: ctx.tenantId,
            intentId: intent.id,
            revision: intent.revision
          });

        const independent = assessReviewerIndependence(
          reviewer, intent, approvals, Date.now()
        );
        if (independent.effect !== "Permit") {
          return "denied" as const;
        }

        const policy = await authorization.decide({
          subject: reviewer,
          action: "payment:approve",
          resource: intent,
          context: { tenantId: ctx.tenantId, approvals }
        });
        if (policy.effect === "Deny") return "denied" as const;
        if (policy.effect !== "Permit") return "unavailable" as const;

        await tx.approvals.insertDistinctHuman({
          tenantId: ctx.tenantId,
          intentId: intent.id,
          revision: intent.revision,
          digest: intent.digest,
          reviewerUserId: reviewer.userId,
          reviewerHumanId: reviewer.humanId,
          policyVersion: policy.policyVersion
        });

        const nextApprovals = [...approvals, {
          reviewerUserId: reviewer.userId,
          reviewerHumanId: reviewer.humanId,
          revision: intent.revision,
          digest: intent.digest,
          effect: "approved" as const,
          revokedAtMs: null
        }];

        // Candidate state only; executor must still revalidate.
        if (countMatchingDistinctApprovals(intent, nextApprovals) >=
            intent.requiredReviewerCount) {
          await tx.intents.markReadyIfRevision({
            tenantId: ctx.tenantId,
            id: intent.id,
            revision: intent.revision
          });
        }

        await tx.auditOutbox.recordApproval({
          tenantId: ctx.tenantId,
          intentId: intent.id,
          reviewerHumanId: reviewer.humanId,
          revision: intent.revision,
          policyVersion: policy.policyVersion
        });
        return "recorded" as const;
      });

      if (result === "not_found") return res.sendStatus(404);
      if (result === "changed") {
        return res.status(409).json({ code: "REVIEW_CONTENT_CHANGED" });
      }
      if (result === "denied") return res.sendStatus(403);
      if (result === "unavailable") {
        return res.status(503).json({ code: "AUTHZ_UNAVAILABLE" });
      }
      return res.status(200).json({ reviewRecorded: true });
    } catch {
      // Includes unique conflict/DB failure; never report approved.
      return res.status(503).json({ code: "REVIEW_NOT_RECORDED" });
    }
  }
);
~~~

**Code is illustrative and not standalone runnable.** Real applications need typed errors, transaction timeouts, membership/version freshness, role scope, conflict checks on the reviewer, signatures/step-up when needed, and replay/idempotency protection per contract. To avoid holding database locks too long, policy can be pre-evaluated before the transaction and then **re-checked or guarded with a version fence** at write time. Never lower check rigor just to reduce latency.

### 15.1. Why is observedDigest a precondition, not a permission?

The client sends `observedDigest` to confirm they are approving a specific revision. It **does not prove identity** and does not replace permissions. The server compares against the stored snapshot; never treat a client-provided digest as the source of truth.

A reviewer intending to rubber-stamp without reading content could still submit a digest obtained elsewhere. When high assurance is needed, the workflow may require diff-display UI, step-up, and content-bound transaction signing, though no UI measure alone guarantees the person read carefully.

### 15.2. Uniqueness needs DB-level enforcement

Two concurrent approve requests from the same reviewer must never create two rows that get counted. A **unique constraint on humanId + intentId + revision** is an important safeguard alongside code checks. Return 409/conflict or an idempotent result per contract; never turn a duplicate into a second approval.

### 15.3. Approval has not executed payout yet

A response **reviewRecorded: true** only confirms the server recorded one valid review; it **does not mean funds have been transferred**. Workflows must manage Ready/Executed states separately, and clients must never infer HTTP 200 on Approve means HTTP 200 on PaymentRelease.

## 16. Execution PEP: execute only when all conditions are met

The final worker or endpoint must independently verify **two genuine humans** and current validity, even when `intent.status=ready`.

### 16.1. Preconditions before commit

- Intent and action match, tenant verified, not already executed/cancelled/expired.
- Canonical payload and digest unchanged, exact revision.
- Reviewer set meets quorum **under the currently effective policy**.
- Reviewers are distinct by `humanId`, and differ from requester if rule requires.
- Every reviewer has a valid approval matching tenant, action, and digest; none revoked.
- Actor/delegation/assurance and resource state are sufficiently fresh per contract.
- Payment recipient, invoice, account version, currency/amount, and limits remain valid.
- Executor workload is permitted to execute this job type/scope.
- No explicit Deny or policy/tenant suspension applies.
- Side effect happens **once**, with audit and idempotency.

### 16.2. Execution pseudocode

~~~ts
async function executeReadyPayment(
  worker: TrustedWorkload,
  tenantId: string,
  intentId: string
): Promise<"executed" | "blocked" | "retryable"> {
  return db.transaction(async tx => {
    const intent = await tx.intents.lockWithinTenant({ tenantId, id: intentId });
    if (!intent || intent.status !== "ready") return "blocked";

    const approvals = await tx.approvals.listForRevision({
      tenantId, intentId, revision: intent.revision
    });

    // Assume evaluator returns Permit only after checking headcount,
    // role/membership, SoD, resource version, digest, and policy version.
    const decision = await policy.evaluateExecution({
      worker, intent, approvals, tenantId
    });
    if (decision.effect !== "Permit") {
      return decision.effect === "Deny" ? "blocked" : "retryable";
    }

    const changed = await tx.payments.applyOnceIfCurrent({
      tenantId,
      paymentId: intent.id,
      expectedResourceVersion: intent.resourceVersion,
      payloadDigest: intent.digest
    });
    if (changed !== 1) {
      throw new ConflictError("PAYMENT_CHANGED_OR_ALREADY_EXECUTED");
    }

    await tx.intents.markExecuted({ tenantId, id: intentId });
    await tx.auditOutbox.recordExecution({
      tenantId, intentId, policyVersion: decision.policyVersion
    });
    return "executed";
  });
}
~~~

This is **architectural pseudocode**. **payments.applyOnceIfCurrent** must enforce conditional updates or ledger writes with unique idempotency keys and appropriate business constraints. For transfers via external providers, **atomicity between the internal database and external API cannot be guaranteed** by a single DB transaction; stateful workflows, provider idempotency, transactional outboxes, and reconciliation are needed. Never claim a real payment succeeded before obtaining evidence from the provider.

### 16.3. Do not trust stored `approvalCount` alone

A counter **approvedCount=2** is derived data that can become stale or be miswritten. The executor should compute/decide from valid approval records alongside identity bindings, revision/digest, and current permissions. If quorum is cached, consistency and version fencing are required.

## 17. Transactions, TOCTOU, and concurrent changes

**Time-of-check to time-of-use (TOCTOU)** occurs when facts used during evaluation no longer hold at execution time.

Example:

1. Binh approves PAY-102 at revision 3, amount 50,000,000.
2. An edits the beneficiary account, creating revision 4.
3. Chi approves revision 4.
4. A careless worker counts Binh's approval on revision 3 and Chi's on revision 4 as "two people."
5. The worker pays out revision 4 without **two approvals on revision 4**.

**Solution:** Count only approvals belonging to **the same intent revision/digest**; material payload edits must invalidate/require re-review.

### 17.1. Concurrent approvals

Binh and Chi approve in two requests simultaneously. Transactions lock the intent or use concurrency control and unique constraints so no data is lost and Ready is not triggered prematurely/erroneously.

### 17.2. Concurrent revision edits

One request alters the payload while an approval is being written. Without locking the intent or checking revision, the approval could target old content yet attach to new content. Serialization, expected revisions, and state machines are needed.

### 17.3. Membership/reviewer role revoked

Row-locking the intent does not lock an external IAM system. A reviewer could lose their role while a worker is revalidating. Establish a **revocation latency/freshness contract**, minimum membership/policy versions, or other consistency checks. For very sensitive operations, do not accept last-known-good Permits outside contract.

### 17.4. Expiration close to execution time

If an approval is only valid until 10:00:00 and the worker runs at 10:00:01, do not treat it as valid merely because the job entered the queue earlier. Define the evaluation timestamp, trusted clock, timezone, and transaction boundary.

## 18. Role management, privilege grants, and the two-person rule

An example beyond payments: **granting TenantAdmin or GlobalAdmin roles**.

A workflow may require:

- Requester holds **role:assignment:request** in the right tenant.
- Approver holds **role:assignment:approve** and is independent of requester/beneficiary per policy.
- Target user, target role, and tenant are verified from trusted sources.
- GlobalAdmin cannot be granted via ordinary TenantAdmin endpoints.
- Approval binds to **targetUserId, targetRole, tenantId, expiry, and conditions**.
- Execution service revalidates all parties' permissions and target assignment before writing.

### 18.1. Do not self-approve one's own privileges

Someone may initiate a privilege-elevation request for themselves while being barred from approving it; for special roles, policy may even **forbid self-requests** or require additional independent people. Rules must be predefined, never assuming that having a second reviewer allows every self-benefit.

### 18.2. Can the role recipient act as checker?

If `targetUser` is also a reviewer, they have a conflict of interest. Policy may forbid the beneficiary from approving, even if they were not the requester. To enforce this, check **requester, approver, beneficiary, and their relationships**.

### 18.3. Approvals for policy changes themselves

If someone changes the quorum rule from 2 to 1 and then self-approves a payment, the two-person rule was bypassed at the **PAP** instead of the payment API. Sensitive policy changes also require separated review/approval, versioning/auditing, and least-privilege publishing authority.

## 19. Two-person rule for owner transfer, data deletion, and export

| Action | Why is it sensitive? | Evidence to bind |
|---|---|---|
| **tenant:transfer_owner** | Transfers administrative control of organizational assets | Source/target owner, tenant, consent, approval |
| **document:bulk_delete** | Can wipe many resources | Tenant, query snapshot, item IDs/scope, count |
| **customer_data:export** | Large-scale data exfiltration risk | Tenant, data types, fields, filters, recipient, expiry |
| **policy:publish** | Can broaden privilege grants | Diff, policy hash, actor/reviewer, version |
| **key:rotate** | Impacts security and availability | Key ID, environment, scope, schedule |
| **billing:refund** | Financial risk | Amount, currency, beneficiary, invoice, requester |

**Checker permission does not grant access to every object.** A T-ALPHA reviewer cannot approve a T-BETA bulk export merely because both use the export action. For object/field-level data, both request and execution must enforce tenant/object/field scopes.

### 19.1. Bulk actions require an immutable scope definition

If a request says "delete all documents matching filter X," the matching item list can change by the time the job runs. The contract must specify whether the approval covers a **snapshot of item IDs** or an **approved bounded live query**, and revalidate each item if policy depends on object-level attributes. Never approve a narrow filter and execute with a broader one.

### 19.2. Exports and job results

Approving creation of an export does not automatically grant everyone permission to download the resulting file. Job status, results, and signed URLs need separate object-level/field-level authorization, expiration, and auditing. Workloads using broad service accounts must still obey the authorization approved for the job.

## 20. Review UI: show exact content, decide on server

A proper UI should clearly display:

- Requester, tenant, action, resource.
- Amount and currency; payee and appropriately masked destination account.
- Diff between the current version and prior version if the request was edited.
- Risk tier, applicable policy, number of approving reviewers, and remaining required count.
- Expiration, constraints, and post-execution effects.
- Approve/Reject buttons based on current permissions, plus step-up mechanisms when needed.

However:

- **Hiding Approve for the requester does not replace server-side Deny.**
- **Disabling buttons in the frontend does not protect against direct HTTP or GraphQL mutations.**
- Do not serialize sensitive payloads to reviewers lacking view permission.
- Do not trust a "2 of 2" value sent from the client as an authorization decision.
- When the server reports the request is stale, force the reviewer to reload the snapshot/digest before approving.

### 20.1. UX must not masquerade as evidence

A "I have carefully reviewed this" checkbox can assist workflow, but does not prove content was actually read. Policy may require explicit confirmation, step-up, and clear diff display, while the server still enforces identity/permissions and content binding.

## 21. Protecting REST, GraphQL, workers, and internal APIs

The two-person rule is often bypassed via secondary access paths:

~~~graphql
mutation {
  releasePayment(intentId: "PAY-102") {
    status
  }
}
~~~

If REST release is guarded while a GraphQL resolver calls `paymentRepo.release` directly, the checker can be bypassed. Similarly, an admin batch endpoint or internal worker API could write `Executed` without checking approvals.

**Requirement:** Every entry point leading to the same side effect must share **the same domain enforcement** and verify quorum before execution.

### 21.1. Direct database updates

Application database credentials should not hold arbitrary `UPDATE` access to sensitive states if roles/stored procedures or controlled services can isolate them. RLS/column constraints/unique idempotency keys reduce risk, **but do not understand real-human independence rules**, so the PEP must still enforce workflow rules.

### 21.2. Background workers

A worker technically authorized to disburse funds does not imply every queued job has two-person approval. The worker must verify job provenance, tenant, digest, revision, quorum, policy, expiry, and replay protection before side effects.

### 21.3. Webhooks and callbacks

A payment provider callback may notify that payout completed. Webhook signatures and idempotency must be verified. Never allow an external webhook containing **approvedCount=2** to replace internal reviewer decisions.

### 21.4. Service delegation

When an internal service calls on behalf of a user, the system must record the **real actor**, delegated scope, user identity, and workload identity. Never count a service and a human requester as "two people" under the two-person rule.

## 22. Fail closed, 401/403/404/409/503, and error states

| Situation | Appropriate behavior | Invariant |
|---|---|---|
| Unauthenticated | 401/challenge | No approval written |
| Reviewer lacks permission in tenant | 403/404 per policy | No valid approval |
| Reviewer matches requesterHumanId | Deny | Quorum does not increase |
| Reviewer already approved this revision | 409/idempotent per contract | Not counted twice |
| Out-of-scope tenant/resource | Consistent 404 or 403 | Leaks no data from other tenants |
| Digest/revision mismatch | 409/412, require re-review | Old approval not applied to new content |
| Intent expired/cancelled | 409/410 or contract status | No execution |
| Quorum unmet | Pending/Ready=false | No side effect committed |
| PDP/PIP unavailable | 503/Indeterminate | Never use ungrounded Permit |
| Transaction conflict | 409 or retryable | No double execution |
| Already executed on repeat request | Return idempotent result if identity matches | No duplicate payout |

**Fail closed** does not require returning 403 for every error. It means **without a valid Permit and sufficient independence evidence, the PEP produces zero side effects**. Operational logs must distinguish policy **Deny** from **Indeterminate** caused by missing data or system failures.

### 22.1. Do not leak identities/tenants via errors

If a reviewer in T-BETA tries to approve PAY-102 in T-ALPHA, the response must not reveal the amount, vendor name, or list of approving reviewers. A uniform 404 can be returned while internal audits log the specific reason code.

## 23. Caching, revocation, and policy-version drift

Decision inputs can change:

- Reviewer has their role revoked or leaves the tenant.
- Requester's account is locked.
- Policy increases reviewer count or adds a conflict-of-interest Deny.
- Intent changes digest/revision.
- Payment transitions state or beneficiary account changes.
- Identity binding discovers two user accounts share one humanId.
- Approval is revoked or expires.

### 23.1. Never cache Permits indefinitely

Decision cache keys must include subject, action, tenant, resource, revision/digest, policyVersion, and relevant context. TTL cannot replace revocation if policy demands fast effect. For sensitive execution, re-evaluate or use version fences from authoritative sources.

### 23.2. Version fencing for approvals

Approvals can store `policyVersion`, `identityVersion`, `membershipVersion`, and `intentRevision`. The executor must verify versions still meet **minimum effective versions** or reauthorization contracts. An old approval row must never bypass a newly mandated two-checker policy.

### 23.3. Out-of-order events

An **ApprovalRevoked v4** event may arrive at a cache before **Approved v3**. Consumers must not let a late v3 event restore a revoked approval. Use monotonic sequences, idempotent handlers, reconciliation, and consumer-lag alerts.

### 23.4. Multi-region

If two PDP/PEP regions observe approvals or memberships at different versions, one region might think Ready too early. For sensitive transfers/payments, enforce explicit consistency/fencing mechanisms, or block whenever quorum and current permissions cannot be verified.

## 24. Break-glass and emergency exceptions

In an emergency, no reviewer may be available. **Never silently disable the two-person rule** via a request flag **force=true** or by letting GlobalAdmin self-approve in normal code paths.

If an organization permits **break-glass**, design a dedicated approved workflow:

- Trigger conditions and severity threshold for incidents.
- Temporary special permissions, minimal scope, expiration, and step-up AuthN.
- Mechanism recording activator, reason, evidence, and notifications.
- Limits on allowed actions; some actions may be strictly non-bypassable.
- Independent post-hoc review and near-real-time alerting.
- Revocation of emergency privileges once the incident ends.

**Break-glass is not ordinary compliance with the two-person rule.** It is a **controlled exception** that must be declared and monitored per organizational policy; never mark audits as "dual approval fulfilled" when fewer than two humans participated.

## 25. Auditing, non-repudiation, and operational observability

An audit event for a two-person workflow must be sufficient to answer:

- Who initiated? How were userId and humanId authenticated?
- Who reviewed? Real identity, role, tenant, authentication method, and scope?
- What content was reviewed? Revision/digest, amount/currency, resource IDs?
- What was the decision? Permit, Deny, Indeterminate, reason code, policy version?
- Was the approval still valid at execution time?
- Who/which worker executed? Actual outcome, transaction/job/provider ID?
- Were there revocations, retries, break-glass, conflicts, or payload edits?

| Audit field | Example | Value |
|---|---|---|
| tenantId | T-ALPHA | Permission boundary |
| intentId / revision | PAY-102 / 3 | Exact request |
| payloadDigest | sha256:... | Bound content |
| requesterUserId / requesterHumanId | U-17 / H-17 | Maker |
| reviewerUserId / reviewerHumanId | U-29 / H-29 | Checker |
| action | payment:approve | Action |
| policyVersion | v13 | Applied policy |
| decision | Permit | PDP result |
| effectRecorded | approved | Workflow event |
| requiredReviewerCount | 2 | Rule quorum |
| requestId / timestamp | req-901 / UTC | Correlation |
| executionOutcome | pending/executed/blocked | Actual side effect |

Example approval event:

~~~json
{
  "requestId": "req-901",
  "tenantId": "T-ALPHA",
  "intentId": "PAY-102",
  "revision": 3,
  "payloadDigest": "sha256:EXAMPLE_DIGEST",
  "requesterHumanId": "H-17",
  "reviewerUserId": "U-29",
  "reviewerHumanId": "H-29",
  "action": "payment:approve",
  "decision": "Permit",
  "policyVersion": "v13",
  "effectRecorded": "approved",
  "executionOutcome": "pending"
}
~~~

### 25.1. Auditing is not automatically a digital signature

A log proves the system recorded an action, **but does not automatically guarantee legal non-repudiation**. Where strict **non-repudiation** is required, apply digital signatures, key protection, transaction signing, retention, and appropriate standards; those controls complement AuthZ/SoD.

### 25.2. Protecting audit data

Do not log raw tokens, OTPs, passwords, full bank account numbers, or unnecessary personal data. Audits may store masked beneficiaries, digests, and references to encrypted/protected records. Audit read access and retention require dedicated policies.

### 25.3. Metrics and alerts

- Rate of rejected self-approvals and duplicate-human attempts.
- Count of requests awaiting reviewers, pending age, expired/rejected rates.
- Distribution of `requiredReviewerCount` by action/risk type.
- Count of Ready intents blocked at execution by reauthorization.
- Count of approvals with digest/revision mismatches.
- Latency between final reviewer and execution.
- Count of sensitive actions missing audit/approval (target: 0).
- PDP/PIP timeout rate, stale memberships, policy-version drift.
- Break-glass count, reasons, and post-review completion rate.
- Duplicate provider payments/retry conflicts and reconciliation findings.

Metrics do not replace investigation conclusions; high Deny counts could reflect stale UIs, misconfiguration, or suspicious activity.

## 26. Common mistakes when implementing the two-person rule

### Mistake 1: Treating two accounts as two humans

An uses U-17 to create a request and U-88 to approve, even though both share humanId H-17. **Fix:** Canonical identity, identity linking, server-side independence checks.

### Mistake 2: Two Approve clicks from one reviewer

Binh clicks twice and `approvedCount` increments to 2. **Fix:** Unique constraint on humanId+intentRevision, quorum computed from distinct approvals.

### Mistake 3: Relying on role name without checking tenant

PaymentReviewer of T-BETA approves a T-ALPHA payment. **Fix:** Scoped role assignments and verified resource tenant.

### Mistake 4: Blocking self-approval only on the frontend

Maker hides the button yet calls POST /approve directly. **Fix:** PEP/PDP checks `requesterHumanId != reviewerHumanId`.

### Mistake 5: Trusting `approvedBy` or `isApproved` from the body

Client sends JSON impersonating an approver. **Fix:** Derive reviewer identity from AuthN and store records on server.

### Mistake 6: Not binding approval to payload

Payee/amount is changed after review and still executes. **Fix:** Immutable revision/digest and re-approval upon material changes.

### Mistake 7: Counting all approval rows

One rejected row and one approved row get counted as two. **Fix:** Quorum counts only valid approvals with `effect=approved`, matching digest/revision, neither revoked nor expired.

### Mistake 8: Relying solely on a Ready flag

Worker sees `status=ready` and pays out, ignoring role/revocation/expiry. **Fix:** Execution PEP revalidates quorum, context, and resource state.

### Mistake 9: Letting requester alter `requiredReviewerCount`

Client sends `reviewerCount=1` to drop the second person. **Fix:** Threshold comes from versioned policy, never from input.

### Mistake 10: Reviewer delegates to the maker themselves

A delegation account is used to mask `realActor`. **Fix:** Audits and policies evaluate `realHumanId`/`effectiveSubject` without breaking SoD.

### Mistake 11: Counting actor + service account as two people

A user and a worker have two principal IDs, yet a worker is not a human reviewer. **Fix:** Separate workload execution from human approvals.

### Mistake 12: Failing to protect approval records from modification

Maker or a job can update the approval table directly. **Fix:** Least-privilege DB roles, domain services, validation, and auditing.

### Mistake 13: Transaction writes payment before checking quorum

API returns 403 for missing reviewer yet already created the transfer. **Fix:** Check before side effects, transaction/outbox, and DB/provider tests.

### Mistake 14: GraphQL or batch API lacks SoD

REST requires a checker while a GraphQL mutation `releasePayment` updates directly. **Fix:** Shared domain enforcement across all entry points.

### Mistake 15: Forgetting policy changes or revoked reviewers

Approval was recorded while the reviewer had permissions, and the worker runs long after permissions were revoked. **Fix:** Freshness/version contract, reauthorization at execution.

### Mistake 16: Break-glass masquerading as dual approval

An emergency override is logged as "2 approvals" despite only one person acting. **Fix:** Separate event type, flag exception, monitor/post-review.

### Mistake 17: Two reviewers share a conflict of interest

Two different people, yet both are beneficiaries or share a policy-prohibited interest. **Fix:** Conflict-of-interest ABAC, not just distinct IDs.

### Mistake 18: Treating step-up MFA as a second person

One reviewer completing two-factor authentication does not equal two people. **Fix:** Distinguish authentication factors from independent human approvals.

## 27. Two-person rule test matrix

Fixtures: U-17/H-17 is maker in T-ALPHA; U-88/H-17 is alternate account; U-29/H-29 and U-34/H-34 are reviewers in T-ALPHA; U-70/H-70 is reviewer in T-BETA. PAY-101 requires one independent reviewer; PAY-102 requires two independent reviewers. Use only synthetic data on authorized test systems.

| # | Scenario | Expected outcome |
|---|---|---|
| 1 | Unauthenticated caller invokes approve | 401/blocked, no approval recorded |
| 2 | U-17 creates valid PAY-101 | PendingReview, no payout |
| 3 | U-17 self-approves PAY-101 | Deny SELF_APPROVAL |
| 4 | U-88/H-17 approves PAY-101 | Deny, same real human |
| 5 | U-29/H-29 approves PAY-101 | May meet one-reviewer quorum |
| 6 | U-29 approves PAY-101 twice | Only one approval, no double counting |
| 7 | U-29 and U-34 approve PAY-102 | May meet two-reviewer quorum if other conditions pass |
| 8 | Only U-29 approves PAY-102 | Not Ready, no payout |
| 9 | U-29 approves PAY-102 twice | Still only one reviewer |
| 10 | U-29 approves PAY-102 with two user accounts sharing H-29 | Only one humanId |
| 11 | U-17 and U-29 approve PAY-102 | Insufficient, maker does not count |
| 12 | U-70 of T-BETA approves PAY-102 of T-ALPHA | Deny tenant scope |
| 13 | User lacking payment:approve calls endpoint | Deny function |
| 14 | Reviewer holds role in another project | Deny out of resource scope |
| 15 | Reviewer holds role but membership suspended | Deny |
| 16 | Reviewer identity binding unknown | No Permit |
| 17 | Reviewer has role but action/amount exceeds limit | Deny |
| 18 | Reviewer has conflict-of-interest with beneficiary | Deny per policy |
| 19 | Reviewer uses maker's impersonation session | Check realHumanId, do not break SoD |
| 20 | Delegated approval executed by maker themselves | Does not create an independent reviewer |
| 21 | Body sends `approvedBy=U-29` from U-17 | Does not spoof approval |
| 22 | Body sends arbitrary `reviewerHumanId=H-29` | Ignore or reject, take from trusted identity |
| 23 | Body sends `requiredReviewerCount=1` | Does not lower quorum |
| 24 | Body sends `status=ready` or `force=true` | Does not transition state |
| 25 | Reviewer approves expired intent | No approval recorded |
| 26 | Reviewer approves cancelled/rejected intent | No approval recorded |
| 27 | Reviewer approves old revision | Conflict, not counted for new revision |
| 28 | An edits amount after Binh approved | Old approval no longer qualifies |
| 29 | An edits beneficiary account after Binh approved | Require re-review |
| 30 | An edits currency after approval | Do not use old approval |
| 31 | Client-sent digest mismatches server | No approval recorded |
| 32 | Approval record has digest differing from current | Executor does not count it |
| 33 | One approval approved, one rejected | Does not meet two approvals |
| 34 | One approval revoked | Not counted toward quorum |
| 35 | Approval expires before execution | Do not execute if policy requires still-valid |
| 36 | Reviewer role revoked before execution | Reauthorize per policy; never use stale Permit |
| 37 | Maker disabled after request | Evaluate per current execution policy |
| 38 | Tenant suspended before execution | Do not disburse against policy |
| 39 | PDP/PIP unavailable at approve | Do not record approval as Permit |
| 40 | PDP/PIP unavailable at execute | Do not disburse |
| 41 | PDP uses stale policy version for quorum | Version fence/revalidation blocks |
| 42 | Same humanId from two IdP identities | Link identities accurately, never double count |
| 43 | Two reviewers approve concurrently | Unique + transaction, no lost or over-counted votes |
| 44 | Request increments revision during approval | Do not attach approval to wrong revision |
| 45 | Two executors run same Ready intent | Only one side effect, deduplicated |
| 46 | Transaction rolls back after approval insert | No review or invalid state persisted |
| 47 | Mandatory audit/outbox write fails | Do not fake successful commit |
| 48 | Payment provider times out then retries | No duplicate payout, reconciliation/idempotency |
| 49 | Worker receives fake PAY-102 job lacking approvals | Never trust queue as Permit |
| 50 | REST release blocked while GraphQL release is open | Test FAILS if bypass exists |
| 51 | Batch approval contains out-of-tenant request | Do not count/write out-of-scope request |
| 52 | Payment release endpoint has only UI guard | Direct HTTP test must be Denied |
| 53 | Approver GETs review details of another tenant | Deny object/field level |
| 54 | Error response leaks beneficiary/amount of another tenant | Test FAILS |
| 55 | Valid break-glass per special workflow | Audit records dedicated exception type |
| 56 | Break-glass missing scope/expiry | Deny |
| 57 | Someone edits `reviewerCount` policy and self-executes | PAP change governance/SoD blocks |
| 58 | Target GlobalAdmin role self-approved by beneficiary | Deny per privileged grant policy |
| 59 | Approval created for tenant A reused in tenant B | No cross-tenant reuse |
| 60 | Valid approval audit | Includes actor/humanId/intent/revision/digest/policyVersion |
| 61 | Execution audit | Includes quorum evidence and real outcome |
| 62 | API returns 403 yet payment was released | Test FAILS: side effect |
| 63 | UI shows Ready early due to cache | Execution PEP still blocks unmet quorum |
| 64 | Revoke v4 event arrives before approve v3 event | Does not resurrect old approval |
| 65 | M-of-N policy needs Finance + Security two people | One person with two roles never counts as two |
| 66 | Counting userId only when humanId matches | Test FAILS, must count canonical human identity |

### 27.1. What data should be inspected during testing?

Do not assert only HTTP status:

- Count of valid approval records **by humanId, revision, and digest**.
- Pending/Ready/Executed status and valid transitions.
- Ledger/payment transaction or actual resource mutation.
- Job queue, outbox events, provider calls, and idempotency records.
- Role/membership/identity bindings used at decision time.
- Policy version and threshold actually applied.
- Audit/trace with actor, action, resource, tenant, reason, effect, and outcome.
- Responses/GraphQL leaking no beneficiary or out-of-scope data.

An API returning 403 that still creates a payment order or calls the provider is a **security failure**.

### 27.2. Integration test examples

~~~ts
describe("Two-person rule on payment release", () => {
  it("rejects self-approval", async () => {
    const before = await testDb.approvalCount("T-ALPHA", "PAY-101");
    const res = await request(app)
      .post("/api/tenants/T-ALPHA/payment-intents/PAY-101/approve")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .send({ observedDigest: "TEST_DIGEST_PAY101" });

    expect(res.status).toBe(403);
    expect(
      await testDb.approvalCount("T-ALPHA", "PAY-101")
    ).toBe(before);
  });

  it("does not count two accounts of one person as two reviewers", async () => {
    await testFixture.review("PAY-102", "U-29");

    const res = await request(app)
      .post("/api/tenants/T-ALPHA/payment-intents/PAY-102/approve")
      .set("Authorization", "Bearer TEST_TOKEN_U29_ALT")
      .send({ observedDigest: "TEST_DIGEST_PAY102" });

    expect([403, 409]).toContain(res.status);
    expect(await testDb.distinctReviewerCount("PAY-102")).toBe(1);
    expect(await testDb.paymentStatus("PAY-102")).not.toBe("executed");
  });

  it("cannot release a request before quorum", async () => {
    await testFixture.review("PAY-102", "U-29");

    const res = await request(app)
      .post("/api/payment-intents/PAY-102/execute")
      .set("Authorization", "Bearer TEST_WORKER_TOKEN");

    expect([403, 409, 503]).toContain(res.status);
    expect(await testDb.paymentStatus("PAY-102")).not.toBe("executed");
    expect(await testProvider.releaseCount("PAY-102")).toBe(0);
  });

  it("invalidates approvals after a material edit", async () => {
    await testFixture.review("PAY-102", "U-29");
    await testFixture.changeBeneficiaryAndIncrementRevision("PAY-102");

    expect(await testDb.validApprovalCount("PAY-102")).toBe(0);
    expect(await testDb.paymentStatus("PAY-102")).not.toBe("executed");
  });
});
~~~

**Test limitations:** `TEST_TOKEN` and `TEST_WORKER_TOKEN` are placeholders for authorized test fixtures. HTTP expectations may vary by API contract, but the invariant never changes: **without a valid quorum, there are zero side effects**. Testing two accounts of one person requires a trustworthy identity-linking test fixture.

## 28. Case study: GlobalAdmin privilege escalation

A SaaS app has a member-management screen. U-17 is TenantAdmin of T-ALPHA and wants to grant GlobalAdmin to U-17 via endpoint:

~~~http
POST /api/roles/assign HTTP/1.1
Authorization: Bearer <TEST_TOKEN_U17>
Content-Type: application/json

{
  "targetUserId": "U-17",
  "targetRole": "GlobalAdmin",
  "tenantId": "T-ALPHA",
  "approvedBy": ["U-17", "U-88"]
}
~~~

U-88 is U-17's own alternate account. The backend only checks **approvedBy.length >= 2**, without checking approver roles, real identities, tenant scope, or who submitted the list.

**Requirements:**

1. List at least eight flaws or wrong assumptions in this design.
2. Distinguish permissions **role:assignment:request**, **role:assignment:approve**, and **role:assignment:execute**.
3. Explain why two user IDs still represent only one person.
4. If policy forbids beneficiary self-approval, who else must be checked?
5. Design an immutable approval request and state which fields must bind into its digest.
6. Describe how to prevent changing `targetRole` after two reviewers approve.
7. Design handling when an approver has GlobalRoleReviewer revoked before execution.
8. List at least six test cases and how to verify no unauthorized role assignment occurred.
9. When break-glass is valid, how must it be recorded without falsely claiming dual approval?

### Solution hints

1. **Flaws:** Trusting body `approvedBy`, merely counting strings, not authenticating approver users, not binding roles/scope, not checking self-benefit, not checking creator, lacking payload binding, lacking state machine/expiry, letting TenantAdmin grant GlobalAdmin, missing outbox/audit and replay protection.
2. **Permissions:** Request allows proposing within scope; Approve is an independent reviewer action on an intent; Execute is limited to an authorized service/actor once workflow completes. All permissions must be checked on the server.
3. **Identity:** U-17 and U-88 map to the same canonical `humanId` H-17, so they do not satisfy two independent people.
4. **Conflict:** `targetUserId`/beneficiary must also be checked, not only requester. If beneficiary self-approves, Deny per conflict-of-interest.
5. **Digest:** tenant, target user, target role, permission scope, expiry, reason/justification, requester, policy requirement, and revision.
6. **Material edit:** Increment revision, invalidate prior approvals; executor checks content digest and version.
7. **Revoke:** Apply freshness/reauthorization policy; if an approval is no longer valid, do not execute; require an eligible replacement reviewer.
8. **Tests:** Self-approval, alternate account, cross-tenant role, edited target role, duplicate approval, revoked role, policy unavailable, execution before quorum, direct GraphQL bypass; verify DB role assignments and audit/outbox.
9. **Break-glass:** Separate event with actor, reason, expiry, scope, step-up, and post-review, never falsely logged as "two-person approved."

## 29. Checklist for implementing the two-person rule safely

- [ ] Clearly define which actions require the two-person rule and their risk thresholds.
- [ ] Explicitly write whether policy is maker + checker or two checkers, avoiding miscounting people.
- [ ] Define canonical human identity and handling for multiple accounts, impersonation, and delegation.
- [ ] Separate permissions for request, read review, approve/reject, cancel, execute, and audit.
- [ ] Scoped RBAC and ABAC by tenant, resource, amount, status, and conflict of interest.
- [ ] Maker cannot self-approve when policy forbids; matching `humanId` is also blocked.
- [ ] Each reviewer is counted at most once per intent revision.
- [ ] Quorum is computed from **valid** approvals, not from a counter or request body.
- [ ] Requests/payloads are canonicalized, versioned, and immutably digested.
- [ ] Material edits create a new revision or require re-review.
- [ ] Approvals record exact reviewer identity from AuthN and resource scope from DB.
- [ ] Consistent expiry, revocation, rejection, cancellation, and state machine exist.
- [ ] Worker/executor revalidates quorum, policy, membership, tenant, digest, and resource state.
- [ ] Side effects occur only after Permit and sufficient independence evidence.
- [ ] Transactions and conditional writes prevent races, replays, and double execution.
- [ ] External APIs/payment providers have idempotency and reconciliation.
- [ ] REST, GraphQL, internal APIs, batch, CLI, and workers share common enforcement.
- [ ] Never let UI button hiding replace server checks.
- [ ] Changes in PAP/quorum thresholds also undergo appropriate review/approval.
- [ ] Cache/revocation/policy version drift never keeps stale Permits alive beyond contract.
- [ ] Fail closed when reviewers are missing, attributes are missing, or PDP/PIP is unavailable.
- [ ] Break-glass is a separate exception with scope, expiry, audit, and post-review.
- [ ] Never count workloads or MFA factors as a second person.
- [ ] Audits include requester/reviewer human IDs, tenant, digest, version, and outcome.
- [ ] Test self-approval, same humanId, duplicates, cross-tenant, stale revisions, and unmet quorum.
- [ ] Test concurrency, rollback, provider side effects, job/GraphQL bypasses, and revocations.
- [ ] After Deny, verify DB/queue/provider/cache/audit, not just HTTP responses.

## Key takeaways

**The two-person rule protects sensitive actions by requiring verified participation from independent humans per policy.** Maker–checker typically means **one proposer and another approver**, whereas **two reviewers excluding the requester** typically requires **three people total**. One reviewer with two accounts, two button clicks, two tokens, or a worker does not constitute two independent humans.

Evaluate **subject – action – resource – context**, scoped RBAC/ABAC, tenant, identity linking, conflicts of interest, and per-step permissions; bind reviews to **immutable revisions/digests**; and execute only when sufficient valid approvals and conditions still hold. Server PEPs must block every bypass path, prevent TOCTOU/replays, fail closed when evidence is missing, and audit the exact person, content, version, and actual outcome.
