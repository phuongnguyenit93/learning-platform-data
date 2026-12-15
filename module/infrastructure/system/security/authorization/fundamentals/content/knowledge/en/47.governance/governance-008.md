# Documentation obligation: Documentation obligations in authorization governance

## 1. Why does authorization require documentation and evidence?

A system may enforce RBAC, ABAC, ACLs, and tenant isolation accurately today yet remain hard to govern if no one can answer: **Who is allowed to do what? Why? Which rules are active? Who approved the change? Can the decision be proven and reproduced?**

For example, user An receives `report.export` on sensitive data in tenant Acme. Three months later, a data leak occurs. Without justification, approver identity, resource scope, duration, test results, and revocation events for that permission change, investigators struggle to determine whether the permission was validly granted or misconfigured.

**Documentation obligation** in authorization governance is the **requirement to create, maintain, approve, and retain necessary documentation or evidence for an authorization policy, granted permission, decision, or change**. The goal is accountability, auditability, incident response, and detecting out-of-process changes.

~~~text
To publish a policy opening sensitive data export:
  - know the policy owner and data owner
  - know subject, action, resource, context, and tenant scope
  - have business justification and change ID
  - have impact/risk analysis and negative authorization tests
  - have authorized, independent approval when required
  - bind approval to the candidate digest
  - have rollout and rollback plans
Missing mandatory evidence => blocked from publish
~~~

Documentation **does not replace** runtime authorization. A policy document stating "only HR may view salaries" does not stop an API from returning salary data to unauthorized callers. Conversely, code currently blocking correctly does not replace knowing the rationale and evidence behind a change.

This lesson belongs to the **Governance** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. It connects authentication and **subject – action – resource – context** authorization decisions with RBAC, ABAC, object-level ACLs, tenant isolation, PEP/PDP/PIP, auditing, and access vulnerability testing.

Learning objectives:

1. Distinguish governance documentation obligations from execution obligations returned by a policy engine.
2. Identify minimal records required for policies, roles, grants, ACLs, exceptions, and sensitive changes.
3. Bind owners, scope, versions, approvals, evidence, and decision audits to each policy.
4. Design gates blocking publish/granting when mandatory documentation is missing.
5. Manage history, integrity, retention, and access control over evidence.
6. Write negative tests proving missing documentation or approvals produce no side effects.
7. Detect drift between documentation, code, and actually enforced policies.

## 2. Two distinct meanings of "obligation"

In authorization systems, **obligation** can refer to two different things:

| Meaning | Content | Example |
| --- | --- | --- |
| **Documentation obligation** (governance layer) | Mandatory records/justification in the policy lifecycle | Block publishing `role.admin` changes without approval |
| **Decision obligation** (enforcement layer) | Action PEP/workflow must execute alongside a PDP decision | ALLOW yet mandate audit logging or sensitive-field redaction |

The two layers can connect, yet **are not identical**. Not every policy engine supports an output field named `obligations`; many systems verify evidence in separate workflow or service logic.

An *illustrative* PDP output:

~~~json
{
  "decision": "ALLOW",
  "policyVersion": "v12",
  "obligations": [
    {"type": "RECORD_APPROVAL_EVIDENCE", "required": true},
    {"type": "AUDIT_ACTION", "required": true}
  ]
}
~~~

When an obligation is mandatory, the PEP must not ignore it during enforcement. To guarantee durable audit events, write to a transactional outbox in the same transaction as the permission change; a publisher delivers to the audit sink post-commit with retries and monitoring. **Having a durable outbox does not mean the audit sink received the event immediately**.

If an obligation requires redacting fields in a response, redact **before returning data**—never emit an async event and treat it as complete.

## 3. Sources defining documentation obligations

There is no single fixed checklist mandatory for every organization. Obligations may derive from:

- Internal governance and change-control regulations.
- Data classification policies and data owner decisions.
- Contracts, customer commitments, or audit scopes.
- Laws/industry standards applicable to specific products and regions.
- Risk assessments for admin roles, exports, ACL edits, and emergency access.
- Technical contracts of the policy administration system itself.

Therefore, maintain an approved **documentation requirement matrix** rather than claiming every field or retention period is mandated by one universal standard.

| Change | Typical records needed | Illustrative approval mechanism |
| --- | --- | --- |
| Description edit with unchanged semantics | Revision, author, rationale | Document owner |
| Add internal read permission | Policy scope, impact, positive/negative tests | Policy owner |
| Open sensitive export permission | Risk assessment, data owner, tests, rollback | Data owner + security reviewer |
| Assign tenant admin | Subject, tenant, role, justification, duration | Tenant authority |
| Open platform-wide permission | Scope, separation of duties, security tests | Platform-level authority |
| Break-glass | Incident, scope, expiry, monitoring, review | Approved emergency process |
| Revoke permission | Actor, target, timestamp, outcome, audit | Per authority and policy |

