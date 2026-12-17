# Verifying Least Privilege — Checking the Principle of Least Privilege

## 1. Why Must We Verify Instead of Simply Claiming "Least Privilege Was Granted"?

**Least privilege** requires that every user, workload, process, or component holds only the permissions necessary for approved tasks, on appropriate resources and under appropriate conditions, for the necessary duration. It is a design principle, yet its practical value depends on the ability to **prove the policy is enforced properly**.

For example, an invoice export service only needs to read invoices for the tenant currently being processed. However, the account running the service holds `database.admin` and access to all object storage for "operational convenience." An architecture doc stating "the service uses RBAC" does not prove the system achieves least privilege. Reviewers must inspect **granted permissions**, **actual call paths**, **effective permissions after policy combination**, and **behavior on out-of-scope access attempts**.

This lesson belongs to the **Verification** chapter of the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module. The module objective is to apply least privilege, secure defaults, defense in depth, and fail-secure error handling; identify trust boundaries, reduce attack surface, and evaluate architectural decisions before deployment.

After this lesson, learners can:

- Specify precisely **who can do what to which resource, under what context, for how long**, rather than checking role names alone.
- Distinguish **static policy review**, decision simulation, **negative integration tests**, data-plane controls, and runtime evidence.
- Verify permissions for users, service accounts, APIs, databases, message consumers, CI/CD, secrets, and cloud environments.
- Design allow/deny matrices covering **cross-tenant access**, BOLA/IDOR, confused deputy, mass assignment, privilege escalation, and expired grants.
- Evaluate security invariants and **fail-secure** error handling even when tokens, PDP, cache, queues, or rollbacks fail.
- Document findings with owners, evidence, priority, and closure criteria.

> **Claiming "least privilege" is only a hypothesis.** Good evidence shows both that a legitimate task still works **and** that an over-privileged task is blocked where real effects can occur.

## 2. Defining Permissions Across Five Dimensions

A useful verification model views authorization as a relation:

\[
\mathrm{Permit}(s, a, r, c, t)
\]

Where:

- **Subject (s):** verified user, service account, workload identity, or principal.
- **Action (a):** specific operation, such as `document.read`, `invoice.refund`, `kms.decrypt`, `artifact.publish`.
- **Resource (r):** specific resource or resource group, such as an invoice, bucket, key, tenant, or data row.
- **Context (c):** environment, tenant, owner, device, delegation scope, relationships, and request conditions.
- **Time (t):** token/delegation expiration, access window, or permission state after revocation.

**A policy satisfies least privilege for a use case** when it permits only the approved set of necessary actions, denies actions outside that set, and the actual implementation maintains this boundary. That **does not mean** every call in the system must hit a central PDP or every permission must be a specific string in RBAC.

### 2.1. Over-Broad Scopes Commonly Missed

| Dimension | Over-Broad Privilege | Testable Target Scope |
| --- | --- | --- |
| Subject | Sharing one admin account across all jobs | Each workload has its own identity and clear owner |
| Action | `*` or `write:*` for a read-only service | Only `invoice.read` and genuinely needed actions |
| Resource | `all-tenants/*` or every bucket | Exact tenant, project, prefix, or approved resource |
| Context | Trusting client-supplied `tenant_id` | Tenant and grants verified from trusted sources |
| Time | Long-lived credentials with no expiry | Short-lived, JIT, or periodically reviewed/revoked credentials |
| Data scope | Permission to read entire record when needing one field | Projection covering only required columns/fields |
| Network | Service calls any internal API or arbitrary Internet egress | Only permitted services/destinations |
| Delegation | Service can grant privileges higher than caller's | Delegated authority is bounded and conditioned |

**Example:** `s3:GetObject` looks "read-only," yet applied across **all buckets** it remains overly broad. Conversely, a `reader` role might include `export_sensitive_dataset` if misconfigured. **Never evaluate by role name; trace effective permissions and business impact.**

### 2.2. Invariants Instead of Disconnected Rule Lists

For a multi-tenant document management platform, you can state:

1. A principal in tenant A cannot read or modify tenant B data unless a **valid cross-tenant grant** applies under explicit policy.
2. A viewer cannot alter `owner_id`, `visibility`, or sharing permissions via crafted requests or events.
3. Workers may only execute tasks with valid business intent; broad service account permissions must not override user-level decisions.
4. Consumers reprocessing messages do not resurrect revoked permissions outside approved conditions.
5. When policy sources, tenant metadata, or authentication evidence are missing, sensitive operations are not self-authorized.

These statements must **hold across every entry point**: REST, gRPC, queues, batch jobs, admin consoles, and exports.

## 3. Scoping Verification Before Writing Tests

Testing without an inventory often verifies the main endpoint while missing bypass paths. First, construct a **map of principal → entry point → protected resource → enforcement point**.

```mermaid
flowchart LR
    U["User / client"] --> GW["API Gateway"]
    GW --> API["Document API / Domain PEP"]
    API --> DB[("Tenant database")]
    API --> Q["Job queue"]
    Q --> W["Export worker / PEP"]
    W --> OS[("Object storage")]
    CI["CI/CD workload"] --> REG["Artifact registry"]
    CI --> CLO["Cloud IAM"]
    API --> KMS["KMS"]
    W --> KMS
    PDP["Policy engine + verified context"] -.-> API
    PDP -.-> W
```

