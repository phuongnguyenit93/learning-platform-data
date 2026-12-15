# Maker-checker: separating creators from verifiers/approvers

A finance employee creates a payment request for 250 million VND while also holding the `finance_approver` role. If the API only checks the role and accepts `POST /payments/P-17/approve`, that person can **self-approve the proposal they created**. This is a *Separation of Duties* (SoD) vulnerability: a single subject controls both creating a transaction and the independent verification step designed to prevent errors or fraud.

Another scenario: Mai creates a proposal and Binh approves it. After Binh approves the 250-million version, Mai edits the amount to 900 million while the system retains the "approved" status. Although the creator and approver were originally different, the approval **is no longer bound to the current content**.

**Maker-checker** is a mechanism requiring the person who **creates/initiates or materially modifies content (maker)** and the person who **verifies/approves it (checker)** to satisfy independence conditions under policy. This mechanism is also called the *four-eyes principle* when at least two genuine individuals must participate. The objective is not merely two button clicks, but guaranteeing **the right person, right action, right data version, right scope, and right time**.

This lesson belongs to the **Separation of duties** chapter in the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Learners combine **authentication and authorization**, RBAC, ABAC, object-level permissions, tenant isolation, policy decision/enforcement, auditing, and access-control vulnerability testing to implement maker-checker safely on the **server**.

## 1. What problem does maker-checker solve?

Consider the lifecycle of a purchase request:

```text
Mai (maker) creates/edits proposal PR-17
    -> submits revision=5, amount=250,000,000 for approval
Binh (checker) verifies supporting documents, content, and permissions
    -> approves exact revision=5
Only then may the system transition state / execute the approved action
```

Purposes of the independent checker step:

- Reduce the chance of one person creating and self-confirming an erroneous or fraudulent transaction.
- Require important content to be verified before triggering consequences such as payments, large data exports, or granting administrative roles.
- Produce audit evidence: **who created it, who verified it, which version, under which policy, and what the execution outcome was**.
- Prevent overly broad operational roles or permissions from being used to bypass business controls.
- Divide accountability among proposer, approver, and executor when the workflow requires it.

**Maker-checker does not guarantee protection against collusion.** Two individuals can conspire to commit fraud; this mechanism is a risk-reduction layer. Additional measures such as limits, multi-tier approvals, anomaly detection, reconciliation, and independent oversight may still be needed.

### Not every action needs maker-checker

Reading a public report within granted scope generally does not need two people. Large fund transfers, cancelling accounting entries, approving contracts, changing authorization policies, granting admin roles, or exporting sensitive data may require this workflow depending on risk.

**Policies must explicitly define which actions require a checker**. Never use a blanket rule like "every POST requires approval" or "anyone with manager role skips approval."

## 2. Roles in a maker-checker transaction

| Role/concept | Responsibility | What to distinguish |
| --- | --- | --- |
| **Maker / proposer** | Drafts or initiates a change, submits the version for approval | Do not assume it is only `createdBy` |
| **Material editor** | Modifies critical data after creation | May need to be counted as maker of the new revision |
| **Submitter** | Formally sends the proposal into the approval workflow | Not necessarily the initial creator |
| **Checker / reviewer** | Independently verifies completeness and validity of content | Reviewing does not necessarily mean final approval |
| **Approver** | Makes the approval decision within limits, scope, and permissions | Approver role must still pass SoD on the specific request |
| **Executor / finalizer** | Executes business effects after sufficient approvals | May be a service, worker, or another person |
| **Policy owner** | Defines workflows, limits, and exceptions | Does not grant this person power to bypass all checks |
| **Auditor** | Inspects process evidence and evaluates independently | Audit read access does not grant approval permission |

For example, `createdBy=Mai`, `submittedBy=Lan`, and `lastMaterialEditedBy=Binh`. If the maker-checker policy only forbids Mai from approving, Binh could self-approve the critical change he made.

Therefore, **the maker set of the exact request revision** must be determined:

```text
makerIdentityKeys(revision 5)
  = { creator, submitter, material-field editors }
  according to the published policy for the workflow
```

Not every minor edit necessarily turns an editor into a maker: fixing a typo in an internal note might not affect the amount. However, **the "material change" rule must be explicit and tested**, never letting the client claim `isMaterial=false` to keep old approvals valid.

## 3. Maker-checker and the two types of Separation of Duties

### Static Separation of Duties (SSoD)

**Static SoD** places constraints on role/permission grants or memberships, preventing a single person from simultaneously holding conflicting roles.

Example:

```text
A user cannot be simultaneously granted:
  role payment_creator
  AND role payment_approver
within the same policy-prohibited scope.
```

Advantage: prevents conflicts starting at **provisioning**. Limitation: many small organizations need one person to hold both roles for **different transactions**, while barring them from self-approving their own transactions.

### Dynamic Separation of Duties (DSoD)

**Dynamic SoD** evaluates relationships and history **per transaction or execution context**. A user may hold both maker and approver roles, yet:

```text
ALLOW approve(PR-17) when:
  user has approve permission on PR-17
  AND user is not a maker of the revision to be approved
  AND all additional conditions are satisfied.
```

For instance, Mai holds both creator and approver roles. Mai can approve PR-18 created by Lan, but **cannot approve PR-17 created by Mai herself**.

| Scenario | SSoD | DSoD |
| --- | --- | --- |
| A user is granted both maker and checker roles | Can block immediately at role assignment | May allow if policy does not forbid globally |
| User both creates and approves the same request | Can prevent indirectly via separate roles | **Blocks directly** by transaction/revision |
| User approves a request created by someone else | Depends on assigned roles | Evaluated on the specific transaction |
| Checking editor/submitter history | Not solved by roles alone | Requires trusted historical data |
| Permissions change between two points in time | Needs role grant/revocation process | Needs re-evaluation at approval/execution time |

Both mechanisms **can be combined**: prohibit dual assignment of certain high-risk roles, **and** always verify an independent approver on the exact resource.

## 4. "Two accounts" does not guarantee "two independent people"

A serious bug is checking only:

```ts
if (request.createdByUserId !== approverUserId) {
  allow();
}
```

This is insufficient in scenarios such as:

- The same person owns two different accounts.
- A service account approves under delegation from the maker themselves.
- A manager is using `act as` for another user.
- One person approves using both a corporate account and a support account.
- A worker runs under a `service-account`, making `actorId != makerId` always true even when the job is controlled by the maker.

When risk requires independence between **real human beings**, an authoritative identifier or linkage is needed to recognize accounts representing the same person. Illustrative name: `verifiedHumanKey`, verified by IAM/identity governance. Never construct this key from email, display name, or a client-supplied `req.body.humanId`.

### Verifying real identity and delegated principals

| Attribute | Example | Purpose |
| --- | --- | --- |
| `authenticatedPrincipalId` | `user-binh` | Authenticated account/session |
| `verifiedHumanKey` | `human-204` | Individual identity from a trusted source |
| `actingOnBehalfOfHumanKey` | `human-101` | Represented person in a delegation flow |
| `tenantMembership` | Tenant A/P-10, active | Actual scope of subject |
| `approvedDelegation` | Grant with target/action/expiry | Whether delegation is authorized |
| `makerHumanKeys` | `human-101`, `human-103` | People excluded from acting as checker for the revision |
| `reviewerHumanKey` | `human-204` | Person who completed independent review |
| `approverHumanKey` | `human-205` | Person who approves |

