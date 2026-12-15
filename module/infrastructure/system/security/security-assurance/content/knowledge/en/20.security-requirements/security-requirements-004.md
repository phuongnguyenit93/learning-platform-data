# Authorization Requirements: Specifying and Verifying Authorization Requirements

## 1. Learning objectives

After this lesson, learners will be able to:

1. Explain **authorization requirements** and their place within **security requirements**, distinguishing them from authentication, identity management, and technical implementation decisions.
2. Write requirements clearly specifying **who (subject), may do what (action), to which resource (resource), under what conditions (context)**, and what system state must be guaranteed.
3. Derive requirements from business processes, data classification, threat models, risk assessments, security policies, stakeholder rights, and trust boundaries.
4. Specify **deny by default, least privilege, complete mediation, separation of duties, tenant isolation, resource ownership, delegation, privileged access, and revocation** in testable statements.
5. Compare and select ways to express requirements with **RBAC, ABAC, ReBAC, and policy-based authorization** without conflating permission models with a specific library/framework.
6. Write **acceptance criteria** covering positive, negative, abuse, failure, and concurrency cases; understand why checking HTTP 403 alone is insufficient.
7. Design requirements for APIs, data layers, background jobs, machine identities, exports, integrations, and the admin plane.
8. Establish traceability **risk → objective → requirement → control → test → evidence → finding → remediation → residual risk**.
9. Apply these concepts to a multi-tenant Java/Spring Boot application handling reports, fund transfers, and approvals, including policy YAML, permission matrices, and illustrative test cases.
10. Evaluate requirement quality and distinguish requirements that are **written**, **implemented**, **tested**, and **assured with evidence**.

This lesson belongs to the **Security requirements** chapter of the **SECURITY_SECURITY_ASSURANCE** module. The module's goal is to build an **evidence-based** approach to evaluating whether a system meets security objectives, from risk analysis and requirements to security controls, testing, auditing, finding remediation, and continuous assurance in development and operations. Accordingly, this lesson focuses on **specifying verifiable access conditions**, not just assigning roles or writing annotations in code.

## 2. What is an authorization requirement?

An **authorization requirement** is a verifiable statement specifying **which subjects are permitted or prohibited from performing which actions on which resources**, based on defined conditions, while stating the mandatory behavior when permissions are invalid or cannot be verified.

Rough example:

> Only administrators may manage users.

This leaves open questions:

- "Administrators" of which organization or tenant?
- Does "manage" include view, invite, lock, delete, grant privileges, or export data?
- May an administrator grant themselves higher privileges?
- May they modify accounts in another tenant?
- What state is the target object in?
- Who approves sensitive changes?
- Does denial cause side effects or disclose information?

Testable version:

> **AUTHZ-USER-004:** For the user management API in production, the system **must** permit only subjects holding an active `USER_MANAGE` permission within tenant T to lock accounts belonging to tenant T; client-asserted tenant values must not be accepted as a basis for granting access. If the target account belongs to another tenant or the permission has been revoked, the request must be denied **before any state changes**, create no management jobs/notifications, and emit an audit event with minimized sensitive data.

The sentence above states scope, actor, action, resource, condition, failure behavior, and verifiable elements. Specific implementation mechanisms—Spring Security, API gateway, policy engine, or database row-level security—can be decided during the design phase.

### 2.1. Authentication does not equal authorization

- **Authentication:** verifies who the credential-presenting subject is.
- **Authorization:** decides what the subject may do to a specific resource.
- **Entitlement administration:** creates, grants, modifies, revokes permissions and permission ownership.
- **Enforcement:** prevents unauthorized actions from occurring.
- **Assurance:** gathers evidence that requirements and enforcement mechanisms operate within the defined scope.

A valid JWT, successful MFA, or internal network connection is not enough to infer that a subject has permission to view another tenant's records.

### 2.2. Authorization requirements vs. security controls

Requirements state **what must be true**; controls are the mechanisms aimed at making it true.

| Layer | Example |
| --- | --- |
| **Risk** | Tenant A staff can download tenant B's reports |
| **Security objective** | No data disclosure across tenant boundaries |
| **Requirement** | Only authorized subjects in the report's owning tenant may export |
| **Control** | Policy check in service + tenant-scoped query + object storage policy |
| **Verification** | Positive/negative integration tests; direct URL and async job tests |
| **Evidence** | Test report for exact build, code/config, decision logs, and access trace |
| **Conclusion** | Verified in stated scope; list untested paths |

Do not write a requirement as "must have `@PreAuthorize`" when the actual business goal is **blocking unauthorized actions across every access path**.

## 3. Why does authorization often fail even when a system has login?

Common failure modes:

- **BOLA/IDOR:** requests use IDs of resources outside the caller's access rights.
- **BFLA (broken function-level authorization):** sensitive action endpoints lack permission checks, even if the UI hides the button.
- **Vertical privilege escalation:** regular users act like admins.
- **Horizontal privilege escalation:** users with the same role access another user's records.
- **Cross-tenant access:** one tenant accesses another tenant's data/operations.
- **Missing ownership check:** checks only role while ignoring owner or relationship.
- **Confused deputy:** broadly privileged workers/services are exploited by less privileged callers.
- **Stale permissions:** revoked roles continue working via sessions/jobs/caches.
- **Insecure default:** new users receive broad rights or new routes permit by default.
- **Side-effect before check:** exports, payments, or published messages happen before denial.
- **Object-level bypass:** file download/broker/database paths lack policies equivalent to the API.
- **Separation-of-duties breach:** transaction creators self-approve or alter approved vouchers.

A requirement stating only "must be authenticated" does not address these scenarios. Permissions must be described by **actor, action, resource, state, and context**.

## 4. Input sources for identifying authorization requirements

Requirements should not be reverse-engineered from roles currently hardcoded. Gather them from multiple sources:

| Source | Content to extract | Input evidence |
| --- | --- | --- |
| Business process | Who acts at which step, who approves, prohibited actions | Process maps, approval workflows |
| Data classification | Which data is sensitive, who has need-to-know | Data inventory, classification policy |
| Risk assessment | Abuse scenarios, impact, likelihood | Risk register, risk owners |
| Threat modeling | Actors, trust boundaries, attack paths | DFDs, abuse cases, STRIDE/other methods |
| Security policy | Least privilege, separation of duties, exception rules | Current approved policies |
| Legal/contractual duties | Access/data-scope constraints if applicable | Verified legal/privacy requirements |
| Architecture | APIs, tenant boundaries, workers, providers, stores | Service/data-flow diagrams |
| Current IAM model | Identities, roles, groups, and entitlement lifecycle | IAM inventory, access reviews |
| Incident/finding history | Types of bypasses that previously occurred | Incident RCAs, audit findings |
| Operations | Break-glass, support access, outages | Runbooks, SLOs, incident policies |
| Product UX | How permissions and access errors are represented | Use cases, screens, API contracts |

### 4.1. Asking the right elicitation questions

- What subject groups exist? Users, bots, services, admins, vendors?
- Which organization, tenant, project, or team scope does a subject belong to?
- Which resources exist and who owns them?
- Which actions can **read**, **disclose**, **modify**, **approve**, **delete**, **delegate**, or **administer**?
- When do permissions begin/expire, and how are they revoked?
- Is data sensitive at the field/record level or by purpose?
- Which business states constrain actions?
- Who must not combine two roles or two steps?
- Does the system have async processing, direct file downloads, legacy APIs, or operational support tools?
- When policy/identity providers fail, how does the system respond?

### 4.2. Locking scope and assumptions

For instance, a requirement meant for "bank employees in tenant A" cannot automatically apply to "platform support technicians." Support permissions require their own policy and threat treatment, avoiding turning an exception into a general bypass path.

## 5. Attributes of a good authorization requirement

A requirement should be:

1. **Necessary:** tied to a specific business/security objective.
2. **Unambiguous:** clear actor, action, resource, and conditions.
3. **Atomic where reasonable:** each obligation can be identified and tested.
4. **Consistent:** free of conflicts with other requirements/policies or having rule precedence.
5. **Complete within scope:** specifies permit, deny, and missing-information cases.
6. **Feasible:** implementable and behaviorally measurable.
7. **Testable:** has preconditions, actions, expected decisions, and state effects.
8. **Traceable:** links to risks, designs, code, tests, and evidence.
9. **Owned:** has a requirement owner and an exception decision-maker.
10. **Versioned:** when permissions change, the applicable version is identifiable.

A multi-part sentence like "the system must enforce strict, secure, and user-friendly authorization" is a **security aspiration**, not an acceptance-ready requirement.

### 5.1. Writing with normative language

Distinguish these terms:

- **MUST:** mandatory constraint evaluable as pass/fail.
- **MUST NOT:** prohibited behavior.
- **SHOULD:** recommendation or conditional expectation; if important, define waiver rules.
- **MAY:** permitted option, not mandatory.

Avoid mixing multiple meanings under one ID. If a requirement spans permit decisions, auditing, revocation, and latency, split it into linked sub-requirements.

### 5.2. Minimal requirement template

```text
ID: AUTHZ-<domain>-<number>
Scope: application / environment / data class / entry points
Subject: trusted identity, role, relation, tenant
Action: read / export / approve / update / delete ...
Resource: type, owner, tenant, classification, state
Conditions: policy, purpose, session, time, risk, approvals
Rule: MUST permit only when ...; MUST deny when ...
Failure behavior: deny / safe restricted mode / no side effects
Freshness: when to reevaluate, revocation bound
Evidence: test IDs, required logs/config/provenance
Owner and review trigger: <team / policy revision / change>
```