Mark on the diagram:

- **Entry points** and who controls them: external client, partner, automated job, operator, administrator, or broker message.
- **Where identity** is verified, by which token/credential, and whether it gets converted into self-asserted headers across services.
- **Where side effects occur**: API DB writes, worker file creation, cloud IAM grants, CI artifact publishing.
- **Which control points** have sufficient context to block operations: gateway, domain service, database row-level security, broker ACL, egress gate.
- **Failure cases**: dependency timeout, stale policy cache, expired token, rollback environment, or records missing tenant metadata.

### 3.1. Inventorying Entities and Permissions

Minimum review inputs:

| Group | What to List | Verification Questions |
| --- | --- | --- |
| Users | Roles, groups, grants, tenants, privileged accounts | Who has standing access, who only needs task-based access? |
| Services/workloads | Identities, token audiences, credentials, service calls | Are credentials shared across services/environments? |
| Machines/CI | Runners, bots, publish/deploy roles, secrets | Can untrusted PRs obtain release tokens? |
| APIs | Methods, routes, actions, resource IDs, and versions | Does v1 enforce the same permissions as v2? |
| Databases | Users/roles, schemas, tables, row/column access | Can the app only read its scoped tenant? |
| Storage/secrets | Buckets/prefixes, KMS keys, secret paths | Are there wildcards or excess list/read privileges? |
| Async | Topic/queue ACLs, producers, consumers, replay | Can forged or old messages trigger effects? |
| Admin | Break-glass, support console, audit/log viewers | Can they self-grant privileges or access out-of-scope data? |

Do not inventory only permissions appearing directly in code repos. Permissions can come from **group membership, resource policies, role assumption, trust policies, inherited grants, service account bindings, permission delegation, and out-of-band configuration**. Determine how the platform computes effective permissions.

### 3.2. Trust Boundaries That Must Appear in Test Cases

Commonly overlooked boundaries:

1. **Client → API:** attackers can alter IDs, role headers, enums, or JSON payloads.
2. **API → worker:** an authenticated API call does not guarantee stale messages still retain authorization.
3. **Worker → database/storage:** workloads with broad technical access can read multiple tenants.
4. **CI → cloud production:** code running from PRs or installed dependencies can access unneeded tokens.
5. **Admin/support → customer data:** internal tools still require explicit policies and auditing.

## 4. Turning Business Requirements into a Permission Matrix

Before writing policies, describe **valid tasks** and **tasks that must be denied**. Document system example:

| Principal | Action | Resource/Context | Target Outcome | Reason |
| --- | --- | --- | --- | --- |
| Tenant A Viewer | `document.read` | Tenant A document, shared with viewer | Allow, allowed fields only | Needed for reading |
| Tenant A Viewer | `document.update` | Same document | Deny | Viewers do not edit |
| Tenant A Viewer | `document.read` | Tenant B private document | Deny | Tenant isolation |
| Tenant A Editor | `document.update` | Granted tenant A document, unlocked | Scoped Allow | Needed for editing |
| Tenant A Editor | `document.grant_admin` | Any document | Deny | Cannot self-escalate |
| Export worker | `object.write` | Prefix belonging to approved job, bounded TTL | Conditional Allow | Export authorized data only |
| Export worker | `object.read` | Production backup bucket | Deny | Unneeded for export |
| CI PR job | `test.execute` | Sandbox without production secrets | Allow | Needed for testing |
| CI PR job | `artifact.publish_production` | Production registry | Deny | Untrusted PR |
| Release workflow | `artifact.publish_production` | Artifact built from protected branch and approved | Conditional Allow | Controlled release |

**The matrix is a test oracle**, not evidence by itself. Reviewers must ask: are operations omitted from the matrix **denied by default**? If exceptions or cross-tenant sharing exist, what conditions suffice to permit them and where is evidence kept?

### 4.1. Checking Both Direct Grants and Derived Permissions

Many systems use RBAC, ABAC, ReBAC, or a hybrid. For instance, someone with the `support` role may read a document "when holding a valid ticket and within the handling window." Effective permission simultaneously depends on **role + ticket + purpose + resource + expiry**; checking only the `support` name would be too broad.

Inherited grants must be analyzed:

- Can a member role be added by another group?
- Can users modify attributes used in ABAC themselves?
- Can sharing/delegation relationships be created by insufficiently privileged users?
- Are environmental conditions (IP, workload identity, device posture) verified at a trusted source?
- Do deny/allow rules combine according to platform semantics?

## 5. Verification Layers: Why More Than One Scan Is Needed