**If required independence cannot be verified, do not assume two different account IDs suffice.** Depending on policy, the system must block, require manual review, or invoke a governed exception workflow.

Nor should one claim a `verifiedHumanKey` alone stops all collusion or conflicts of interest. Controls for relatives, direct reporting lines, or conflicts of interest require separate data and rules if mandated by the organization.

## 5. Maker-checker in the subject–action–resource–context model

An approval request is a full authorization decision:

```text
authorize(
  subject = authenticated checker,
  action = "purchase.approve",
  resource = PR-17 at revision 5,
  context = makerSet, reviewer, project, tenant,
            limits, state, session, policy
)
-> PERMIT | DENY | INDETERMINATE
```

| Component | Trusted attributes required | Common mistake |
| --- | --- | --- |
| **Subject** | User ID, verified identity, membership, role, limits | Trusting role/identity in body |
| **Action** | `purchase.review`, `purchase.approve`, `payment.execute` | Using `purchase.update` permission to approve |
| **Resource** | `tenantId`, `projectId`, amount, state, revision, snapshot hash | Approving another resource via ID |
| **Context** | Maker set, reviewer evidence, MFA, approval policy, timestamp | Trusting `isIndependent=true` sent by client |

A policy may require simultaneously:

```text
PERMIT purchase.approve when:
  authenticated subject has active membership
  AND subject.tenantId == purchase.tenantId
  AND subject has scope for purchase.projectId
  AND RBAC/ABAC allows purchase.approve
  AND subject is within limit and meets step-up if needed
  AND purchase.status == reviewed
  AND checker matches no maker of the revision being approved
  AND checker differs from prior reviewer if policy mandates
  AND review evidence belongs to exact purchase/revision/content
  AND revision remains valid, content unchanged after review
  AND no mandatory deny applies
```

**An RBAC approver role is necessary but not sufficient.** That person must also have permission on **the specific request**, be independent of the maker, and not exceed tenant or amount limits.

### Tenant isolation and object-level permissions

An approver of tenant A cannot approve PR-88 of tenant B even if both tenants have a project ID `P-10`. Within tenant A, an approver who only manages P-10 also cannot approve request P-20 by default.

Tenant in the URL/header is only a selector. The backend must load **the actual tenant and project from the resource**, verify membership/authority from a trusted source, and only then evaluate maker-checker.

## 6. Illustrative workflow: draft → submitted → reviewed → approved

A two-step verification workflow:

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> submitted: submit/revision frozen
    submitted --> reviewed: independent reviewer confirms
    submitted --> rejected: reviewer rejects
    reviewed --> approved: independent approver approves
    reviewed --> rejected: approver rejects
    reviewed --> draft: material change, invalidate review
    submitted --> draft: maker edits content, creates new revision
    approved --> execution_pending: eligible for execution
    execution_pending --> executed: business commit
    execution_pending --> execution_failed: execution failure
    rejected --> draft: edit and resubmit new revision
```

This is an **illustrative state machine**, not a rule that every workflow needs both a reviewer and an approver. A simple four-eyes flow may consist solely of maker submit + checker approve. Complex workflows may require three or more independent approvals.

| State | Meaning | Illustrative valid actions |
| --- | --- | --- |
| `draft` | Maker is drafting | `purchase.update`, `purchase.submit` |
| `submitted` | Content frozen, awaiting reviewer | `purchase.review`, `purchase.reject` |
| `reviewed` | Valid review exists on current revision | `purchase.approve`, `purchase.reject` |
| `approved` | Final approval decision recorded | `purchase.execute` per separate policy |
| `execution_pending` | Awaiting business processing | Only authorized executor may perform |
| `executed` | Effect committed successfully | No repeat execution for the same transaction |
| `rejected` | Rejected | May allow editing and submitting a new version |
| `execution_failed` | Approved but execution errored | Retry/idempotency or reversal workflow |

**Approved ≠ executed.** Recording that a checker received Permit does not mean funds were transferred, roles were granted, or files were released. Audits must separate **the decision** from **the business outcome**.

### PEP must forbid arbitrary state transitions

A request:

```http
PATCH /purchases/PR-17
Content-Type: application/json

{ "status": "approved" }
```

must not substitute for the `purchase.approve` action. Draft update endpoints must enforce a **field allowlist**: forbid clients from modifying `status`, `approvedBy`, `reviewedBy`, `makerHumanKeys`, `approvalRevision`, or `snapshotHash`.

Never run `UPDATE purchases SET state=:req.body.state` for every role, because workflow state is **the result of an authorized action**, not an ordinary input field.

## 7. Approvals must bind to an immutable snapshot/revision

This is a core principle of maker-checker:

> The checker must approve **the exact content that will be executed**, not an ID whose content can be freely altered after sign-off.

Example:

```text
PR-17 revision 4: amount=250 million, recipient=Supplier-A
Binh reviews revision 4 -> APPROVED_REVIEW

