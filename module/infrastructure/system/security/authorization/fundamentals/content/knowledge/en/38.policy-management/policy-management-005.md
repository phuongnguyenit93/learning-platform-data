# Policy approval: Controlled approval of authorization policy changes

## 1. What is policy approval?

In the **Policy management** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, **policy approval** is the process of evaluating and approving **an authorization policy version before it is allowed to take effect**. Here, a policy comprises the rules governing who (subject) may perform which action (action) on which resource (resource) under which conditions (context): RBAC, ABAC, ACLs, object scope, tenant boundaries, expiration, step-up authentication obligations, and deny rules.

Example: a SaaS system has tenants A and B. Current rules allow the Finance Analyst role only to view summary reports for assigned departments. Someone proposes modifying the policy so Finance Analysts **can export all reports**. This is not simply editing a config file: the change could broaden data access across many resources, leading to data leaks and tenant isolation breaches if the rule is too permissive. The approval workflow must establish **who proposed it, which policy changed, expected impact, who holds authority to approve, which tests passed, and which exact version is actually deployed**.

**Distinguish two types of approval:**

- **Policy approval:** approving **changes to policy definitions** (e.g., adding rules, changing ABAC conditions, adjusting PERMIT/DENY combining) before the new policy takes effect. This is the focus of this lesson.
- **Action/transaction approval:** approving **a specific business operation** under an existing policy (e.g., approving a data export or granting a user a role). A policy may require action approval, yet approving a transaction never authorizes silently editing policies.

**An approval does not automatically equal deployment, nor does it equal PERMIT for end users.** It only confirms that a specific revision passed approval criteria at a point in time within a defined scope. Subsequent activation and enforcement steps must still be controlled.

### Learning objectives

After this lesson, learners can:

1. Design a policy lifecycle of Draft → Review → Approved → Published/Activated and separate approval state from live runtime state.
2. Define a matrix of proposers, reviewers, approvers, and deployers following separation of duties (SoD).
3. Bind approvals to **immutable content**, version, tenant, environment, and risk tier to avoid deploying "something different from what was approved".
4. Combine policy-as-code tests, impact analysis, tenant boundary checks, and rollback mechanisms.
5. Protect APIs and CI/CD pipelines from approval bypasses, even by administrative accounts or service accounts.
6. Record complete audits and test permission changes, concurrency races, approval revocation, and publish-time failures.

## 2. Why do policy changes require an approval workflow?

Policies are code controlling the behavior of the PDP (**Policy Decision Point**). PEPs (**Policy Enforcement Points**) apply decisions across APIs, services, queries, background jobs, and administrative actions. A tiny edit can alter thousands of decisions:

~~~text
Before:
  Permit invoice:read when subject.tenantId == invoice.tenantId
  and subject has invoice:read permission.

After (bug):
  Permit invoice:read when subject has invoice:read permission.

The tenant-matching condition disappeared.
~~~

When the new rule omits the tenant check, an account with functional permissions in tenant B can read tenant A's invoices. The change author might make an honest mistake or be compromised, so policy-editing rights cannot imply arbitrary self-approval and activation rights.

| Risk | Example | Control at approval time |
| --- | --- | --- |
| **Privilege escalation** | Editor role granted action user:grant-role | Analyze newly granted rights, enforce assignable role bounds |
| **Cross-tenant access** | Dropping resource.tenantId condition | Tenant A/B tests, compare resource scopes |
| **Object-level bypass (BOLA/IDOR)** | Checking action only while dropping resource ACL | Test multiple objects of the same type, ownership, ACLs |
| **ABAC weakened** | Dropping data classification or device posture | Test context conditions and attribute boundaries |
| **Deny semantics changed** | New Permit rule overrides explicit deny | Inspect combining algorithms and deny overrides |
| **Policy shadowing** | General rule renders restrictive rule ineffective | Analyze ordering/precedence and coverage |
| **Access outage** | Faulty deny rule blocks legitimate users | Positive/negative tests, canary, prepared rollback |
| **Audit disabled** | Sensitive action stops requiring audit | Test obligations and audit evidence |
| **Stale cache** | PDP/PEP keeps using old rules | Version/epoch, cache invalidation, rollout monitoring |

**Policy approval is a change control**, not a replacement for authorization logic. A flawed policy approved by three people can still grant access erroneously; therefore, reviews must include test evidence and server-side enforcement.

## 3. Terminology to keep distinct

| Concept | Meaning | Must not be confused with |
| --- | --- | --- |
| **Policy definition** | Rule contents and decision combining logic | Allowing an individual request |
| **Policy change request** | Proposal to create/edit/delete rules or bindings | Active policy in effect |
| **Policy revision** | Specific content version with an ID/digest | A mutable Git branch |
| **Review** | Technical, security, and business evaluation | Authoritative approval grant |
| **Approval** | Decision authorizing a revision to proceed within a defined scope | Direct publish command |
| **Publish** | Releasing an approved version to a deployment channel | PDPs already synced and using that version |
| **Activate** | Making a policy revision effective for a live scope | Guarantees that every cache is already invalidated |
| **Rollout** | Distributing a version across multiple instances/regions | System-wide atomicity guarantee |
| **Rollback** | Restoring a prior policy revision to active status | Automatically safe without re-verification |
| **Policy exception** | Authorized, time-bound, audited exception workflow | Skipping checks due to a runtime exception |

Separating these concepts clarifies **control gates**. An approved revision can still be blocked from activation due to missing tests, expired approvals, environment mismatch, revoked approver authority, or an intervening policy change.

## 4. Policy approval lifecycle model