## 6. Subject–Action–Resource–Context: core of the model

Conceptual formula:

```text
authorization_decision =
    evaluate(
        trusted_subject_attributes,
        requested_action,
        trusted_resource_attributes,
        verified_context,
        current_policy
    )
```

| Part | Example | Verification question |
| --- | --- | --- |
| **Subject** | user ID, workload ID, tenant membership, role | Where does identity come from; is it verified? |
| **Action** | view, export, approve, delete, assign-role | Does permission match the exact action? |
| **Resource** | report R, transfer X, key K, tenant T | What owner/tenant/classification does the resource have? |
| **Context** | approval state, session assurance, device posture, risk | Are conditions trustworthy and still valid? |
| **Policy** | rule ID/version, deny overrides, exceptions | Which rules actually apply? |
| **Decision** | permit, deny, challenge/step-up, indeterminate | What must the PEP do before side effects? |

### 6.1. Do not trust client-asserted attributes

A client can send `tenantId=A`, `isAdmin=true`, or `resourceOwnerId=me`. These are **request parameters**, not trustworthy authorization data.

Requirements should state the source:

> The system **must** obtain the caller's tenant membership and permissions from a trusted identity/policy source; resource tenant/owner must come from server-controlled data; access must never be granted solely based on client-sent owner/role/tenant information.

### 6.2. When attributes are missing or stale

If resource classification is missing or device posture is expired, the result may be `indeterminate`. Requirements must mandate that for sensitive operations, inability to verify mandatory conditions **must not yield a default permit**; handle via challenge, restricted mode, or deny per approved policy.

## 7. Deny by default and complete mediation

### 7.1. Deny by default

Illustrative requirement:

> **AUTHZ-BASE-001:** Every entry point for actions on protected resources **must** deny access when no explicit allow policy exists; absence of a matching policy, valid subject lacking permission, or unverifiable mandatory context **must not** result in a default permit.

This covers new APIs, internal methods, message consumers, download tickets, admin tools, and scheduled jobs in scope.

**Not every HTTP endpoint must require login.** Public endpoints may be explicitly permitted by policy; the key is intentional access typing rather than accidental exposure from missing rules.

### 7.2. Complete mediation

Requirement:

> **AUTHZ-BASE-002:** Every attempt to perform a protected action must pass through corresponding authorization enforcement; no alternate access path may bypass policy.

Cached decisions can be used if the design includes appropriate TTL, context binding, and invalidation; **complete mediation does not necessarily mean calling a network PDP for every single byte of data**.

### 7.3. Tests for default deny

- Call a new API lacking a policy mapping.
- Call a valid action with an undeclared role.
- Go through direct storage/worker paths instead of the gateway.
- Send missing/unknown subject attributes.
- Policy service timeout or stale configuration.
- Use a public route containing authorization-dependent data access.

Expected outcome is denial or policy-compliant restricted behavior, without unauthorized side effects.

## 8. Least privilege, need-to-know, and scope of authority

**Least privilege** requires granting only necessary permissions, for necessary resources, for the necessary duration.

Specifications can span multiple dimensions:

- **Actions:** view differs from export, approve, revoke, delete.
- **Scope:** only responsible tenants/projects/cases/records.
- **Data:** only fields needed for the task; masked vs. full.
- **Time:** expiring or JIT privileges.
- **Context:** allowed only with appropriate session/device/risk.
- **Delegation:** permissions exercised on behalf of others must not exceed delegated scope.
- **Environment:** dev/staging/prod differ; never carry roles from test into prod.
- **Target:** permissions to use keys or service identities differ from reading business data.

### 8.1. Example from a money transfer system

| Role/Subject | View transfer | Create transfer | Approve transfer | Export PII | Change policy |
| --- | --- | --- | --- | --- | --- |
| Customer user | Only within granted scope | Per account permissions | Not an internal approver | No | No |
| Maker | Only assigned tenant and case | Within approved limits | Cannot approve own transaction | Per separate permission | No |
| Approver | Only assigned transfers | Not by default | Conditional, dual control | Not by default | No |
| Reconciliation | Only reconciliation data | No | No | Only with separate permission/purpose | No |
| Platform support | Minimal metadata when needed | No | No | No by default | No |
| Security policy admin | Required policy metadata | No | No | Not by default | With approval, JIT |

This is an **illustrative matrix**; actual permissions must be confirmed by business/data owners. Every "yes" cell further depends on tenant, resource state, purpose, and policy—not role name alone.

### 8.2. Prohibit broad permissions as shortcuts

Example requirement:

> **AUTHZ-LP-001:** The transaction status notification workload may read only fields needed to generate notifications and must not hold permissions to access private signing keys, the full customer ledger, or administrative APIs.

Implementation may use service identities, scoped database views, field projections, and IAM, yet the requirement must verify **effective permissions**, not just the count of permission strings.

## 9. Resource ownership and tenant isolation

**Tenant isolation** is a critical requirement group when multiple organizations or customers share a platform.

A typical requirement set:

- **AUTHZ-TEN-001:** Callers may access only resources belonging to tenants for which the current identity holds a corresponding entitlement, barring an explicitly approved and separately controlled cross-tenant use case.
- **AUTHZ-TEN-002:** Search, list, pagination, export, and bulk operations must filter by the exact tenant across the entire result set, not check only the first record.
- **AUTHZ-TEN-003:** Callers must not be allowed to change `tenantId`, `ownerId`, or path IDs to escape scope; any client-sent values act solely as query criteria, never as authorization grounds.
- **AUTHZ-TEN-004:** Direct downloads, caches, object storage, webhooks, callbacks, background jobs, and legacy APIs must apply equivalent enforcement.
- **AUTHZ-TEN-005:** The system must not disclose another tenant's data or metadata via response bodies, error details, counts, logs, or timing outside approved scope.
- **AUTHZ-TEN-006:** Support's delegated cross-tenant access must have separate purpose, scope, approval, expiry, audit, and review.

### 9.1. Object-level vs. function-level authorization

- **Function-level:** does the subject have permission to call `GET /reports/{id}` or `POST /reports/{id}/export`?
- **Object-level:** does the subject have permission on that specific report?
- **Field-level:** is the subject allowed to receive columns containing PII?
- **Tenant-level:** does the report lie within the right organizational boundary?
- **State-level:** is the report in an exportable state?

An endpoint already protected by role checks can still fail at object/tenant/field levels.

### 9.2. Commonly overlooked paths

- `findById` instead of tenant-bound queries.
- List queries filter by tenant, while aggregation/count queries omit it.
- Cache keys use only resource ID without authorization context.
- Export files written to buckets with public ACLs or long-lived URLs.
- Background jobs read tenant from payload without verifying producer.
- Batch endpoints check permission only on the first item.
- WebSockets/subscriptions receive events from other tenants.
- Reindexing/search indices expose unfiltered data bypassing policy.

Requirements must state **coverage across access paths**, not just main UI routes.

## 10. RBAC, ABAC, ReBAC, and policy-based authorization

Authorization models help express requirements; they are not security objectives by themselves.

| Model | Decision basis | Strengths | Risks to manage |
| --- | --- | --- | --- |
| **RBAC** | Role → permissions | Easy to administer stable functions | Role explosion, overly broad roles |
| **ABAC** | Subject/resource/action/environment attributes | Expresses tenant, classification, context | Source integrity, stale/unknown attributes |
| **ReBAC** | Subject ↔ resource relationships | Fits ownership, team/case membership | Relationship graph and consistency |
| **Policy-based** | Rules/decisions by policy version | Centralized monitoring, testing, and changes | Policy drift, PEP bypass, failure behavior |

### 10.1. Writing implementation-independent requirements

Requirement:

> Only staff assigned to handle case C in tenant T may view documents belonging to case C while the assignment remains active.

Implementation can combine role `CASE_AGENT` (RBAC), `tenantId` and classification (ABAC), and `assignedTo(case, user)` relation (ReBAC). Avoid forcing a requirement to be written solely with the phrase "use RBAC".

### 10.2. Policy precedence and conflicts

When a general allow coexists with a conflict-of-interest deny, the requirement must specify ordering:

> **AUTHZ-POL-001:** Deny rules under SoD or tenant isolation must take precedence over general role permits, barring conditional exceptions approved via the defined mechanism.

Rule conflicts must never be left to load order or accidental code behavior.

### 10.3. Versioning and policy lifecycle

Requirements must define policy owners, approval workflows, rollouts, rollbacks, runtime version checks, change events, and traceability. **A policy file in Git does not prove which version is enforced in production**.

## 11. Separation of duties and business constraints

**Separation of duties (SoD)** requires separating operations that could create conflicts of interest or defeat controls. Two forms exist:

- **Static SoD:** the same subject must not hold conflicting permission sets simultaneously.
- **Dynamic SoD:** a subject may hold the permissions yet must not perform both conflicting roles **on the same transaction or context**.

### 11.1. Maker–Checker

Example requirements:

> **AUTHZ-SOD-001:** The transfer creator must not approve that same transfer, even when holding the approver role.

> **AUTHZ-SOD-002:** Modifying `amount`, `beneficiary`, or `fundingAccount` after approval must invalidate the prior approval decision and require re-verification per policy before execution.

> **AUTHZ-SOD-003:** Approval actions may execute only when the transfer is in `PENDING_APPROVAL` state; all invalid transitions must be denied without calling the payment provider.