Mai edits amount=900 million, recipient=Supplier-B
PR-17 revision 5
If revision 4 review is still reused -> VULNERABILITY
```

An approval record should bind to:

- `resourceId`, `tenantId`, and the request's actual scope;
- explicitly identified `revision` or content version;
- `snapshotHash` of the content being approved, if applicable;
- specific `action/stage`: `review`, `approve`;
- acting principal and **verified human identity**;
- timestamp, policy version, and approval conditions;
- approval validity/expiry and any revocation status.

### How should revisions and hashes be managed?

`snapshotHash` is a value computed by the server from a **canonical representation** of material data: amount, currency, recipient, line items, scope, and fields policy defines as material. Never accept a client-submitted hash as proof that content is unchanged.

The hash must bind to **the exact revision and tenant/resource**; do not hash only an amount string. Canonicalize property order, number formatting, currency units, and encoding deterministically so systems do not interpret data differently.

A hash **does not replace transactions, approval signatures, or authorization**. If both payload and hash can be overwritten after approval via another endpoint, hash comparison is worthless. Snapshots and revisions must be protected by storage and workflow controls.

### Handling material changes

| Change after review | Illustrative policy | Why? |
| --- | --- | --- |
| Increase amount from 250 to 900 million | New revision; **invalidate old review/approval** | Checker has not inspected the new amount |
| Change recipient or destination account | New revision, re-review | Risk/consequence changed |
| Add line item | New revision, re-review | Business value changed |
| Change request tenant/project | Separate workflow, usually invalidate | Scope changed; approver may no longer hold permission |
| Fix minor typo in notes | May not invalidate if policy permits | Must be clearly defined and tested |
| Change approval policy or limits | May require re-evaluation at approve/execute | Policy/authority changed |

A safe approach is to **freeze the entire snapshot under review** upon submission; if a user needs to modify material content, return it to draft, increment the revision, and invalidate prior approvals per rules.

## 8. Maker-checker decisions in the procurement example

Assumptions:

- Mai creates PR-17, amount 250 million, belonging to tenant A/P-10.
- Binh is a reviewer of A/P-10; Mai cannot review her own request.
- Lan is an approver of A/P-10 with a limit of 300 million.
- PR-17 is `submitted` at revision 5, snapshot hash `H5`.
- Reviewer must differ from maker; approver must differ from maker **and reviewer**.
- When the amount exceeds 100 million, the approver requires recent MFA under the illustrative policy.

| Request | Governing condition | Outcome |
| --- | --- | --- |
| Binh reviews PR-17 | Binh differs from maker, right tenant/project/role | **ALLOW** if other conditions hold |
| Mai reviews PR-17 | Mai is in maker set | **DENY** |
| Mai approves PR-17 despite holding approver role | Mai is in maker set | **DENY** |
| Binh approves PR-17 after reviewing | Two-stage checkers must be independent | **DENY** under example policy |
| Lan approves PR-17 after Binh's review | Within limit, valid MFA, differs from maker/reviewer | **ALLOW** |
| Approver with 100M limit approves 250M | Exceeds limit | **DENY** |
| Lan approves request in tenant B | Wrong tenant | **DENY** |
| Lan approves out-of-scope request P-20 | Lacks object/project permission | **DENY** |
| Lan approves revision 5 with revision 4 review | Snapshot/revision mismatch | **DENY** |
| Lan approves before review | Insufficient state/evidence | **DENY** |
| User with `purchase.update` uses PATCH to set `approved` | Lacks approve action | **DENY** |
| PDP cannot load maker history | Missing mandatory SoD basis | **Do not execute; fail closed** |

Limits, step counts, MFA criteria, and timeframes are **training policy examples** only; do not treat them as universal financial quotas or legal regulations.

## 9. Classifying conflicts: role, record, proxy, and interest

`makerId != checkerId` alone is not enough for every business workflow.

| Conflict | Example | Control |
| --- | --- | --- |
| **Role conflict** | One person granted two mutually exclusive roles | SSoD at provisioning |
| **Same transaction** | Creator self-approves request | DSoD on resource/revision |
| **Material editor** | Checker edited the request's amount | Add editor to the revision's maker set |
| **Delegation/proxy** | Maker asks assistant to approve on their behalf | Verify represented person and delegation rights |
| **Same human, different accounts** | Person holds both regular and admin accounts | Identity governance / verified identity key |
| **Same reviewer at multiple stages** | Binh both reviews and approves | Block if policy requires three people |
| **Approval limit** | Checker max authority 100 million | ABAC limits and currency |
| **Reporting line/related party** | Approver has conflict of interest | Dedicated conflict-of-interest policy if needed |
| **Service account** | Worker submits approval on user's behalf | Protect both actor and delegated human |
| **Tenant conflict** | Admin A approves B's resource | Strict tenant isolation unless explicit sharing policy |

**Role independence** and **human independence** are not the same. One person with two different roles is still **the same person**. And even if two people are different, if they collude, maker-checker cannot detect it on its own.

### Does someone editing for a maker become a maker?

If Binh is allowed to modify `amountMinor` after Mai created the request, decide whether **Binh becomes a material editor and is disqualified from approving that revision**. Under strict maker-checker policies, the answer is generally yes.

Do not clear `makerHumanKeys` during state transitions unless a workflow explicitly creates a new revision and recomputes the maker set **from trusted history**, avoiding "laundering" maker identity via proxy submission.

## 10. Architecture: Policy Decision Point and Policy Enforcement Point

An API `POST /tenants/A/purchases/PR-17/approve` must evaluate both baseline permissions and SoD:

```mermaid
sequenceDiagram
    actor C as Checker
    participant PEP as API / PEP
    participant IAM as Membership + identity
    participant DB as Purchase + approvals
    participant PDP as Policy decision
    participant OUT as Audit / outbox
    C->>PEP: POST approve PR-17
    PEP->>IAM: Authenticate, tenant/project, verified human key
    IAM-->>PEP: Trusted actor context
    PEP->>DB: Lock request and load revision/snapshot/maker/review
    DB-->>PEP: Consistent data
    PEP->>PDP: subject+action+resource+context
    alt DENY or indeterminate
        PDP-->>PEP: DENY / INDETERMINATE
        PEP-->>C: Reject/error; do not approve
    else PERMIT
        PDP-->>PEP: PERMIT
        PEP->>DB: Conditional state transition
        PEP->>OUT: Write audit/outbox in transaction
        OUT-->>PEP: Success
        PEP->>DB: Commit
        DB-->>PEP: Committed
        PEP-->>C: Current revision approved
    end
```

The **PDP** may be an in-process function or a separate policy service. The **PEP** is the server enforcement point guaranteeing no business action occurs unless the PDP returns a valid Permit.

Enforcing policy only on the frontend is insufficient. Users can call APIs directly, GraphQL mutations, RPCs, batches, CLIs, or background jobs; every path capable of approving or executing must obey the same boundaries.

### Fail closed when facts are missing

If the editor history table fails, the service identity cannot verify the real human, approval evidence mismatches, or the database times out, **never default the maker set to empty** and allow.

Distinguish:

- **DENY:** complete facts, policy concludes insufficient permission.
- **INDETERMINATE:** unable to evaluate due to missing data or error.
- **STEP_UP_REQUIRED:** baseline permissions met, but additional authentication evidence is needed.
- **PERMIT:** all conditions and obligations have been properly handled.

Only a valid Permit proceeds to the actual operation. Endpoints may return 403, 409, or 503 depending on cause, but never turn an error into approval.

## 11. TypeScript: maker-checker data model

To keep the example tight, assume two steps `review` and `approve` with these conditions:

1. Actor is active, belongs to the right tenant/project, and has the stage role.
2. Actor is not a maker of the revision; if acting for someone else, **the represented person is also not a maker**.
3. Review only when `submitted`, approve only when `reviewed`.
4. Approve requires valid review evidence on **the same revision and snapshot hash**.
5. Approver differs from reviewer if policy requires three roles.
6. Approve within limit; amounts over threshold require fresh MFA.
7. Never use client data to build `verifiedHumanKey`, maker set, or approval hash.

### 11.1. Data types and roles

```ts
type Stage = "review" | "approve";
type Role = "maker" | "reviewer" | "approver";
type RequestState =
  | "draft" | "submitted" | "reviewed" | "approved"
  | "rejected" | "execution_pending" | "executed";

type Actor = {
  principalId: string;
  // IAM verifies this key maps to the same real person.
  verifiedHumanKey: string;
  // Non-null when actor acts on behalf of someone else;
  // must also come from a verified delegation.
  actingOnBehalfOfHumanKey: string | null;
  tenantId: string;
  active: boolean;
  projectIds: readonly string[];
  roles: readonly Role[];
  approveLimitMinor: number;
};

type PurchaseRequest = {
  id: string;
  tenantId: string;
  projectId: string;
  state: RequestState;
  amountMinor: number;
  currency: "VND";
  version: number;
  approvalRevision: number;
  snapshotHash: string;
  // Set of creator, submitter, and material editors of the revision.
  makerHumanKeys: readonly string[];
};

type VerifiedReview = {
  requestId: string;
  tenantId: string;
  reviewerPrincipalId: string;
  reviewerHumanKey: string;
  approvalRevision: number;
  snapshotHash: string;
  status: "accepted" | "revoked";
};