A reference workflow:

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> IN_REVIEW: Submit for review, freeze candidate
    IN_REVIEW --> CHANGES_REQUESTED: Reviewer requests changes
    CHANGES_REQUESTED --> DRAFT: Create new revision
    IN_REVIEW --> REJECTED: Reject
    IN_REVIEW --> APPROVED: Sufficient valid reviews + approvals
    APPROVED --> READY_TO_PUBLISH: Re-check gates
    APPROVED --> EXPIRED: Approval expired/revoked
    READY_TO_PUBLISH --> PUBLISHING: Authorize publish
    PUBLISHING --> ACTIVE: Activation conditions confirmed
    PUBLISHING --> FAILED: Deployment/validation error
    FAILED --> READY_TO_PUBLISH: Remediate and re-verify
    ACTIVE --> SUPERSEDED: Newer policy revision activated
    REJECTED --> [*]
    EXPIRED --> [*]
    SUPERSEDED --> [*]
~~~

Not every system needs these exact states; states like **QUEUED**, **CANARY**, **ROLLED_BACK**, **REVOKED**, **ABORTED**, or **EMERGENCY_ACTIVE** may exist. The key is that **review/approval state and deployment/effective state are never collapsed into one**.

### Standard flow

1. Proposer creates a change request with purpose, policy/tenant scope, risk level, base version, and recovery plan.
2. The system canonicalizes and **freezes a candidate revision** for review. Any content edit creates a new digest/revision.
3. CI and test suites run schema validation, policy linting, permission expansion/reduction analysis, allow/deny scenarios, and tenant isolation tests.
4. Reviewers evaluate technical, security, and business impact; authorized approvers inspect that evidence.
5. When criteria pass, approval is recorded for the **exact digest, scope, and target environment**.
6. The publish gate re-verifies digest, approval status, approver count/authority, test artifacts, base version, and current conditions.
7. Controlled deployment and activation occur; caches, PDP instances, and PEPs must observe the right policy version.
8. Audit is recorded; canary/shadow evaluation or post-rollout reconciliation detects drift and triggers rollback if needed.

### Trust boundaries

~~~mermaid
sequenceDiagram
    participant A as Policy author
    participant R as Reviewers / Approvers
    participant W as Policy workflow service
    participant CI as Validation and test pipeline
    participant P as Policy publisher
    participant PDP as PDP fleet
    participant AUD as Audit store

    A->>W: Submit immutable revision + scope
    W->>CI: Validate and test exact digest
    CI-->>W: Test attestations and findings
    W->>R: Review candidate + impact
    R->>W: Approve exact digest and target
    W->>AUD: Record approval evidence
    W->>P: Publish request with revision ID
    P->>W: Recheck approval, tests, scope, base version
    W-->>P: Authorized publication intent
    P->>PDP: Deploy signed/versioned artifact
    PDP-->>P: Version loaded/health status
    P->>AUD: Record rollout and activation outcome
~~~

Real systems must ensure the publisher **never blindly trusts an `"approved"` string** in a request. The publisher must verify approval state from an authoritative source and its binding to the exact deployed artifact content.

## 5. Separation of duties and approver permissions

**Separation of duties (SoD)** ensures no single individual can author, approve, and activate policies that expand their own permissions without independent oversight.

| Workflow role | Allowed to do | Should not do by default |
| --- | --- | --- |
| **Policy author** | Draft proposals, revise candidates when requested | Self-approve changes they authored |
| **Technical reviewer** | Inspect syntax, rule interactions, performance | Push to production solely because code "runs" |
| **Security reviewer** | Analyze privilege escalation, tenant boundaries, fail-closed | Override business approval when scope needs an owner |
| **Business/data owner** | Confirm intended usage and data scope | Authorize violating tenant/platform policies |
| **Authorized approver** | Approve revisions within assigned tenant/scope and risk tier | Approve outside their tenant or grant themselves approval rights |
| **Publisher/deployer** | Deploy approved artifacts after passing gate checks | Alter artifact content or skip approval checks |
| **Auditor** | Read decision and deployment history within scope | Modify/delete original approval evidence |

RBAC grants permissions such as **policy:propose**, **policy:review**, **policy:approve**, **policy:publish**, and **policy:revoke-approval**. ABAC and object-level rules narrow them further: tenant A approvers only approve tenant A policies unless granted separate platform rights; a reviewer might be scoped to **invoice** resources or the **staging** environment.

**Never check only for a role named Admin.** A Tenant Admin may have rights to edit their tenant's policies, but must not modify global deny rules or grant themselves platform-level policy approval rights.

### Independence rules

- Change authors cannot act as the sole approver when policy requires SoD.
- High-risk changes may require **at least two independent approvers** from distinct roles/teams.
- Approver authority must be valid at signing time and at publish time per policy; if revoked, the gate may require re-approval.
- Reviewers cannot evade controls by using two accounts owned by the same person when two independent individuals are required.
- Delegation/acting-on-behalf must log the real actor and check scope and expiration, preventing indirect self-approval.
- Emergency overrides, if allowed, must be an explicit special workflow—never an untraceable bypass of SoD.

Example approval rule: routine tenant policy updates need one security reviewer; changes widening sensitive export permissions additionally require an independent data owner; changes to platform-wide deny-by-default or tenant isolation require platform security approval and a dedicated rollout process. **The exact matrix is set by the organization per risk**, with no universal fixed approver count.

## 6. Risk classification for selecting policy approval gates

| Change category | Example | Recommended approval/checks |
| --- | --- | --- |
| **Controlled privilege reduction** | Revoking an unused action | Outage impact review, valid-path tests, ready rollback |
| **Scoped privilege expansion** | Adding report:view for one group within same tenant | Authorized reviewer, positive/negative tests, scope review |
| **Sensitive privilege expansion** | Adding export:data, role:grant, secret:read | Security + data owner, leak tests, step-up where applicable |
| **Tenant isolation impact** | Editing subject.tenantId == resource.tenantId predicate | Platform-level approval, multi-tenant and object tests |
| **Policy combining algorithm change** | Switching deny-overrides to permit-overrides | Global analysis, rule-conflict tests, constrained rollout |
| **Policy governance permission change** | Granting policy:approve/publish | Strict SoD, auditing, anti-self-elevation checks |
| **Emergency fix** | Immediately blocking an unsafe access path | Approved emergency channel with TTL/monitoring/post-review |

Do not assume **privilege reduction** is always low-risk: overly restrictive rules can take down production systems. Risk assessments should evaluate **confidentiality, availability, tenant count, affected resources, recoverability, and reversibility**.