### 11.2. Why roles alone are insufficient

A caller holding both `MAKER` and `APPROVER` may be valid in a small system, yet **must not approve a transaction they created**. Requirements must check relationships and transaction state, not just role lists.

### 11.3. Admin and key management

Similarly, permission to modify KMS policy differs from decrypting data; a risk exception approver should not self-grant access when independent approval is required. SoD requirements should specify **conflicting permission pairs**, scope, and verification methods.

## 12. Entitlement lifecycle: granting, modifying, and revoking permissions

Authorization is not just runtime checks; permissions also require lifecycle governance.

Stages:

1. Request access with business justification.
2. Identify data/resource and role owners.
3. Approve per risk level/SoD.
4. Provision access with clear scope and expiry.
5. Log change events and policy/role versions.
6. Review access periodically and upon functional changes.
7. Revoke upon offboarding, role change, incident, or expiry.
8. Verify caches/sessions/jobs do not continue using out-of-bounds permissions.
9. Retain access, approval, and revocation evidence.
10. Retire unused permissions and check for privilege creep.

### 12.1. Sample requirements

- **AUTHZ-LIFE-001:** Production admin permissions must have a business owner, justification, expiry, and risk-appropriate review.
- **AUTHZ-LIFE-002:** Tenant membership or role changes must trigger reevaluation/revocation within organization-approved target latency.
- **AUTHZ-LIFE-003:** Disabled subjects or compromised credentials must not continue executing sensitive actions past defined system bounds and limits, evidenced by propagation-time measurements.
- **AUTHZ-LIFE-004:** Existing entitlements lacking owners or past review deadlines must be handled per risk policy rather than assumed permanently valid.

### 12.2. Do not mandate "immediately" if unmeasurable

A requirement "revoke permissions immediately" is hard to evaluate with offline tokens, caches, multi-region setups, and async jobs. Specify **maximum tolerated delay per resource/action class**, evaluate provider limitations, and measure with tests.

If high-risk access mandates immediate blocking, the architecture must include session invalidation/introspection or suitable mechanisms proven at runtime.

## 13. Sessions, tokens, and step-up authorization

### 13.1. Token validation is a prerequisite, not final permission

Requirements must distinguish:

- Does the token have valid issuer, audience, algorithm, signature, and validity period?
- Is the subject still active and allowed to use the system?
- Do token scopes match the target API/action?
- Do resource owner/tenant/relationships match?
- Does session assurance meet the action's sensitivity?
- Were permissions revoked or did context change?

### 13.2. Step-up and context-sensitive requirements

For example:

> **AUTHZ-STEP-001:** When a user requests exporting data of high classification, the system must check `REPORT_EXPORT_SENSITIVE` permission, approved purpose, and session authentication assurance/freshness per the applicable baseline; if unmet, require step-up or deny before exporting files.

> **AUTHZ-STEP-002:** Issue download tickets only after authorization checks; tickets must bind resource, subject or delegated scope, expiry, and audience per threat model. Post-revocation behavior must be defined and tested.

**MFA is not required for every data read.** The requirement is using assurance levels commensurate with risk and controlling session reuse.

### 13.3. Token replay, confused scope, and cached decisions

- Bearer tokens can be replayed if leaked; policies must consider suitable protection.
- Caching decisions must bind subject, action, resource, context, and policy version; avoid reusing tenant A's decision for B.
- Relying solely on role claims inside long-lived tokens can preserve access after offboarding.
- Using an access token with the wrong audience is a trust boundary failure.
- When policy/risk changes, invalidation or re-evaluation per SLO is required.

## 14. Machine/workload authorization and delegation

A worker or service account is a **subject**, not an implicitly trusted channel.

### 14.1. Service-to-service requirements

> **AUTHZ-WL-001:** Only workload identities granted appropriate permissions may invoke protected service actions; network location or possessing a valid mTLS certificate does not auto-grant all actions.

> **AUTHZ-WL-002:** Workloads may access only resources, secrets, database schemas, and KMS operations within their service purpose and environment scope.

> **AUTHZ-WL-003:** Workload credentials must have lifecycle, rotation/revocation, and expiration behavior per policy; do not share overly broad identities across unrelated services.

### 14.2. Delegation: what does a worker do on a user's behalf?

When an API creates an export job, the worker must know:

- Original subject and verified permissions.
- Authorized action and resource.
- Tenant and allowed data fields.
- Time/job expiry.
- When to reauthorize if permissions change.
- Integrity/provenance of the job envelope.
- How to block replay, duplicate jobs, and altered payloads.

Illustrative requirement:

> **AUTHZ-ASYNC-001:** The report worker must export data only under an authorization context issued by a trusted producer, bound to tenant/report/allowed fields with an expiration; invalid jobs, policy-violating replays, or out-of-scope jobs must be rejected without creating files.

### 14.3. Do not pass all user rights via a service account

If a worker holds global database permissions for "simplicity", a forged queue message can exploit the worker to access another tenant's data. Least privilege, payload integrity, resource-scoped access, and auditing are required. Never treat "the broker sits on a private network" as a sufficient security requirement.

## 15. Privileged access, JIT, and emergency exceptions

Admin authorization typically carries a large blast radius. Specify:

- Dedicated privileged identities, purpose, and owner.
- Separation of admin rights from data read/decrypt wherever possible.
- Just-in-time access and expiration.
- Approval/dual control for high-risk actions.
- Session assurance, device/context, and command-level auditing.
- Post-task revocation and periodic access reviews.
- Break-glass with triggers, scope, alerts, and post-event review.
- Service/admin accounts do not implicitly bypass tenant constraints.

### 15.1. Sample requirements

> **AUTHZ-ADM-001:** Only privileged principals with active `MANAGE_PROD_POLICY` permission, baseline-compliant session assurance, and proper change approval may modify production policies; all changes must record actor, policy version, reason/change ID, and secret-free before/after metadata.

> **AUTHZ-ADM-002:** Emergency access must have an incident reference, scope, expiry, monitoring, and independent post-review; it must not be used as a routine access path.

### 15.2. Exceptions are not the primary design

A requirement using "unless admin" without constraining admin type/tenant/action can shatter the entire boundary. Every exception needs:

- Business justification and risk owner.
- Subject and resource/action scope.
- Applicability conditions and duration.
- Compensating controls and monitoring.
- Tests and evidence.
- Revocation and re-review mechanism.

## 16. Field-level, row-level, and purpose-based authorization

A single record contains multiple sensitivity levels:

| Field/data group | Example | Suggested requirement |
| --- | --- | --- |
| Public metadata | Public product name | Readable under explicit public policy |
| Tenant business metadata | Transfer status, reconciliation code | Only matching tenant/relationship |
| Personal data | Customer contact, email | Only need-to-know purpose and role |
| Financial sensitive | Account identifiers, beneficiary | Masking/field selection per action |
| Credentials/secrets | API key, signing key | Never returned via normal application DTOs |
| Audit evidence | Actor, risk decision, policy result | Assessors/authorized operators only, retention, and tamper protection |

### 16.1. Requirement for API responses

> **AUTHZ-DATA-001:** APIs must return **only fields permitted by policy** for the current subject/resource/action, across list, export, aggregation, search, and download paths; never serialize raw database entities if they contain unpermitted data.

### 16.2. Purpose limitation

An employee authorized to view figures for reconciliation is not automatically authorized to export PII for marketing. Purpose is a policy dimension requiring verified sources and approvals, not just a client-sent `"purpose=approved"` text parameter.

### 16.3. Bulk operations

For bulk export/delete/update, requirements must state:

- Per-item or set evaluation per policy; one permitted item does not authorize the whole batch.
- No partial unauthorized side effects.
- On mixed-authorization batches, define all-or-nothing vs. partial-with-report behavior.
- Logging and responses must not disclose unauthorized items.
- Retries/continuation tokens must not expand scope.

## 17. Authorization requirements by enforcement point

Requirements represent resource protection outcomes, so multiple enforcement points may be required.

```mermaid
flowchart LR
    U["User / External Client"] --> G["API Gateway"]
    G --> A["Spring Boot API"]
    A --> P["Policy Decision / Authorization"]
    P --> ID["Trusted Identity Attributes"]
    P --> RA["Trusted Resource Attributes"]
    A --> DB[("Tenant-scoped DB")]
    A --> Q["Broker / Job Context"]
    Q --> W["Worker Identity + Policy"]
    W --> O["Export Object Store"]
    W --> EXT["External Provider"]
    A --> AUD["Decision & Enforcement Logs"]
    W --> AUD
```

### 17.1. Choosing where to enforce

| Boundary | Candidate control | Requirement to verify |
| --- | --- | --- |
| Gateway | Authentication, coarse action scope | Clients cannot enter out-of-scope routes |
| Application service | Business authorization, SoD/state | Decisions reflect exact resource, action, context |
| Data layer | Tenant/owner predicates, RLS if used | Never read/write rows outside scope |
| Worker/job | Trusted producer, job scope, reauthorization | No side effects outside delegated scope |
| Object storage | Scoped tickets/ACLs, expiry | Cannot download files with wrong URL/identity |
| Cloud admin | IAM, JIT, approval | Cannot edit policies/keys outside authorized roles |
| External provider | Service identity, signed callbacks | Cannot forge webhooks/responses to bypass state/policy |

**This does not mean building an identical authorization service at every layer.** Requirements are allocated across different controls, yet overall checking must ensure no bypasses exist.

### 17.2. Avoiding TOCTOU

