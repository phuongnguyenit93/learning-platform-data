# Access Control Requirements

## 1. Verification Objective and Scope

Access control determines which subject may perform which action on which resource, with which data and under what conditions. In an application, a successful login only confirms part of an identity; it does not grant permission to read every object, edit every field, or use admin features.

In the **Verification framework** chapter of module **SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS**, access control requirements must translate into measurable, verifiable specifications. Each rule must link to risks, identity sources, enforcement points, failure behaviors, and evidence for both permitted and denied cases.

After this lesson, learners should be able to:

- Model permissions across subject, action, resource, data field, tenant, and context.
- Distinguish controls at function, object, property, and service-boundary levels.
- Specify granting, changing, and revoking permissions plus cache/token impacts.
- Build verification matrices, select evidence, and uncover paths bypassing policy.
- Connect requirements with logging, governance exceptions, error handling, and recovery.

`AC-*` IDs, policy examples, and thresholds in this lesson are illustrative project requirements, not official clause identifiers. This lesson uses [OWASP ASVS](https://asvs.owasp.org/) as one framework source; when reconciling, record version, scope, and per-requirement outcomes rather than merely writing "authorization implemented."

## 2. Access Control Needs a Clear Decision Model

### 2.1. Decision Inputs

A conceptual decision can be described as:

```text
decision = authorize(subject, action, resource, context, policyVersion)
```

| Component | Details to Specify | Example |
| --- | --- | --- |
| Subject | User, service, process, or delegated principal | Employee A; export worker; partner app |
| Action | Concrete business operation | Read invoice; edit address; approve; export; grant access |
| Resource | Target object and relevant attributes | Invoice ID, tenant, owner, status, version |
| Context | Trusted attributes used in policy | Auth context, timestamp, device, or risk level if used by system |
| Policy | Rules and conflict resolution | Explicit grants, scope conditions, deny or challenge per contract |

An allow outcome may still carry obligations such as restricting returned fields, constraining queries, requiring audits, or supplemental verification. If policy returns a challenge/step-up, completing extra verification still requires re-evaluating permissions and resources; never automatically convert every challenge into an allow.

Attributes are useful only when their source and freshness are trusted. Client-sent `tenantId`, `role`, or `ownerId` do not automatically become security truth. IP/device context also needs verified sources; never trust arbitrary headers and label that adaptive control.

### 2.2. Roles, Attributes, and Relationships Can Work Together

RBAC can describe role-based permission groups, yet role names alone are often insufficient to decide access on specific objects. ABAC evaluates attributes of subject, resource, action, and environment; relationship models represent access via ownership, membership, or delegation.

For example: someone with role `invoice-reader` reads only invoices within their granted tenant and customer set, whereas support staff may need a separate time-bounded delegation. Never grant role `admin` cross-tenant access if policy does not state it.

[NIST SP 800-162](https://csrc.nist.gov/pubs/sp/800/162/upd2/final) is a reference on ABAC. Projects do not have to pick a single model label; what matters is that rules combining grants, conditions, and conflicts are clearly documented, implemented, and verified consistently.

## 3. Threat Model and Permission Layers

| Risk ID | Scenario | Consequence |
| --- | --- | --- |
| R-01 | Only hiding UI buttons while backend accepts admin operations | Functional privilege escalation |
| R-02 | Swapping IDs or paths to read/modify other resources | Horizontal access, BOLA/IDOR, data leak or loss |
| R-03 | Allowed to view object yet reads/modifies unauthorized fields | Sensitive property leak or mass assignment |
| R-04 | Tenant, cache, batch, or export not bound consistently | Cross-customer data boundary breach |
| R-05 | Intermediary service uses its own broad permissions instead of delegated rights | Confused deputy, privilege expansion across call chains |
| R-06 | Permissions changed yet token/cache/worker uses stale state | Actions post-revocation or on wrong resource state |
| R-07 | Faulty policy, concurrent updates, bypasses, or restores weaken controls | Unauthorized state, untraceable actions, recurring bugs |

Layers to check include:

- **Function:** may the subject invoke this action?
- **Object/data:** may the action execute on this specific resource?
- **Field:** which properties may be read, created, or modified?
- **Tenant/relationship:** does the resource lie within the granted boundary?
- **Context and lifecycle:** do conditions still hold at the moment permissions are used?

[OWASP API1:2023](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/) describes object-level authorization risks; UUIDs or unguessable IDs do not replace permission checks. [OWASP API3:2023](https://api-security.owasp.org/editions/2023/en/0xa3-broken-object-property-level-authorization/) distinguishes property-level read/write risks. An endpoint can be right at one layer while still failing at another.

## 4. Linking to the Verification Framework

Several reference points in [ASVS 5.0.0 V8 Authorization](https://github.com/OWASP/ASVS/blob/v5.0.0/5.0/en/0x17-V8-Authorization.md):

| Reference | High-Level Content |
| --- | --- |
| `v5.0.0-8.1.1` | Document functional and data authorization rules |
| `v5.0.0-8.2.1` | Enforce function-level authorization |
| `v5.0.0-8.2.2` | Enforce authorization on specific data |
| `v5.0.0-8.2.3` | Enforce field-level authorization |
| `v5.0.0-8.3.1` | Enforce at a trusted service layer |
| `v5.0.0-8.4.1` | Control cross-tenant interactions |

This table is a lookup pointer, not verbatim clause text or proof of full chapter compliance. The project requirements below must be evaluated per applicability and selected profile; logging, testing, recovery, or business-domain invariants may need extra requirements beyond these referenced items.

## 5. Policy Requirements and Enforcement Layers

### AC-01 — Have a Policy and Permission Matrix Sufficient for Review

**Requirement:** The project must document subjects, actions, resources, fields, tenants/relationships, and conditions altering decisions. Define grant/deny combination rules, defaults when no rule matches, and behavior when mandatory attributes are missing.

Do not let each endpoint invent its own interpretation of a role. Strong privileges like granting access, transferring ownership, approving, or bulk exporting need dedicated contracts. Policies need owners and versions to reconcile against code, configs, and tests.

Illustrative matrix for an invoice service:

| Subject | Scope | Action | Fields/Conditions | Decision |
| --- | --- | --- | --- | --- |
| Tenant A reader | Granted invoice A | Read | Public read field set for role | Allow |
| Tenant A reader | Ungranted invoice B | Read | Any protected field | Deny |
| Tenant A clerk | Draft invoice A in scope | Edit | Only permitted fields, cannot change tenant/owner | Per policy |
| Tenant A reader | Invoice A | Approve | Lacks approval permission | Deny |
| Export worker | Dataset delegated for task | Export | Valid actor/scope and active conditions | Per policy |
| Support operator | Specific tenant | Support action | Bounded, time-limited delegation exists | Per policy |

**Acceptance Criteria:** Reviews distinguish allowed vs. denied actions and data scopes without guessing from role names. The matrix does not assume users sharing a role have identical access to all objects.

### AC-02 — Identities and Decision Attributes Come from Trusted Sources

**Requirement:** Subject inputs must be authenticated prior to authorization use. Claims, relationships, states, and attributes used in decisions must have clear origin, freshness, and trust scope.

If users can select an active tenant, the server must verify tenant membership before establishing context. A `tenantId` in body/query is only a selection request, never self-granting membership. Proxy headers are trusted only within defined connection chains and proxy configs.

**Acceptance Criteria:** Spoofing roles/tenants/actors, using invalid tokens, or swapping context on direct backend paths grants zero access. Valid requests using legitimate identities and permissions continue working, avoiding overly broad deny-all fixes.

### AC-03 — Enforce Function-Level Permissions at a Trusted Layer, Deny by Default

**Requirement:** Every protected action must verify permissions before returning data or causing business effects. Never rely on UI hiding, client-side JavaScript, obscure paths, or merely having logged in. Cases lacking explicit permission must deny per policy.

Cover REST/GraphQL/RPC, admin endpoints, internal operations, and workers able to invoke the same capabilities. HTTP method or route permissions must bind to real actions; aliases, older API versions, or direct call paths must never bypass controls.

**Acceptance Criteria:** Subjects lacking permission cannot invoke functions across in-scope paths, even via crafted requests. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) is a reference for deny-by-default, least privilege, and enforcement placement; verifiers must confirm real behavior rather than only inspecting annotations.

### AC-04 — Enforce Object-Level and Actual Dataset Checks

**Requirement:** Permission to call a function does not grant access to every object it accepts. Each operation must scope resources by subject, action, and needed attributes/relationships. Do not compare only one ID against user ID when policy involves richer relationships.

Lists, search, pagination, totals, aggregates, downloads, and exports must be constrained to the same scope. Never load all data and let clients filter. For parent/child resources, verify real relationships and permissions on the accessed resource, not just permissions on a URL-declared parent.

Capabilities like signed download URLs can act as delegation if designed explicitly; when used, specify scope, lifetime, sharing, and revocation. Never treat them merely as "unguessable IDs so allowed."

**Acceptance Criteria:** Swapping IDs, mixing parent/child resources, adding unauthorized IDs in batches, and querying lists/exports leak or affect zero out-of-scope resources. Denied responses contain no protected data; error codes and existence disclosure match defined contracts.

### AC-05 — Specify Field-Level Read and Write Permissions

**Requirement:** For each resource/action type, define readable fields and modifiable fields. Both sets need not match and may depend on object state. Never serialize full entities or bind request bodies directly onto entities with privileged fields.

Attributes like `tenantId`, `ownerId`, `role`, `approvedBy`, `status`, or internal notes must follow actual policy. If operations disallow modifying them, exclude from update contracts or reject violating inputs per design; never assume safety because the UI omits those fields.

Illustrative policy example: PATCH on a draft invoice accepts only `customerReference` and `note`; sending `tenantId` or `approvedBy` must be rejected without partially updating business fields. Once finalized, edit permissions may differ and need separate tests.

**Acceptance Criteria:** Sending hidden/privileged fields, nested requests, state updates, and reads across serializers/exports do not bypass permissions. Prohibited fields never appear in responses or get persisted out of policy.

### AC-06 — Tenant Boundaries Exist on Every Data Path

**Requirement:** All multi-tenant operations must bind granted tenants at ingress and enforce matching data usage. Never let unverified client-selected tenants, unscoped shared caches, or unfiltered aggregates leak cross-tenant data.

Caches may include tenant/scope in keys, yet proper keys do not replace current permission evaluation when policy requires it. Object storage, download links, search indexes, and message queues also need policies and owners, not just primary database tables.

Cross-tenant support or admin actions, if business requires them, must be explicit scoped and conditioned permissions, never a check-skipping branch whenever an admin role appears.

**Acceptance Criteria:** Use at least two tenants, warm caches with an authorized actor, then invoke as an unauthorized actor. Check lists/counts, exports/files, and backing stores in scope; never conclude compliance from a single detail endpoint.

## 6. Permissions Across Service Chains and Resource Lifecycles

### AC-07 — Delegation Must Not Be Replaced by Broad Intermediary Privileges

**Requirement:** Distinguish the calling service's identity from the principal it acts on behalf of. For user-initiated actions, effective permissions must stay within the scope delegated for that action/resource rather than borrowing the service account's full rights for every request.

Context propagation must be authenticated and bounded by audience, purpose, and lifetime per chosen mechanism. Never trust client/producer-supplied `onBehalfOf`, roles, or tenants in request bodies. Nor forward tokens to services outside valid audiences; dedicated token exchange, assertions, or delegation mechanisms may be needed.

Workers executing system-level tasks may use their own service permissions if policy states so. That differs from workers running user-requested exports: task records need origin, data scope, and rules when requester permissions change prior to execution/download.

**Acceptance Criteria:** Low-privilege users cannot use intermediary APIs or queues to read inaccessible data. Swapping actors, targets, or task scopes grants no extra privilege; legitimate system tasks still execute under their documented policy.

### AC-08 — Permission Changes and Revocations Take Effect Per Contract

**Requirement:** Specify effective timing for permission grants/revocations, membership, delegation, and resource states. Effective cutoffs must be clear for new requests, active sessions, caches, queued jobs, and long-lived connections like WebSockets.

If permissions sit inside self-contained tokens or caches, add mechanisms keeping decisions accurate per chosen requirement: current permission source, versioning/invalidation, or verifiable alternatives. Never treat an unexpired token as proof permissions were not revoked. When policy allows latency bounds, record units, measurement anchors, scope, and residual risk.

When reconciling against `v5.0.0-8.3.2`, read exact effectiveness conditions and compensating controls. Never replace immediate update requirements with an arbitrary TTL and report passing; post-read detection and rollback cannot undo leaked data.

**Acceptance Criteria:** Revoke permissions then probe with old tokens/sessions, cache hits, pending jobs, and long connections. Outcomes match applicable contracts with timestamped proof; unmet or unchecked parts must not be hidden by asking users to manually log back in.

### AC-09 — Admin and Sensitive Contexts Have Additional Controls

**Requirement:** Admin privileges must be explicit per function/resource, never relying solely on network location or VPN traversal. If policy uses step-up auth, device, time, or contextual risk, document attribute sources, thresholds, allow/challenge/deny actions, and re-evaluation points.

Completing MFA does not grant editing rights on out-of-scope resources. Support accounts, impersonation, and emergency break-glass access need original identity, scope, rationale, expiration, and audit. Never share one all-powerful on-call account destroying traceability.

Context policies must not be checked only at login if the profile mandates continuous in-session checks. State which changes halt access or trigger re-evaluation instead of assuming initial session trust holds throughout.

**Acceptance Criteria:** Clients on internal networks lacking privileges are still denied; completed challenges with wrong tenants remain disallowed. Expired special sessions or exceeded scopes cease working even if login cookies remain valid.

### AC-10 — Decisions Bound to Operations, Safe Failure Handling

**Requirement:** For sensitive state transitions, permission conditions and resource properties must remain true at execution time per contract. Never assume separate read–check–write sequences are atomic under concurrent edits or mid-flight permission revocations.

Transactions, resource versions, conditional updates, or architecture-appropriate coordination may be needed. If policy service and database are separate, clarify gaps and controls; calling an `authorize` helper before a write does not create cross-system transactions.

When mandatory permissions cannot be determined due to policy/context faults, normal flows must not fail open to allow. Cached decisions apply only while policy-valid, never merely because the primary source errored. Responses may deny or return temporary errors per contract; never return protected data before reporting errors.

**Acceptance Criteria:** Mutate owner/state or revoke permissions mid-flight in a sandbox alongside policy source faults. Never violate specified invariants; partial actions leave traces and proper handling without treating undo as erasing data read leaks.

## 7. Logging, Evidence, and Recovery

### AC-11 — Audits Suffice to Determine Decisions Without Leaking Secrets

**Requirement:** Specify logged events for significant allow/deny decisions, permission changes, delegation, impersonation, and break-glass access. Events should distinguish original subject, executing service, action, resource scope, decision, reason code, and policy version where useful.

Minimal event example:

```json
{
  "event": "authorization_denied",
  "subjectRef": "user-lab-A",
  "executorRef": "export-service",
  "action": "invoice:export",
  "resourceScopeRef": "scope-lab-042",
  "policyVersion": "invoice-policy-7",
  "reason": "outside_delegated_scope",
  "requestId": "req-lab-042"
}
```

Never log tokens, cookies, secrets, or sensitive resource contents to explain denials. Audit IDs and metadata may also require classification, read permissions, and retention; avoid exposing detailed internal reasons in public responses that leak existence/permission details.

[OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) supports event content design and protection. If auditing is mandatory for an operation, define behavior when logging fails; never ad hoc allow or halt everything without a contract.

**Acceptance Criteria:** Trace sensitive actions back to original subjects and actual decisions; denied events leak zero canary secrets. Actors authorized only to execute business ops cannot alter/delete audits outside designed permissions.

### AC-12 — Verify Full Scope and Preserve Policies Across Changes/Recovery

**Requirement:** Every requirement has an owner, method, and scope-aligned evidence. Combine policy/architecture/code/config reviews and behavioral tests at the right layers; never use endpoint scans or one mocked unit test to declare full control compliance.

When modifying policies, schemas, serializers, caches, proxies, or service identities, assess impact on permissions and regression suites. Exceptions record scope, owner, compensating controls, and expiration. Never mark N/A simply for lacking test accounts or permission-source access.

Rollbacks/restores must reconcile permissions, memberships, delegations, and effective configs so revoked grants do not silently resurrect outside valid decisions. If incidents require break-glass paths, keep identity, limits, and audits; never replace policies with system-wide wildcards.

**Acceptance Criteria:** Evidence binds to exact source/artifact/config/policy and deployment state; missing evidence stays visible. Change/recovery drills never silently revive old grants or erase decision history.

## 8. Permission Specification and Enforcement Point Templates

### 8.1. A Measurable, Verifiable Requirement

Example for reading an invoice:

```yaml
requirementId: ORG-AC-INVOICE-READ-01
policyVersion: invoice-policy-7
actor: Validly authenticated subject
action: invoice:read
resource: Invoices within granted tenant and relationships
readableFields:
  - id
  - publicReference
  - totalMinor
  - currency
denyConditions:
  - Missing action permission
  - Resource outside granted tenant or relationships
  - Mandatory context unverifiable
failureBehavior:
  - Deny per API contract
  - Return no protected fields or create unauthorized side effects
verification:
  - Review context sources, policy, and enforcement points
  - Test authorized, unauthorized, swapped ID, cross-tenant, and cache hit
  - Inspect responses, related states, and policy-compliant audits
ownerRole: Invoice service security owner
```

This is a contract template, not an executable policy engine. Projects must add exact data conditions, error states, covered API/export paths, and permission validity contracts. Internal IDs must link to relevant framework clauses if used in assessments.

### 8.2. Read Flow with Object and Field Permissions

```text
readInvoice(request):
    subject = requireVerifiedSubject(request)
    action = trustedActionForThisOperation()
    input = parseRequestWithinLimits(request)

    scope = deriveAuthorizedTenantAndRelations(subject, action)
    require scope is established under current policy

    resource = loadInvoiceWithinScope(input.invoiceId, scope)
    require resource exists under the endpoint contract

    decision = evaluatePolicy(subject, action, resource, trustedContext)
    require decision permits this operation

    result = mapOnlyReadableFields(resource, decision)
    recordAuditIfRequiredWithoutSecretValues()
    return serializeSafeResponse(result)
```

Pseudocode expresses responsibilities, not guaranteed safety of a concrete implementation. Query filtering, object decisions, and field mapping must coordinate so data does not leak via responses, exceptions, logs, or caches. For writes, preserve permission/state conditions at update time per `AC-10`.

Implementations may use middleware, interceptors, policy engines, repository scopes, or row-level security. Verifiers must know which layer enforces what and which paths might bypass it. Decisions inside clients or policy engines whose outputs the app fails to enforce do not meet the objective.

```mermaid
flowchart LR
    C[Consumer] --> E[Trusted service layer]
    E --> P[Policy decision]
    A[Trusted-source attributes and policy] --> P
    P --> E
    E --> D[Scoped data access]
    D --> F[Field and side-effect restrictions]
    F --> C
    E --> L[Protected audit]
```

## 9. Traceability Matrix of Requirements and Framework

Mappings below are lookup pointers needing source text verification, not claims that internal requirements fully replace standard clauses.

| Requirement | Risks | Related References/Groups | Primary Evidence |
| --- | --- | --- | --- |
| AC-01 | R-01, R-03 | ASVS 5.0.0: 8.1.1, 8.1.2 | Owned policy and function/object/field matrix |
| AC-02 | R-02, R-04 | Project identity and attribute-source baseline | Valid context, spoofing grants no access |
| AC-03 | R-01 | ASVS 5.0.0: 8.2.1, 8.3.1 | Controls at trusted layer covering real call paths |
| AC-04 | R-02 | ASVS 5.0.0: 8.2.2 | IDs, relationships, lists/batches/exports properly scoped |
| AC-05 | R-03 | ASVS 5.0.0: 8.1.2, 8.2.3 | Readable/writable fields and stored/response states |
| AC-06 | R-04 | ASVS 5.0.0: 8.4.1 | Multi-tenant, cache, storage, and related channel tests |
| AC-07 | R-05 | ASVS 5.0.0: 8.3.3 where applicable | Original identity and delegation scope across services |
| AC-08 | R-06 | ASVS 5.0.0: 8.3.2 where applicable | Effectiveness contract, stale permission/token/cache/job tests |
| AC-09 | R-01, R-07 | ASVS 5.0.0: context group and 8.4.2 where applicable | Admin privileges, context sources, and special sessions |
| AC-10 | R-06, R-07 | Project state invariants and failure policy | Concurrency, policy fault, and conditional update tests |
| AC-11 | R-07 | Project logging/audit requirement set | Events with subject/decision, zero secret leaks |
| AC-12 | R-07 | Verification profile and change governance | Version-bound evidence, regressions, and recovery drills |

If the target level or scope excludes a clause, the profile must still address identified project risks. Conversely, once a clause is selected, never lower criteria just because the control is hard to test. Separate PASS, FAIL, unverified, and justified N/A.

## 10. Acceptance Test Suite

Execute in a sandbox with synthetic identities/resources and narrow permissions. Fixtures must confirm resources exist, actors hold proper context, and permitted cases pass via the exact functioning path. Never treat `404` from missing data or `401` from broken token setup as passing object-authorization evidence.

[OWASP Authorization Testing Automation](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Testing_Automation_Cheat_Sheet.html) is a reference for automating permission matrices. The matrix below is an illustrative design needing concretization per real policy.

| ID | Setup | Pass Condition |
| --- | --- | --- |
| T-01 | Actor with valid permissions, scope, and field set | Valid op succeeds, returning/writing only allowed data |
| T-02 | Missing identity or forged role/tenant context | No access granted; auth/deny behavior matches contract |
| T-03 | Reader invokes admin function via crafted request | Denied server-side regardless of UI |
| T-04 | Swap object ID to same-role resource outside granted relationships | No out-of-scope read/update/delete |
| T-05 | Mix parent/child or add unauthorized IDs in batch | Real relationships and per-item/contract outcomes checked without leaking forbidden objects |
| T-06 | List/search/count/aggregate/export with unauthorized resources | No out-of-contract content or aggregate leakage |
| T-07 | Read request for valid object containing sensitive internal fields | Only permitted fields output across serializers/exports |
| T-08 | PATCH adding `tenant`/`owner`/`approvedBy` or non-editable fields | Prohibited fields unwritten; no out-of-contract partial updates |
| T-09 | Resource transitions from draft to locked state | Field/action permissions shift per current policy |
| T-10 | Two tenants, cache warmed by actor from other tenant | Unauthorized actor receives zero cached data or out-of-scope links/files |
| T-11 | Aliases/old API versions, GraphQL/RPC, or direct backend | Controls unbypassed on all in-scope paths |
| T-12 | Over-privileged intermediary service receives low-privilege request | Broad intermediary rights cannot bypass delegation |
| T-13 | Tamper actor/tenant in message or fetch job results as another actor | Self-asserted context untrusted; tasks/results stay scoped |
| T-14 | Revoke permissions then reuse old tokens/sessions/caches/jobs/WebSockets | Enforcement matches contract and selected requirements, discrepancies unmasked |
| T-15 | Client on VPN/internal network lacking admin permissions | Still denied; network location never sole basis |
| T-16 | Step-up completed for wrong resource, or emergency session expired | No access granted beyond scope/expiration |
| T-17 | Mutate owner/state or permissions between check and write | Invariants upheld via specified concurrency mechanisms |
| T-18 | Policy service/context source fails | No fail-open allow; caches used only while policy-valid |
| T-19 | Deny/error branches with canary secrets and resource info | Responses/audits/logs leak zero prohibited values, traced per contract |
| T-20 | Operator tries modifying unauthorized policy/permissions or deleting audits | Controlled; remaining special privileges stay scoped and monitored |
| T-21 | Restore old permission/config data or roll back application | No revival of grants/weak controls outside valid decisions |
| T-22 | Missing evidence, skipped tests, or report from another version | Requirement never marked verified PASS |

For async ops, observe completion checkpoints/states with finite timeouts rather than briefly sleeping and seeing no event. Legitimate side effects like audits must be distinguished from prohibited business operations.

## 11. Applied Scenario: Export Using Over-Broad Privileges

A portal lets users view invoices only in their own tenant. Detail APIs check permissions properly, yet export accepts an ID list and sends it to a worker whose service account reads the entire database. The worker trusts `tenantId` inside the request-supplied message and creates download files keyed solely by job ID.

Risks appear at three boundaries: `AC-04/AC-06` demand object and tenant scoping; `AC-07` demands task delegation scoping; `AC-04` also applies upon downloading results. Proper checks on the detail endpoint do not protect this export path.

Design-fix requirements must specify trusted context sources for jobs, resource-set bounds, worker permissions, and re-check policies per contract at execution/download. Never just make job IDs UUIDs or hide the export button. Tests use a tenant A actor supplying out-of-scope IDs, tampering with sandbox messages, revoking permissions before run, and downloading files as another actor.

Evidence must cover requests, exported data, file-target permissions, and audits showing original subjects. When exposure is discovered, address exposed exports/links and actual impact per runbook; deleting job records does not recall already downloaded copies.

## 12. Self-Check Questions

1. An endpoint checks roles yet accepts any object ID. Write object-level requirements and acceptance cases for horizontal access.
2. Users can read an entity yet cannot edit `owner`/`tenant` fields. Specify separate readable/writable sets and behavior when requests carry forbidden fields.
3. Cache keys include tenant, yet user permissions were just revoked. What contracts and evidence keep caches from serving stale allows against policy?
4. Workers use a strong service account acting for users. How do you preserve original identity and delegation without forwarding tokens to wrong audiences?
5. Policy service fails temporarily or permissions change between check and write. Describe failure behavior and invariant preservation beyond a single `authorize` call.
6. An assessment tested only the detail API and marked the entire access control chapter PASS. How must scope, evidence, and result presentation be fixed?

Each answer should connect **risk → policy by subject/action/resource → enforcement points → permission lifecycle → verification evidence → logging and recovery**. This chain turns access control requirements into evaluable controls across the development lifecycle rather than a mere role or annotation in code.