### Minimum change request metadata

~~~yaml
changeId: pc-104
policyId: report-access
scope:
  level: tenant
  tenantId: tenant-a
targetEnvironment: production
baseRevision: 17
candidateRevision: 18
candidateDigest: sha256:example-candidate-digest
riskTier: high
intent: "Allow Finance Exporter group to export reports within D1 scope"
requestedBy: user-alice
testsRequired:
  - tenant-isolation
  - resource-acl
  - export-scope
  - deny-precedence
rollbackTargetRevision: 17
~~~

This is illustrative only; actual digests must be computed from canonical artifacts and verifiable, never trusting client-supplied values as truth. The **intent** field helps reviewers understand the goal, but does not replace real permission-change evidence.

## 7. Binding approval to immutable content

This is a core invariant: **approvers must approve the exact policy artifact that will be activated**.

An unsafe workflow:

1. Alice opens a pull request updating a report:view rule.
2. Carol approves because the change affects only tenant A.
3. Alice adds a rule granting system-wide export permissions after approval.
4. The pipeline only checks "PR is approved" and deploys the final content.

That is an **approval bypass via post-approval content modification**.

### Tight binding design

Approvals should bind to:

- **policy ID, tenant/scope, and target environment**;
- **candidate revision ID + canonical content digest**;
- **base revision or compatibility conditions** if the policy depends on prior state;
- **risk tier** and required approver set;
- **test evidence** matching that exact digest (never reusing test reports from another commit);
- **approver identity**, timestamp, expiration, and revocation state;
- **purpose/approval decision**, change request ID, and granted scope.

Whenever any material field—policy content, tenant scope, target environment, or effective semantics—changes, prior approvals **must be invalidated or require re-approval** per policy; never carry them over automatically to a new revision.

### Digest verification

~~~text
canonicalArtifact = canonicalEncode({
  schemaVersion,
  policyId,
  scope,
  rules,
  combiningAlgorithm,
  obligations,
  defaultDecision,
  dependencies
})

candidateDigest = SHA-256(canonicalArtifact)

approvalBinding = {
  changeId, policyId, candidateDigest, targetEnvironment,
  tenantScope, reviewerId, approvedAt, expiresAt
}
~~~

A hash protects nothing if someone with permission to modify both artifacts and approval records can overwrite the digest. Therefore, enforce **separated write permissions, append-only history, data-source access control, and protected artifact repositories**; add signing or attestation depending on risk level. **A digest proves content matches the approved version, not that the version is secure.**

In Git workflows, require fresh reviews when commits change, protect main branches, verify commit SHAs/artifact digests, and execute deployments using a dedicated service identity. In database-managed workflows, keep revisions immutable and verify approval states at gates from authoritative sources.

## 8. Policy-as-code and pre-approval evidence

Policies may be stored as code, DSL, JSON, YAML, or database records. Regardless of format, reviews require **machine-verifiable evidence**.

### Types of checks

| Check | Purpose |
| --- | --- |
| **Schema/syntax validation** | Policy parses cleanly; fields/enums are valid |
| **Type checking** | Subject/action/resource/context used with valid types |
| **Rule linting** | Warns on unreachable rules, wildcards, or missing conditions |
| **Positive tests** | Authorized cases still PERMIT with the right scope |
| **Negative tests** | Unauthorized cases still return DENY/NOT_APPLICABLE |
| **Cross-tenant tests** | Tenant A users cannot touch tenant B resources |
| **Object-level tests** | Same role without ACL cannot access the object |
| **Deny-precedence tests** | Mandatory blocking rules are not shadowed by broad Permit rules |
| **ABAC boundary tests** | Classification, state, time, risk, device, ownership |
| **Obligation tests** | Step-up, approval, audit, row/column filtering stay effective |
| **Backward compatibility** | Older PEP/PDP services handle new policies per contract |
| **Performance & load** | New policies do not cause PDP timeouts/DoS |

Crucially important: **negative testing**. A policy granting access to the intended group may still inadvertently grant access to unintended ones. Tests proving only a single PERMIT case are insufficient.

### Example policy test matrix

| Principal | Tenant | Action | Resource | Expected |
| --- | --- | --- | --- | --- |
| Alice, Finance Exporter | A | report:export | R17 in A, ACL granted, D1 | PERMIT within D1 if obligations met |
| Bob, Viewer | A | report:export | R17 in A | DENY |
| Carol, Finance Exporter | B | report:export | R17 in A | DENY or not visible |
| Alice | A | report:export | R18 in A, no ACL | DENY |
| Alice | A | report:export | R17, also requesting D2 | DENY or restrict to D1 per API contract |
| Alice | A | report:export | R17, step-up unmet | Do not execute; appropriate challenge/deny |
| Alice | A | report:export | R17, PDP missing required attribute | Fail closed/INDETERMINATE |

A **PERMIT scoped to D1** must also be verified at the query/serializer layer, not only at the PDP. Policy change approval does not ensure security if the PEP drops row-level filters.

## 9. Analyzing pre- and post-policy permission changes

A tiny textual diff can carry major semantic impact. Compare decisions between the old policy and candidate across a meaningful scenario set:

~~~text
oldPolicy   newPolicy   Meaning
DENY        PERMIT      Permissions expanded; requires high-risk evaluation
PERMIT      DENY        Permissions narrowed; could cause an outage
PERMIT D1   PERMIT D1,D2  Data scope expanded
PERMIT+MFA  PERMIT      Protective obligation removed
DENY        DENY        Same outcome; reason/metadata might still change
~~~

One technique is **shadow evaluation**: running the candidate policy in evaluation-only mode over selected (or anonymized/protected) inputs and comparing outcomes against the active policy **without using candidate decisions to grant access**.

~~~mermaid
flowchart TD
    A[Trusted test inputs / protected sampled requests] --> B[Current policy]
    A --> C[Candidate policy, shadow mode]
    B --> D[Decision diff engine]
    C --> D
    D --> E[Risk report: broadened, narrowed, changed obligations]
    E --> F[Human reviewer + approval gate]