If a service checks permissions before enqueuing a job yet the job runs hours later, context may change. Requirements must specify **when to recheck, how long jobs retain authority, and revocation conditions**. For transaction states, checks and commits must use appropriate concurrency mechanisms.

## 18. Behavior on denial: deny before side effects

An authorization requirement is incomplete if it says only "return 403".

### 18.1. Observable negative outcomes

When denying:

- Do not modify records/balances/permissions.
- Do not create unauthorized jobs, tasks, events, or export objects.
- Do not invoke external providers if the action requires authorization.
- Do not issue download tickets, signed URLs, sessions, or tokens.
- Do not return out-of-scope data/resource metadata.
- Do not write raw PII/secrets to logs due to exceptions.
- Emit an appropriate audit decision if policy requires, with actor, action, resource reference, and minimal reason code.
- Response codes/bodies must not leak resource existence if the threat model requires hiding it.

### 18.2. 401, 403, and 404

In HTTP APIs, `401` usually indicates missing/unmet authentication; `403` indicates denied authorization. `404` may be used to avoid revealing resource existence where appropriate. **Do not hard-code a rule "always use 404"**; define API contracts, privacy requirements, and logging.

### 18.3. Challenge and step-up behavior

If a requirement allows step-up, the client must know how to complete it without exposing excessive internal policy details. Step-up must never happen **after** creating a transfer or export that already required authorization.

## 19. Failure behavior, revocation latency, and consistency

Requirements must cover abnormal states:

| Scenario | Risk | Outcome-based requirement |
| --- | --- | --- |
| Policy engine timeout | Fallback permit | Disallow sensitive actions when a trusted decision is missing |
| Identity provider unavailable | Unupdated identities | Classify actions that may restrict/deny |
| Resource attributes missing | Unclear resource scope | Never treat missing tenant/owner as public |
| Cache retains stale permissions | Revoked user retains access | Delay bounded and tested |
| Policy version drift | Inconsistent cluster decisions | Version tracing, alerts, and controlled rollout |
| Client claims modified | Privilege escalation | Never trust client sources for authoritative attributes |
| Concurrent state changes | Out-of-condition approve/cancel | Atomic state/authorization checks per design |
| Job runs after revocation | Unauthorized side effects | Explicit recheck or delegated authorization semantics |
| Audit pipeline outage | Evidence loss | Define buffering/alerts/gaps and release treatment |
| Backup/restore old rights | Privilege resurrection | Reconcile IAM/policy state and test restores |

### 19.1. Do not turn availability into unauthorized access

For example, if the permission service fails, the system may serve public help pages or return non-sensitive status, yet must not default-allow money transfers, PII exports, or KMS key policy edits.

### 19.2. How long do permissions remain valid?

A requirement should state a **max tolerated stale authorization window** by risk level; this may differ between reading a dashboard and approving a payout. Do not invent a universal "5 seconds" SLO; owners must set it based on threat model, token architecture, and implementation feasibility.

### 19.3. Explicitly document exceptions

If an offline authorization cache or degraded mode is needed, it must have an action/resource allowlist, TTL, audit, owner, monitoring, and recovery behavior. "On error, skip verification" is never an acceptable specification for sensitive data.

## 20. Specifying Policy Decision and Policy Enforcement

Requirements should clarify **where authorization decisions are computed, where they are enforced, and which information sources they depend on**. Logical model:

- **PDP/Policy Engine:** decides based on attributes and policy.
- **PIP:** attribute sources for user/workload/resource/context.
- **PEP:** enforcement at API, service, data layer, worker, gateway, or other access boundaries.
- **Policy administration:** issuing, modifying, approving, and deploying policies.

Logical roles can be deployed centrally or distributed. Requirements need not force every service to call a network PDP if a library and local policy cache satisfy the required security properties.

### 20.1. Key requirements

> **AUTHZ-PDP-001:** Every authorization decision for a protected action must rely on an approved policy version, trusted attribute sources, and relevant resource state; the decision must be enforced prior to side effects.

> **AUTHZ-PEP-001:** All identified paths reaching a protected resource must have corresponding enforcement; direct database/object access, legacy APIs, and worker entry points must not implicitly inherit protection from the public gateway.

> **AUTHZ-PEP-002:** If the decision is `deny` or `indeterminate` without an approved degraded mode, the system must not execute the protected action.

> **AUTHZ-POL-002:** Policy deployments must have version/owner/approval and the ability to reconcile active versions on each PEP against tested versions.

### 20.2. Decision obligations and context

A decision is not always a bare boolean. It may carry conditions:

- Return only selected fields.
- Require stronger verification.
- Allow read only, no export.
- Require a second approval.
- Limit quota/rate or duration.
- Mask certain fields.
- Emit an audit event or require justification.

Reviewers must verify **the PEP enforces obligations**, not merely receives `PERMIT`. If the PDP returns "show only 3 columns" yet the service returns the whole object, the field-level requirement still fails.

## 21. Requirement catalog: ID, ownership, and hierarchy

A security requirements set is governed via a catalog with stable IDs.

Example hierarchy:

- **AUTHZ-BASE:** foundational policies, deny by default, complete mediation.
- **AUTHZ-TEN:** tenant/owner/resource isolation.
- **AUTHZ-FUNC:** functional actions/permissions.
- **AUTHZ-SOD:** separation of duties and workflow state.
- **AUTHZ-DATA:** field-level, purpose, export, and masking.
- **AUTHZ-LIFE:** entitlement lifecycle and revocation.
- **AUTHZ-WL:** workloads/services/delegation.
- **AUTHZ-ADM:** admin/JIT/emergency.
- **AUTHZ-FAIL:** outages, stale signals, and consistency.
- **AUTHZ-AUD:** decision/enforcement evidence.
- **AUTHZ-OPS:** review, monitoring, and runtime effectiveness.

### 21.1. Metadata template

| Attribute | Meaning | Example |
| --- | --- | --- |
| Requirement ID | Identifier invariant under editorial edits | `AUTHZ-TEN-004` |
| Statement | One or more verifiable obligations | "MUST deny cross-tenant report access" |
| Rationale | Risk/business objective | `RISK-CROSS-TENANT-01` |
| Data/asset | Resource type, classification | `financial-report / confidential` |
| Scope | Services, paths, clients, environments | `report-api, worker, object store` |
| Sources | Policy, threat model, data owner | `SEC-POL-ACCESS-v3` |
| Priority | By risk and impact | High |
| Owner/approver | Who decides requirements and accepts risk | Data owner + security owner |
| Verification method | Test/review/inspection/monitoring | `AUTHZ-NEG-07` |
| Evidence | Report/log/approval and provenance | CI run ID, build digest |
| State | Draft/approved/implemented/verified | `approved` |
| Version/change reason | History control of requirements | `v2 — export path added` |
| Exceptions | Scope, expiry, risk decision | Exception reference |

### 21.2. Do not turn requirements into contextless role lists

A catalog of 200 `CAN_READ_X` permissions may still be insufficient. Every role/permission must link to resource types, owner boundaries, actions, conditions, states, and test oracles.

## 22. Traceability: connecting risks to evidence

Security assurance must answer two questions:

1. **Coverage:** which critical risks have corresponding requirements and controls?
2. **Effectiveness:** do controls operate, and does evidence sufficiently support the claim?

```mermaid
flowchart TD
    R["Risk / Abuse Scenario"] --> OBJ["Security Objective"]
    OBJ --> REQ["Authorization Requirement ID"]
    REQ --> ARCH["Design / Policy / Trust Boundary"]
    ARCH --> CTRL["PEP / Data / IAM Control"]
    CTRL --> TEST["Positive + Negative + Failure Tests"]
    TEST --> EVI["Evidence with Build & Policy Version"]
    EVI --> ASS["Assessment: Pass / Partial / Fail"]
    ASS --> FIND["Finding / Exception / Residual Risk"]
    FIND -. "Change / Retest" .-> REQ
```

### 22.1. Risk–requirement–control–test–evidence matrix

| Risk scenario | Requirement | Control implementation | Verification | Evidence |
| --- | --- | --- | --- | --- |
| Authenticated user reads another tenant | `AUTHZ-TEN-001` | Service policy + tenant query predicate | Cross-tenant negative test | Repository review, integration report |
| User views PII fields without need-to-know | `AUTHZ-DATA-001` | Field projection/serialization policy | Role/field matrix test | Redacted API response snapshot |
| Maker self-approves | `AUTHZ-SOD-001` | Creator/approver relation check | Maker-checker negative test | Workflow integration run |
| Privileged permission never expires | `AUTHZ-LIFE-001` | JIT entitlement + expiry scheduler | Expiration/revocation test | IAM change log, test |
| Worker exports beyond scope | `AUTHZ-ASYNC-001` | Signed/verified job context and worker policy | Forged/replayed job test | Queue/worker audit trace |
| Policy outage permits blindly | `AUTHZ-BASE-001` | Safe failure behavior | Fault injection | Failure test result |
| Direct object URL bypass | `AUTHZ-TEN-004` | Scoped ticket/object ACL | Unauthorized download test | Storage policy test |
| Role change not revoked | `AUTHZ-LIFE-002` | Token/session invalidation | Revocation propagation test | Runtime timestamps |
| Admin self-grants permissions | `AUTHZ-ADM-001` | SoD/approval workflow | Self-grant negative test | Policy change audit |

### 22.2. Many-to-many traceability

One requirement may be realized by multiple controls. One test may support multiple claims, yet must not be extrapolated beyond scope. For example, testing a REST endpoint does not prove Kafka consumers, gRPC admin APIs, or object stores cannot be bypassed.