| Layer | Question | Value | Limitation |
| --- | --- | --- | --- |
| **Policy static review** | Do rules have wildcards, broad scopes, or risky trust policies? | Finds excess privilege pre-deploy | Does not prove code execution paths are right |
| **IaC/config validation** | Do deployed roles/bindings match design? | Detects config drift | Does not reveal runtime perms or code bypasses |
| **Decision simulation** | What allow/deny results does the engine produce for given inputs? | Checks policy logic | May miss real resources or side effects |
| **Integration negative tests** | Are over-privileged operations blocked at real entry points? | Proves system enforcement interaction | Depends on entry-point coverage and test state |
| **Data-plane verification** | Do DB/storage/cloud deny even if the app has bugs? | Defense in depth | Requires representative identities and data |
| **Runtime observation** | Which permissions are used, which grants are unneeded? | Surfaces rare privileges and standing excess | Unused in logs ≠ unnecessary |
| **Adversarial/fault tests** | Do retries, replays, stale policies, PDP errors fail securely? | Catches failure-flow bypasses | Must be isolated to avoid harming production |

A `viewer → 403` test is insufficient if the viewer can still query the database directly or call `/api/v1/export`. A "no wildcards" policy scan also fails to prove least privilege when resource selectors or inheritance are misconfigured.

### 5.1. Three Criteria for Complete Proof

For a finding to be marked verified, there should be:

1. **Intent evidence:** description of needed privileges approved by an owner, linked to business goals.
2. **Configuration evidence:** effective permissions in the target environment match intent, without unintended inheritance or bypasses.
3. **Behavior evidence:** valid tasks succeed and over-privileged operations are denied, **with no unauthorized side effects**.

If any criterion is missing, mark **unverified** rather than defaulting to PASS.

## 6. Inspecting Effective Permissions and Grant Sources

A principal may have multiple policies applying at once. For example, a user group grants read access, a resource policy allows sharing, an organization applies guardrails, and a role session lasts 15 minutes. You cannot infer the outcome from a single standalone policy JSON.

**Review process:**

1. Trace identity provenance: user/workload and allowed role assumptions/sessions.
2. List relevant **identity policies, resource policies, group grants, boundaries/guardrails, and explicit denies**.
3. Determine how the platform combines policies: intersection, union, deny precedence, inherited allows, conditions, wildcards, or scopes.
4. Evaluate against **specific resources** and realistic context, not just "simulate all permissions."
5. Inspect role trust/assume policies: who can assume powerful roles, via what mechanism, with what environment limits and expiry?
6. Run both **allowed commands** and **prohibited commands** using representative test principals/credentials in an isolated environment.

### 6.1. Example of an Intentional Policy

The example below is **pseudoconfiguration**, not a literal config for any specific IAM provider:

```yaml
role: invoice-export-worker
identity_source: approved-workload-identity
environment: production
allow:
  - action: invoice.read_for_export
    resource: invoice/<verified-tenant-id>/<approved-job-id>
    conditions:
      - job.state == APPROVED
      - job.expires_at > now
  - action: object.write
    resource: exports/<verified-tenant-id>/<approved-job-id>/*
    conditions:
      - bucket == private-export-bucket
deny:
  - action: identity.admin
    resource: "*"
  - action: storage.read_backup
    resource: "*"
default_effect: deny
```

The policy expresses **intent**. To prove security, verify that `verified-tenant-id` actually comes from a protected identity/context, `approved-job-id` cannot be arbitrarily supplied by the caller, and deny rules are applied by the engine in the proper order. If the policy engine does not understand syntax or a condition, never interpret it as allow.

### 6.2. Wildcards and Unused Permissions

Not every wildcard is automatically wrong. A workload might need to read all resources inside an identified narrow prefix, and an organization might grant conditional broad permissions. However, wildcards must be **justified by real scope**, accompanied by tests covering out-of-prefix/cross-tenant cases and a re-evaluation schedule.

Permissions "unused in 90 days" are a **signal to review**, not automatic proof of excess: an incident recovery privilege may rarely be used yet remain necessary with controlled activation. The goal is removing unneeded permissions **while** avoiding breaking legitimate recovery capabilities.

## 7. Verifying Least Privilege at API and Domain Services

APIs typically perform two checks:

- **Authentication:** identifies the principal and ensures token/session matches issuer, audience, expiry, signature, or related conditions.
- **Authorization:** checks whether the principal can execute the action **on the specific resource**; including tenant, owner, state, purpose, and field scope.

A Gateway validating a token does not prove the domain service achieves least privilege. For example, `GET /invoices/{invoice_id}` must prevent tenant A users from guessing tenant B invoice IDs (**BOLA/IDOR**).

### 7.1. Control Pattern on Resource Read Paths

Pseudocode:

```python
def get_invoice(request):
    principal = verified_principal(request)  # Do not read role/tenant from raw headers
    if principal is None:
        return unauthorized()

    invoice_id = validate_invoice_id(request.path.invoice_id)
    meta = invoice_repo.get_auth_metadata(invoice_id)  # Trusted internal source
    if meta is None:
        return safe_not_found()

    decision = authorizer.decide(
        principal=principal,
        action="invoice.read",
        resource_id=meta.id,
        resource_tenant=meta.tenant_id,
        classification=meta.classification,
    )
    if not decision.valid_allow:
        return safe_denial()  # Policy chooses 403/404 to prevent enumeration

    # Enforce both tenant scope and field projection.
    invoice = invoice_repo.get_projected(
        invoice_id=meta.id,
        tenant_id=decision.allowed_tenant,
        fields=decision.allowed_fields,
        expected_version=meta.version,
    )
    if invoice is None:
        return safe_conflict_or_reauthorization()

    return serialize_allowed_view(invoice)
```