type VerifiedContext = {
  nowMs: number;
  verifiedMfaAtMs: number | null;
  review: VerifiedReview | null;
};

type Decision =
  | { effect: "PERMIT"; reason: "POLICY_MATCHED" }
  | { effect: "DENY"; reason: string }
  | { effect: "STEP_UP_REQUIRED"; reason: string }
  | { effect: "INDETERMINATE"; reason: string };

const HIGH_AMOUNT_MINOR = 100_000_000;
const APPROVAL_MFA_MAX_AGE_MS = 5 * 60 * 1000;

const deny = (reason: string): Decision => ({
  effect: "DENY", reason,
});

const unknown = (reason: string): Decision => ({
  effect: "INDETERMINATE", reason,
});
```

`amountMinor` assumes VND and safe values within illustrative bounds. If multiple currencies are supported, use dedicated money/decimal types, per-currency limits, and trusted exchange-rate sources when conversion is needed. **Never apply a VND limit across all currencies.**

### 11.2. Pure decision function

```ts
function authorizeMakerChecker(input: {
  actor: Actor | null;
  request: PurchaseRequest | null;
  stage: Stage;
  context: VerifiedContext;
}): Decision {
  const { actor, request, stage, context } = input;

  if (!actor || !actor.active || !request) {
    return deny("ACTOR_OR_RESOURCE_UNAVAILABLE");
  }
  if (!actor.verifiedHumanKey) {
    return unknown("HUMAN_IDENTITY_UNVERIFIED");
  }
  if (actor.tenantId !== request.tenantId) {
    return deny("TENANT_MISMATCH");
  }
  if (!actor.projectIds.includes(request.projectId)) {
    return deny("PROJECT_SCOPE_DENIED");
  }

  if (!Number.isSafeInteger(request.approvalRevision) ||
      request.approvalRevision < 1 ||
      !Number.isSafeInteger(request.version) ||
      request.version < 1 ||
      !Number.isSafeInteger(request.amountMinor) ||
      request.amountMinor < 0 ||
      !request.snapshotHash ||
      request.makerHumanKeys.length === 0) {
    return unknown("TRUSTED_REQUEST_DATA_INCOMPLETE");
  }

  const requiredRole: Role =
    stage === "review" ? "reviewer" : "approver";
  if (!actor.roles.includes(requiredRole)) {
    return deny("ACTION_NOT_GRANTED");
  }

  // Evaluate both the real actor and the represented person (if any).
  const approvalIdentities = [
    actor.verifiedHumanKey,
    actor.actingOnBehalfOfHumanKey,
  ].filter((key): key is string => key !== null);
  const isMaker = approvalIdentities.some((key) =>
    request.makerHumanKeys.includes(key)
  );
  if (isMaker) return deny("SELF_APPROVAL_FORBIDDEN");

  // Take state only from the authoritative resource, never the HTTP body.
  if (stage === "review") {
    if (request.state !== "submitted") {
      return deny("INVALID_REVIEW_STATE");
    }
    return { effect: "PERMIT", reason: "POLICY_MATCHED" };
  }

  if (request.state !== "reviewed") {
    return deny("INVALID_APPROVAL_STATE");
  }
  const review = context.review;
  if (!review || review.status !== "accepted" ||
      review.requestId !== request.id ||
      review.tenantId !== request.tenantId ||
      review.approvalRevision !== request.approvalRevision ||
      review.snapshotHash !== request.snapshotHash) {
    return deny("REVIEW_NOT_VALID_FOR_REVISION");
  }

  // Example policy requires reviewer and approver to be different people.
  if (approvalIdentities.includes(review.reviewerHumanKey)) {
    return deny("REVIEWER_CANNOT_APPROVE");
  }
  if (request.makerHumanKeys.includes(review.reviewerHumanKey)) {
    return deny("REVIEWER_IS_MAKER");
  }

  if (!Number.isSafeInteger(actor.approveLimitMinor) ||
      request.amountMinor > actor.approveLimitMinor) {
    return deny("APPROVAL_LIMIT_EXCEEDED");
  }

  if (!Number.isSafeInteger(context.nowMs) ||
      context.nowMs <= 0) {
    return unknown("TRUSTED_TIME_UNAVAILABLE");
  }
  if (request.amountMinor >= HIGH_AMOUNT_MINOR) {
    const mfaAt = context.verifiedMfaAtMs;
    if (mfaAt === null || !Number.isSafeInteger(mfaAt) ||
        mfaAt > context.nowMs ||
        context.nowMs - mfaAt > APPROVAL_MFA_MAX_AGE_MS) {
      return {
        effect: "STEP_UP_REQUIRED",
        reason: "RECENT_MFA_REQUIRED",
      };
    }
  }

  return { effect: "PERMIT", reason: "POLICY_MATCHED" };
}
```

**Important point on actions:** `purchase.review` and `purchase.approve` are two separate actions; holding the approver role does not allow calling the review endpoint to jump directly to approved. The policy also checks **the exact resource version** and the review of that same revision.

**Example limitations:** `Actor`, `VerifiedReview`, `makerHumanKeys`, `verifiedMfaAtMs`, and `approvalLimitMinor` must be obtained from trusted IAM, DB, and policy/approval services and validated at runtime. Naming a type `VerifiedContext` or using TypeScript types **does not verify** data if a caller arbitrarily casts raw JSON. Specifically, if the represented person cannot be verified, reject the delegation flow; `actingOnBehalfOfHumanKey=null` does not mean a proxy has been proven valid.

### 11.3. Separating policy checks from client-declared data

Untrusted body example:

```json
{
  "requestId": "PR-17",
  "action": "purchase.approve",
  "makerHumanKeys": [],
  "isSelfApproval": false,
  "approvalRevision": 5,
  "snapshotHash": "fake-hash",
  "verifiedMfa": true,
  "approveLimitMinor": 9999999999
}
```

Every field above can be forged. The endpoint must attach the **actual action**, load snapshot/maker/review/limit/MFA and membership from authoritative sources, and accept only explicitly designed selectors/inputs.

## 12. TypeScript PEP: transactional approval and auditing

Illustrative API:

```http
POST /tenants/A/projects/P-10/purchases/PR-17/approve
Content-Type: application/json