### 22.3. Coverage gaps

Conditions requiring explicit reporting:

- **Unmapped risk:** risk without a requirement.
- **Unimplemented requirement:** approved yet lacking controls.
- **Untested control:** code/config exists without verification.
- **Stale evidence:** tests apply to old builds/policies.
- **Unverified access path:** a consumer or legacy route outside test scope.
- **Open/accepted exception:** risk still exists, needing owner and expiry.

## 23. Acceptance criteria must include "disallowed" behaviors

A requirement is incomplete if it specifies only valid cases.

### 23.1. Given–When–Then template

```text
Given: subject, credential/session, tenant/role/relationships,
       resource owner/state/classification, policy version, context
When:  subject requests action A on resource R
Then:
  - permit/deny/challenge outcome exactly matches requirement
  - response fields are correctly scoped
  - no unauthorized database/queue/object/provider side effects
  - audit event records decision metadata without secrets/PII
  - behavior remains correct under specified failure or retry
```

### 23.2. Rules for defining the oracle

A **test oracle** is the criterion determining test pass or fail. For authorization, verify:

- **Real preconditions:** token valid, resource exists, right state, right role.
- **Exact boundary:** test traverses the path under evaluation rather than failing earlier in AuthN and skewing conclusions.
- **Exact decision:** permit/deny or challenge.
- **No side effects:** DB, broker, cache, external provider, object storage.
- **No leakage:** body, headers, metadata, logs, and timing when relevant.
- **Correct scope:** accurate fields/resources/tenants.
- **Correct provenance:** build/policy/environment under evaluation.

### 23.3. Meaningful negative tests

BOLA tests must use a **valid tenant A token** requesting an **existing resource of tenant B**. If the token is invalid, the test proves only authentication. If resource B does not exist, a `404` response does not prove tenant authorization.

### 23.4. Acceptance criteria for policy exceptions

If a requirement has an exception, tests must prove:

- The exception applies solely to the exact subject/resource/action/period.
- It does not expand to other tenants or resources.
- It auto-revokes upon expiration.
- Required alerts and audit/approvals occur.
- Insufficiently authorized personnel cannot self-create exceptions.

## 24. BDD example: tenant-scoped transaction reporting

```gherkin
Feature: Tenant-scoped report authorization

  Scenario: Authorized user reads an assigned report
    Given Alice is authenticated in tenant A
    And Alice has REPORT_VIEW permission for tenant A
    And report R1 exists in tenant A and is visible
    When Alice requests R1
    Then access is permitted
    And the response contains only allowed fields

  Scenario: Valid user cannot read a different tenant's report
    Given Bob is authenticated in tenant B with REPORT_VIEW
    And report R1 exists in tenant A
    When Bob requests R1
    Then access is denied according to the API contract
    And no report data or sensitive metadata is disclosed
    And no export job or download ticket is created

  Scenario: Viewer cannot export even if they can read
    Given Alice is authenticated and has REPORT_VIEW only
    And report R1 belongs to Alice's tenant
    When Alice requests export of R1
    Then export is denied
    And no output object or export job is created

  Scenario: Stale permission cannot exceed the allowed revocation window
    Given Alice has a still-valid session
    And Alice's REPORT_EXPORT entitlement is revoked
    When Alice requests an export after the defined revocation bound
    Then the request is denied
    And the policy version and decision are auditable

  Scenario: Authorization dependency fails
    Given a request requires an unavailable policy decision service
    When the user requests an export
    Then the system follows the approved safe-failure behavior
    And does not issue an export file or ticket
```

The scenarios above are **illustrative** and must be tailored to active policies, environments, and concrete actions before serving as a formal acceptance suite.

## 25. Java/Spring Boot: from requirement to error-prone code

Assume a multi-tenant app where each report has `tenantId` and `ownerId`. The gateway has validated the JWT and the route checks role `REPORT_VIEW`.

### 25.1. Unsafe example

```java
// Unsafe example for analysis: do not use in production.
@GetMapping("/api/reports/{id}")
@PreAuthorize("hasAuthority('REPORT_VIEW')")
public ReportDto getReport(@PathVariable UUID id) {
    Report report = reportRepository.findById(id)
        .orElseThrow(NotFoundException::new);
    return ReportDto.from(report);
}
```

Why this is insufficient:

1. `@PreAuthorize` verifies only function-level authority.
2. `findById(id)` does not bind resource owner/tenant.
3. A tenant B user with `REPORT_VIEW` can guess report A's ID.
4. `ReportDto.from` may return sensitive fields beyond the caller's permissions.
5. No policy is stated for report state, purpose, and field access.
6. Alternate download/export/worker paths remain unprotected.

This is a classic example of **valid authentication and function-level role present, yet object authorization missing**.

### 25.2. What matters in the requirement

Write: "Subjects may receive only reports belonging to their granted tenant and permission scope" rather than "endpoints must have the `@PreAuthorize` annotation". An annotation may be part of implementation, yet is insufficient as acceptance criteria for the business objective.

## 26. Java/Spring Boot: multi-layer enforcement pattern

Pseudocode illustrating requirement mapping. The interfaces/records below are illustrative abstractions, not default Spring Security APIs.

```java
public record VerifiedSubject(
    String subjectId,
    String tenantId,
    Set<String> permissions,
    String sessionReference
) {}

public record ResourceContext(
    UUID resourceId,
    String tenantId,
    String ownerId,
    String classification,
    String state
) {}

public enum DecisionType {
    PERMIT, DENY, CHALLENGE, INDETERMINATE
}

public record AuthorizationResult(
    DecisionType decision,
    String policyId,
    String policyVersion,
    String reasonCode,
    Set<String> allowedFields
) {
    public boolean permitted() {
        return decision == DecisionType.PERMIT;
    }
}
```

### 26.1. Illustrative service implementation

```java
@Service
public final class ReportAccessService {
    private final ReportRepository reports;
    private final AuthorizationService authorization;
    private final AuditSink audit;

    public ReportAccessService(
            ReportRepository reports,
            AuthorizationService authorization,
            AuditSink audit) {
        this.reports = reports;
        this.authorization = authorization;
        this.audit = audit;
    }

    public ReportView viewReport(
            VerifiedSubject caller,
            UUID reportId) {

        // Retrieve metadata from a server-side trusted store.
        ResourceContext resource = reports.loadMetadata(reportId)
            .orElseThrow(NotFoundException::new);

        // Caller cannot choose tenant from the request.
        if (!caller.tenantId().equals(resource.tenantId())) {
            audit.recordDenied(caller.subjectId(),
                reportId, "TENANT_MISMATCH");
            throw new AccessDeniedException("Access denied");
        }

        AuthorizationResult result = authorization.evaluate(
            caller, "REPORT_VIEW", resource);

        if (!result.permitted()) {
            audit.recordDenied(caller.subjectId(),
                reportId, result.reasonCode());
            throw new AccessDeniedException("Access denied");
        }

        // Do not rely solely on gateway policy; bind tenant
        // in data queries and restrict projections per decision.
        return reports.loadAuthorizedView(
                reportId,
                caller.tenantId(),
                result.allowedFields())
            .orElseThrow(NotFoundException::new);
    }
}
```

**Important:** This example is purely pedagogical. Production code must also handle null/invalid claims, authoritative resource owners, authorization cache/version, TOCTOU, timeouts, privacy-safe errors/logging, query projections, races, and tests against real schemas. Between `loadMetadata` and `loadAuthorizedView`, a resource's tenant/state could change; bind/recheck via transactions, versions, or appropriate atomic predicates. Never insert `allowedFields` into dynamic SQL identifiers via string concatenation; use allowlisted projections.

### 26.2. From code back to acceptance

Tests must verify:

- Tenant A caller reads report A when role/policy suffices.
- Tenant B caller with the same role cannot read A.
- When resource state is locked, related actions are denied.
- A user with only `REPORT_VIEW` cannot export.
- Sensitive fields are absent from responses if disallowed by policy.
- When policy decisions are missing or versions mismatch, behavior is safe.
- Metadata, caches, and async paths create no bypasses.
- Audit records reason codes/correlation IDs without raw tokens or report data.

## 27. YAML requirement catalog template

The template below is an **academic illustration**, not lesson status YAML and does not assert controls are implemented.