These are design examples, not substitutes for actual organizational regulations.

## 4. Map of linked records

An authorization system may require the following record types:

| Type | Purpose | Reference key |
| --- | --- | --- |
| Policy specification | Rules, targets, effects, conditions, and scope | `policy_id`, `policy_version` |
| Permission catalog | Permitted actions and resource types | `permission_id` |
| Role catalog | Roles and permission mappings | `role_id`, `role_revision` |
| Data classification | Sensitivity level and data owner | `resource_type`, `classification` |
| Grant/assignment record | Who holds which role/ACL, in which scope | `grant_id` |
| Change request | Rationale, base version, diff, impact | `change_id` |
| Approval evidence | Approvers, authority, digest | `approval_id` |
| Test evidence | Test suites and tested build/policy | `test_run_id`, `digest` |
| Deployment evidence | Active version/digest on targets | `bundle_id`, `target_id` |
| Decision audit | Decisions and real outcomes | `decision_id`, `request_id` |
| Exception/break-glass | Exception authority and expiry | `exception_id` |
| Review/incident | Post-review and remediation | `review_id`, `incident_id` |

Records may reside in Git, IAM, change management, CI, policy registries, or audit stores. What matters is **durable references, clear versioning, and access control**. Ticket URLs can change; for critical evidence, preserve snapshots/digests or storage meeting integrity requirements.

## 5. Describing policies via subject – action – resource – context

A sound policy specification must answer:

- **Subject:** which user or workload identity; role/group, account status, membership.
- **Action:** concrete meaningful permission name, e.g., `document.read`, `document.export`, `role.assign`.
- **Resource:** object type, tenant, owner, ACL, classification, and parent–child relationships.
- **Context:** assurance, access hours, session, device, risk, purpose, and grant duration.
- **Effect and rule combination:** ALLOW, DENY, default deny, deny-overrides, or other mechanism.
- **Facts:** which PIP provides them, freshness, and behavior on missing/error.
- **Enforcement:** API, service, repository, worker, export, download, and commit timing.
- **Obligations:** auditing, masking, approvals, transaction confirmation, or step-up.
- **Governance:** owner, approvers, version, tests, rollback, review date.

If a spec merely says "Admin has all permissions" without stating **tenant admin or platform admin**, documentation is insufficient to review permission boundaries.

Never use a user-facing summary sentence in place of a technical contract. Reviewers must know **exactly which subject, action, resource, and context** each rule governs.

## 6. Sample governance YAML record

This is an **illustrative documentation DSL**, not a formal policy engine schema:

~~~yaml
documentation_schema: 1
policy:
  id: document-export
  version: 12
  scope:
    type: tenant
    tenant_id: tenant-acme
  owner_team: data-platform
  data_owner_role: tenant-data-owner
  default_decision: DENY
  combining: deny-overrides

authorization:
  subject:
    types: [user]
    membership_state: ACTIVE
    permission: document.export
  action: document.export
  resource:
    type: document
    same_verified_tenant_required: true
    object_grant_required: true
  conditions:
    - classification_allows_export
    - current_acl_allows_export
    - session_assurance_sufficient
  missing_data_behavior: FAIL_CLOSED

enforcement:
  points:
    - export-api
    - export-worker
    - download-api
  recheck_before_commit: true
  dependency_revisions:
    - policy
    - membership
    - object_acl

change_control:
  change_id: CHG-731
  rationale_ref: DOC-44
  approved_bundle_digest: sha256:illustrative-value
  approval_refs: [APR-18]
  test_run_ref: CI-926
  required_tests:
    - cross_tenant_negative
    - revoked_acl_negative
    - export_item_authorization

review:
  effective_from: "2026-11-28T08:00:00Z"
  next_review_at: "2027-02-28T00:00:00Z"
  exceptions: []
~~~

Identifiers, digests, and timestamps are examples only. This YAML is **not proof of accurate runtime enforcement**: link it to real policy bundles, real test reports, and PEP/PDP activation states.

Documentation describes *intent* and evidence; the policy engine decides; the PEP enforces. Never assume the three stay in sync simply by sharing a `policy_id` name.

## 7. RBAC documentation: Permissions and roles need concrete meanings

A role catalog should capture:

| Attribute | Example | Why it is needed |
| --- | --- | --- |
| Role ID | `TENANT_REPORT_EDITOR` | Avoid confusion with global admin |
| Scope | Tenant | Prevent cross-tenant permissions |
| Permissions | `report.read`, `report.update_draft` | Specify every action clearly |
| Eligibility | ACTIVE user with membership | Block granting to invalid subjects |
| Restrictions | No role self-grant, no sensitive export | Bound the role |
| Grant authority | Tenant admin with proper `role.assign` | Verify the grantor |
| Owner/version | Data owner, role revision | Trace mapping changes |
| Review trigger | When rights expand or role goes unused | Support recertification |

Role `ADMIN` in tenant Acme does not equal `ADMIN` in Beta or system-wide admin. Document namespaces/scopes, delegation permissions, revocation conditions, and inheritance.

Changing a role-to-permission mapping can affect **every subject holding that role**, even without creating new grants. Change documentation must detail blast radius and corresponding negative tests.

## 8. ABAC documentation: Facts and semantics

ABAC must document attributes by type, trusted source, and freshness:

~~~text
allowRead =
    activeMember(subject, resource.tenant_id)
    AND subject.clearance_rank >= resource.classification_rank
    AND context.session_assurance >= resource.required_assurance
~~~

| Attribute | Type | Source of truth | Missing or error |
| --- | --- | --- | --- |
| `subject.clearance_rank` | Integer/rank | IAM/profile service | ERROR; never auto-grant |
| `resource.classification_rank` | Integer/rank | Resource DB | ERROR; never default public |
| `resource.tenant_id` | Tenant ID | Resource repository | ERROR/404 per contract |
| `subject.membership_state` | Enum | Tenant membership service | DENY/ERROR per cause |
| `context.session_assurance` | Enum/rank | AuthN/session service | Unmet or ERROR |
| `context.now` | UTC timestamp | Server clock | Never trust client time |

A condition like "only trusted devices may export" must state **who attests the device**, freshness bounds, and handling when that service is unavailable. To avoid type bugs, never compare `"HIGH"` vs. `"MEDIUM"` alphabetically; use defined numeric ranks.

Attributes from request bodies such as `isOwner=true` or `tenantId=beta` are client-supplied intent, never trusted facts for policy evaluation.

## 9. Object-level ACL and tenant isolation documentation

For example, An belongs to tenant Acme, holds `REPORT_VIEWER`, and is shared on `report-41` yet barred from Bob's `report-42`. A doc stating only "`REPORT_VIEWER` reads reports" overlooks ACLs.

Documentation should specify:

1. Does the owner receive automatic rights, and what conditions bound them?
2. Which actions can ACLs grant; do they distinguish read, update, delete, and export?
3. What scope, approvers, expiration, and revocation revisions govern grants?
4. Is tenant membership always a mandatory guard?
5. How does permission inheritance work from projects/folders?
6. When a resource changes owner/classification/tenant, how are permissions re-evaluated?
7. Do search, list, attachment, export APIs and background workers apply the exact same rules?

Example of writing a flawed condition:

~~~text
allow = isOwner OR (hasRole("VIEWER") AND sameTenant)
~~~

If the resource belongs to another tenant while `isOwner` evaluates true, the `OR` branch can bypass the tenant check. A clearer formulation:

~~~text
allow =
    activeMembership(subject, resource.tenant_id)
    AND sameVerifiedTenant(subject, resource)
    AND (
      isOwner(subject, resource)
      OR hasReadObjectGrant(subject, resource)
      OR roleAllowsRead(subject)
    )
~~~

This is an illustrative policy where owner/ACL independently grant read access. If role permission is mandatory for everyone, pull it outside the `OR`. Documentation obligations must clarify **combining intent**, not merely list attribute names.

## 10. Documenting PEP, PDP, PIP, and execution paths

A properly documented rule still leaves a vulnerability if an endpoint skips calling it. Therefore, enforcement documentation must pinpoint:

- **PEP:** where decisions execute, e.g., API handler, service, worker, repository.
- **PDP:** evaluator or policy service, which version, and ERROR semantics.
- **PIP:** where membership, roles, ACLs, classification, and resource state come from.
- **Propagation:** how downstream services receive delegated identity and tenant context.
- **Cache:** keys, TTL, version/revision, invalidation, and consistency bounds.
- **Audit:** where decisions and business outcomes are logged, and who may read them.
- **Fallback:** when PDP/PIP fail, do requests fail closed?

~~~mermaid
flowchart TD
  A[API or worker] --> B[Authentication]
  B --> C[Resolve subject tenant resource]
  C --> D[PIP membership role ACL attributes]
  D --> E[PDP evaluate policy version]
  E --> F{Decision}
  F -- ALLOW --> G[PEP enforce and commit]
  F -- DENY --> H[PEP block]
  F -- ERROR --> I[Fail closed]
  G --> J[Audit outcome]
  H --> J
  I --> J
~~~