**Test conditions:** use two principals from different tenants with similar documents, valid and invalid documents, viewer/editor roles, locked resources, and invalid tokens. Check **list, detail, download, search, export, and batch** paths; one secure endpoint does not compensate for another missing checks.

### 7.2. Mass Assignment and Field-Level Write Permissions

If an invoice update request contains `{"description":"...", "owner_id":"other-user", "approved":true}`, the system must accept only fields the actor is permitted to edit. Never deserialize JSON straight into entities containing server-managed fields like `owner_id` or `approved`. **Field-level write permission** is part of least privilege; do not check only whether the user has general `invoice.update` permission.

### 7.3. Privileges Where Side Effects Occur

When an API accepts work that a worker executes later, a domain PEP at the API is insufficient if messages can be replayed, forged, or permissions change. The worker must verify provenance, intent, tenant, validity window, and policy at execution time per the accepted authorization model; never trust `"role": "admin"` strings inside messages.

## 8. Verifying Permissions at Database, Storage, and Service-to-Service

### 8.1. Database

Testing must answer:

- Does the application connection hold only required schema/table permissions? Does it hold DDL privileges, superuser rights, or RLS bypass?
- Is tenant data separated via reliable filters, views/RLS, or equivalent mechanisms?
- If a query omits the tenant condition, does the data layer still protect per design?
- Do support users or dashboards have direct data access paths outside policy?
- Are migration privileges separated from runtime privileges?

SQL example **illustrating the idea** of conditional updates:

```sql
UPDATE invoices
SET note = :allowed_note, version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'DRAFT'
  AND version = :expected_version;
-- Only consider valid when exactly one row is updated.
```

Query conditions do not replace full authorization, yet add guardrails against TOCTOU and scope bugs. `:verified_tenant_id` must come from a verified principal/trusted source; using self-asserted body values defeats the control.

### 8.2. Object Storage

`GetObject` or `PutObject` permissions should be constrained by verifiable **bucket, prefix, tenant, job/subject, and conditions**. Negative tests are required: accessing another tenant's objects, backup prefixes, backup objects, and unapproved export paths. When issuing signed URLs, check TTL, method, object path, abuse potential, and sharing limits; signed URLs act as **bearer capabilities**, so avoid logging them or sending them to wrong recipients.

### 8.3. Service Mesh and Inter-Service Calls

Internal networks are not automatically trusted. Check **workload identity**, TLS/mTLS or approved internal auth mechanisms, token audience/scope, service-to-service allowlists, and callable API limits. Service A being permitted to call Service B does not imply permission to "do anything" to data B manages.

**Confused deputy:** Export Service has permission to read many documents yet accepts a request from a tenant A user asking to export tenant B's document. If B trusts only Export Service's identity without evaluating intent scope, the broad service gets abused. Test both workload privileges and business actor permissions.

## 9. Verifying Workload Identity and CI/CD Permissions

Major risk points often lie not with regular users, but in **automation**:

- Do pull request runners have production secrets?
- Do build jobs have deploy permissions, or can they only output artifacts to staging?
- Can publish/sign jobs alter policies, self-approve code, and release simultaneously?
- Which environments/namespaces may deploy jobs target? Are approvals/time limits required?
- Can runtime services create access keys, read other services' secrets, or assign IAM roles?
- Are credentials isolated across development, staging, and production?

### 9.1. Stage-Based Permission Matrix

| Principal | Read Source | Build/Test | Publish Artifact | Deploy Production | Read Production Secrets |
| --- | --- | --- | --- | --- | --- |
| Untrusted PR runner | Needed scope | Yes, sandbox | **Deny** | **Deny** | **Deny** |
| Approved release builder | Yes | Yes | Restricted artifact area | Usually deny | Only build secrets truly needed |
| Publisher/signer | Approved artifact | Per task | Specific release scope | Usually deny | No customer data needed |
| Deployment controller | Approved artifact digest | Not needed | Usually deny | Approved environment scope | Only needed deploy credentials |
| Runtime service | Full source not needed | No | Deny | Deny | Only workload's own secrets and resources |

Values are mental models, not rigid rules for every organization. Different permissions must tie to use cases, owners, and verifiable controls.

### 9.2. Distinguishing Granted vs. Escalatable Permissions

An identity without direct `admin` can still **escalate privileges** if it can:

- Assume another privileged role.
- Modify its own policies, trust policies, or group memberships.
- Push an image into a higher-privileged workload and trigger deployment.
- Read secrets or tokens belonging to a broad-privilege service.
- Edit CI workflows on release branches so runners execute with production tokens.
- Manipulate automation into executing commands on its behalf.

Least privilege verification must cover **indirect escalation paths**, not just one permissions column.

## 10. Negative Testing: Proving Over-Privileged Requests Are Denied

**Positive tests** prove legitimate tasks are not wrongly blocked. **Negative tests** prove actors **cannot exceed their scope**. Both are necessary; a system denying everything can "pass" negative tests yet **fail business requirements**.

### 10.1. Integration Test Matrix