```yaml
security_requirements:
  service: "transfer-platform"
  module: "SECURITY_SECURITY_ASSURANCE"
  domain: "authorization"
  version: "draft-v1"
  owner: "<security-and-business-owner>"
  baseline: "<approved-policy-reference>"

  requirements:
    - id: "AUTHZ-TEN-001"
      title: "Tenant-scoped report access"
      priority: "high"
      risk_refs:
        - "RISK-CROSS-TENANT-01"
      statement: >
        A verified subject MUST access report data only when
        the trusted resource tenant and the subject's authorized
        tenant scope match and the requested action is allowed.
      scope:
        environments: ["<target-environment>"]
        entry_points:
          - "report-api"
          - "report-worker"
          - "object-download"
      input_attributes:
        subject:
          - "verified_subject_id"
          - "authorized_tenant_scope"
          - "entitlements"
        resource:
          - "resource_id"
          - "trusted_resource_tenant"
          - "classification"
          - "state"
        action: ["view", "export"]
      requirements:
        default_decision: "deny"
        source_of_tenant: "trusted-server-side"
        denied_side_effects: "none"
        audit_record: "required-with-minimal-metadata"
      acceptance_tests:
        - "AUTHZ-T01-valid-own-tenant"
        - "AUTHZ-T02-valid-other-tenant"
        - "AUTHZ-T03-wrong-action"
        - "AUTHZ-T04-direct-download-bypass"
        - "AUTHZ-T05-policy-unavailable"
      evidence:
        code_revision: "<reviewed-commit>"
        build_digest: "<tested-artifact>"
        policy_version: "<active-policy-version>"
        test_report: "<protected-evidence-link>"
        deployed_environment: "<environment>"
        collected_at: "<UTC-time>"
      evaluation:
        status: "not_assessed"
        limitations:
          - "<unverified-legacy-path>"
        residual_risk_owner: "<risk-owner>"

    - id: "AUTHZ-SOD-001"
      title: "Maker-checker separation"
      statement: >
        The transfer creator MUST NOT approve the same transfer,
        even when the creator also has the APPROVER role.
      acceptance_tests:
        - "AUTHZ-S01-maker-self-approve-denied"
        - "AUTHZ-S02-assigned-approver-allowed"
        - "AUTHZ-S03-amount-change-requires-new-approval"
      evaluation:
        status: "not_assessed"

  review_triggers:
    - "New resource, action or tenant boundary"
    - "Role, relationship or policy change"
    - "Security incident or access-control finding"
    - "New service, export or third-party integration"
```

When designing real systems, separate the requirement catalog from runtime policy artifacts alongside traceability IDs; never treat YAML describing requirements as an enforced policy.

## 28. Authorization test matrix for assurance

| Test ID | Preconditions | Action | Expected authorization | Additional assertion |
| --- | --- | --- | --- | --- |
| AUTHZ-T01 | Alice in tenant A with `REPORT_VIEW`, R1 in A | GET R1 | Permit | Only allowed fields |
| AUTHZ-T02 | Bob in tenant B with `REPORT_VIEW`, R1 in A | GET R1 | Deny | No metadata leak |
| AUTHZ-T03 | Alice has `REPORT_VIEW` but not `REPORT_EXPORT` | POST export R1 | Deny | No job/object |
| AUTHZ-T04 | Unauthenticated user | GET protected R1 | Reject | No data |
| AUTHZ-T05 | Non-existent resource | GET unknown ID | Per API contract | No inference of other resources |
| AUTHZ-T06 | Alice still holds token, permission revoked | Export after revocation bound | Deny | Propagation evidence |
| AUTHZ-T07 | Valid token with wrong audience | GET R1 | Reject | Handler not executed |
| AUTHZ-T08 | Batch contains R1 of A and R2 of B | Bulk export | Per bulk policy | R2 not exported |
| AUTHZ-T09 | Worker receives payload from unauthorized producer | Process export job | Deny | No file created |
| AUTHZ-T10 | Download ticket copied to another identity | Download object | Deny by binding | No data |
| AUTHZ-T11 | User creates transfer and self-approves | Approve | Deny | State unchanged |
| AUTHZ-T12 | Approved transfer has amount changed | Execute | Deny/reapprove | Provider not called |
| AUTHZ-T13 | Policy engine timeout | Export PII | Safe failure | No side effects |
| AUTHZ-T14 | Resource tenant changes between read and write | Update/report | Per atomic policy | No cross-tenant leak |
| AUTHZ-T15 | Privileged role expired | Change IAM policy | Deny | Expiration audited |
| AUTHZ-T16 | Admin uses emergency permission within expiry/scope | Authorized emergency action | Conditional permit | Alert, reason/expiry |
| AUTHZ-T17 | Emergency permission expired | Same action | Deny | No bypass |
| AUTHZ-T18 | Policy version drift between 2 instances | Same protected action | No unsafe permit | Alert + version trace |
| AUTHZ-T19 | Client self-injects `isAdmin=true` claim | Assign role | Deny | Source validation |
| AUTHZ-T20 | API response includes ungranted PII field | View record | Permit fields only | DTO projection |
| AUTHZ-T21 | Queue retries/duplicates same job | Export/execute once | Per idempotency policy | No duplicate effects |
| AUTHZ-T22 | Storage URL called directly bypassing API | Download object | Enforce scoped access | No direct bypass |

### 28.1. Coverage is not measured solely by passing tests

A suite with 100% pass containing only positive cases does not prove robust authorization. Measure:

- Coverage across resource types/actions/roles/tenant boundaries.
- Coverage across API/data/worker/admin/third-party paths.
- Negative cases for **real** out-of-scope resources.
- High-risk role/state/relationship combinations.
- Failure/revocation/cache/concurrency behavior.
- Policy versions and build mappings.
- Untested paths and residual risk owners.

### 28.2. Avoid unnecessary testing on real data

Use isolated test fixtures, illustrative actors and tenants, sandbox providers, and redacted audit logs. Never perform payment/role mutations in production just to generate evidence if safer methods exist.

## 29. Case study: authorization requirements for a multi-tenant transfer platform

### 29.1. Hypothetical system

- Customer portal and employee portal call API Gateway.
- Transfer API in Java/Spring Boot.
- PostgreSQL stores accounts, transfers, approvals, and report metadata.
- Broker stores jobs; payment worker calls external payment provider.
- Object store stores reports/export files.
- IdP/IAM manages user/workload identities.
- Policy service evaluates resource/action/context.
- Admin plane manages entitlements, security controls, and emergencies.
- SIEM receives audit/authorization events.

### 29.2. Assets and risks

| Asset/business flow | Risk | Priority requirement |
| --- | --- | --- |
| Transfer details | Cross-tenant read | Tenant- and resource-scoped authorization |
| Create/approve transfer | Self-approval or exceeding amount threshold | SoD, transaction state, dual control |
| Execute payment | Retry/worker runs unauthorized | Delegation, idempotency, state authorization |
| Customer contact | Over-purpose export | Field/purpose-based permission |
| Object export | URL bypass/copy | Scoped ticket, short expiry, revoke semantics |
| IAM roles | Privilege escalation/self-grant | JIT, approval, SoD, and audit |
| Admin policy changes | Unauthorized policy modification | Elevated authentication and change governance |
| Background broker | Forged/replayed job | Trusted producer, job scope, integrity, replay policy |

### 29.3. Flow-based requirement set

**Scenario A — Customer views transfer**

- Subject authenticated, tenant/account relationship verified.
- Read action restricted to transfers within account scope.
- Resource metadata from trusted database, never trusting URL IDs.
- Response contains only customer-appropriate fields.
- Do not leak existence of other tenants' transfers per API privacy contract.

**Scenario B — Reconciliation staff exports**

- `RECONCILIATION` role does not automatically include `EXPORT_SENSITIVE`.
- Report belongs to assigned tenant with appropriate purpose and classification.
- Step-up if action/sensitivity requires.
- Worker accepts authorized jobs, never trusting unverified payload tenants.
- Download tickets have resource/action/subject or delegated scope, expiry, and audit.
- Revocation between enqueue and download is handled per policy.

**Scenario C — Maker/Approver**

- Maker creates requests yet cannot self-approve.
- Approver holds permissions for exact tenant, amount threshold, and transaction state.
- Changing amount/beneficiary post-approval invalidates approval per rules.
- Execution proceeds only when both authorization and business state are valid.
- Concurrent approve/cancel/execute must use appropriate atomic state transitions.

**Scenario D — Platform admin**

- Support, policy admin, IAM admin, and data decrypt rights are distinct permissions.
- Modifying sensitive permissions requires approval, expiry, and event logging.
- Break-glass has an incident purpose and post-event review.
- Do not let an overly broad cloud role read all data across every tenant by default.

### 29.4. Failure and recovery cases

- Policy/IdP unavailable: protected payments/exports follow safe-failure policy.
- Slow worker: must recheck whether delegation remains valid at execution time if required.
- Provider timeout: do not blindly retry to create duplicate transfers; reconcile state.
- IAM role revocation: test propagation across gateway, service, worker, and caches.
- Restore from backup: do not resurrect revoked roles/permissions.
- Feature flag mode switches: do not open permissions beyond approved policy.

### 29.5. Sample finding and remediation

**Finding:** API `GET /transfers/{id}` checks token and `TRANSFER_VIEW` role, yet the repository uses `findById(id)`. Tenant A users can read tenant B transfers if they know the ID.

**Risk:** cross-tenant disclosure/confidentiality violation; scope requires further evaluation across lists, exports, workers, and logs.

**Violated requirements:** `AUTHZ-TEN-001` and `AUTHZ-TEN-004`.

**Remediation:** server-side trusted tenant/resource mapping, resource authorization, tenant-scoped queries, check analogous paths, add regression tests, and define cache behavior.

**Verification:** valid token A, existing transfer B, request to exact fixed endpoint results in denial; no data/side effects; build/config and deployed version identified.

**Conclusion:** once retests pass, record "verified for paths and build stated in report"; do not extrapolate that all multi-tenant subsystems are safe without checking them.

## 30. Authorization evidence: decisions alone are not enough, prove enforcement

An evidence package should include:

1. **Scope:** system, environment, versions, entry points, resource types, tenants, and time window.
2. **Requirements:** approved IDs, owners, risk references, and policy baseline.
3. **Design:** trust boundaries, access matrices, policy data models, PEP coverage.
4. **Implementation:** repository queries, service checks, IAM/policy deployments, and reviews.
5. **Test results:** positive/negative/failure/concurrency cases and test oracles.
6. **Runtime config:** active policy version, workload identities, token validations, resource ACLs.
7. **Decision telemetry:** request/subject/resource/action, decision/reason/version.
8. **Enforcement telemetry:** actual HTTP, DB, storage, worker, or provider outcomes.
9. **Revocation and lifecycle:** access reviews, JIT expiry, stale-cache tests.
10. **Findings/limitations:** open gaps, exceptions, remediation, residual risk owner.