~~~

**Shadow traffic does not replace negative tests:** live traffic may not contain the cross-tenant probing patterns an attacker will try. Combine proactive tests, property/security invariants, and semantic comparison within engine capabilities.

### Invariants that must not be violated

- Default deny when no applicable policy matches.
- Tenant isolation and resource ownership/ACLs are never overridden by a generic role.
- Explicit deny or deny-overrides preserved if required by design.
- Role-granting, policy-editing, and sensitive-data-export actions continue to require appropriate obligations.
- Never rely on hiding frontend buttons; enforce on the server.
- No API/worker/bulk/export path continues using old policies or bypasses policies after deployment.

## 10. Special controls for administrative rules and policy engines

The following must be treated as **high-risk policy changes**:

- Allowing a role to edit RBAC/ABAC rules or granting **policy:approve**.
- Switching policy combination from deny-overrides to permit-overrides.
- Permitting cross-tenant access, tenant-wide wildcards, or object wildcards.
- Removing step-up requirements, independent approvals, or mandatory auditing.
- Altering principal identification or trusting client-declared tenantIds.
- Creating unbounded or unmonitored emergency bypass paths.
- Modifying policies governing the **policy management system itself**.

### Governance dependency loops

If a user can grant themselves **policy:approve** by modifying the policy controlling approval rights, the approval workflow can unlock itself. Maintain a **bootstrap/root policy** or higher-tier governance mechanism isolated from regular tenant policies to protect rights to edit and approve rules inside this trust boundary.

For root policies, enforce stronger separation of duties and isolated deployment environments. Never let an unapproved candidate policy decide **who is allowed to approve that candidate itself**.

## 11. Expiration, approval revocation, and pending-state changes

An approval can become invalid even when policy content has not changed:

1. The approver loses their role or their account is disabled.
2. The change is re-targeted to a different tenant/environment.
3. The base policy revision changes, altering the candidate's semantics from when it was evaluated.
4. Test evidence expires or no longer matches updated dependencies.
5. Updated approval policies require additional approvers or a new risk-category review.
6. Approval is revoked after discovering a security flaw.

Therefore, approval records need explicit states **APPROVED/REVOKED/EXPIRED/SUPERSEDED** and must be verified at the publish gate. An APPROVED database row must never be assumed permanently valid.

### Preventing TOCTOU bugs

If a gate checks policyDigest=x, sees enough approvals, and another thread modifies the candidate or activates a new baseRevision before publish completes, the system risks **time-of-check to time-of-use**. Candidates must be immutable; recording a publication intent must use transactional locking/CAS versioning or an equivalent consistency protocol.

**Approval authorizes a specific revision**, not a reusable pass for future revisions. An approver signing off on policy version A does not automatically approve rolling back to A months later when conditions have changed; rollbacks require a designed workflow and appropriate risk assessment.

## 12. Approval data design and integrity protection

A policy management system should store **immutable revisions** and **approval events** as separate datasets. There is no need to duplicate full policies into every approval; verifiable references to frozen content suffice.

### Reference data model

~~~sql
CREATE TABLE policy_revisions (
  revision_id UUID PRIMARY KEY,
  policy_id UUID NOT NULL,
  tenant_id UUID,
  target_environment TEXT NOT NULL,
  base_revision_id UUID,
  content_digest TEXT NOT NULL,
  content_uri TEXT NOT NULL,
  risk_tier TEXT NOT NULL,
  created_by UUID NOT NULL,
  created_at TIMESTAMPTZ NOT NULL,
  status TEXT NOT NULL,
  UNIQUE(policy_id, tenant_id, target_environment, content_digest)
);

CREATE TABLE policy_approval_events (
  event_id UUID PRIMARY KEY,
  revision_id UUID NOT NULL REFERENCES policy_revisions(revision_id),
  approver_id UUID NOT NULL,
  decision TEXT NOT NULL,
  authority_scope TEXT NOT NULL,
  approval_policy_version TEXT NOT NULL,
  reviewed_content_digest TEXT NOT NULL,
  test_attestation_ref TEXT,
  decided_at TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ,
  event_type TEXT NOT NULL
);

CREATE TABLE active_policy_bindings (
  policy_id UUID NOT NULL,
  tenant_key TEXT NOT NULL,
  target_environment TEXT NOT NULL,
  active_revision_id UUID NOT NULL,
  binding_version BIGINT NOT NULL,
  PRIMARY KEY (policy_id, tenant_key, target_environment)
);
~~~

**This is an illustrative schema, not a production-ready migration.** Production requires FK constraints, global tenant identifiers (e.g., canonical tenant keys instead of NULL), enum check constraints, SQL-semantics-aware uniqueness, immutability guards, update privileges, and proper indexes. Avoid assuming **UNIQUE** treats NULL as a single tenant across all databases.

Two critical details:

- **policy_revisions.content_digest** is the digest of the actually verified artifact; artifact sources must be immutable or integrity-attested. Prevent authors from repointing content_uri to different content post-review.
- **policy_approval_events** should be **append-only events**; when revoking an approval, record a REVOKED event or update state in an immutably audited system instead of silently deleting approval history. Effective approval is computed from currently valid events.

### Never count approvals by counting rows

One approver clicking Approve twice or sending a retry does not create two independent approvers. Count **distinct approved people/independent roles**, filtering out revoked, expired, wrong-revision, wrong-tenant, or outdated approval-policy-version events.

For a "two independent people" rule, require two distinct **human identities**, and under strict policies add organizational/reporting-line or SoD checks. Two service accounts or two accounts owned by the same individual do not inherently satisfy independence.

### Approval evidence and auditing

An approval event may contain:

~~~json
{
  "eventType": "POLICY_APPROVAL_GRANTED",
  "eventId": "evt-ap-901",
  "changeId": "pc-104",
  "revisionId": "rev-18",
  "policyId": "report-access",
  "tenantId": "tenant-a",
  "targetEnvironment": "production",
  "candidateDigest": "sha256:illustrative-digest",
  "approvedBy": "security-reviewer-7",
  "approvalRole": "tenant-security-reviewer",
  "approvalPolicyVersion": "approval-matrix-v4",
  "reviewedTestAttestationRef": "ci-run-781",
  "decision": "APPROVED",
  "occurredAt": "2026-11-28T08:00:00Z",
  "expiresAt": "2026-12-05T08:00:00Z"
}
~~~

**Approval records are security-sensitive data**, capable of revealing policies, org structure, privileges, and governance activity. Viewing, searching, exporting, or revoking approvals requires dedicated authorization and corresponding audits.

## 13. TypeScript example: Approving a policy revision

The example uses illustrative types, separating the **approver** from the **proposer**. Repository and policy engine functions below must be implemented separately.

~~~typescript
type Principal = {
  userId: string;
  tenantId: string | null;
  principalType: "user" | "service";
};

type PolicyRevision = {
  id: string;
  policyId: string;
  tenantId: string | null;
  targetEnvironment: "staging" | "production";
  contentDigest: string;
  baseRevisionId: string;
  authorId: string;
  riskTier: "low" | "medium" | "high" | "critical";
  status: "IN_REVIEW" | "APPROVED" | "REJECTED";
  version: number;
};

type ReviewApproval = {
  revisionId: string;
  approverId: string;
  contentDigest: string;
  targetEnvironment: string;
  approvalMatrixVersion: string;
  testAttestationRef: string;
  approvedAt: string;
};

async function approvePolicyRevision(
  actor: Principal,
  revisionId: string,
  submittedDigest: string,
  requestId: string
) {
  return database.transaction(async tx => {
    const revision: PolicyRevision | null =
      await tx.policyRevisions.findForUpdate(revisionId);
    if (!revision || revision.status !== "IN_REVIEW") {
      throw new Error("REVISION_NOT_REVIEWABLE");
    }
    if (revision.contentDigest !== submittedDigest) {
      throw new Error("CONTENT_CHANGED_REVIEW_REQUIRED");
    }

    // Do not use an unapproved candidate policy to determine
    // who is allowed to approve that candidate itself.
    await approvalAuthority.assertCanApprove({
      actor,
      policyId: revision.policyId,
      tenantId: revision.tenantId,
      targetEnvironment: revision.targetEnvironment,
      riskTier: revision.riskTier,
      action: "policy:approve",
      transaction: tx
    });

    await separationOfDuties.assertIndependent({
      approverId: actor.userId,
      authorId: revision.authorId,
      revision,
      transaction: tx
    });

    const attestation =
      await validationArtifacts.getTrustedAttestation({
        revisionId: revision.id,
        digest: revision.contentDigest
      });
    if (!attestation.passedMandatoryChecks) {
      throw new Error("MANDATORY_POLICY_TESTS_FAILED");
    }

    const approval: ReviewApproval = {
      revisionId: revision.id,
      approverId: actor.userId,
      contentDigest: revision.contentDigest,
      targetEnvironment: revision.targetEnvironment,
      approvalMatrixVersion:
        await approvalAuthority.currentMatrixVersion(),
      testAttestationRef: attestation.id,
      approvedAt: serverClock.isoTimestamp()
    };

    // Unique approval identity + idempotency per revision and
    // reviewer; retries must never duplicate quorum.
    await tx.approvalEvents.appendUniqueApproval(approval);
    await tx.auditOutbox.append({
      eventType: "POLICY_APPROVAL_GRANTED",
      requestId,
      policyId: revision.policyId,
      revisionId: revision.id,
      actorId: actor.userId,
      tenantId: revision.tenantId,
      candidateDigest: revision.contentDigest,
      approvalMatrixVersion: approval.approvalMatrixVersion
    });

    // Do not activate the policy at the approve endpoint.
    return { revisionId: revision.id, approvalRecorded: true };
  });
}
~~~

**Adjustments required for production:**

1. **Approval authority** must read trusted, sufficiently fresh authorization state; never use permissions defined inside the unapproved candidate to self-approve. Actor privileges might be revoked between check and commit; ensure appropriate versioning/consistency.
2. **Validation artifacts** must prove tests actually executed for the exact digest and dependencies, not merely relying on a client-supplied CI log URL.
3. **Approval events** should include expiration, approval role, tenant/environment scope, and the real actor during delegation; the example omits some metadata for brevity.
4. **Simply recording an approval** does not create an effective APPROVED state if quorum is not yet reached. Compute effective status from ledger events or update state atomically after checking.
5. **Prevent one person approving a revision multiple times** from forming a quorum; unique keys must bind identity and handle withdraw/re-approve rules.
6. If auditing is mandatory, writing the outbox event must succeed within the approval transaction. Events outside the transaction can be lost.

## 14. Publish gate: Never deploy merely upon seeing APPROVED

This is where approval workflows are most often bypassed. Publishers or CI/CD deployment services must **re-verify compliance with approval policies and artifact content** before creating a publication intent.

### Minimum publish gate conditions

1. Immutable candidate revision exists, artifact digest matches, source is trusted.
2. Target tenant and environment match granted approvals.
3. **Sufficient independent approvers and roles**, still valid and not revoked/expired.
4. Reviewers inspected the exact digest, risk tier, and scope; no subsequent commits altered content.
5. Test/lint/impact attestations match the digest and current policy matrix requirements.
6. Base revision matches the active binding; no unreviewed concurrent updates occurred.
7. Requesting user/service holds **policy:publish** in this scope.
8. Change window, emergency procedure, or feature flags satisfy deployment policy.
9. Rollout, monitoring, rollback, and audit provenance plans exist.

### Publish gate pseudocode

