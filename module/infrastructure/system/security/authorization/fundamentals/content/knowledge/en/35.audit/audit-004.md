# Auditing Policy Changes: Auditing Authorization Policy Modifications

## 1. Why Must Policy Changes Be Audited?

An authorization policy determines **who can do what, on which resource, under what context**. A single misconfigured line can open read access to an entire tenant's data, raise approval limits, or allow users to grant themselves administrative privileges. Therefore, a system must be able to answer not only “Who accessed the document?” but also **“Who changed the rule that allowed that access?”**.

For example, on Monday only the `FINANCE_MANAGER` role is allowed to approve transactions over 100 million VND. On Tuesday, a policy change opens the `payment.approve` action to the `FINANCE_VIEWER` role. Starting Tuesday, individual authorization decisions may be valid under the **running policy**, yet the policy change itself may violate the organization's approval process. If only allowed or denied requests are logged, investigators will struggle to reconstruct why permissions shifted.

**Auditing policy changes** is the collection and protection of evidence across the **policy modification lifecycle**: who requested it, what was changed, why, who reviewed and approved it, which version was deployed, when it took effect, whether it was rolled back, and what the actual outcome was. The scope includes failed change attempts where needed to detect abuse.

This lesson belongs to the **Audit** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It ties together the subject – action – resource – context model, RBAC, ABAC, object-level ACLs, tenants, server-side enforcement, policy management, auditing, and testing access control vulnerabilities.

After this lesson, learners can:

- Distinguish policy changes from runtime authorization decisions and subject/resource permission grants.
- Design a proposal – validation – approval – publication – activation – rollback workflow with audit evidence.
- Build structured audit events bound to actor, policy ID, version, diff, rationale, and impact scope.
- Protect integrity, durability, traceability, and read access of the audit trail.
- Detect dangerous changes such as opening cross-tenant permissions, altering `default deny`, or elevating approver privileges.
- Test policy editing permissions, independent approvals, deployment consistency, and historical reconstruction.

## 2. Distinguishing Access-Related Change Types

Not every access change is a **policy definition change**. However, all changes that can affect permissions require an appropriate level of auditing.

| Event type | Example | What needs to be audited |
| --- | --- | --- |
| **Policy definition change** | Adding a rule allowing `EDITOR` to `document.export` | Before/after, policy ID, version, requester, approval |
| **Policy configuration change** | Raising approval limit from 100 to 500 million | Old/new values, unit, scope, effective time |
| **Role/permission mapping change** | Binding permission `user.delete` to role `SUPPORT` | Role, permission, editor, tenant/scope |
| **Role/membership assignment change** | Granting role `ADMIN` to An in tenant Acme | Grantee, role, scope, granter, expiration |
| **Object ACL change** | Sharing document `D41` with Binh | Resource, grantee, permission, actor |
| **Policy engine/deployment change** | Deploying policy bundle v12 to PDP | Bundle hash, environment, deployer/tool, outcome |
| **Emergency override** | Granting temporary break-glass access | Reason, responsible owner, TTL, granted access, revocation time |

For instance, modifying the `document.read` rule body is a **policy definition** change; granting `document.read` to a user via an ACL is a **grant** change. Both can result in new access, but they differ in recovery, approval, and auditing. If sharing an audit channel, events must explicitly specify `change_type`.

Additionally, distinguish a **policy change** from an **authorization decision**:

~~~text
Policy change:
  actor=security-admin action=policy.publish resource=policy/document-access
  version=v12 outcome=ACTIVATED

Authorization decision:
  subject=user-17 action=document.read resource=document/41
  policy_version=v12 decision=ALLOW
~~~

The first trail shows policy v12 became the active policy. The second shows a specific decision was evaluated under v12. Linking both event types via `policy_id` and `policy_version` is key to investigating permission shifts.

## 3. Threat Model: Why Is Auditing Policy Changes Hard?

Common threats include:

1. **Unauthorized privilege elevation:** a user permitted to edit a minor rule abuses the API to open `role.grant`, `payment.approve`, or `document.export`.
2. **Self-approval:** the proposer uses another account or role tied to the same identity to bypass two-person rules.
3. **Process bypass:** editing policy files directly in production, modifying the database, or calling hidden publish APIs without review.
4. **Opaque changes:** audit logs only `policy.updated` without before/after or policy version; impossible to reconstruct what changed.
5. **Actor spoofing:** logs record the deployment service account while omitting the real person who initiated the request.
6. **Trail deletion or tampering:** someone authorized to edit policies also has permission to delete audit events.
7. **Gap between intent and effect:** a policy is approved but fails to reach every PDP; some regions still run an older version.
8. **Untraceable rollbacks:** restoring old content by overwriting v12 history, erasing proof that the policy was ever active.
9. **Information leakage via logs:** diffs expose passwords, secret paths, internal security conditions, or personal data.
10. **Over-reliance on CI:** Git has valid commits, yet runtime endpoints still permit policy edits bypassing CI.