### 30.1. Sample event metadata

```json
{
  "eventType": "authorization_decision",
  "requestId": "req-example-19",
  "subjectRef": "subject-opaque-01",
  "resourceRef": "report-opaque-07",
  "action": "REPORT_EXPORT",
  "policyId": "AUTHZ-TEN-001",
  "policyVersion": "v3",
  "decision": "DENY",
  "reasonCode": "TENANT_SCOPE_MISMATCH",
  "enforcementResult": "NO_EXPORT_CREATED",
  "environment": "test",
  "buildRef": "sha-or-artifact-reference",
  "timestamp": "2026-01-01T00:00:00Z"
}
```

This is a **simulated record**, not real results. Logs must not contain raw access tokens, session cookies, private keys, full transaction payloads, or unnecessary PII. `subjectRef` and `resourceRef` must be protected to prevent unauthorized re-identification.

### 30.2. Decision vs. enforcement evidence

A PDP may return `DENY`, yet if a worker already created the file before receiving the decision, the requirement still fails. Reconcile decision logs against resource states, queue events, object creation, and external calls in negative tests.

### 30.3. Quality dimensions

- **Provenance:** who collected it, from which source/tool.
- **Integrity:** can the artifact be verified untampered?
- **Freshness:** matches the policy/build/config under evaluation?
- **Coverage:** which paths/actions/subjects/resources are covered?
- **Completeness:** which negative/failure routes are missing?
- **Reproducibility:** are test cases/preconditions available to repeat?
- **Confidentiality:** does the evidence itself expose sensitive data?
- **Independence:** do different sources verify distinct assumptions?

Never use a role-mapping screenshot in place of runtime authorization evidence across all paths.

## 31. Authorization-related nonfunctional requirements

Alongside permit/deny decisions, operational quality constraints are needed.

### 31.1. Latency and availability

- Policy evaluation time on critical requests.
- Timeout, retry, and circuit breaker behavior.
- Safe failure/restricted modes.
- Latency bounds on entitlement/revocation updates.
- Resilience when PDP/IdP is unavailable.
- Monitoring of authorization failures and error budgets.

Do not invent sourceless numbers. Owners must select **SLOs based on risk, load, and architecture**, then retain benchmarks/evidence.

### 31.2. Consistency

- Consistent policy versions across regions/instances.
- Attribute TTLs and invalidation.
- Decision cache keys must bind sufficient context.
- Atomic SoD/state checks per business requirements.
- Read, write, export, and async paths must share consistent policy semantics.
- Policy rollbacks must not accidentally reopen overly broad permissions.

### 31.3. Observability and audit

- Structured decision/enforcement events.
- Source/policy versions and reason codes.
- Alerts for deny anomalies, privilege changes, break-glass.
- Protected audit logs retained per policy with minimal access.
- No need to log raw credentials/PII to measure effectiveness.

### 31.4. Usability and legitimate access

Overly strict policies can block legitimate users, causing workarounds or shared accounts. Requirements should cover:

- Deny/challenge reasons informative enough to guide users without leaking details.
- Access request/approval flows with clear owners, SLAs, and expiries.
- Legitimate support/break-glass paths that do not become arbitrary bypasses.
- Accessibility and service availability impacts when step-up fails.
- Proper appeal/permission adjustment processes.

## 32. Cloud/SaaS and third-party authorization requirements

Applications routinely rely on resources outside their own codebase:

- IAM roles accessing KMS, DB, queues, object storage.
- SaaS admin consoles and service integrations.
- API tokens issued to payment providers.
- Webhook credentials and callback signatures.
- Cross-account/cross-project access.
- Data processors, support agents, and delegated access.

### 32.1. Shared responsibility

| Boundary | Provider may support | Organization must specify/verify |
| --- | --- | --- |
| Cloud IAM | Policy engine, roles, audit events | Who gets roles/actions/resources, review, and revocation |
| Object storage | ACLs, bucket policies, signed URLs | Tenant scope, token expiry, download authorization |
| KMS | Key permissions, audit | Key usage purpose, principals, separation of duties |
| SaaS | SSO/SCIM, access logs | Role mapping, offboarding, delegated admin |
| Message broker | Producer/consumer ACLs | Job integrity, tenant scope, and worker authorization |
| Vendor API | Client credentials and request identity | Least privilege, rate/limits, and provider impact |
| Managed DB | Database privileges, optional RLS | App object-level authorization and trustworthy tenants |
| CI/CD | Branch/environment protection | Who may modify policies, IAM, secrets, and deployments |

A provider's compliance report does not prove custom IAM policies in the customer's account are configured properly. Requirements must state provider/customer responsibilities and corresponding evidence.

### 32.2. Cross-organization access

Cross-tenant use cases such as support, delegated partners, or regulator access need dedicated requirements for purpose, authorization chains, data minimization, audit, expiry, and revocation. Never install a blanket super-admin bypass merely to simplify integration.

## 33. Change governance for authorization requirements

Any change to roles, policies, resource ownership, API actions, tenant models, or data must trigger requirement reviews.

Illustrative workflow:

1. **Change proposal:** what is changing and why.
2. **Impact analysis:** roles, resource types, trust boundaries, data flows, active sessions, async jobs.
3. **Risk reassessment:** new misuse/abuse cases.
4. **Requirement update:** ID, wording, priority, owner, and backward compatibility.
5. **Control allocation:** gateway, service, data, worker, cloud/third party.
6. **Test update:** positive/negative/failure/concurrency and regression.
7. **Approval:** business/data/security/risk owners per policy.
8. **Deployment and migration:** policy version rollout, role/entitlement migration, old tokens.
9. **Verification:** runtime enforcement, drift, monitoring, revocation.
10. **Evidence refresh:** update traceability, findings, and next review date.

### 33.1. Policy exceptions and risk acceptance

If a legacy API cannot yet support tenant-scoped policies, record:

- Requirement ID and concrete gap.
- Affected resources/data classes and exposure.
- Authorized risk owner.
- Evidenced compensating controls.
- Scope and expiration date.
- Remediation plan and review triggers.
- Release decision aligned with risk appetite.

**An accepted exception is not a met requirement.** Assurance reports must explicitly show failure/partial status alongside risk acceptance rationale.

### 33.2. Post-incident evaluation

A BOLA or privilege escalation incident is critical input to requirements. The organization must examine whether requirements were missing, implementation erred, test oracles were weak, or evidence drifted; then update mappings and inspect other systems sharing the same pattern.

## 34. Metrics and coverage controls for authorization requirements

| Metric | Meaning | Limitation |
| --- | --- | --- |
| % protected resources/actions with requirement IDs | Requirement coverage | Inventory may miss paths |
| % high-risk requirements with acceptance tests | Testability | Right test name does not guarantee right assertions |
| % negative tests traversing exact authorization boundary | Verification quality | Must verify preconditions and side effects |
| % policy changes with owner/approval/version | Governance | Approval alone does not prove runtime |
| % production PEPs enforcing the right policy version | Runtime coverage | PEP presence does not prove object-level control |
| Time from permission revocation to effective denial | Lifecycle effectiveness | Must measure by region/subject/action |
| Count of cross-tenant/privilege findings | Risk visibility | Low counts may reflect weak detection |
| % critical access paths untested | Residual gap | Requires a complete population |
| Count of privileged accounts lacking expiry/review | Privilege creep | Must categorize account/service exceptions |
| % open exceptions past expiry | Lingering risk | Accepted risk is not a pass |
| % evidence matching build/config/policy | Evidence freshness/provenance | Fresh does not automatically mean sufficient |
| Count of repeat incidents from the same authorization gap | SDLC feedback | Never use "zero incidents reported" as the sole gauge |

### 34.1. Defining the denominator

```text
Authorization Requirement Coverage =
  Protected resource-action pairs with approved,
  testable authorization requirements
  ---------------------------------------------------
  All inventoried protected resource-action pairs
```

If worker paths or admin APIs are missing from the inventory, coverage percentages will be inflated. Reports should publish populations, exclusions, update dates, testing methods, and missing evidence.

### 34.2. Do not optimize policy rule counts

Having many roles/rules does not imply better security. A simple policy covering every resource/action/context can outperform hundreds of unowned rules.

## 35. Roles in specifying and assuring authorization

| Role | Key decisions/responsibilities |
| --- | --- |
| **Product/Business Owner** | Permissions supporting business processes and invariants |
| **Data/Resource Owner** | Classification, ownership, permitted purposes, access approvals |
| **Security Architect** | Trust boundaries, policy model, requirement coverage |
| **IAM/Identity Team** | Identity sources, entitlements, provisioning, revocation |
| **Application Engineering** | API/service/DB/worker enforcement and tests |
| **Platform/Cloud Team** | KMS/IAM/storage/network controls and runtime configuration |
| **QA/AppSec** | Acceptance criteria, abuse cases, negative/failure tests |
| **SecOps** | Runtime anomalies, revocation monitoring, investigations |
| **Risk Owner** | Residual risk decisions and exceptions |
| **Internal Audit/Assessor** | Independent review of control evidence and coverage |
| **Vendor/Contract Owner** | Third-party access obligations, service scopes, and assurance |