~~~typescript
async function requestPolicyPublication(
  publisher: Principal,
  revisionId: string,
  expectedActiveRevisionId: string,
  operationId: string
) {
  return database.transaction(async tx => {
    const revision =
      await tx.policyRevisions.findImmutable(revisionId);
    const binding = await tx.policyBindings.findForUpdate({
      policyId: revision.policyId,
      tenantId: revision.tenantId,
      environment: revision.targetEnvironment
    });

    if (binding.activeRevisionId !== expectedActiveRevisionId) {
      throw new Error("BASE_POLICY_REVISION_CHANGED");
    }

    await publishAuthority.assertCanPublish({
      principal: publisher,
      policy: revision,
      transaction: tx
    });

    // Quorum must be computed from valid, distinct-person approvals matching
    // digest/tenant/environment/risk/matrix version.
    const approvals = await tx.approvalEvents.effectiveFor(revision.id);
    const matrix = await approvalAuthority.currentMatrixFor(revision);
    if (!matrix.isSatisfiedBy(approvals, revision)) {
      throw new Error("APPROVAL_QUORUM_NOT_SATISFIED");
    }

    const testEvidence =
      await attestations.verifiedForDigest(revision.contentDigest);
    if (!testEvidence.passes(matrix.requiredTestSuites)) {
      throw new Error("POLICY_VALIDATION_NOT_CURRENT");
    }

    const artifact =
      await immutableArtifactStore.getVerified(revision.id);
    if (artifact.digest !== revision.contentDigest) {
      throw new Error("ARTIFACT_DIGEST_MISMATCH");
    }

    // Do not activate across regions directly inside the transaction.
    // Only create a protected publication intent with version CAS.
    const intent = await tx.policyPublicationIntents.insertUnique({
      operationId,
      revisionId: revision.id,
      baseRevisionId: binding.activeRevisionId,
      targetEnvironment: revision.targetEnvironment,
      tenantId: revision.tenantId,
      status: "READY_TO_DEPLOY"
    });

    await tx.auditOutbox.append({
      eventType: "POLICY_PUBLICATION_AUTHORIZED",
      operationId,
      actorId: publisher.userId,
      revisionId: revision.id,
      contentDigest: revision.contentDigest,
      tenantId: revision.tenantId
    });
    return intent;
  });
}
~~~

The example intentionally creates only a **publication intent**. Actual deployment to the PDP fleet is a separate step with state tracking, artifact verification, and activation confirmation. If a system has one authoritative database, updating the active binding can happen inside a transaction with version CAS; across multiple regions/PDP instances, a rollout protocol and partial-load failure rules are required.

**TOCTOU warning:** Checking the approval matrix, artifacts, and versions may depend on external services outside the database. Strong guarantees require proving that read data belongs to a consistent snapshot or is bound by signatures, locks, or compare-and-swap. Running a transaction in one database does not lock state in external systems.

## 15. Policy rollout, policy version, and cache invalidation

An approved and published revision is not immediately used by all PDPs. In distributed models:

- PDP instance A has loaded revision 18.
- PDP instance B still runs revision 17.
- A PEP may be caching a PERMIT computed under revision 17.
- Workers running previously scheduled jobs still hold stale authorization contexts.

To manage risk, rollouts should incorporate:

**Version pinning:** Every decision must know the policy ID/version used. PEPs can reject or re-evaluate when a policy version fails to meet the effective version for the tenant/action.

**Revision/epoch invalidation:** When the active policy changes, update the epoch/revision from a trusted source so cached PDP responses from prior revisions become invalid. Plain pub/sub notifications can arrive late; sensitive operations require checking a consistent version source.

**Canary rollout:** Route only an approved slice of traffic/tenants to the new revision; monitor PERMIT/DENY ratios, INDETERMINATE rates, latency, and application errors. Canaries must be designed not to breach tenant boundaries or treat an un-gated candidate as a live Permit.

**Shadow evaluation:** Compare the candidate against the active policy without using candidate results to grant access; ideal before activation or while investigating discrepancies.

**Rollback:** When vulnerabilities emerge, a publication intent can restore a safe revision, yet current compatibility, approval/emergency paths, and auditing must still be checked. "Reverting to an old version" can be unsafe if data models, service contracts, or dependencies have changed.

### Security cases where deny must take priority

If a new revision closes a severe access vulnerability, during rollout you cannot assume every PEP is already blocking it. You may need to **temporarily halt sensitive actions**, use an independent deny gate, or block routes during transition, alongside audits and a recovery plan. Never fall back to stale cached results merely because the PDP or policy store errors.

## 16. Emergency change paths and break-glass privileges

A change blocking unauthorized access may require an out-of-band emergency release. However, emergency does not mean "any admin can edit any policy".

A valid workflow may include:

- Classifying an **emergency security fix** with explicit rationale and incident ID.
- Constraining who may activate it, target tenants/objects/actions, scope, and expiration (TTL).
- Requiring strong authentication and one or more independent approvers when feasible.
- Minimum automated evidence: syntax, default deny, tenant isolation, critical regressions.
- Recording immutable audits of activator, artifact digest, approvers, scope, and timestamps.
- Scoping temporary policies and requiring post-incident review; never turning emergency changes into permanent rights.
- Scenarios where approvers are unavailable must be pre-approved by higher governance with compensating controls.

**Distinction:** Holding a **break-glass access grant** for incident response does not imply permission to alter the policy approval workflow. Even if an emergency policy change uses a special path, revision integrity and auditing must still be enforced.

## 17. Logging, auditing, and policy approval traceability

Audits must answer these questions:

- Who proposed the policy change and for what purpose?
- What are the candidate digest, base revision, tenant/environment scope, and risk tier?
- Who reviewed, who approved/rejected, what was their authority at that time, and were they independent?
- Which tests ran on which exact revision, what were the outcomes, and why were any exceptions granted?
- Which approvals were revoked/expired, and which new approvals replaced them?
- Who triggered publish, when was the artifact loaded, and which tenants activated it?
- Did rollbacks, fail-closed events, deployment errors, or anomalies occur post-publish?

### Example event