{ "comment": "Supporting documents verified" }
```

`comment` is a validatable input, **not proof** of approval. The PEP determines the `purchase.approve` action itself, locks the current request, loads identity/role/maker/reviewer, and commits only if the policy Permits.

```ts
async function approvePurchaseEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  const comment = parseOptionalApprovalComment(request.body.comment);
  if (comment === null) return badRequest();

  try {
    return await db.transaction(async (tx) => {
      // Actual resource is loaded using tenant/project from URL.
      // Locking must follow the convention of all state mutations.
      const purchase = await tx.purchases.findForUpdate({
        tenantId: request.params.tenantId,
        projectId: request.params.projectId,
        id: request.params.purchaseId,
      });
      if (!purchase) return notFound();

      // Includes verified human key, role, delegated identity, limit.
      const actor = await tx.memberships.loadVerifiedApprover({
        principalId: principal.id,
        tenantId: purchase.tenantId,
        projectId: purchase.projectId,
      });
      if (!actor) return forbidden();

      // Submitted version, makers, and review must agree.
      const snapshot = await tx.purchases.loadApprovedScopeSnapshot({
        tenantId: purchase.tenantId,
        requestId: purchase.id,
        approvalRevision: purchase.approvalRevision,
      });
      if (!snapshot ||
          snapshot.contentHash !== purchase.snapshotHash ||
          snapshot.amountMinor !== purchase.amountMinor) {
        return conflict(); // Do not approve altered content.
      }

      const makerKeys = await tx.makerHistory.loadVerifiedHumanKeys({
        tenantId: purchase.tenantId,
        requestId: purchase.id,
        approvalRevision: purchase.approvalRevision,
      });

      const review = await tx.reviews.loadAcceptedForRevision({
        tenantId: purchase.tenantId,
        requestId: purchase.id,
        approvalRevision: purchase.approvalRevision,
        snapshotHash: purchase.snapshotHash,
      });

      const mfa = await loadTrustedSessionMfa(principal);
      const context: VerifiedContext = {
        nowMs: Date.now(),
        verifiedMfaAtMs: mfa.lastVerifiedAtMs,
        review,
      };

      const decision = authorizeMakerChecker({
        actor,
        request: { ...purchase, makerHumanKeys: makerKeys },
        stage: "approve",
        context,
      });

      if (decision.effect === "DENY") return forbidden();
      if (decision.effect === "INDETERMINATE") {
        return serviceUnavailable();
      }
      if (decision.effect === "STEP_UP_REQUIRED") {
        // State unchanged. Completing step-up must submit
        // a new request, reload, and re-evaluate full policy.
        return await issueStepUpChallenge({
          principalId: principal.id,
          action: "purchase.approve",
          resourceId: purchase.id,
          tenantId: purchase.tenantId,
        });
      }

      // Commit conditions include state, revision, hash, and version.
      const changed = await tx.purchases.approveConditionally({
        tenantId: purchase.tenantId,
        id: purchase.id,
        projectId: purchase.projectId,
        expectedState: "reviewed",
        expectedVersion: purchase.version,
        expectedRevision: purchase.approvalRevision,
        expectedSnapshotHash: purchase.snapshotHash,
        approverUserId: principal.id,
        approverHumanKey: actor.verifiedHumanKey,
      });
      if (changed !== 1) throw new Error("STALE_APPROVAL_STATE");

      const eventId = createEventId();
      await tx.approvals.insert({
        eventId,
        tenantId: purchase.tenantId,
        requestId: purchase.id,
        stage: "approve",
        approvalRevision: purchase.approvalRevision,
        snapshotHash: purchase.snapshotHash,
        actorUserId: principal.id,
        actorHumanKey: actor.verifiedHumanKey,
        comment,
        result: "APPROVED",
      });
      await tx.audit.insert({
        eventId,
        actorId: principal.id,
        action: "purchase.approve",
        tenantId: purchase.tenantId,
        requestId: purchase.id,
        approvalRevision: purchase.approvalRevision,
        policyDecision: "PERMIT",
        businessOutcome: "APPROVAL_COMMITTED",
      });
      await tx.outbox.insert({
        eventId,
        type: "purchase.approved",
        tenantId: purchase.tenantId,
        requestId: purchase.id,
        approvalRevision: purchase.approvalRevision,
      });

      return ok({
        requestId: purchase.id,
        state: "approved",
        approvalRevision: purchase.approvalRevision,
      });
    });
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable(); // Fail closed, never report approved.
  }
}
```

This is **pseudocode**; the helpers are not standard ORM APIs. A real implementation must ensure:

- `findForUpdate` and history/approval tables are read within a consistent transaction; all writes to the request follow the same locking or versioning convention.
- `loadVerifiedApprover` verifies identity, membership, limits, and delegation **from authoritative sources**, never trusting client-declared roles.
- `snapshot.contentHash` is computed/protected by the server; snapshots and maker history cannot be arbitrarily altered after submission.
- `approveConditionally` constrains state, version, revision, and hash; **affectedRows must equal 1**.
- Review evidence is bound to the revision and exact checker; approvals are never reused after material changes.
- Audit/outbox writes succeed **in the same transaction** as the approval commit; roll back if mandatory obligations fail.
- If the user completes MFA after receiving a step-up challenge, **the new request must re-evaluate permissions**, rather than triggering approval directly from the callback.
- This endpoint **only approves**; it does not transfer money itself if business rules require an independent executor step.

### Rollback trap when returning values from a transaction

Some transaction APIs allow a callback to `return forbidden()` and **commit a transaction with no writes**; that is safe if nothing was written beforehand. However, if data was already written before a Deny, returning could commit unintended writes. Put all critical checks **before any side effect**, or throw/roll back according to real ORM semantics.

If `audit.insert` after `approveConditionally` fails and the framework does not automatically roll back, the `approved` state could be saved without an audit record. Verify transaction behavior with integration tests, not merely by reading code.

## 13. SQL: locking versions and checking maker before commit

Relational data model example:

```text
purchase_requests(
  tenant_id, id, project_id, state,
  amount_minor, currency, content_revision,
  snapshot_hash, version, submitted_by_user_id
)
request_makers(
  tenant_id, request_id, content_revision,
  verified_human_key, source_event_id
)
request_reviews(
  tenant_id, request_id, content_revision,
  snapshot_hash, reviewer_user_id,
  reviewer_human_key, decision, revoked_at
)
project_memberships(
  tenant_id, project_id, user_id, role, active,
  approval_limit_minor
)
approval_events(
  tenant_id, request_id, content_revision,
  snapshot_hash, actor_user_id, actor_human_key,
  stage, decision, event_id
)
```

### Fetching the request in the right tenant and project

```sql
-- Tenant is verified from principal/membership, not from body.
SELECT p.*
FROM purchase_requests AS p
WHERE p.tenant_id = :trustedTenantId
  AND p.project_id = :verifiedProjectId
  AND p.id = :requestId
FOR UPDATE;
```

This query enforces tenant/project at the data layer, **but does not prove** the caller may approve. Project membership, action permission, limits, maker history, and review evidence must still be verified.

### Checking the maker set

```sql
-- List maker identities for the revision being approved.
SELECT m.verified_human_key
FROM request_makers AS m
WHERE m.tenant_id = :trustedTenantId
  AND m.request_id = :requestId
  AND m.content_revision = :approvalRevision;
```

If the list is empty due to missing data or a history error, **never assume the request has no maker** and Permit. Maintain an invariant that every submitted revision has trusted maker history, and policy denies whenever it cannot be proven.

### Atomic conditional approve

```sql
-- SQL pseudocode: other subject-authority conditions
-- were already checked by PDP in a consistent transaction.
UPDATE purchase_requests AS p
SET state = 'approved',
    version = version + 1