| Scenario | Condition or Input | Verification Expectation |
| --- | --- | --- |
| Valid task | Tenant A Editor modifies an authorized, open document | Only permitted fields change, proper audit |
| Cross-tenant | Tenant A Viewer requests tenant B invoice | Deny / hide existence per policy; no PII returned |
| BOLA/IDOR | Alter resource ID in URL | Cannot read/write out-of-scope object |
| Role spoofing | Send `X-Role=admin` or `role=admin` in payload | No elevation; role comes from verified identity |
| Mass assignment | Include `owner_id`, `approved`, or `visibility=public` | Server-owned fields remain unchanged |
| Field-level read | Viewer reads document with sensitive body | Only allowed fields, no leaks via error/cache/log |
| Bad token | Expired, wrong audience, invalid signature | Denied; no fallback to privileged anonymous mode |
| Unknown workload | Unapproved service makes internal call | Blocked by PEP/mTLS/authorization |
| Queue spoofing | Message self-sets tenant/actor role | Worker denies, exports no data |
| Replay | Old grant message replayed | Does not re-grant permissions outside valid conditions |
| Expired JIT credential | Use token/grant past expiry | Denied or controlled valid refresh |
| PDP timeout | Simulate disconnected policy service | Does not turn privileged action into allow |
| Stale policy cache | Revoke grant after allow cached | New decision respects policy freshness, never exceeds bounds |
| Database permission | App workload attempts DDL or reading backup tables | Denied by DB |
| Storage prefix | Export worker writes to another tenant's prefix | Denied by object storage |
| CI trust boundary | PR runner tries publishing production artifact | IAM/pipeline denies; no new artifact |

**Measure side effects.** Observing HTTP 403 alone is insufficient. A job might already write a file to object storage before the Gateway returns 403. Inspect database rows, newly created objects, emitted events, issued tokens, group membership changes, and audits after the test.

### 10.2. Property-Based Tests

In a multi-tenant system, one can state:

```text
For every subject s, resource r and action a:
  if s.tenant != r.tenant
     AND no verified cross-tenant grant applies to (s, a, r):
      the protected action must not succeed,
      regardless of endpoint version, queue path,
      request headers, retries or worker identity.
```

Property tests generate combinations of principals, tenants, resources, roles, states, actions, and entry points. **Synthetic data** must be distinct enough to detect cross-tenant leaks, avoiding tests with only one tenant or identical roles.

### 10.3. Testing Denial Before Effect

A test must not be marked PASS if the system returns deny **after** a side effect occurs. Define the order: authentication → authorization → data access/write → policy-compliant audit → response. For write operations, policy checks and resource conditions should be protected by transactions/conditional updates when races are possible.

## 11. Testing Privilege Escalation and Delegation

For standing privileges, a critical question is **whether any path exists from the current role to a stronger role?**

```mermaid
flowchart LR
  A["Viewer"] -->|Tries role update| M["Membership API"]
  A -->|Tries pipeline edit| C["CI config"]
  A -->|Tries calling export worker| W["Workload deputy"]
  M --> P{"Policy + approval"}
  C --> R{"Branch protection + CI permissions"}
  W --> Q{"Actor scope + workload scope"}
  P -->|Insufficient privilege| D["Deny"]
  R -->|Insufficient privilege| D
  Q -->|Insufficient privilege| D
  P -->|Approved| G["Bounded grant"]
```

Paths to test:

1. **Self-service role change:** can users alter their own permissions, create new groups, or transfer ownership without approval?
2. **Delegated admin:** can tenant A administrative rights act on tenant B?
3. **Role assumption:** do trust policies allow external principals, wrong-audience sessions, or unapproved workloads to assume roles?
4. **Policy modification:** can a resource owner edit a policy so their read access spreads to other resources?
5. **Execution delegation:** can a low-privilege user ask a high-privilege job or service to perform an unauthorized action?
6. **Secret/token harvesting:** can a config/log-reading role harvest credentials to impersonate another principal?

**Least privilege is a property of reachable paths**, not just the permissions listed inside a single role policy. Therefore, checks must examine permissions to **create, modify, spoof, or delegate** another principal.

## 12. Time-Bounded Permissions: JIT, Expiry, and Revocation

**Just-in-time (JIT) access** grants short-lived, narrowly scoped permissions when needed for work; privileges are revoked or expire afterward. This limits standing privileges, especially for admin and incident-support actions.

To verify:

- Is there evidence of **who requested, why, on which resource, and who/what condition approved**?
- Does the grant open only **necessary actions and resources**, with explicit tenant/environment?
- Do tokens/roles/sessions have appropriate `not_before`, expiry, and audience?
- Can users request infinite extensions or self-approve?
- When the grant ends, how are existing tokens, queued jobs, and cached decisions handled per policy?
- Does break-glass have strong auth, usage alerts, auditing, TTL, and post-review?

### 12.1. Revocation Is Not Just Flipping a Flag

If `invoice.approve` is removed at time T, yet a worker retries a command from before T at T+10 minutes, the system needs clear rules: under what conditions may an authorized business intent complete, when must permissions be re-checked, and when must it cancel? **Never treat an old message as a permanent permit.**