Crucially, **enumerate every entry point**: REST, GraphQL, gRPC, exports, search, downloads, message consumers, admin CLIs, and background tasks. Stating "authorization is checked" without naming specific endpoints/PEPs is usually insufficient evidence.

## 11. Documentation gates for permission changes

Actions that may require justification and evidence prior to execution:

- Granting admin roles or roles capable of self-granting further privileges.
- Publishing policies that broaden `ALLOW` or alter rule-combining semantics.
- Sharing sensitive objects outside a group or tenant.
- Exporting sensitive data outside standard workflows.
- Changing file classification, owner, or accessibility.
- Creating exceptions or cross-tenant support access.

An illustrative predicate:

~~~text
canPublish(subject, candidate, context) =
    authenticated(subject)
    AND hasPermission(subject, "policy.publish")
    AND scopeCovers(subject, candidate.scope)
    AND candidate.validation_passed
    AND candidate.required_negative_tests_passed
    AND approvedDigest(candidate) == digest(candidate.bundle)
    AND independentApprovalValid(candidate)
    AND requiredEvidenceComplete(candidate.change_id)
~~~

`requiredEvidenceComplete` must inspect **verified** records. Never trust a `documented=true` flag or client-supplied approval URL.

A workflow might look like:

~~~text
PROPOSED -> VALIDATED -> DOCUMENTED -> APPROVED -> PUBLISHED
~~~

If mandatory docs are missing, hold in `PENDING_DOCUMENTATION`/`VALIDATION_FAILED` per contract. Never publish first and merely remind the author to update docs later when policy makes documentation a prerequisite.

## 12. Runtime obligations and execution order

Some engines attach obligations to decisions:

~~~text
decision: ALLOW
obligations:
  - redact_fields
  - record_audit
  - attach_approval_reference
~~~

Distinguish four categories:

| Category | Timing | Behavior if unachievable |
| --- | --- | --- |
| Precondition | Before authorize/commit | Block action |
| Synchronous mandatory obligation | Before returning response or committing | Halt, return error, or roll back |
| Durable post-commit obligation | Write outbox in transaction, process later | Commit only if durable obligation writes |
| Advice/optional telemetry | Best-effort | Not treated as a security obligation |

For instance, mandatory field redaction must finish **before returning the object**. An audit event may be guaranteed via a transactional outbox; however, if the contract requires the audit sink to receive it prior to processing, an async outbox does not satisfy that requirement.

If the PDP returns `ALLOW` with a mandatory obligation the PEP does not understand, the PEP must not treat it as an unconditional `ALLOW`. Contract documentation must state who enforces obligations and how that is verified.

## 13. Change requests: Pre- and post-publish documentation

**Pre-change** should include:

- Policy ID, base version, scope, owner.
- Business driver, ticket, and actor.
- Semantic diff of rules, permissions, grants, ACLs.
- Affected subject/action/resource sets, especially `DENY → ALLOW` transitions.
- Risk assessment: cross-tenant, privilege escalation, IDOR, field leaks, TOCTOU.
- Positive/negative test suite and test result source.
- Reviews/approvals, digest, rollout/rollback plan.

**Post-change** needs:

- Actually published bundle ID/digest/version.
- Targets/regions/PEPs/PDPs activated and timestamps.
- Canary, smoke-test, and post-deploy verification results.
- Incidents, drift, exceptions, and remediation.
- Receiving operational owner and next review date.

**Approved does not mean published; published does not mean active.** Never mark records "completed" while mandatory PDPs still run an old version if synchronous rollout is required.

## 14. Approvals must bind to the exact candidate digest

A common flaw:

~~~text
09:00 Reviewer approves candidate A.
09:05 Author edits candidate to B, adding role.assign.
09:06 Pipeline publishes B using the approval meant for A.
~~~

If approval binds only to a policy ID or filename, reviewers did not actually approve the deployed content. Bind **approval + candidate digest + base version + scope + change ID**.

~~~mermaid
flowchart TD
  A[Candidate and evidence] --> B[Validate and test]
  B --> C[Compute immutable digest]
  C --> D[Independent review]
  D --> E{Approval digest matches candidate}
  E -- No --> F[Reject and request new approval]
  E -- Yes --> G[Publish immutable bundle]
  G --> H[Rollout and target acknowledgement]
  H --> I[Audit and verify activation]
~~~

Any edit changing the candidate digest must prevent reusing prior approvals unless an explicit re-approval workflow occurs. Test reports must also bind to the exact source/policy version.

Hashes bind content integrity, yet do not independently verify approvers, scopes, or approval-store integrity.

## 15. Separation of duties and reviewer authority

Approval records must be **authorized and verified**, not merely a name typed in a ticket.