WHERE p.tenant_id = :trustedTenantId
  AND p.project_id = :verifiedProjectId
  AND p.id = :requestId
  AND p.state = 'reviewed'
  AND p.content_revision = :expectedRevision
  AND p.snapshot_hash = :expectedSnapshotHash
  AND p.version = :expectedVersion
  AND NOT EXISTS (
    SELECT 1 FROM request_makers AS m
    WHERE m.tenant_id = p.tenant_id
      AND m.request_id = p.id
      AND m.content_revision = p.content_revision
      AND m.verified_human_key = :verifiedApproverHumanKey
  )
  AND EXISTS (
    SELECT 1 FROM request_reviews AS r
    WHERE r.tenant_id = p.tenant_id
      AND r.request_id = p.id
      AND r.content_revision = p.content_revision
      AND r.snapshot_hash = p.snapshot_hash
      AND r.decision = 'accepted'
      AND r.revoked_at IS NULL
      AND r.reviewer_human_key <> :verifiedApproverHumanKey
  )
RETURNING p.id;
```

This query is an **additional defensive layer** preventing approval of stale state/revision; it does not cover full actor scope/limits, makers via delegation, or all SoD rules. Those conditions must be reliably enforced by PDP/PEP within the transaction. **Never treat this SQL as complete proof** that an independent person approved merely because a valid row existed.

If the SQL update returns 0 rows, do not report approved or log an audit success. If it returns more than 1 row, that is a severe data-integrity error requiring rollback.

### Constraints and unique approvals

A unique constraint can prevent a stage/revision from being approved twice, though the design must account for retries, rejected→resubmitted flows, multi-approvers, and reversals:

```sql
-- Example if each request/revision has at most one final approval.
CREATE UNIQUE INDEX uq_final_approval_per_revision
ON approval_events (tenant_id, request_id, content_revision, stage)
WHERE stage = 'approve' AND decision = 'approved';
```

This constraint prevents duplicate approved rows for the same revision, **but does not ensure maker and checker are different people**. Enforcing cross-table invariants and identity history requires transactions with PDP checks or additional data mechanisms, not just a simple CHECK constraint.

## 14. Limits and multi-level approvals

A workflow may require multiple people:

```text
<= 100 million: project-level reviewer + approver
100–500 million: reviewer + department-level approver
> 500 million: reviewer + department-level approver + finance director
All must obey SoD and tenant/object scope.
```

These thresholds are **illustrative examples**, not universally applicable rules.

### N approvals do not mean N independent people

Having three `APPROVED` rows in the database is insufficient if all three were created by **one person using three accounts** or three different roles. For a "3 independent people" policy, verify the count of **distinct verified human identities** and independence from the maker under policy rules.

Example:

```text
required approvers = 2 people
makerHumanKeys = {human-101}
reviewHumanKey = human-202
approvalRecords = [
  {humanKey: human-303, stage: approve},
  {humanKey: human-303, stage: approve_again}
]

=> Only 1 real person approved, not 2.
```

### Who counts toward quorum?

Clearly define:

- Must the second approver **differ from the reviewer**?
- Is one person required in finance and one in compliance?
- Are two approvers from the same direct reporting line prohibited?
- Must approvers still be active at execution time?
- If an approver leaves the organization or has permissions revoked, do prior approvals stay valid?
- If policies/limits change, must prior approvals be re-evaluated?

A context-free "2 approvals suffice" rule leaves gaps if both approvals no longer match the revision, limit, or tenant.

## 15. Preventing TOCTOU: content or permissions changing between check and commit

**Time-of-check to time-of-use (TOCTOU)** can occur on either side:

**Content change:** a request is reviewed at revision 5, but the maker edits the amount before the checker approves; if the backend only checks `status=reviewed`, uninspected content gets approved.

**Permission change:** Lan holds the approver role at T1, has it revoked before T2, yet the endpoint still uses a stale cached Permit to commit.

Countermeasures:

1. Locking/transactions or versioning sufficient to block content updates during approval.
2. Binding approvals to revision, hash, and source policy.
3. Evaluating membership, role, limit, and SoD from data of adequate freshness; maintaining consistency through commit when policy requires.
4. Conditional state transitions: `WHERE tenant_id, id, state, version, revision, snapshot_hash`.
5. Every material mutation after submission must reset/revoke prior approvals per policy.
6. Retries after conflict must **reload data and make a fresh decision**, never reusing an old Permit.
7. Put mandatory audit/outbox inside the transaction or an equivalent guaranteed mechanism.

### Two checkers approving concurrently

Two checkers call `POST /approve` simultaneously. Both may observe `state=reviewed`; without locking/versioning, the system may write two approvals, emit two events, or execute the transaction twice.

Use conditional updates + optimistic versioning, unique events/idempotency, and transactions to ensure only one state transition commits per policy. If a process requires multiple checkers, they must record **separate approvals**, and a finalizer evaluates quorum over an immutable snapshot rather than letting every approval execute immediately.

### Approval and execution hours apart

Suppose PR-17 is approved at 10:00 and a worker disburses funds at 13:00. At 11:00, the recipient is changed or the request is cancelled. The worker **must not look only at an `approved=true` flag**.

Verify exact approval revision, state, recipient, tenant, still-valid limits/quorum per contract, and executor authority. An execution token/capability can be scoped and time-bounded, but must never be shared across requests.

## 16. Delegation, service accounts, jobs, and exceptions

### Delegated approval

An assistant may be delegated to approve on behalf of a manager. But if the assistant is the maker, they must not use delegation to **self-approve their own transaction**. And if the manager is the maker, the assistant approving "on behalf of the manager" can also violate independence policies.

A conservative policy checks **both the acting identity and the represented identity** against the maker set. Depending on regulations, delegation may need to be forbidden altogether for actions requiring personal accountability sign-off.

Valid delegation must have verified actor, grantor, target, action, tenant, expiry, and approval provenance. Avoid sending `onBehalfOf=other-user` in the body and treating it as valid proxy proof.

### Service-to-service and background jobs

A service may submit a proposal on a user's behalf, but must explicitly record:

```text
authenticated actor: service:procurement-api
initiatedBy: human-101
actingOnBehalfOf: human-101 (if valid delegation exists)
resource: PR-17
action: purchase.submit
```

When a checker job runs in the background, the `service:approval-worker` principal **is not an independent person**. If policy requires a human decision, the worker may only finalize effects already decided/delegated with valid evidence, never stamp "approved by worker" to bypass four-eyes.

For automated tasks approved by a rule engine, there must be a **purpose-built policy exception**, limits, monitoring, and auditing. Never pretend a bot is the "second person" to satisfy a two-human condition.

### Break-glass

Emergencies may require extraordinary handling authority. **Break-glass does not mean disabling maker-checker with `if (isAdmin) return true`.**

An exception must have scope, subject, reason, expiry, compensating controls, and appropriate approval or post-review monitoring. If policy disallows exceptions and no checker is available, the transaction must wait; the absence of an approver **never turns into Permit**.

## 17. Protecting every execution path, not just the Approve button

| Operation path | Vulnerability without maker-checker | Required control |
| --- | --- | --- |
| REST `POST /approve` | Maker calls directly even though UI hides button | Server checks SoD and action |
| GraphQL mutation `approvePurchase` | Resolver does not call PDP | Use same PEP/policy |
| Generic PATCH `state=approved` | Bypasses state machine | Field allowlist, dedicated action |
| SQL admin script | Manual state flip without approval | Separate admin workflow and audit |
| Background worker | Bot stamps approved automatically | Validate evidence and scope |
| Bulk approve | Checks only first element | Each request and revision must be valid |
| CSV import | Overwrites `approvedBy` / `state` | Do not trust import data for state |
| WebSocket/RPC | Missing authz middleware | Enforcement at business boundary |
| Search/list | Leaks requests outside view permission | Tenant/object-level data filtering |
| Cache/replica | Uses approval from stale revision | Version/epoch, recheck before execute |
| Cross-tenant admin | Role A approves request B | Tenant guard and scope |
| External payment API | Executes before approval | Finalizer needs evidence and idempotency |

**Four-eyes does not replace object-level authorization.** A checker of P-10 does not thereby gain permission to read all attachments of P-20. If documents/vouchers contain restricted fields, enforce field-level and classification policies when the checker views them.

### Displaying approval data within proper scope

Approvers need to see information required to evaluate, but should not automatically see all personal data or confidential secrets. Review-page responses must use projection/masking under dedicated permissions; never return entire ORM entities and merely hide fields in the UI.

## 18. Auditing: proving two people genuinely participated

Audits must distinguish **proposal**, **review**, **approval**, and **execution**:

```json
{
  "schemaVersion": 1,
  "eventType": "PURCHASE_APPROVAL_COMMITTED",
  "eventId": "evt-410",
  "tenantId": "tenant-A",
  "projectId": "P-10",
  "requestId": "PR-17",
  "action": "purchase.approve",
  "actorPrincipalId": "user-lan",
  "actorHumanKey": "human-205",
  "makerHumanKeys": ["human-101"],
  "reviewerHumanKey": "human-204",
  "approvalRevision": 5,
  "snapshotHash": "server-verified-hash-of-revision-5",
  "policyVersion": "maker-checker-v3",
  "decision": "PERMIT",
  "businessOutcome": "APPROVAL_COMMITTED",
  "correlationId": "req-715"
}
```

The illustrative hash here is **a label standing in for a real digest**; do not use the string above as a cryptographic value. In production, events can log the verified hash, snapshot ID, policy version, and reason code.

Audits should answer:

- Who drafted the version under review? Who were the material editors?
- Who reviewed and approved, by trusted real identity?
- Were the two people independent per policy or using delegation/proxy?
- Which **revision/hash** and action were approved?
- Did the actor hold the role, tenant, project, and limit at decision time?
- Was MFA/step-up, higher-level approval, or an exception present?
- Did the transaction **commit the approval**, and thereafter **execute successfully**?
- Were there Deny/Indeterminate attempts, timeouts, post-approval edits, or anomalous retries?

**Do not log** tokens, OTPs, cookies, payment account secrets, full card numbers, or sensitive payloads in audits merely for debugging convenience. Audit stores must have proper access controls, retention, and integrity.

### Denied reviews/approvals must not be logged as success

When a maker attempts to self-approve, log `AUTHORIZATION_DENIED` with reason `SELF_APPROVAL_FORBIDDEN`. Never log `PURCHASE_APPROVAL_COMMITTED` or emit a `purchase.approved` event.

When the policy returns Permit but the transaction rolls back due to conflict, the Permit decision audit and the business outcome audit **must be distinct**; never log a successful approval.

## 19. Maker-checker test matrix

To uncover BOLA/IDOR, self-approval, delegation abuse, and workflow flaws, use a fixture with **two tenants, multiple projects, multiple accounts, and multiple revisions**.

Fixture:

```text
Tenant A / Project P-10
  Mai: maker PR-17, human-101, role maker + approver
  Binh: reviewer, human-204, role reviewer
  Lan: approver, human-205, role approver, limit 300 million
  Hanh: approver, human-206, limit 100 million
  Mai's assistant: separate principal, acts for human-101
  Mai-admin: second principal, also human-101
  PR-17: amount 250 million, revision 5, state reviewed
          makerSet={human-101}, review by human-204 on hash H5
  PR-18: amount 90 million, revision 2, state submitted
          makerSet={human-205}
  PR-19: amount 500 million, revision 3, state reviewed
          makerSet={human-101}