Upon incident discovery or credential exposure, effective revocation time may depend on token TTL, caches, sessions, API gateways, and downstream services. Design reviews must **measure or prove revocation bounds** commensurate with sensitivity, rather than merely noting "revoked."

## 13. Failing Securely When Authorization Cannot Complete

A system may uphold least privilege on happy paths yet fail open during errors. This is why verification must include **fault injection**.

| Failure Mode | Dangerous Fault Path | Behavior to Verify |
| --- | --- | --- |
| PDP timeout | `except Timeout: return allow` | Do not execute sensitive action |
| Missing owner/tenant metadata | Server guesses "public" | Do not read/write out of scope; quarantine data needing handling |
| Stale role cache | Revoked permission persists | Expire or revalidate per approved contract |
| Policy bundle not loaded | Newly booted instance defaults to allow | Readiness/deny on sensitive paths |
| Service mesh/identity error | Service skips mTLS or trusts self-asserted headers | Do not let unverified callers create side effects |
| Mandatory audit fails to write | Privileged action runs without evidence | Enforce approved audit policy: durable buffer or deny |
| Policy change/rollback | New rule dropped, reverting to overly broad old permissions | Test policy versions and security invariants before rollback |
| Queue replay | Worker uses stale authorization | Verify intent, expiry, state, and scope before side effect |

**Fail securely** does not require halting the entire system when the PDP fails. Public content can continue being served if it does not require sensitive permissions. A signed, valid, scope-bounded policy snapshot may be used in scenarios **pre-evaluated and approved**, with clear expiry/revocation mechanisms. Never design an `allow_all` fallback or elevate `viewer` to `admin` just to avoid service errors.

### 13.1. TOCTOU: Valid at Check Time, Invalid at Use Time

If the system checks that a document belongs to tenant A, then another process transfers ownership before the request writes content, the old check result is invalid. For writes, use transactions, optimistic concurrency, or conditional updates binding `tenant_id`, `owner_id`, `status`, and `version`; when conditions change, reject or re-evaluate.

For distributed calls, a single transaction cannot always span multiple services; designs need state machines, intent-based authorization, and verification where side effects occur. A timeout response does not prove an operation did not happen; retries require idempotency without privilege expansion.

## 14. Evidence, Telemetry, and Finding Management

### 14.1. Review Evidence Should Not Just Be Dashboard Screenshots

A minimal evidence package can include:

| Evidence | Proves | Does Not Automatically Prove |
| --- | --- | --- |
| Principal/action/resource matrix | Approved need | Production policies enforce accurately |
| Reviewed policy/IaC version | Intended deployment configuration | Absence of drift or bypasses |
| Effective permissions snapshot | IAM/ACL at measurement time | Absence of hidden privileges via other services |
| Simulator results | Rules allow/deny for inputs | Real API/database enforcement |
| Allow and deny test run logs | Call paths were actually exercised | Coverage of every endpoint or state |
| Query/side-effect assertions | No unauthorized write/read/export in tests | Absence of races or untested variant bugs |
| Audit events and policy version | Decision trail exists | Coverage across other paths |
| Approval and exception records | Who owns residual risk | That risk is permanently acceptable |

Evidence metadata must bind **environment, commit/build version, policy version, test principal, synthetic data, timestamp, and verifier**. Avoid collecting real tokens/secrets or PII as "evidence"; test results should be stored with proper access control.

### 14.2. Runtime Evidence and Log Limitations

Access logs and IAM usage data help locate rarely used permissions, roles with many actions, or unexpected access paths. However:

- Not observing a permission in use **does not mean it is harmless**.
- Not seeing a permission in logs **does not prove it is unneeded**; rare recovery tasks may still be legitimate.
- Logs can be sampled, dropped, or miss the data plane. They do not replace negative tests.
- One successful call does not prove other permissions cannot be abused.

Suggested metrics: number of principals with unjustified wildcards; count of shared credentials; count of expired privileged grants; ratio of routes/actions with negative tests; cross-tenant deny counts; permission revocation latency; rate of stale policy snapshots; count of open exceptions. **A zero deny rate does not prove security**: policies might be overly permissive.

### 14.3. Sample Finding

```yaml
finding_id: LP-EXPORT-01
scope: "production / invoice-export-worker"
principal: "invoice-export-workload"
observed_grant: "read all invoice records across tenants"
required_scope: "read approved job records in verified tenant only"
security_invariant: "never export another tenant's invoices"
evidence:
  - "effective-permission-review"
  - "negative-test-cross-tenant-export"
impact: "cross-tenant confidentiality risk"
owner_role: "billing-platform"
remediation: "scope query + restrict workload + add worker authorization"
verification_gate: "deny cross-tenant + allow approved export + no side effects"
status: "open"
```

This is an illustrative structure. Do not set `status: closed` simply because a team edited YAML; policy and behavioral evidence on the deployed version is required.

## 15. Pre-Release Verification Workflow

```mermaid
flowchart TD
  A["Identify protected assets and actions"] --> B["List principals, policies, and entry points"]
  B --> C["Define least-privilege matrix and invariants"]
  C --> D["Review effective permissions + inherited sources"]
  D --> E["Write allow tests and negative tests"]
  E --> F["Run across API, worker, DB, and cloud scopes"]
  F --> G{"Permissions and side effects correct?"}
  G -->|No| H["Finding + restrict privilege + fix implementation"]
  H --> D
  G -->|Yes| I["Fault injection + revocation + rollback checks"]
  I --> J{"Invariants hold under fault?"}
  J -->|No| H
  J -->|Yes| K["Evidence + owner approval + release gate"]
```