~~~json
{
  "eventType": "POLICY_REVISION_ACTIVATED",
  "eventId": "evt-9012",
  "operationId": "policy-release-83",
  "occurredAt": "2026-11-28T09:00:00Z",
  "actorId": "policy-deployer-service",
  "initiatingActorId": "user-operator-2",
  "policyId": "report-access",
  "tenantId": "tenant-a",
  "environment": "production",
  "oldRevisionId": "rev-17",
  "newRevisionId": "rev-18",
  "newContentDigest": "sha256:illustrative-digest",
  "approvalSetRef": "approval-set-104",
  "testAttestationRef": "ci-run-781",
  "result": "ACTIVATED"
}
~~~

A deployment record must reflect **ground truth**: if only submitted to the publisher, the event is PUBLISH_REQUESTED; if PDPs load unevenly, it may be PARTIALLY_ROLLED_OUT; record ACTIVATED only once the system's activation criteria are satisfied.

Audits themselves can be sensitive data, revealing admin privileges, policy structure, and tenants. Never write tokens, private keys, raw credentials, or full sensitive policy contents to general logs. Protect audit read/export privileges, and maintain provenance, correlation IDs, and retention per organizational policy.

For policy changes requiring mandatory audits, transactional outbox or equivalent durable storage helps prevent approvals/activations committing in the database without audit records. An outbox does not guarantee instant delivery to the audit store; implement retries, idempotency, and backlog monitoring.

## 18. Policy approval anti-patterns

**1. Self-approving.** Policy authors hold policy:approve rights and the publisher fails to check SoD. Consequence: silent privilege escalation. Fix: separate permissions, verify actor identity and effective authority.

**2. Approve a branch, deploy a different commit.** "Approved" PR status persists after code edits. Fix: bind approvals to immutable artifact digests and require re-review when the digest changes.

**3. Approving by generic role without tenant scoping.** Tenant A Admin approves Tenant B's policy. Fix: enforce authorization on the change request itself and its target scope.

**4. Testing only PERMIT.** New policies allow the right group while also allowing unintended groups. Fix: negative tests, cross-tenant checks, ACLs, deny precedence, and property tests.

**5. Ignoring obligations as part of policy.** Rules still PERMIT while dropping MFA, audits, or approvals. Fix: diff both effective scopes and obligations.

**6. Approvals never expire.** An approver whose permissions were revoked months ago still satisfies publish gates. Fix: verify validity and authority at the gate per policy.

**7. Enforcing gates in UI while letting CI/CD deploy directly.** Privileged APIs or service accounts bypass the workflow. Fix: place gates server-side and enforce barriers at publishers/artifact registries.

**8. Unchecked auto-rollback.** Faulty candidates revert to old policies even though the old policy had a patched flaw or data schemas changed. Fix: select verified rollback targets and use emergency gates.

**9. Relying solely on Git commit SHAs to prove approvers.** Commits reference content, not authority/quorum. Fix: link commits/digests with approval events and security controls.

**10. Assuming ACTIVE means every PEP enforces it.** Replicas/PDP caches still run older versions. Fix: define activation semantics, monitor versions, and enforce consistency/revocation SLAs.

**11. Using the candidate policy to decide who can approve it.** Candidates grant approval rights to their own author. Fix: keep approval authority independent or grounded in protected active policies, never in the candidate under review.

**12. Bundling unrelated changes to evade review.** Harmless code hides broad permission expansions. Fix: run semantic diffs, escalate risk tiers to the highest impact, and split proposals when appropriate.

## 19. Practical scenario: Expanding report export permissions

A SaaS system has:

| Entity | Role/scope |
| --- | --- |
| Alice | Policy Author for tenant A |
| Bob | Technical Reviewer for tenant A |
| Carol | Data Owner for tenant A |
| Dave | Platform-level Security Reviewer |
| Eve | Tenant Admin for tenant B |
| Current policy v17 | Analysts can view only ACL-granted reports in their tenant, scoped to departments |
| Candidate policy v18 | Adds report:export action for Finance Exporter on dataset D1 |
| System | Uses RBAC, ABAC, object ACLs, tenant isolation, step-up for export |

The workflow requires independent reviews from Security and Data Owner for sensitive export changes, plus negative tests for cross-tenant/ACL/data scope. The candidate is stored with digest H18.

### Questions

1. Alice both creates the candidate and submits a self-approval request: is this valid?
2. Bob reviews code but lacks Data Owner authority: can he substitute for Carol alone?
3. Carol approves H18, then Alice alters the rule to export all departments, producing digest H19. Does H18's approval apply to H19?
4. Eve holds Tenant Admin role in tenant B. May she approve policy changes for tenant A?
5. Candidate v18 passes Alice's positive tests yet allows a tenant B user to export tenant A's R17. Should it be approved?
6. Security Reviewer Dave's permissions are revoked before publish. What should the publisher do?
7. Policy v17 denies when device posture fails; v18 accidentally drops this obligation while returning PERMIT for normal cases. Why is a text diff insufficient?
8. The CI/CD service takes only revisionId, skipping digest/approval checks, and deploys a different artifact. What flaw is this?
9. After activating v18 in region A, region B still uses v17 and cached old PERMITs. Can rollout be declared complete?
10. An urgent rollback is needed because v18 errors out. Can it automatically revert to any prior revision?

### Answers and explanations

1. **No**, per the workflow's SoD. Authors cannot be independent approvers for changes they created.
2. **No.** Technical review does not replace Data Owner authority; all roles/quorum defined for the risk tier are required.
3. **No.** Approval binds to digest H18. H19 is a different revision requiring fresh review/testing/approval.
4. **No** if Eve only holds permissions in tenant B. Admin rights never span tenants automatically.
5. **No.** Negative tests catching tenant boundary violations are blockers; passing PERMIT tests cannot excuse them.
6. The publish gate must evaluate authority/quorum at publish time per policy, requiring a replacement approval if quorum drops short.
7. Because obligations and effective scope are part of policy semantics; comparing normal PERMIT/DENY outcomes misses dropped protections on risky cases.
8. **Approval/artifact substitution bypass**. The publisher must verify artifact digests and approval states from trusted sources.
9. **Not yet.** Activation/rollout criteria must verify coverage, policy versions, cache freshness, and real PDP/PEP status.
10. **No.** Rollback targets must be compatible and safe in the current context, passing through defined rollback/emergency policies with auditing.