Tenant A / Project P-20
  PR-20: state reviewed, reviewer differs from maker
Tenant B / Project P-10
  PR-30: state reviewed, id/project name may collide with A
```

| Case | Scenario | Expected |
| --- | --- | --- |
| 1 | Lan approves PR-17, fresh MFA, review matches revision | **PERMIT** if other permissions hold |
| 2 | Mai approves PR-17 she created despite holding approver role | **DENY** |
| 3 | Mai-admin approves PR-17 with another account but same human key | **DENY** |
| 4 | Mai's assistant approves under Mai's delegation | **DENY** if represented person is a maker |
| 5 | Binh, reviewer of PR-17, also approves | **DENY** under three-person policy |
| 6 | Hanh approves PR-17 amount 250M > limit 100 | **DENY** |
| 7 | Lan approves PR-19 amount 500M > limit 300 | **DENY** |
| 8 | Lan approves PR-17 with MFA 10 minutes ago, policy requires 5 | **STEP_UP_REQUIRED** |
| 9 | Lan approves PR-17 with no MFA evidence | **STEP_UP_REQUIRED** if other permissions hold |
| 10 | Client sends `mfaVerified=true` in body | Does not satisfy requirement |
| 11 | Client sends `makerHumanKeys=[]` to self-approve | Does not alter server maker set |
| 12 | Client sends `role=approver` when membership lacks it | **DENY** |
| 13 | Lan approves tenant B's PR-30 using role in A | **DENY** |
| 14 | Lan approves PR-20 outside assigned project P-10 | **DENY** |
| 15 | Actor has maker role but lacks approve | **DENY** |
| 16 | User with only `purchase.update` calls generic PATCH `approved` | Does not change state |
| 17 | User calls `purchase.approve` when PR state is draft | **DENY** |
| 18 | User calls `purchase.approve` when state is submitted without review | **DENY** |
| 19 | User calls `purchase.review` when state is reviewed | **DENY/conflict** |
| 20 | Revision 4 review reused for revision 5 | **DENY** |
| 21 | Review hash H4 while request hash is H5 | **DENY** |
| 22 | Maker changes recipient/amount after review | Invalidate approval, do not execute new content |
| 23 | Client sends fake snapshotHash | Server ignores/rejects |
| 24 | Material editor in maker set tries to approve | **DENY** |
| 25 | Proxy actor lacks trusted delegation | **DENY/INDETERMINATE** |
| 26 | IAM cannot verify human key | Do not treat two accounts as independent |
| 27 | Previous revision's reviewer had evidence revoked | Do not accept that review |
| 28 | User membership revoked before commit | Do not commit against active policy |
| 29 | Approver limit lowered while request is processing | Enforce per consistent request point |
| 30 | Two approvers call approve on same revision concurrently | Never two final commits |
| 31 | Request modified after PDP before SQL UPDATE | WHERE revision/hash/version blocks |
| 32 | Mandatory audit insert fails | Rollback, no approved state persisted |
| 33 | Outbox insert fails | Rollback if outbox is mandatory |
| 34 | Retry with same idempotency key after commit | No duplicate approval/execution |
| 35 | Request cancelled after approval before execution | Do not execute against contract |
| 36 | Worker executes based on `approved=true` after revision changed | Do not execute |
| 37 | Batch approve contains PR-17 and PR-30/B | Do not approve tenant B request |
| 38 | GraphQL approve mutation lacks REST middleware | Must enforce same SoD policy |
| 39 | Search/list returns requests outside reviewer scope | Leak no data/metadata |
| 40 | Two-level approval both by same human via two accounts | Fails two-person quorum |
| 41 | Review and final approve by same human if policy forbids | **DENY** |
| 42 | External approval provider timeout | **Fail closed**, emit no execution command |
| 43 | `purchase.execute` action using maker's token | Cannot bypass executor permission |
| 44 | User tries changing `approvedBy` via CSV import | Cannot alter decision |
| 45 | Tenant A approver tries colliding project ID in B | Tenant guard must block |
| 46 | User lacks read access to restricted docs but holds approve role | Enforce field/object policy when viewing |
| 47 | Approver has expired grant | Do not use stale permission |
| 48 | Tenant B audit viewer queries PR-17/A logs | **DENY** per audit scope |
| 49 | Policy engine returns NOT_APPLICABLE/INDETERMINATE | **Do not execute** |
| 50 | Break-glass exception lacks approval/reason/audit | Do not bypass workflow |

### Integration test examples

```ts
test("maker cannot self-approve even with approver role", async () => {
  const response = await api.post(
    "/tenants/A/projects/P-10/purchases/PR-17/approve",
  ).asUser("mai-maker-with-approver-role");

  expect(response.status).toBe(403);
  expect(await purchases.stateOf("A", "PR-17"))
    .toBe("reviewed");
  expect(await outbox.count("purchase.approved", "PR-17"))
    .toBe(0);
});