Core principles:

- Proposers do not self-approve sensitive changes when workflows require maker-checker.
- Tenant Acme admin lacks authority to approve Beta or global policies.
- Data owners should hold authority over the data category affected by the change.
- Approvals are in `ACTIVE` status, neither revoked nor expired at check time.
- Reviewers inspect accurate diffs, impacts, tests, and digests.
- Pipeline service accounts cannot arbitrarily publish any policy.
- Approval permissions themselves require scoped auditing and reviews.

Example:

~~~text
canApproveChange(actor, change) =
    actor.account_active
    AND hasPermission(actor, "policy.approve")
    AND approvalScopeCovers(actor, change.scope)
    AND actor.id != change.proposer_id
    AND change.candidate_digest == change.reviewed_digest
~~~

This is an **authorization decision** over the governance workflow itself. If evidence is missing or the reviewer lacks scope, never "skip it for speed."

## 16. Grant records and role assignments

Privilege-grant records must bind exact **subject, tenant, role/action, resource scope, duration, and actor**.

~~~json
{
  "grant_id": "grant-411",
  "subject_ref": "user-pseudo-an",
  "grantor_ref": "admin-pseudo-binh",
  "tenant_ref": "tenant-acme",
  "role_id": "TENANT_REPORT_EDITOR",
  "resource_scope": "reports/project-7",
  "effective_from": "2026-11-28T09:00:00Z",
  "expires_at": "2026-12-05T09:00:00Z",
  "justification_ref": "ticket-730",
  "approval_ref": "approval-119",
  "change_id": "change-81",
  "status": "ACTIVE"
}
~~~

These IDs are illustrative placeholders. Never use ticket status as the sole source determining whether a grant remains active; runtime must query the source of truth, checking membership, expiry, revocation, and role/ACL revisions.

When revoking a grant, record actor, rationale, commit time, scope, and PEP/cache propagation results per consistency contract. Never delete all history when audits must prove a privilege once existed.

## 17. Emergency exceptions and break-glass

Emergencies sometimes require bypassing routine approval steps, yet never abandoning governance.

A break-glass record needs:

1. Incident ID and emergency access justification.
2. Requester and risk-accepting authority.
3. Granted action/resource/tenant scope.
4. Time bounds, auto-expiration, and revocation mechanism.
5. Step-up/high assurance if policy mandates.
6. Elevated auditing across the entire usage period.
7. Independent post-action review, revocation evidence, incident closure.
8. Preventive measures for next time.

~~~text
Exception EX-42
  Subject: on-call-responder
  Action: audit-metadata.read
  Scope: tenant-acme, incident-731
  Validity: 30 minutes
  Approval: emergency process
  Extra: high-assurance session and elevated audit
  Review: after incident closure
~~~

This is an illustrative design. If workflows allow post-review instead of pre-approval, specify allowed action classes, limits, and post-review deadlines. Never issue a permanent wildcard admin instead of a scoped exception.

## 18. Versioning of documentation, policies, roles, and entitlement facts

A single runtime decision can depend on multiple versions:

~~~text
effective authorization:
  platform-policy v8
  tenant-policy Acme v12
  role-definition revision 18
  membership revision 8
  resource-ACL revision 21
  session revision 4
~~~

Documentation obligations must allow tracing the **exact documentation version explaining that snapshot**. Storing only "current policy" loses the ability to reproduce past decisions once v13 replaces v12.

Rollout example:

~~~text
Approved: policy v12, digest D12
Published: v12, digest D12

Runtime:
  API-A PDP active v12
  API-B PDP active v11

Rollout: PARTIAL, not VERIFIED
~~~

Never let a `deployed=true` flag hide per-target states. Store actual versions/digests and activation timestamps. Across multiple namespaces/regions, enforce proper scope and check returning legacy nodes.

## 19. Documentation as code and CI gates

Keeping policies and governance docs together in Git aids review, yet requires real verification:

~~~text
Pull request:
  -> Validate documentation schema and required fields
  -> Verify permission/action catalog
  -> Lint tenant scope and wildcard permissions
  -> Run positive/negative decision tests
  -> Generate impact report
  -> Compute candidate digest
  -> Verify reviewer authority and approval
  -> Publish immutable bundle
  -> Observe activation and audit
~~~

Useful automated checks:

- Policy missing mandatory owner or tenant scope.
- Permission used in a role lacking a catalog entry.
- `ALLOW` rule on tenant resources lacking a tenant guard.
- Privilege-expanding change missing negative tests.
- Approval or test artifact mismatching the candidate digest.
- Evidence link broken or reviewer lacking access rights.
- Expired exception whose runtime grant stays `ACTIVE`.
- Policy v12 active while documentation describes v11.
- A worker or export endpoint lacking a PEP documented in the spec.