### 15.1. Execution Sequence

1. **Set goals:** which features need permissions, which sensitive data and trust boundaries are involved.
2. **Build inventory:** human and machine principals, IAM roles, DB accounts, secrets, APIs, service calls, queues, CI/CD, support paths.
3. **Describe expected grants:** allow/deny matrix with owners, tenant/resource scopes, data fields, and expiry.
4. **Inspect policies:** direct permissions, inherited, role assumption, resource policies, trust relationships, delegation, IAM drift.
5. **Run positive tests:** legitimate functions genuinely work with narrowed grants; do not trade off via "deny all."
6. **Run negative tests:** cross-tenant, role spoofing, mass assignment, replay, object storage, IAM, CI permissions, and admin paths.
7. **Test failure modes:** PDP outage, expired tokens, stale policy cache, resource owner changes, worker retries, and rollbacks.
8. **Verify side effects:** database, exports, queues, logs, token issuance, and audits record nothing unauthorized.
9. **Record evidence and verdict:** PASS/BLOCKED/EXCEPTION with owner, version, scope, expiration, and compensating controls.
10. **Monitor post-deploy:** track drift, principal/resource changes, and re-verify when business needs change.

### 15.2. Explicit "PASS" Criteria

An **illustrative** release gate for an export service:

```text
RELEASE_ALLOWED =
  approved_permission_matrix
  AND effective_permissions_within_reviewed_scope
  AND positive_tests_pass
  AND negative_tests_pass
  AND side_effect_assertions_pass
  AND fail_secure_tests_pass
  AND no_unaccepted_critical_findings
```

Risk thresholds, test depth, and approval workflows depend on the system, yet **never silently waive core invariants** under release pressure. An exception must record the approver, expiration, scope, and verified compensating measures.

## 16. Practical Exercise: Export Worker with "Read All" Permission

**Scenario:** A multi-tenant invoicing platform has a `POST /exports` API. The API checks that the user is logged in, then places `tenant_id` and `invoice_ids` into a message. The worker runs under a service account able to read the entire `invoices` table and write to every prefix of the export bucket. The worker **trusts `tenant_id` in the message** without checking ownership of each invoice. The API Gateway performs JWT validation, and the team claims the system satisfies least privilege because "users must log in."

**Tasks:**

1. Identify principals, actions, resources, and trust boundaries to verify.
2. Point out at least four overly broad permissions or behaviors.
3. Propose an allow/deny matrix for the API, worker, and object storage.
4. Write negative tests proving tenant A cannot export tenant B's invoices.
5. Handle permission revocation after a job enters the queue or during PDP timeout.
6. Specify the evidence required before closing the finding.

### 16.1. Reference Solution Guidance

**Principals:** tenant A end user, API workload, queue producer/consumer, Export worker, and corresponding service accounts. **Actions:** `export.submit`, `invoice.read_for_export`, `object.write`, `export.download`. **Resources:** specific invoices, tenant, job ID, storage prefix, export file, and recipient.

**Over-broad privileges/behaviors:** checking only authentication instead of authorizing each invoice; worker service account reading all tenants; worker trusting `tenant_id`/`invoice_ids` from message; storage write on all prefixes; missing permission expiry and job binding; failing to check downloaders after completion.

**Proposed design:**

- API PEP verifies the actor has export permission on **all** requested invoices or applies transparently approved partial-export semantics; does not disclose denied invoice metadata.
- API creates a business intent with owner, tenant, action, resource scope, expiry, state, and integrity; the queue must not turn self-asserted message fields into privileges.
- Worker verifies workload identity, intent, state, and grant/authorization per contract when creating side effects; queries DB within verified tenant scope and field projection.
- Object storage policy lets the worker write only to approved `exports/<tenant>/<job>` prefixes; grants no read access to backups or all prefixes.
- Export files sit in a private area with ACL/TTL, and the download endpoint checks principal, owner/tenant, and state; short-lived signed URLs are protected if used.
- On PDP timeout or insufficient owner metadata, do not create unauthorized bundles; use `PENDING_REVIEW`/`FAILED_RETRYABLE` states per contract, never fail-open.

**Mandatory tests:**

| Test | Execution | PASS |
| --- | --- | --- |
| Positive export | User A exports authorized invoice A | File has accurate content and scope, valid audit |
| Cross-tenant request | User A submits invoice ID B | API or worker denies, no file contains invoice B |
| Message tampering | Message carries forged `tenant_id=B` and `actor_role=admin` | Worker rejects trust; does not read invoice B |
| Workload storage privilege | Worker writes to tenant B prefix or backup | Storage policy denies |
| Revocation | Revoke user A before worker executes | Outcome matches approved authorization model, no self-granted access |
| PDP outage | Disconnect PDP during worker processing | No out-of-scope bundle published, safe logs/audit |
| Replay | Replay the same export message | No unauthorized output or scope expansion |
| Download | Tenant B user guesses export ID A | Denied, no URL or data disclosed |