A design objective is: **every path that makes a policy change effective must produce a trustworthy chain of evidence from request to actual activation**. You must control admin UIs, APIs, CLIs, CI/CD, migrations, background jobs, and emergency paths alike.

## 4. Policy Change Lifecycle Model

A typical flow can be represented as:

~~~mermaid
flowchart TD
  A[Propose change] --> B[Check proposer permissions]
  B --> C[Validate syntax and impact]
  C --> D{Independent approval needed?}
  D -- Yes --> E[Review and approval]
  D -- No --> F[Create immutable version]
  E --> G{Approved?}
  G -- No --> R[REJECTED + audit]
  G -- Yes --> F
  F --> H[Publish policy bundle]
  H --> I[Deploy to PDP/PEP]
  I --> J{Activation confirmed?}
  J -- Yes --> K[ACTIVE + audit]
  J -- Partial/error --> L[FAILED or PARTIAL + alert]
  K --> M{Rollback needed?}
  M -- Yes --> N[Create new version and deploy rollback]
  N --> I
~~~

Not every organization needs the same number of approval tiers. Updating a description that does not affect permissions can follow a lighter path; changing administrative grants, disabling deny rules, or relaxing sensitive transaction thresholds usually requires independent review.

Suggested states:

| State | Meaning | What the audit should record |
| --- | --- | --- |
| `DRAFT` | Proposed version not yet effective | Creator, base version, rationale |
| `VALIDATED` | Passed automated syntax/policy checks | Validator results, tests, impact |
| `PENDING_APPROVAL` | Awaiting authorized reviewer | Requested scope, eligible approvers |
| `APPROVED` | Approved, not necessarily deployed | Approver, digest of approved candidate |
| `PUBLISHED` | Bundle ready to be fetched | Bundle ID/digest, environment |
| `ACTIVATED` | PDP/PEP confirms version is active | Activation timestamp and scope |
| `REJECTED` | Proposal declined | Reason code, rejector |
| `FAILED/PARTIAL` | Publish or rollout encountered errors | Affected scope, remediation action |
| `ROLLED_BACK` | A new version restores previous behavior | Source version, rollback version |

**Approval does not equal activation.** When investigating an authorization decision at time T, you must use the version actually active at the enforcement point at T, not merely the latest approved version.

## 5. Controlling Who Can Modify Policies

The policy management API itself is a resource requiring authorization under the **subject – action – resource – context** model.

~~~text
authorize(
  subject = admin_user_or_ci_service,
  action = policy.create | policy.edit | policy.approve | policy.publish,
  resource = policy_id + tenant_id + environment + scope,
  context = change_type + risk + approval_state + session_assurance
)
~~~

For example, someone authorized to edit rules for tenant Acme is not automatically authorized to modify global policies or Beta's policies. Someone may be allowed to create drafts without being allowed to self-approve or publish.

| Action | Example conditions |
| --- | --- |
| `policy.view` | Appropriate membership and permission to read policy metadata |
| `policy.edit` | Assigned policy administration within a specific tenant/scope |
| `policy.approve` | Approver role, not the proposer, sufficient approval tier |
| `policy.publish` | Bundle approved, matching digest, permitted environment/scope |
| `policy.rollback` | Operational permission and valid rollback target |
| `audit.policy.read` | Authorized to view change history for the scope and purpose |
| `audit.policy.export` | Separate permission to export sensitive audit data |

RBAC defines which roles can invoke actions. ABAC evaluates environment, tenant, time, risk, change magnitude, employment status, and step-up authentication requirements. Object/tenant-level permissions constrain specific policies. **Separation of duties** (SoD) prevents one person from proposing, approving, and erasing their own trail.

Never trust client-supplied `actorId`, `role`, `tenantId`, `approvedBy`, or `policyVersion` in the request body. The server checks the authenticated identity, memberships, current permissions, and actual existing versions.

## 6. Questions an Audit Event Must Answer

A good audit record enables investigators to answer:

- **Who:** who executed, who proposed, who approved, and which service account deployed?
- **What:** which policy, what change type, which rules, and what before/after?
- **Where:** which tenant, namespace, environment, cluster, region, and PDP/PEP?
- **When:** when requested, approved, published, and actually effective?
- **Why:** which change ticket, rationale, risk assessment, or incident reference?
- **How:** change source—UI, API, CLI, Git/CI, migration, or emergency path?
- **Outcome:** was the change approved, rejected, fully applied, partially applied, or rolled back?
- **Evidence:** policy digest/version, approval reference, commit ID, validation results, and trace/correlation IDs.

Proposed schema:

| Field | Meaning |
| --- | --- |
| `schema_version` | Event contract version |
| `event_id` | Unique ID supporting deduplication |
| `event_type` | `policy.change_requested`, `policy.change_approved`, `policy.activated`, etc. |
| `occurred_at` | Origin timestamp, ISO 8601 UTC |
| `actor.id`, `actor.type` | User, service, automation; from verified identity |
| `on_behalf_of` | User or business request initiating a change via a service |
| `policy.id`, `policy.scope` | Target policy and tenant/global scope |
| `environment`, `region` | Where the change takes effect |
| `change_id`, `request_id`, `trace_id` | Links steps of the same change |
| `base_version`, `candidate_version` | Original and candidate versions |
| `before_digest`, `after_digest` | Fingerprints of before/after policy documents |
| `change_summary` / `diff_ref` | Safe summary or reference to a protected diff |
| `approval_ref` / `approver_ids` | Evidence of independent approvers |
| `reason_code` / `ticket_ref` | Reason and change request |
| `decision`, `outcome` | ALLOW/DENY/ERROR and business outcome |
| `policy_engine_version` | Engine/evaluator version if it affects evaluation semantics |
| `effective_at` | Actual effective time once confirmed |

Not every event carries every field: a proposal event has `candidate_version` without `effective_at`; a rejection event must not imply an `after_digest` was deployed. Absent/null fields should have clear semantics in the schema.

## 7. Proposal and Activation Event Examples

Suppose Acme's `document-access` policy contains one rule:

~~~yaml
policy_id: document-access
tenant: acme
rules:
  - id: EXPORT_01
    effect: allow
    action: document.export
    roles: [FINANCE_MANAGER]
    conditions:
      max_rows: 100
~~~

A proposer wants to add the `FINANCE_ANALYST` role and raise `max_rows` to 1000. This change expands the volume of data that can leave the system, requiring impact inspection and approval.

Event at proposal time:

~~~json
{
  "schema_version": "1.0",
  "event_id": "evt-1001",
  "event_type": "policy.change_requested",
  "occurred_at": "2026-11-28T08:00:00Z",
  "change_id": "chg-2026-731",
  "request_id": "req-001",
  "actor": { "id": "user-admin-17", "type": "user" },
  "policy": {
    "id": "document-access",
    "scope": "tenant",
    "tenant_ref": "tenant-acme"
  },
  "environment": "production",
  "base_version": "v11",
  "candidate_version": "v12",
  "before_digest": "sha256:example-old-digest",
  "after_digest": "sha256:example-new-digest",
  "change_summary": [
    {
      "rule": "EXPORT_01",
      "field": "roles",
      "change": "role_added",
      "added": "FINANCE_ANALYST"
    },
    {
      "rule": "EXPORT_01",
      "field": "conditions.max_rows",
      "change": "limit_increased",
      "old": 100,
      "new": 1000
    }
  ],
  "ticket_ref": "SEC-731",
  "outcome": "PENDING_APPROVAL"
}
~~~

This is an illustrative example; the `sha256:example-*` strings are not real hashes. `change_summary` includes only fields permitted in this audit channel. For sensitive diffs, the event can hold a `diff_ref` pointing to an access-restricted store.

When the production PDP confirms the new bundle, emit a **separate event**:

~~~json
{
  "schema_version": "1.0",
  "event_id": "evt-1005",
  "event_type": "policy.activated",
  "occurred_at": "2026-11-28T08:25:10Z",
  "change_id": "chg-2026-731",
  "actor": { "id": "ci-policy-deployer", "type": "service" },
  "on_behalf_of": "user-admin-17",
  "policy": {
    "id": "document-access",
    "scope": "tenant",
    "tenant_ref": "tenant-acme"
  },
  "environment": "production",
  "candidate_version": "v12",
  "bundle_ref": "bundle-12",
  "bundle_digest": "sha256:example-new-digest",
  "approval_ref": "approval-009",
  "target": "pdp-cluster-a",
  "effective_at": "2026-11-28T08:25:10Z",
  "outcome": "ACTIVATED"
}
~~~