If runtime allows editing policies directly in a dashboard outside GitOps, documentation-as-code **does not prevent drift by itself**; restrict out-of-band edit paths or enforce reconciliation monitoring.

## 20. Audit events vs. change documentation

**Change documentation** answers "why and who approved." **Runtime audit** answers "what actually happened and what was the outcome."

Example role-grant audit event:

~~~json
{
  "event_type": "authorization.role_granted",
  "request_id": "req-901",
  "actor_ref": "admin-pseudo-1",
  "subject_ref": "user-pseudo-17",
  "tenant_ref": "tenant-acme",
  "role_id": "TENANT_REPORT_EDITOR",
  "resource_scope": "reports/project-7",
  "policy_version": "v12",
  "grant_id": "grant-411",
  "change_id": "change-81",
  "approval_ref": "approval-119",
  "outcome": "COMMITTED"
}
~~~

A ticket marked Done does not prove the transaction committed. Similarly, PDP returning `ALLOW` does not prove the business action succeeded. Separate `authorization.decision` and `business.operation_outcome`, linked by request/trace IDs.

For `DENY`/`ERROR`, record safe internal reason codes and never disguise them as `ALLOW` or `COMMITTED`. When policy requires hiding resource existence, client responses may return generic 404s while access-controlled internal audits record the true cause.

## 21. Protecting evidence and privacy

Authorization records can reveal identities, sensitive roles, tenant scopes, ACLs, incidents, and data paths. Enforce:

- Read/edit permissions per owner, auditor, reviewer, and tenant scope.
- Separate approval-editing and evidence-deletion privileges from proposers where required.
- Pseudonymization or redaction before broad sharing.
- Never log/store raw access tokens, refresh tokens, passwords, OTPs, private keys, or live signed URLs.
- Edit history tracking and integrity controls.
- Retention/deletion per evidence type and applicable requirements.
- Auditing reads of sensitive records as well.
- Protecting backups, exports, and search indexes of docs.

**Never fix the same retention period for every record.** Retention depends on internal policies, contracts, applicable laws, purpose, and data class.

Hashes/digests verify whether content changed if the digest store is trusted; they do not inherently prove approvals were valid or prevent deletion. High-value evidence may require append-only/WORM storage and dedicated access controls.

## 22. Controlling stale documentation and policy drift

Signs of drift:

- Catalog lists `document.read` while the API actually allows export.
- Role permission mappings changed without updating role docs.
- Approvals describe v11 while runtime executes v12.
- Exception expired on the ticket yet the grant remains unrevoked.
- A worker or internal API skips field filtering.
- Docs state fail closed while PDP timeouts fail open.
- Tenant isolation documentation contradicts repository queries.

Detection methods:

1. Collect active versions/digests from PEPs/PDPs.
2. Compare against source bundles and approved records.
3. Reconcile runtime roles/permissions/ACLs against catalog/grant records.
4. Run negative tests across APIs, workers, search, and exports.
5. Reconcile `ACTIVE` exceptions against expirations/approvals.
6. Open findings with owners, priorities, deadlines, and fixes.
7. Record reconciliation evidence and verify closure.

Never treat a reminder to "update the docs" as sufficient when drift opens unauthorized permissions. Severe mismatches must block publishes, revoke access, or restrict actions per risk contract.

## 23. Strictness levels and error behavior

Do not turn minor typos into outages, nor turn missing approvals into optional warnings.

| Level | Example | Behavior |
| --- | --- | --- |
| Blocking documentation precondition | Missing approval/digest/scope for sensitive policy | Block publish |
| Blocking runtime obligation | Failed redaction or step-up | Block response/commit |
| Durable post-commit | Write audit outbox in same transaction | Abort commit if mandatory outbox fails |
| Review required | Runbook lacks post-review section | Backlog within SLA; do not fake reviewed |
| Advisory | Add examples/diagrams | Does not alter permission decisions |
| Emergency exception | Process permits post-review | Strictly approved action/scope/duration |

If the documentation service fails, **policy publishes** requiring mandatory evidence must fail closed. Yet an API reading public documents need not fail simply because a ticketing service is down: separate governance-workflow dependencies from runtime request paths.

## 24. TypeScript pseudocode: Publish with a documentation gate

This example is illustrative pseudocode independent of any library:

~~~typescript
type PublishResult =
  | { kind: "PUBLISHED"; version: number }
  | { kind: "DENIED" }
  | { kind: "MISSING_EVIDENCE"; fields: string[] }
  | { kind: "CONFLICT" }
  | { kind: "UNAVAILABLE" };