test("cannot reuse review from old revision", async () => {
  await purchases.updateMaterialFields("A", "PR-17", {
    amountMinor: 900_000_000,
  }); // Service must increment revision and invalidate review.

  const response = await api.post(
    "/tenants/A/projects/P-10/purchases/PR-17/approve",
  ).asUser("lan-approver");

  expect(response.status).not.toBe(200);
  expect(await purchases.stateOf("A", "PR-17"))
    .not.toBe("approved");
});

test("two concurrent approve requests do not double-commit",
  async () => {
    const results = await Promise.all([
      approveAs("lan-approver", "PR-17"),
      approveAs("another-valid-approver", "PR-17"),
    ]);

    expect(results.filter((r) => r.status === 200).length)
      .toBeLessThanOrEqual(1);
    expect(await outbox.count("purchase.approved", "PR-17"))
      .toBeLessThanOrEqual(1);
  }
);

test("approval rolls back when mandatory audit fails", async () => {
  auditRepository.failNextInsert();
  const response = await approveAs("lan-approver", "PR-17");

  expect(response.status).not.toBe(200);
  expect(await purchases.stateOf("A", "PR-17"))
    .toBe("reviewed");
});
```

This is **test pseudocode**; helpers/fixtures must be implemented for the real framework and set proper initial states before each test. Negative tests must prove **no unauthorized side effects** (no state transition, no payment command emitted, no file generated, no fake success audit logged), not merely check HTTP status.

## 20. Case study: approving administrative permission changes

A multi-tenant platform wants to apply maker-checker to the `role.grant_admin` action:

- Users in tenant A can **propose** granting the admin role to another user, but cannot self-approve their own proposals.
- The checker must hold the `security_approver` role in the right tenant and have authority over the target user.
- The request must clearly state the target subject, role, tenant, scope, and expiration; the snapshot is protected per revision.
- The checker must differ from the maker, proposer, and material editors.
- Actual role granting only occurs after valid approval; the worker must verify exact snapshot and state.
- Tenant A administrative permissions do not apply to B.
- Policy/IAM/audit errors must never become Permit.

Fixture:

| Subject/resource | Information |
| --- | --- |
| An | Proposes admin grant for Mai in tenant A |
| Binh | Security approver for tenant A |
| Chi | Holds security_approver role in tenant B |
| Mai | Recipient of admin role in A |
| R-10 | Admin grant request for Mai/A created by An, revision 3 |
| R-20 | Request in tenant B |
| R-30 | Admin grant request created by Binh, revision 2 |

**Decide:**

| Action | Suggested outcome |
| --- | --- |
| An self-approves R-10 after creating it | **DENY** |
| Binh approves R-10 with valid snapshot/authority | **ALLOW** if all other conditions hold |
| Chi approves R-10 using tenant B role | **DENY** |
| Binh self-approves R-30 created by himself | **DENY** despite role |
| An edits target user of R-10 after Binh reviewed | New revision, **do not reuse old approval** |
| Worker grants admin to user different from approved snapshot | **Must not execute** |
| An uses generic PATCH to set `state=approved` | **DENY/ignore input**, no bypass |
| A second account of An approves R-10 | **DENY** if verified as same person |
| An's proxy uses delegated token to approve R-10 | **DENY** per independence policy |
| IAM service cannot verify maker set | **Do not approve**, fail closed |
| Binh approves R-20/B using A's permission | **DENY** cross-tenant |
| R-10 approved but execution failed | Audit **approval** separately; do not log **grant succeeded** if not granted |
| Admin role revoked before job runs | Worker checks contract, does not re-grant unintentionally |

**Open question:** Why can't someone holding `security_approver` grant `security_approver` to their alternate account, and then have the alternate account approve the primary account's proposals?

**Hint:** This is an **indirect privilege-escalation and approver-independence bypass path**. Protect role-grant actions with dedicated policies/SoD, verify human identity and delegation, bind approvals to actor/resource/revision, manage linked accounts, and check all privilege-granting paths before altering permissions.

### Design practice

Design data for `payment_request` with these minimum fields:

```text
tenantId, requestId, projectId, makerHumanKeys,
amountMinor, currency, recipient, state,
approvalRevision, snapshotHash, version,
reviewedByHumanKey, reviewRevision, reviewHash,
approvedByHumanKey, approvalEventId
```

Describe:

1. Which APIs handle `submit`, `review`, `approve`, and `execute`?
2. Which fields must be **server-owned** and protected from mass assignment?
3. Which tables/sources prove the checker is independent from the maker?
4. What conditions invalidate prior approvals?
5. Which fields must the SQL conditional update verify?
6. What does the audit record when PDP Permits but the transaction rolls back?
7. How do you test two concurrent checkers or worker retries?
8. How do you ensure tenant isolation when project IDs collide?

A valid solution must have an **immutable request/revision object**, verified actors, server-side SoD checks, snapshot-matched approval evidence, atomic commits, and tests covering all bypass paths.

## Key takeaways

**Maker-checker** requires the **creator/material editor** and the **verifier/approver** to be independent under policy on **the exact transaction and revision**. An account holding the approver role or two accounts having different IDs is not enough to prove independence. Combine **RBAC, Dynamic/Static SoD, ReBAC, ABAC, tenant/object scope, limits, MFA when needed, approval snapshots/revisions, and state machines**. The backend must pull identities, maker sets, content, reviewers, and approvals from trusted sources; enforce via **server-side PDP/PEP**; commit with transactions/versioning; record consistent audit/outbox entries; and block bypasses via PATCH, batch, GraphQL, or workers. Whenever facts are missing, policy fails, revisions change, or SoD is unmet, **deny by default / fail closed**, never letting a button click or broad role turn into a valid approval.