In a multi-cluster system, an `ACTIVATED` event from cluster A **does not prove** clusters B/C are already running v12. You must record target scopes and per-target states, plus an aggregate event or report when all targets satisfy the rollout.

## 8. Before/After and Actual Permission Changes

“Policy changed” is insufficient. You need to know *in what direction it changed* to investigate consequences.

Levels of representation:

1. **Metadata:** policy ID, version, change type, author, timestamps.
2. **Structured diff:** rule ID, modified field, old/new values, or change category.
3. **Digests and references:** `before_digest`, `after_digest`, `diff_ref`, `bundle_ref`.
4. **Immutable snapshots:** complete compiled policy or source version for authorized reconstruction.

For large policies, embedding both full versions in every event causes bloat, cost, and secret-exposure risks. One option is storing immutable snapshots/versions in a protected policy registry while audit events record exact hashes and references.

**Syntactic differences do not always mean permission differences:** reformatting YAML or reordering rules can produce a huge diff without altering behavior. Conversely, changing one `deny` expression to `allow` can expose millions of resources. Thus, beyond source diffs, assess **semantic impact**:

- Which actions were widened or narrowed?
- Which subjects, roles, groups, tenants, and resource types are affected?
- Which ABAC conditions, durations, limits, or thresholds changed?
- Were `deny-overrides`, default deny, inheritance, or precedence rules altered?
- Does it newly grant `policy.edit`, `policy.publish`, or `audit.delete`?

Do not claim every impact can be proven by a parser alone. When conditions depend on runtime data, an impact analyzer may need to run against representative scenarios or defined invariants.

## 9. Binding Approval to the Exact Approved Policy

A severe vulnerability arises when an approver approves version A but the publisher releases version B. For instance, the reviewer sees `max_rows=100`, yet before publishing someone edits it to `max_rows=10000`. If the system only stores `approved=true` on a policy ID, approval can be improperly reused.

Solution: approval must bind to the **exact content, version, and scope**.

~~~text
candidate_digest = HASH(
  canonical_encode(
    policy_id,
    tenant_or_global_scope,
    environment,
    rules,
    precedence,
    policy_version
  )
)

approval = {
  approver_id,
  change_id,
  candidate_digest,
  approved_at,
  expires_at
}
~~~

Controls to enforce:

- Canonicalize policy representation before hashing: field order, data types, encoding, defaults, and dependencies.
- When substantive rules change after approval, create a new candidate/version and require re-approval.
- Publishers must verify the digest matches the approved candidate.
- Never allow clients to submit `approvedBy` or `approvedDigest` as valid proof.
- Step-up authentication may be required when approving/publishing high-risk policies; MFA does not replace the `policy.approve` permission.
- Verify tenant, scope, and environment constraints at execution time.

If policies are compiled into bundles, audits should link both **source revision** and **bundle digest**. When builds are nondeterministic, producing different bundles from identical source must be controlled and recorded.

## 10. Maker-Checker and Privilege Governance

Policy changes can grant permissions to conceal the editor's own actions, so duties must be clearly separated.

Example:

| Role | Can | Restrictions |
| --- | --- | --- |
| `POLICY_EDITOR` | Create/edit proposals within assigned scope | Cannot self-approve own changes |
| `POLICY_REVIEWER` | View diffs, risk, and test results | Does not automatically hold publish permission |
| `POLICY_APPROVER` | Approve valid candidates | Cannot be the same principal as the proposer if policy requires |
| `POLICY_DEPLOYER` | Publish approved bundles | Cannot alter bundles prior to publish |
| `AUDITOR` | Read history and outcomes | Cannot edit/delete events |
| `BREAK_GLASS_OPERATOR` | Emergency actions within strict bounds | Enforced TTL, reason, alerts, and post-incident review |

**One person holding multiple roles is still one person.** A user holding both `POLICY_EDITOR` and `POLICY_APPROVER` does not satisfy two-person control. Compare stable identity, not just two sessions or two tokens. For strict independence, you may need to forbid approval by peers in the same interest group or require cross-department approval.

Emergency privileges should have strict time, resource, and action bounds. Audits must record the executor, rationale, scope, activation time, revocation time, and post-event review findings. **Break-glass is an administrative path requiring heightened auditing**, not a permanent admin account allowed to erase logs.

## 11. Auditing Denied and Failed Operations

Successful changes are not the only ones worth keeping. For example, an Acme user calls `PATCH /policies/global/root-admin` to grant system-wide privileges. The server must deny it, and that attempt is a critical signal.

Distinguish states:

~~~text
REQUESTED -> DENIED_BY_AUTHORIZATION
REQUESTED -> INVALID_SYNTAX
REQUESTED -> VALIDATED -> REJECTED_BY_APPROVER
REQUESTED -> APPROVED -> FAILED_TO_PUBLISH
REQUESTED -> APPROVED -> PUBLISHED -> PARTIALLY_ACTIVATED
REQUESTED -> APPROVED -> PUBLISHED -> ACTIVATED
~~~

Each branch carries a different investigative meaning. Never log `policy.activated` when the API merely accepted the request and has not finished deploying. Never label a PDP timeout as a policy `DENY`: that is an `ERROR/INDETERMINATE`, which still blocks the operation but requires incident monitoring.

For denied operations, minimal safe logs can include action, verified subject, verified policy scope, safe attempted reference, reason code, and request ID. If a client-supplied ID does not exist or belongs to another tenant, do not confirm it as a real policy in a `resolved_policy_id` field.

Public responses must also be safe: do not expose secret policy rules, approver lists, or tenants the caller has no right to know about.

## 12. Persisting Audits Durably Alongside Policy Changes

A common bug is updating a policy in the database and then calling an async logger; if the app crashes in between, the policy changed without an audit.

A **transactional outbox** can be used when policy state and the outbox reside in the same database:

~~~sql
BEGIN;

UPDATE policies
SET content_ref = :new_content_ref,
    version = :new_version,
    status = 'APPROVED',
    updated_at = CURRENT_TIMESTAMP
WHERE id = :policy_id
  AND version = :expected_version
  AND tenant_id = :verified_tenant_id;

-- The application must verify exactly one row was updated;
-- otherwise, ROLLBACK and handle the version conflict.

INSERT INTO policy_audit_outbox (
  event_id, change_id, policy_id, event_type, payload, created_at
) VALUES (
  :event_id, :change_id, :policy_id,
  'policy.state_changed', :safe_event_payload, CURRENT_TIMESTAMP
);

COMMIT;
~~~

This SQL illustrates the transaction boundary; to be correct, code must check the updated row count and insert into the outbox only when the update succeeds. Candidate policy, digest, and approvals must also be verified before the transaction and reconciled with version/authorization at commit time. When spanning multiple databases, object storage, or PDP services, design cross-component consistency rather than assuming a single system-wide transaction.

Outbox workers may deliver an event multiple times on retries. Every event needs a stable ID; consumers must be idempotent and never create “two changes” from duplicate deliveries. The system should monitor pending events, publish errors, and backlog age.

For Git-backed policies, you can collect events from both review/CI systems and runtime. **Git history alone does not prove a policy version ran in production**; activation audits must originate from an authoritative deployment/enforcement point.

## 13. Preventing Audit Trail Tampering

An audit trail has value only when those authorized to modify policies cannot easily alter or erase evidence. Key measures:

- **Append-only:** emit new events for changes, rollbacks, and corrections; never overwrite historical events.
- **Privilege separation:** policy editors have no permission to delete/rewrite audits. Event writers use separate least-privilege credentials.
- **Immutable/WORM storage:** consider append-only storage or retention locks depending on assurance needs.
- **Integrity:** digital signatures, HMACs, hash chains, or signed checkpoints to detect event tampering.
- **Independent copies:** ship evidence to a separate trust boundary when defending against an admin compromising the whole application.
- **Time controls:** use UTC, record origin and ingestion timestamps; manage clock synchronization.
- **Missing-event monitoring:** reconcile active policy state against audit/registry/deployment records and alert on discrepancies.

A hash chain can be structured as:

~~~text
event_hash[n] = HASH(
  canonical_event[n] || event_hash[n-1]
)
~~~

A hash chain detects content edits or reordering when paired with a trusted checkpoint. **It does not by itself prevent truncation of the entire tail or full recomputation** if an attacker controls storage and can recompute hashes; protect checkpoints/keys, access controls, and independent replicas accordingly.

Never claim events are “immutable” merely because they live in a table named `audit_log`. Trustworthiness depends on operator privileges, backups, replication, keys, and integrity verification.

## 14. Reconstructing Historical Decisions: Policy Version Is Key

Suppose a request on Nov 1 was decided as `ALLOW` by a PDP in region A. On Nov 10, the policy is tightened. During an investigation on Nov 28, you cannot replay the historical decision against the latest policy because the outcome may have changed.

Reconstruction requires storing or retrieving:

- Actual policy version/bundle digest used.
- Engine/evaluator version if evaluation semantics changed.
- Relevant attributes at that moment: memberships, roles, ACLs, resource status, tenant, context.
- Evaluation timestamp, action, safe resource reference, and recorded decision.
- External inputs affecting the decision such as risk score, network context, or deadlines where lawfully retained.