async function publishPolicy(
  actor: VerifiedPrincipal,
  changeId: string
): Promise<PublishResult> {
  const change = await changeRepo.load(changeId);
  if (!change) return { kind: "DENIED" };

  const decision = await adminPdp.authorize({
    subject: actor,
    action: "policy.publish",
    resource: { id: change.policyId, scope: change.scope }
  });
  if (decision.kind === "ERROR") return { kind: "UNAVAILABLE" };
  if (decision.kind !== "ALLOW") return { kind: "DENIED" };

  const evidence = await evidenceService.readVerified(changeId);
  if (evidence.kind !== "OK") return { kind: "UNAVAILABLE" };

  const missing = validateRequiredEvidence(change, evidence);
  if (missing.length > 0) {
    return { kind: "MISSING_EVIDENCE", fields: missing };
  }

  const candidateDigest = sha256(change.bundle);
  if (candidateDigest !== evidence.approvedDigest) {
    return { kind: "CONFLICT" };
  }

  return database.transaction(async tx => {
    const active = await tx.policyVersions.lock(change.policyId);
    if (active.version !== change.baseVersion) {
      return { kind: "CONFLICT" };
    }

    const approval = await tx.approvals.readForUpdate(changeId);
    if (
      !approval.active ||
      approval.digest !== candidateDigest ||
      !approval.scopeCovers(change.scope) ||
      !approval.independentOf(change.proposerId)
    ) {
      return { kind: "CONFLICT" };
    }

    const version = active.version + 1;
    await tx.policyBundles.insertImmutable({
      policyId: change.policyId,
      version,
      digest: candidateDigest,
      bundle: change.bundle
    });
    await tx.outbox.append({
      type: "policy.published",
      changeId,
      policyId: change.policyId,
      version,
      digest: candidateDigest
    });
    return { kind: "PUBLISHED", version };
  });
}
~~~

**Important caveats:**

- Evidence living in another service may mutate between read and commit; use immutable snapshots, version/digest bindings, coordination, or appropriate consistency mechanisms.
- Approvals must be checked by an authoritative workflow; never trust user-supplied flags.
- Real transactions must prevent partial commits on conflicts.
- `PUBLISHED` does not mean every PEP/PDP has `ACTIVATED`. Rollouts need acknowledgements.
- Outboxes guarantee durability when written in-transaction, while publishers need retries/idempotency/monitoring.
- Every administrative action still needs tenant guards and separation of duties.
- Never run this pseudocode directly without concrete API, transaction, and error semantics.

## 25. Testing matrix for documentation obligations

For testing, set up two tenants Acme/Beta; actors proposer, reviewer, data owner, auditor; policy v11/v12; valid/expired/revoked approvals; differing bundle digests; and a PIP/PDP capable of timing out.

| Scenario | Expectation |
| --- | --- |
| Candidate has valid scope, tests, evidence, and approval | Proceeds along workflow |
| Missing mandatory owner or action/resource scope | Validation fails |
| Policy opens permissions without negative tests | Gate blocks |
| Ticket link exists without trusted evidence | Not accepted |
| Approval for policy A reused on policy B | Reject |
| Approved digest differs from candidate | Reject |
| Base version changed after review | Conflict / re-review |
| Proposer self-approves when maker-checker required | Reject |
| Approver has right role but lacks tenant scope | Reject |
| Approval expired/revoked | Reject |
| Role grant lacks mandatory justification or expiry | Grant not issued |
| Acme admin grants permissions in Beta | DENY, no side effects |
| Expired exception still marked ACTIVE | Detected and revoked per contract |
| Break-glass lacks incident reference | Blocked or routed to proper emergency flow |
| Policy published but PDP not yet activated | Not reported `VERIFIED` |
| Mandatory outbox write fails | Do not report commit success |
| Audit sink offline while outbox committed | Retry/alert; do not claim sink received it |
| Evidence service times out | Do not fail open on publish |
| Runtime GET does not depend on docs service | Not blocked unnecessarily |
| Evidence altered post-approval | Old approval not reused |
| Test artifact from a different commit | Reject if mismatched to candidate |
| Doc contains raw tokens | Security scan detects |
| Export API lacks PEP listed in docs | Integration test detects |
| DENY returned yet mutation committed | Critical test failure |
| Rollback creates new version | History stays reproducible |

Invariants:

~~~text
assert publish_implies_required_evidence_is_verified
assert published_digest_equals_approved_digest
assert sensitive_change_requires_authorized_independent_approver
assert approval_scope_covers_change_scope
assert denied_change_has_no_unauthorized_side_effect
assert publication_does_not_imply_activation
assert mandatory_obligation_is_enforced_or_action_blocked
assert audit_outbox_is_durable_with_sensitive_change
assert revoked_or_stale_approval_cannot_publish
assert documentation_does_not_replace_runtime_authorization
~~~