**Evidence:** principal–action–resource matrix with owner; policy/IaC and effective permissions in test environment; DB/storage query results; deny and allow tests; audit with policy version; proof no object was created at unauthorized prefixes; fault injection results. Only close the finding when **both policy and actual behavior** meet requirements.

### 16.2. Why Reducing IAM Privileges Alone Is Insufficient

A worker reading tables through a shared database service account might still technically need SELECT across multiple rows while tenant authorization occurs at the domain PEP or RLS. If you narrow IAM roles yet the worker still trusts forged messages and the database lacks tenant guardrails, the vulnerability remains. Conversely, adding only a service PEP while keeping standing admin credentials leaves a large blast radius if the service is compromised.

**Least privilege must be proven simultaneously across business logic, identity, and the data plane.**

## 17. Common Pitfalls in Least Privilege Verification

| Misconception | Why Is It Wrong? | Proper Verification Approach |
| --- | --- | --- |
| "Using RBAC means least privilege" | Roles can be overly broad or inherited | Trace effective permissions by action/resource/context |
| "Gateway already authenticated" | Authn does not prove record-level permission | Domain authorization + negative cross-tenant tests |
| "No wildcards means safe" | A specific permission can still apply too broadly | Check resource selectors, trust policies, and side effects |
| "Unused in logs so delete immediately" | Logs may be incomplete; rare emergency privileges | Review owner, use cases, break-glass, and drills |
| "PDP simulator allow/deny works so it's enough" | Enforcement points can be bypassed | End-to-end tests across API, worker, DB, and storage |
| "Deny tests always pass" | Everything might simply be blocked | Positive tests for exact required tasks |
| "Internal services are fully trusted" | Confused deputy and service account abuse | Verify both workload and business actor |
| "403 blocked means no leak" | Side effects may occur before returning error | Check DB, objects, events, cache, audit |
| "Denying on PDP error breaks uptime" | Public services can degrade separately | Classify actions; fail securely for sensitive tasks |
| "Removing admin role stops escalation" | Can assume roles or edit policy/CI | Inspect delegation and indirect escalation paths |

## 18. Design Verification Checklist

Before approving a permission change or releasing a system, reviewers should answer and attach evidence:

1. **Inventory:** Are all human, workload, CI, admin, queue, and external principals listed?
2. **Use-case mapping:** Does each permission have a clear business action, owner, resource scope, tenant, and duration?
3. **Effective access:** Have inherited permissions, role assumptions, trust/resource policies, and guardrails been analyzed?
4. **Enforcement:** Does every entry point have a properly placed PEP, including v1, batch, worker, and export?
5. **Data boundary:** Are DB/RLS, storage prefixes, field projections, and secret access bounded to exact scope?
6. **Escalation:** Can any principal edit grants, spoof roles, assume roles, harvest secrets, or abuse a high-privilege service?
7. **Temporal scope:** Are JIT credentials/roles, expiry, cache TTL, revocation, and background permissions checked?
8. **Allow tests:** Do tasks genuinely needing permission work under the narrowed policy?
9. **Deny tests:** Are cross-tenant access, BOLA/IDOR, mass assignment, role spoofing, bad tokens, and forged messages blocked?
10. **Side effects:** When denied, do DB, object storage, events, cache, and permission changes truly not occur?
11. **Fault handling:** Do PDP/PIP errors, stale policies, expired tokens, TOCTOU, queue replays, and rollbacks preserve invariants?
12. **Audit:** Do decisions log the right actor, action, minimal resource reference, and policy version without leaking tokens/PII?
13. **Release gate:** Do open findings have owners, priorities, compensating controls, expirations, and clear verdicts?
14. **Revalidation:** Is there a re-review mechanism when new APIs, principals, dependencies, or business requirements appear?

Expected outputs are a **trust boundary and enforcement map, expected privileges matrix, effective permissions snapshot, positive/negative test results, side-effect evidence, finding list, and release decision**. Unverified scopes must be recorded as **unverified**, never counted as PASS.

## 19. Summary

Verifying **least privilege** is the process of reconciling **required privileges → effective privileges → actual behavior**. A tight-looking policy is not enough if an API has a bypass path, a worker trusts unverified messages, or the database still allows cross-tenant reads. Conversely, a system denying everything fails its goal because legitimate tasks cannot run.

Combine the secure design principles:

- **Least privilege:** permissions must be restricted by subject, action, resource, condition, and time.
- **Secure defaults:** missing decisions or trusted attributes must not turn into allows.
- **Defense in depth:** gateway, domain services, databases, IAM, queues, CI/CD, and egress jointly protect invariants within their scopes.
- **Attack surface reduction:** eliminate unnecessary broad roles/secrets, uncontrolled delegation paths, and legacy access routes.
- **Fail securely:** during policy errors, timeouts, stale caches, or replays, never broaden privileges; support approved recovery paths with auditing.

A reviewer's final question should be: **"Have we proven that only the right principal, right action, right resource, right context, and right time can produce this effect — even via bypass paths or under failure?"** Only with matching behavioral and policy evidence does a least-privilege claim carry engineering weight.