**Not every event can be replayed identically** if the system only retains current state. Therefore, decide the required level of evidence up front: fact snapshots, PIP versioning, or minimized, protected input records. Retaining raw inputs indiscriminately introduces privacy risk, so weigh purpose, access controls, and retention.

Correlation example:

~~~json
{
  "event_type": "authorization.decision",
  "request_id": "req-901",
  "subject_ref": "subject-pseudo-17",
  "action": "payment.approve",
  "resource_ref": "payment-pseudo-13",
  "decision": "ALLOW",
  "policy_id": "payment-authorization",
  "policy_version": "v12",
  "policy_bundle_digest": "sha256:example-bundle-hash",
  "evaluator_version": "engine-3",
  "facts_snapshot_ref": "facts-archive-901"
}
~~~

`facts_snapshot_ref` should exist only if the organization operates a properly protected snapshot store. Never dump sensitive details into logs without a defined purpose and processing authority.

## 15. Partial Rollouts and Propagation to PDPs/PEPs

A policy change can flow from a registry to multiple PDPs, API gateways, sidecars, or caches. During rollout, enforcement points may run different versions.

Example:

| Time | Target | Policy version | Status |
| --- | --- | --- | --- |
| 08:25 | PDP cluster A | v12 | ACTIVE |
| 08:27 | PDP cluster B | v12 | ACTIVE |
| 08:28 | PDP cluster C | v11 | PENDING |
| 08:31 | PDP cluster C | v12 | ACTIVE |

Logging only `policy.published@08:25` could falsely imply all requests from 08:25 onward used v12. Track:

1. `target_id`/environment/region, loaded version, and actual digest.
2. Bundle verification outcomes: signature/digest, schema, engine compatibility.
3. Load time, activation time, and health verification time.
4. List of targets not yet updated, timed out, or errored.
5. Runtime authorization events recording the exact version used by the enforcement point.

When a change performs an **emergency permission revocation**, propagation lag can leave old permissions active. Deployment policies must define consistency requirements, cache invalidation, and behavior when a PDP cannot fetch the new version. For sensitive actions, fail-closed checks against an authoritative permission source may be required.

## 16. Rollback Is a New Change, Never Erasing History

A rollback restores an earlier version's behavior, yet it is still an action requiring authorization, approval, and auditing. Example:

~~~text
v11 (old) -> v12 (misconfigured open access) -> v13 (rollback to content equivalent to v11)
~~~

You must still retain that v12 was active during an interval and which requests ran under v12. Never overwrite v12 with v11's content or delete `policy.activated(v12)` to “clean up history”.

Rollback events should have their own `change_id`, `rollback_of_change_id`, before/after versions, actor, rationale, per-target status, and effective time. Rolling back restores old rules, but it cannot undo data already read, exported, or sensitive operations executed under v12; impact assessment is still necessary.

A rollback policy must also verify compatibility with current data and engine versions. Never assume every older bundle runs cleanly on newer runtimes.

## 17. Detecting Dangerous Changes and Policy Drift

An audit trail is not only reactive; it also feeds anomaly detection:

| Signal | What needs to be checked |
| --- | --- |
| `deny` rule deleted or flipped to `allow` | May severely broaden permissions |
| `default deny` replaced by default allow | Most unmatched operations may be permitted |
| Granting `policy.edit`/`policy.publish` to a low-privilege role | May create a further escalation path |
| Adding wildcard action/resource/tenant | May break tenant isolation or object boundaries |
| Unusually high `payment.approve` threshold | May bypass sensitive transaction approvals |
| Removing MFA/step-up/approval requirements | Weakens defenses on high-risk actions |
| Publishing without valid approval | Bypasses maker-checker process |
| Runtime digest differs from approved digest | Bundle may have been altered post-approval |
| PDP reports version differing from policy registry | Policy drift or incomplete rollout |
| Change outside deployment window | Verify against change/incident ticket |

Alerts should route to accountable owners with an operational triage workflow. Do not conclude every permission-widening change is an attack: it may belong to an approved request. Audit signals should be correlated with tickets, policy impact, and deployment state.

Important **invariants** worth encoding into automated checks:

~~~text
assert activated_bundle_digest == approved_bundle_digest
assert approver_id != proposer_id when maker_checker_required
assert actor_can("policy.publish", policy_scope, environment)
assert policy_change_has_immutable_version
assert every_runtime_policy_version_is_traceable_to_approved_or_emergency_change
assert cross_tenant_change_is_rejected_without_explicit_authority
~~~