Use a controlled clock for expiry tests, real-API integration tests, fault injection on evidence/outbox, concurrency tests when candidates change between approve and publish, and tenant isolation tests.

## 26. Case study: Complete documentation yet stale runtime permissions

An in tenant Acme receives `report.export` for 24 hours per an approved change request. After an admin revokes the grant, An's token remains unexpired and one PDP node holds a cached `ALLOW`.

If you check only **documentation**, the ticket may say "revoked" while runtime still exports. If you check only **runtime**, the system might block properly yet nobody knows who approved the grant, why, or its scope.

Two tracks are required:

~~~text
Governance:
  request -> approval -> grant -> revocation -> audit evidence

Runtime:
  authenticated subject
    -> current tenant membership
    -> role/ACL/grant revision
    -> authorize export on each resource
    -> worker recheck when required
    -> secure download authorization
~~~

Integration test: after revocation commits, new requests must not create unauthorized exports per consistency contract. Simultaneously, audits must show actor, grant revision, scope, and actual outcome. **Good documentation + accurate enforcement** together prove controls work.

## 27. Measuring documentation obligation quality

Useful metrics:

| Metric | What it reflects | Limitation |
| --- | --- | --- |
| % policies with owner/scope | Completeness | Owner on paper may be inactive |
| % changes with tests and digest-bound approval | Workflow compliance | Link existing does not prove version match |
| Expired exceptions still ACTIVE | Lingering-privilege risk | Must query runtime grants |
| Docs–runtime drift count | Inconsistency level | Must inspect active targets |
| Revoke-to-enforcement latency | Revocation effectiveness | Cannot infer from ticket status |
| Evidence retrieval failures | Audit readiness | Must consider read-access permissions |
| Negative test coverage | Testing of invalid paths | Test count alone does not measure quality |

Never put raw user IDs, tokens, resource IDs, or sensitive tenant data into metric labels. Never claim "100% documented" merely because fields are non-empty; check scope, version, approval, and runtime alignment.

## 28. Hands-on exercise and checklist

**Problem:** A two-tenant SaaS (Acme/Beta) has permissions `report.read`, `report.export`, `report.delete`, `role.assign`, `policy.publish`. A change request proposes allowing `Viewer` in Acme to export sensitive reports.

Tasks:

1. Create a policy specification covering subject/action/resource/context, tenant, owner, ACL, default deny, and fail closed.
2. Create a permission/role catalog distinguishing read, export, delete, and grant.
3. Write a documentation requirement matrix for changes opening sensitive export access.
4. Define approvers, data owner, security reviewer, and Acme/Beta authority scopes.
5. Create a change record with base version, candidate digest, risk assessment, and test evidence.
6. Build a gate blocking publishes missing evidence, mismatched digest/scope approvals, or self-approvals.
7. Design immutable bundles + transactional outbox + activation evidence.
8. Test revoking permissions while JWTs remain valid; prevent stale cached `ALLOW` beyond SLA.
9. Create audit events for role grant/revoke, policy changes, and runtime decisions.
10. Design emergency exceptions with expiry, monitoring, and post-action review.

**Pre-operations checklist:**

- Are owner, scope, version, rationale, and subject/action/resource/context clear?
- Are RBAC, ABAC, ACL, tenant, and grant paths clearly distinguished?
- Do ABAC attributes define types, sources, and missing-data behavior?
- Are PEPs across APIs, workers, search, exports, and downloads explicitly listed?
- Does the documentation gate block sensitive changes lacking approvals/tests/evidence?
- Do approvals bind to exact candidate digests, base versions, and scopes?
- Do reviewers hold valid authority and separation of duties?
- Do exceptions have expiry and break-glass post-use reviews?
- Is the distinction between approved/published/activated tracked?
- Do audits capture decisions, operation outcomes, and correlation IDs?
- Are documents access-controlled, integrity-protected, and retained appropriately?
- Have missing-evidence, wrong-tenant, revocation, concurrency, and drift scenarios been tested?
- Are docs reconciled against runtime rather than assuming a "Done" ticket equals revoked access?

**Remember:** **Documentation obligation is a verifiable governance control, not form-filling bureaucracy.** Obligations must bind to **subject – action – resource – context**, tenants, rules, owners, approvals, versions, tests, and audit evidence. For sensitive changes, missing mandatory evidence must block workflows per contract. At runtime, mandatory obligations must be enforced or durably guaranteed; documentation never replaces server-side authorization. A system is secure when **policies are understood, approved for exact content, enforced at exact versions, and backed by verifiable evidence**.