## 20. Workflow and publish gate testing matrix

Test at the **API/integration level** to prove actual permissions and execution states, not just frontend Approve buttons.

| Scenario | Expected |
| --- | --- |
| Author lacks policy:approve | Cannot approve candidate |
| Author tries to self-approve an SoD-protected change | Rejected; appropriate reason audited |
| Two accounts owned by one person in an independent quorum | Never counted as two approvers when policy requires two individuals |
| Tenant B approver approves tenant A policy | Rejected server-side |
| Tenant approver tries to approve global policy | Rejected if lacking platform scope |
| Candidate digest changes after approval | Prior approval does not apply to the new revision |
| Staging environment approved, publishing to production | Rejected for lacking production approval |
| Risk tier rises after testing | New quorum/tests enforced without loose reuse |
| Approval expired or revoked | Publisher denies when quorum is no longer met |
| Approver loses authority before publish | Evaluated under current policy; re-approval required as needed |
| CI artifact built from a different digest | Publish gate rejects |
| Cross-tenant negative test fails | Publishing blocked |
| New policy deletes a deny override | Security tests/semantic diff detect and block invariant violations |
| Two competing publishes on same base revision | Version CAS allows one valid intent, preventing silent overwrites |
| Client sends self-declared status=APPROVED | Backend does not trust request-supplied state |
| CI/CD service deploys without publish authority | Rejected at deployment gate |
| PDP fails loading new policy | Never accepts unverified policy; handles fail-closed/rollback per policy |
| Partial rollout with stale revision caches | Monitoring catches version mismatch; never declares completion |
| Publisher retries same operationId | Idempotent; does not spawn uncontrolled duplicate activations |
| Audit outbox insert fails on mandatory step | Transaction rolls back or does not report success |
| Job/CLI/admin API edits policy outside workflow | Cannot bypass approvals; logged and alerted |
| Emergency change expires | Automatically revoked/post-reviewed per design; never grants permanent rights |

### Illustrative integration test example

~~~typescript
it("requires reapproval after candidate digest changes", async () => {
  const change = await fixture.createPolicyChange({
    tenantId: "tenant-a",
    authorId: "alice",
    targetEnvironment: "production",
    digest: "H18"
  });
  await fixture.approveAs("carol", change.id, "H18");
  await fixture.approveAs("dave", change.id, "H18");

  // When modifying the policy, backend creates new revision H19.
  const changed = await fixture.revisePolicy(change.id, "H19");
  const result = await api.requestPublishAs(
    "publisher", changed.revisionId
  );
  expect([403, 409, 422]).toContain(result.status);
  expect(await fixture.activePolicyDigest("tenant-a")).not.toBe("H19");
});

it("rejects approval from outside the policy tenant", async () => {
  const change = await fixture.policyRevision({
    tenantId: "tenant-a",
    digest: "H18"
  });
  const result = await api.approvePolicyAs("eve-tenant-b", change.id);

  expect([403, 404]).toContain(result.status);
  expect(await fixture.effectiveApprovals(change.id)).toHaveLength(0);
});

it("rejects publish when required review evidence is stale", async () => {
  const change = await fixture.approvedPolicyRevision({
    tenantId: "tenant-a",
    digest: "H18"
  });
  await fixture.invalidatePolicyTestAttestation(change.id);

  const result = await api.requestPublishAs(
    "publisher", change.revisionId
  );
  expect([403, 409, 422]).toContain(result.status);
  expect(await fixture.isRevisionActive(change.revisionId)).toBe(false);
});
~~~

Illustrative tests use hypothetical helpers. HTTP codes 403/409/422 reflect API contract choices; the core invariant is **never approving or activating out of compliance**. For Git-backed policies, tests must verify the actual deployed commit/digest; for database-backed policies, tests must simulate transaction concurrency and inspect state transitions.

## 21. Checklist before allowing a new policy to take effect

- [ ] Candidate revisions have immutable IDs/digests, clear target tenants, environments, base revisions, and risk tiers.
- [ ] Policy approval is distinguished from action approval; approval is never treated as an end-user Permit.
- [ ] `policy:propose/review/approve/publish/revoke` permissions are checked server-side across RBAC/ABAC, tenant, and object scopes.
- [ ] Proper SoD is enforced: authors cannot self-approve when independent review is required; quorums count real individuals and roles.
- [ ] Approvals bind to exact digests, content schemas, policy scopes, environments, and verified evidence.
- [ ] When content, scope, base policy, or risk tier changes, prior approvals are never automatically reused.
- [ ] Approver authority validity and non-expired/non-revoked approval states are verified at the publish gate per policy.
- [ ] CI runs syntax/type/lint checks, positive/negative tests, BOLA/IDOR, cross-tenant, and ABAC boundary tests.
- [ ] Analysis covers effective data scopes, obligations, deny precedence, access expansion, and outage risks.
- [ ] Publishers verify artifact provenance/digest, sufficient approvals, test attestations, and publish authority.
- [ ] Publication intents/version CAS prevent races and stop artifacts from changing post-approval.
- [ ] Root policies controlling approval/publish rights prevent candidates from self-elevating approval permissions.
- [ ] Rollout/canary/shadow processes have version tracking, cache invalidation, and explicit risk limits.
- [ ] Rollbacks/emergencies have dedicated approval workflows, scopes, expirations, and audits.
- [ ] Audits capture proposals, reviews, approvals/revocations, publishes, activations, rollbacks, and actual outcomes.
- [ ] Bypass attempts are tested across APIs, CLIs, CI/CD, jobs, and service accounts—not only the frontend.

**Key takeaway:** Policy approval safeguards the **permission change process** by permitting only a **specific policy revision**, with clear scope, evaluated by **independent authorized individuals** with **appropriate test evidence**, to advance to deployment. Approval does not replace server-side enforcement; publishing must re-verify digests, validity conditions, versions, and publisher permissions. Safely deployed policies require end-to-end control from proposal through auditing, activation, cache invalidation, and recoverability.