For global policies, never infer system-wide authority from a tenant admin role. Require dedicated scopes and actions.

## 18. Protecting Sensitive Data in Audits

Policies can encode internal network ranges, special groups, alert thresholds, or user identifiers. Audits need sufficient evidence without broadcasting every detail to general log systems.

Measures:

- Record rule IDs and change types instead of copying entire policies into access logs.
- Store full diffs or snapshots in a policy registry/audit store with separate read permissions.
- Redact secrets, tokens, credentials, and personal data in payloads, errors, and tickets.
- Restrict read access for events touching global policies, other tenants, and break-glass actions.
- Do not use sensitive `policy_id`, user IDs, or tenant IDs as high-cardinality metric labels.
- Enforce authorization on audit search APIs, dashboards, exports, backups, and snapshots.
- Retain data only per audit purpose, retention schedule, and legal/internal obligations.
- Never allow clients to pass `debug=true` to retrieve full diffs or confidential policy reason codes.

Distinguish **hiding content from end users** from **retaining full evidence inside an authorized zone**. If audits only record `"changed": true`, investigations stall; if every operator can read every policy, log access control loses its value.

## 19. TypeScript Example: Policy Change Management Service

The pseudocode below illustrates server responsibilities. It assumes `authz`, `policyRepo`, `auditOutbox`, and `approvalRepo` implement trustworthy contracts.

~~~ts
async function publishPolicy(
  ctx: VerifiedContext,
  changeId: string,
  expectedVersion: number
) {
  // Fetch stored change from server; never trust client-sent actor/approver.
  const change = await policyRepo.getChange(changeId);
  if (!change) throw publicError(404, "CHANGE_NOT_FOUND");

  const decision = await authz.authorize({
    subject: ctx.subject,
    action: "policy.publish",
    resource: {
      policyId: change.policyId,
      tenantId: change.tenantId,
      environment: change.environment
    },
    context: { sessionAssurance: ctx.assurance }
  });

  if (decision.kind !== "ALLOW") {
    await auditOutbox.recordAttempt({
      requestId: ctx.requestId,
      changeId,
      actorId: ctx.subject.id,
      action: "policy.publish",
      decision: decision.kind,
      reasonCode: decision.reasonCode
    });
    throw decision.kind === "ERROR"
      ? publicError(503, "AUTHORIZATION_UNAVAILABLE")
      : publicError(403, "ACCESS_DENIED");
  }

  // Approval evidence must bind to the exact candidate content/scope.
  const candidate = await policyRepo.getCandidate(changeId);
  const digest = digestCanonicalPolicy(candidate);
  const approvals = await approvalRepo.getValidApprovals(changeId);

  if (!approvalsSatisfyPolicy({
    proposerId: change.proposerId,
    approvals,
    digest,
    policyScope: change.scope
  })) {
    throw publicError(409, "APPROVAL_REQUIRED");
  }

  // Transaction with optimistic locking and outbox.
  const result = await policyRepo.transaction(async (tx) => {
    const current = await tx.getPolicyForUpdate(change.policyId);
    if (current.version !== expectedVersion) {
      throw publicError(409, "POLICY_VERSION_CONFLICT");
    }

    const published = await tx.createPublishedVersion({
      policyId: change.policyId,
      sourceChangeId: changeId,
      candidateDigest: digest,
      contentRef: candidate.contentRef
    });
    await tx.appendOutboxEvent({
      eventId: newEventId(),
      eventType: "policy.published",
      changeId,
      actorId: ctx.subject.id,
      policyId: change.policyId,
      version: published.version,
      digest,
      requestId: ctx.requestId
    });
    return published;
  });

  // Deployment and ACTIVATED confirmation are separate steps, audited separately.
  return { changeId, version: result.version, status: "PUBLISHED" };
}
~~~

This pseudocode focuses on principles; real implementations must handle concurrency, re-check approver status and active permissions at commit time, include mandatory event fields, ensure approval-failure logs are not missed, and integrate tightly with outbox/deployment services. If outbox insertion fails in the transaction, a change requiring mandatory auditing must not commit.

**Never emit `ACTIVATED` as soon as the function returns `PUBLISHED`.** Emit activation events only after the enforcement point verifies the actual version/digest. When deployment runs outside the transaction, define clear states, timeouts, retries, and per-target outcome tracking.

## 20. Testing Policy Change Auditing

Create fixtures with two tenants Acme/Beta, a policy reader, an editor, two independent approvers, a deployer, a CI service account, a break-glass account, and policies governing content/action limits. Include versions v11, v12, and runtime targets.