No single team completes this alone. Requirement owners and control owners may differ; if no one is designated to approve access, runtime frameworks cannot solve governance problems on their own.

## 36. Common mistakes when writing authorization requirements

| Mistake | Why dangerous | How to improve |
| --- | --- | --- |
| "User must be logged in" instead of authorization | Does not stop BOLA/BFLA | Specify subject, action, resource, context |
| Listing only roles | Lacks owner/tenant/field/state | Permission matrices and resource rules |
| Mandating a specific annotation | Constrains implementation while missing the goal | Write expected outcomes + verification |
| Treating internal networks as trusted | Lateral movement, compromised services | Machine identities and explicit resource policies |
| Trusting client-supplied `tenantId` | Cross-tenant disclosure | Trusted subject/resource attributes |
| Testing only authorized users | Bypasses go undetected | Negative/abuse/failure tests |
| Cross-tenant testing against non-existent resources | False passes | Test with real existing fixtures/resources |
| Treating HTTP 403 as sufficient | Side effects may already have occurred | Assert DB/queue/object/provider state |
| Enforcing policy only at the gateway | Direct worker/storage/DB bypasses | Map all access paths |
| Failing to define role lifecycle | Privilege creep, stale sessions | Provision/review/revoke requirements |
| Unmeasurable "revoke immediately" | Unacceptable/unverifiable | Risk-based latency bounds |
| Treating MFA as authorization | Confuses AuthN and AuthZ | Check resource/action after MFA |
| Letting admins bypass everything | Uncontrolled blast radius | JIT, SoD, approvals, and scoped exceptions |
| Ignoring async and retries | Confused deputy, replay | Delegation, reauthorization, and idempotency |
| Missing state/SoD | Maker self-approves or alters approved content | State machines and relational checks |
| Ignoring field-level permissions | DTOs/exports leak PII | Explicit projections and purposes |
| Ignoring PDP failures | Fail-open | Safe-failure requirements |
| Not managing policy versions | Cross-environment drift | Versioned policies + runtime evidence |
| Using screenshots instead of verification | Lacks provenance/coverage | Code/config/test/runtime evidence |
| Assessing only design | Unknown if controls actually run properly | Design + operating effectiveness |
| Counting accepted exceptions as passes | Hides residual risk | Report exceptions/expiries separately |

## 37. Acceptance checklist for "Authorization Requirements"

### 37.1. Requirement content

- [ ] Does each requirement have ID, owner, scope, version, and risk reference?
- [ ] Does it state subject identities and trusted attribute sources?
- [ ] Does it state resource types, tenant/owner/classification, and state?
- [ ] Does it specify concrete actions, distinguishing read/view/export/approve/delete/admin?
- [ ] Does it specify context, purpose, step-up, device, or approval when relevant?
- [ ] Does it distinguish authentication from authorization?
- [ ] Does it specify exact permit/deny/indeterminate conditions and rule precedence?
- [ ] Does it cover default deny, complete mediation, and least privilege?
- [ ] Does it include SoD, state transitions, and ownership relationships when needed?
- [ ] Does it cover field-level/row-level permissions and data minimization?
- [ ] Does it define entitlement lifecycle, offboarding, and revocation bounds?
- [ ] Does it specify scope/expiry for privileged/JIT/break-glass permissions?

### 37.2. Architectural coverage

- [ ] Are API, data, worker, storage, admin, and integration access paths inventoried?
- [ ] Do alternate/bypass paths have equivalent requirements?
- [ ] Is trusted resource metadata fetched from server-side authorities?
- [ ] Is service-to-service authorization independent of bare internal network location?
- [ ] Do async jobs carry delegated scope and handle permission changes?
- [ ] Do decision/permission caches have TTL/invalidation/context binding?
- [ ] Do bulk/list/export/cached URLs obey tenant and field rules?
- [ ] When policy/identity sources fail, is unsafe default permit prevented?
- [ ] Have cloud/SaaS/vendor responsibilities and IAM policies been reviewed?

### 37.3. Verification and evidence

- [ ] Does each requirement have observable acceptance criteria?
- [ ] Are there positive and negative tests with accurate preconditions?
- [ ] Do tests distinguish AuthN failures from AuthZ failures?
- [ ] Is absence of unauthorized side effects verified on denial?
- [ ] Are there failure, stale policy, revocation, and concurrency tests?
- [ ] Is there evidence of runtime policy versions and enforcement points?
- [ ] Are test reports bound to the exact build/environment/region?
- [ ] Does evidence protect PII/secrets and carry provenance/integrity?
- [ ] Do findings/coverage gaps have severities, owners, remediation, and retests?
- [ ] Do exceptions have scope/expiry/risk owners without being recorded as passes?
- [ ] Are there review triggers when roles/tenants/data flows/services change?
- [ ] Do conclusions distinguish designed/implemented/verified/partial/failed?

Checklists help catch omissions, yet **do not replace risk assessments, threat models, business reviews, and technical testing**.

## 38. Practice exercises

**Exercise 1 — From aspiration to requirement.** Convert "The system must manage authorization strictly" into at least 5 requirement IDs with subject/resource/action/context, expected denial, and test oracles.

**Exercise 2 — Authentication vs. authorization.** API `GET /customers/{id}` requires a valid JWT yet returns any record by ID. Write the missing requirement and a negative test using a real customer of another tenant.

**Exercise 3 — Role matrix.** Design permissions for Maker, Approver, Auditor, Reconciliation, and Platform Support; distinguish read, create, approve, export, delete, and admin.

**Exercise 4 — Field-level.** A record contains status, phone, account number, and fraud reason. Specify which fields each role may receive, and cases disallowed from export.

**Exercise 5 — Maker–Checker.** A transfer creator also holds the approver role. Write dynamic SoD requirements, state preconditions, and tests for self-approval, altered amount, and concurrent approve/cancel.

**Exercise 6 — Stale tokens.** An employee switches teams, yet a token with old role claims remains valid. Specify revocation windows, session invalidation strategies, and actual measurement evidence.

**Exercise 7 — Multi-tenant export.** A worker receives a tenant ID inside a message from the API. Write requirements for trusted producer, tenant scope, allowed fields, expiry, integrity, retries, and direct object access.

**Exercise 8 — Policy outage.** The PDP is unresponsive. Classify read-only dashboards, PII exports, payment approvals, and password resets by verifiable safe-failure behavior.

**Exercise 9 — Policy as Code.** The requirement catalog has `AUTHZ-TEN-001`, yet runtime uses an older version. Specify policy deployment proof, drift monitoring, and integration tests.

**Exercise 10 — Admin exception.** A support engineer needs emergency access to view a tenant's metadata to investigate an incident. Write requirements for purpose, owner, approval, JIT, masking, expiry, audit, and post-review.

**Exercise 11 — BOLA test quality.** A test uses a wrong-audience token and a non-existent resource yet expects 403. Fix preconditions to prove the exact authorization boundary.

**Exercise 12 — Bulk endpoints.** A command exports 100 reports containing 99 tenant A reports and 1 tenant B report. Define all-or-nothing or partial policies, results, and no-leak conditions.

**Exercise 13 — Cache isolation.** Cache keys use only report ID, ignoring tenant/permissions. Write requirements for cache authorization, revocation, TTL, and testing with two differently privileged users.

**Exercise 14 — Third-party APIs.** A payment connector uses a service account permitted to modify all accounts. Specify workload identity, least privilege, permitted actions, and provider reconciliation.

**Exercise 15 — Evidence.** Draft an evidence dossier claiming "all download tickets are bound to subject/tenant/expiry", including tests, policy versions, deployed builds, logs, and limitations.

**Exercise 16 — Risk mapping.** Build a risk → objective → requirement → control → test → evidence matrix for cross-tenant reads, self-approvals, admin self-grants, and job replays.

**Exercise 17 — Reviewing an exception.** A legacy API does not yet support resource-scoped authz yet must run for 3 months. Write exception scope, compensating controls, expiry, risk owner, and retest criteria.

**Exercise 18 — Metrics.** A dashboard reports 100% of protected endpoints have AuthN. Explain why authorization coverage cannot be inferred and design a denominator by resource/action/access path.

**Exercise 19 — Privacy.** A data analyst may read aggregate reports yet may not view PII. Specify purpose- and field-level rules, tests, and audit.

**Exercise 20 — Assurance conclusion.** A requirement has YAML policy and passing staging tests, yet lacks production runtime evidence for workers. Draft an exact "verified in scope / partial / insufficient evidence" conclusion.

## 39. Conclusion

**Authorization requirements** are not merely a list of roles or a promise that "only authorized users may access." They are a set of **concrete, owned, and verifiable statements** about **subject, action, resource, context, conditions, lifecycle, and denial behavior**. Good requirements must address tenant isolation, ownership, least privilege, SoD, privileged access, machine identities, background jobs, revocation, failures, and data minimization. They separate **what must be guaranteed** from **which mechanism is chosen to implement it**.

In **SECURITY_SECURITY_ASSURANCE**, authorization is assured through a traceable chain: **risk/abuse scenario → objective → requirement → policy/control/PEP → positive, negative, concurrency, and failure verification → evidence matching build/policy/environment → findings, remediation, exceptions, and residual risk**. A valid token, a role in code, a checkmark in IAM, or a single HTTP 403 test never suffices to declare authorization works across all access paths. Valuable conclusions tell us **precisely what has been proven, what remains untested, and when reassessment is required**, sustaining continuous security assurance across development and operations.