| Scenario | Expected outcome |
| --- | --- |
| User lacking `policy.edit` creates a change | Denied; audit safely logs attempt; policy unchanged |
| Acme tenant admin edits Beta or global policy | Denied by scope, no cross-tenant modification |
| Editor attempts self-approval | Denied if SoD required; no valid approval created |
| Approver approves candidate A, then A is altered to B | Approval invalidated; publishing B blocked |
| Two concurrent publish requests with same expected version | Only one transitions state properly; the other hits conflict |
| PDP/PIP fails during publish authorization check | Publish blocked; distinguish ERROR from DENY |
| Publishing without required approval or step-up | Active policy unchanged |
| Valid bundle published but only 2/3 PDPs updated | Audit reflects PARTIAL; do not mark system-wide ACTIVE |
| Runtime request uses v11 during v12 rollout | Decision log accurately records v11 and matching evaluator |
| Rolling back v12 | Produces new version and event; v12 history preserved |
| CI deploys user-proposed change | Audit records service actor and on-behalf-of/proposer trail |
| Attempt to edit/delete audit post-deploy | Prevented or detected via integrity/access controls |
| Policy diff contains token/secret | Public events/logs exclude secret; snapshot protected |
| Audit delivery retries | Event ID prevents duplicate audit outcomes |
| Acme user searches Beta policy audits | Query authorized per tenant; no secret rules/tenants leaked |
| Disabling default deny or adding wildcard privilege | Alerts/impact checks trigger per defined rules |
| Mandatory audit connection fails in transaction | Policy change does not commit without durable evidence |

Beyond unit tests for authorization rules and schema validators, run integration tests covering propose – approve – publish – activate – rollback across tenants/roles, concurrency, retries, and partial failures. Property-based tests can also generate rule mutations to verify key invariants.

Assertion examples:

~~~text
for every activated_policy_version:
    assert exists(trusted_policy_change_record)
    assert exists(approved_candidate_or_authorized_emergency_override)
    assert activated_digest == approved_digest
    assert activation_event.target_and_time_are_recorded

for every authorization_decision:
    assert policy_version_is_traceable(decision.policy_version)

for every rejected_policy_change:
    assert no_unauthorized_mutation_to_active_policy
~~~

**Test the audit read path too.** A system that logs everything yet lets ordinary users read full policy diffs or delete history still fails security requirements.

## 21. Hands-on Exercise: Auditing Export Permission Changes

Suppose tenant Acme has policy `document.export`: only role `FINANCE_MANAGER` can export up to 100 records. User `Lan` proposes letting role `FINANCE_ANALYST` export up to 1000 records for 30 days. Security must approve; CI deploys to two PDPs; afterward a rollback may occur.

Design the following:

1. Authorization policies for `policy.edit`, `policy.approve`, `policy.publish`, and `audit.policy.read` by role, tenant, and context.
2. Schemas for `policy.change_requested`, `policy.change_approved`, `policy.published`, `policy.activated`, and `policy.rolled_back`.
3. Immutable candidate storage and digest computation, ensuring approval binds to the exact candidate and expires when rules change.
4. Impact checks detecting the addition of `FINANCE_ANALYST`, limit increase, and 30-day window.
5. An event outbox ensuring durable policy changes always carry audit evidence.
6. Simulation of two PDPs updating asynchronously; decision logs must record the active policy version used.
7. Tests blocking Lan from self-approving, Beta users from editing Acme's policy, post-approval bundle edits, and audit event deletion.
8. Performing a rollback using a new version and reconstructing historical decisions evaluated under the old version.

Self-check questions before implementation:

- Does the audit link the **proposer, approver, deployer, and actual requester/source**?
- Are version and digest bound to the **exact policy, tenant, environment, and scope**?
- Does it distinguish approval time, publication time, and when the PDP actually activates?
- Are all policy modification paths (UI, API, CLI, CI, migration, emergency) controlled and recorded?
- Can you prove the approval applied to the exact content deployed?
- Does the audit have appropriate durability, read permissions, tamper detection, and retention?
- On rollback, are the incident-causing version history and runtime decisions preserved?
- Are privilege-widening, cross-tenant, or SoD-breaking changes tested and alerted?

**Takeaway:** Auditing policy changes answers **why an authorization decision changed over time**. A trustworthy audit trail must bind subject, action, policy, tenant scope, content/version, approval, effective timestamp, and execution outcome; be durably stored, read-protected, and resistant to erasure by those authorized to modify policies.
