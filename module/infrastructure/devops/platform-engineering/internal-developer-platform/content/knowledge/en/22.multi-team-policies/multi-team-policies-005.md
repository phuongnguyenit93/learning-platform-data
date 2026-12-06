# Distinguishing Safe Defaults from Non-Overridable Mandatory Rules

## 1. A Template with Encryption Enabled by Default Does Not Mean Data Is Protected

In an **Internal Developer Platform (IDP)**, developers can select templates to create services, request databases, provision resources, launch preview environments, and deploy via **golden paths**. Platform teams want everyone to adopt the lowest-risk choices without reading dozens of policy pages. Thus, a PostgreSQL creation form may pre-fill:

- Encryption at rest: enabled.
- Network endpoint: private.
- Backups: standard profile.
- Deployment region: an approved region.
- Preview lifetime: 72 hours.
- Database size: small.
- Owner team and cost center labels: derived from the service catalog.

Those defaults deliver good UX, yet raise an important question: **If a developer sends a direct API request to disable encryption or pick a forbidden region, what will the system do?**

If the backend still accepts the request, that is merely a **safe default**. If the organization mandates that every production database be encrypted with no public endpoint, that rule must be a **mandatory constraint non-overridable by tenants**. It must be enforced at authoritative checkpoints, not merely displayed in the UI.

The lesson **"Distinguishing Safe Defaults from Non-Overridable Mandatory Rules"** belongs to the **Multi-Team Policies** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. The goal is designing the IDP as a **self-service internal product**, where developers get convenient safe configurations while teams, products, and organizations cannot accidentally or intentionally break mandatory platform boundaries.

After this lesson, you can:

1. Distinguish **defaults, recommendations, configurable preferences, mandatory invariants, prohibitions, and exceptions**.
2. Express policies in terms of **inputs, effective values, overrideability, authoritative owners, and enforcement points**.
3. Design **policy inheritance** across organization, product tenant, team, service, and environment.
4. Let developers customize within **valid domains** without opening paths to relax parent guardrails.
5. Enforce constraints at the **self-service API, workflows, IaC, CI/CD, GitOps, Kubernetes, cloud providers**, and via runtime reconciliation.
6. Design exceptions and break-glass mechanisms **without turning them into hidden bypasses**.
7. Test commonly overlooked paths: CLI, CI bots, Git PRs, direct provider calls, template rollbacks, and post-deployment drift.

> **Core principle:** A well-chosen pre-filled value only makes it **easier to pick the right option**; a properly enforced mandatory condition ensures the system **never accepts the wrong option**.

## 2. Vocabulary: Defaults, Choices, and Constraints

These concepts are often conflated when discussing "standard policies."

| Concept | Meaning | Example in IDP | Can Users Change It? |
| --- | --- | --- | --- |
| **Safe default** | Value chosen absent a valid override | Preview TTL = 24 hours | Yes, within policy limits |
| **Recommendation** | Recommended value or practice | Use `small` DB for staging | Usually yes |
| **Configurable preference** | Choice belonging to tenant/team/service | Staging replicas = 2 | Yes, if inside allowed range |
| **Mandatory requirement** | Required condition for target scope | Production DBs must be encrypted | Cannot be relaxed by tenants |
| **Prohibition** | Condition that must never appear | No public secrets or banned regions | Not within applicable scope |
| **Guardrail** | Mechanism constraining choices/actions | Forbid unencrypted DB configs | Can be hard or soft; must be explicit |
| **Soft guidance** | Rule issuing warnings or reviews | Projected cost exceeds 80% of budget | Behavior depends on policy |
| **Exception** | Authoritative decision granting a waiver | Raise staging storage for 7 days | Only if the rule permits exceptions |
| **Break-glass** | Bounded, audited emergency operational path | Production rollback when portal is down | Never a license to bypass all invariants |
| **Effective configuration** | Value after applying defaults and restrictions | Effective TTL 48h, `encryption=true` | Traceable evaluation result |
| **Policy owner** | Party authorized to govern a rule/version | Security, platform governance, product owner | Depends on level and delegated rights |

### 2.1. A Single Field Can Have Both a Default and a Constraint

For example, database encryption:

- **Default:** `encryptionEnabled = true` if omitted from the request.
- **Mandatory constraint:** `encryptionEnabled` must equal `true` for all production DBs.
- **Enforcement:** if a request sends `false`, the backend returns **DENY** — rather than silently flipping it to `true` while claiming it applied the user's configuration — unless the API contract explicitly defines normalization and returns the effective value.

Therefore, **default and mandatory are not opposites**. One field can carry both, serving two purposes: convenient UX and non-negotiable safety.

### 2.2. "Non-Overridable" Is a Governance Authority Boundary

A rule may be modified by an **authoritative owner at the proper governance level** through appropriate review/versioning processes, yet **cannot be overridden by a tenant-admin or developer via a request or child policy**. Do not interpret "non-overridable" as impossible to ever change regardless of governance owners and regulations; nor treat just any admin with a technical account as authorized to alter it.

For legal or organizational mandates marked **no exceptions**, even policy owners cannot bypass them via standard exception paths; changing the root rule must follow higher-tier authority and valid governance procedures, if permitted at all.

## 3. A Running Example: Provisioning Managed PostgreSQL

Suppose product tenant **checkout** has two teams: **checkout-backend** and **checkout-frontend**. The backend team uses the self-service API to provision PostgreSQL in staging, and later in production.

### 3.1. Illustrative Policy Table

| Attribute | Safe Default | Valid Customization Domain | Hard Guardrail Applied |
| --- | --- | --- | --- |
| Staging DB profile | `postgres-small` | `small`, `medium` | Cannot exceed entitlements and quotas |
| Encryption at rest | `true` | No `false` option in production | Production must be encrypted |
| Public endpoint | `false` | Staging may have specific rules if explicitly allowed | Production private-only |
| Region | `approved-region-1` | Approved regions | Ban regions outside data residency |
| Production backup retention | 14 days | 14–35 days by profile | Never under 14 days |
| Preview TTL | 24 hours | 1–72 hours | Never over 72 hours |
| Staging storage | 50 GiB | 20–200 GiB | Cannot exceed profile/quotas |
| Resource labels | Derived tenant/service/cost IDs | Add non-sensitive labels | Cannot delete/alter required labels |
| Production approval | Not applied to staging | Can pick allowed windows | Production actions require approval |
| Secret handling | Secret reference | Pick allowed secret references | Never enter raw secrets into Git/operations |

All figures are **illustrative assumptions**, not mandatory standards. Specific policies must be approved based on security requirements, data classification, budgets, and technical capabilities.

### 3.2. When Are Changes Permitted?

- Developer changes `postgres-small` to `postgres-medium`: may **PERMIT** if role, quota, budget, and entitlement allow.
- Developer requests a 96-hour TTL: **DENY**, or require an exception within permitted scope if the TTL cap allows exemptions.
- Developer sets `encryption=false` in production: **DENY** if encryption is a non-overridable invariant.
- Developer changes region to an unapproved region: **DENY** regardless of remaining quota/budget.
- Developer changes the `tenantId` label to another product: must **verify ownership**; never treat this as a simple "label customization."

**The same form can mix editable, read-only, hidden, or derived fields**; however, real enforcement must live in backend and provider guardrails.

## 4. Why Setting Safe Defaults Alone Is Insufficient

A default can be bypassed along many paths where users never even see an edit button.

### 4.1. Bypass Paths

1. **Portal UI:** user edits payloads directly or uses browser developer tools.
2. **CLI/SDK:** sends fields hidden or rarely exposed in the portal.
3. **CI bots:** pipeline payloads generated from variables or repository metadata.
4. **Git PRs:** modifying Terraform variables, Helm values, or Kubernetes manifests.
5. **IaC overrides:** a module exposes `enable_public` or `encryption=false` without a plan gate.
6. **Cloud console/API:** someone with provider rights edits resources directly post-provisioning.
7. **GitOps/controllers:** reconciliation applies new configs to out-of-scope namespaces.
8. **Template drift:** a newer template version switches defaults to less secure values.
9. **Legacy resources:** older resources not created via current golden paths.
10. **Operational overrides:** operators using broad credentials for out-of-band "quick fixes."

If a default only lives inside an HTML form, it stops none of these paths.

### 4.2. "Silently Coerce" Behavior Can Mislead

Suppose a user submits `publicEndpoint=true`, and the backend silently flips it to `false` while returning `202` success. That is safer than provisioning a public DB, yet can trick the user into thinking they got the endpoint they asked for. Depending on the API contract, choose to:

- **Reject** the request with reason `FIELD_NOT_ALLOWED`.
- **Normalize explicitly**: return the effective spec and report which field was coerced to an allowed value.
- **Require explicit acknowledgment** if the change alters product semantics.

For critical safety constraints, **rejecting with an explanation** is usually easier to audit than silently altering payloads. If normalizing, prevent users from drawing false conclusions about resulting side effects.

## 5. Policy Model: Do Not Store Only `defaultValue` and `allowOverride`

A model holding only `default=true` and `allowOverride=false` is too coarse. A policy rule should specify at least:

- **Resource/action scope:** resource kind, environment, tenant tier, data classification, region.
- **Field/condition:** attribute to check and valid condition.
- **Default:** value applied when omitted by the caller.
- **Constraint:** allowed values, min/max, forbidden combinations, or required invariants.
- **Override authority:** which roles can change the default within the allowed domain.
- **Change authority:** who can modify the constraint itself.
- **Exception policy:** whether exceptions are allowed, who grants them, scope/duration.
- **Effective time:** how it applies to new requests, in-flight operations, and existing resources.
- **Enforcement points:** API, plan, provider, admission, runtime.
- **Version/owner:** bundle hash, policy ID, review/audit.

### 5.1. Illustrative Schema

~~~yaml
# Policy interpretation model, not syntax of an existing policy engine.
policy:
  id: managed-db-production
  version: 7
  owner: platform-security
  scope:
    resourceKind: ManagedPostgres
    environment: production
  fields:
    encryptionEnabled:
      default: true
      constraint:
        operator: equals
        value: true
      constraintClass: mandatory
      tenantOverrideAllowed: false
      exceptionAllowed: false
    backupRetentionDays:
      default: 14
      constraint:
        operator: betweenInclusive
        min: 14
        max: 35
      constraintClass: mandatoryRange
      tenantOverrideAllowed: true
      exceptionAllowed: false
    resourceProfile:
      default: postgres-medium
      constraint:
        operator: in
        values: [postgres-medium, postgres-ha-approved]
      constraintClass: entitlementBound
      tenantOverrideAllowed: true
      exceptionAllowed: true
  enforcement:
    request: validateEffectiveSpec
    execution: validateProviderPlan
    runtime: detectDrift
~~~

**Explanation:** `backupRetentionDays` is tenant-customizable **within the valid range**, yet cannot drop below `min`. `tenantOverrideAllowed=true` **does not permit changing the constraint**. The default can be adjusted via product-level config, whereas `min=14` is a mandatory boundary.

A real production schema also needs policy schema validation, constraint sourcing, precedence, exception authority, handling of unknowns, and auditing. Do not treat the sketch above as a complete specification for a live execution system.

### 5.2. Constraints Can Be Relational, Not Just Per-Field

Some invariants span multiple fields:

- Public endpoints are only allowed for certain service types with approved authentication and WAF/controls.
- Production DB backup retention depends on data classification.
- Encryption keys must come from an approved key authority.
- Data copy regions must satisfy residency rules.
- If `environment=production`, profile cannot be `experimental`.
- A service's network exposure must match ingress/domain ownership.

Per-field min/max tables may miss **dangerous combinations**. Policies must evaluate entire resource specs or IaC plans.

## 6. Separating Configuration Ownership: Who Can Write Which Values?

In an IDP, a single resource spec may combine fields owned by different authorities.

| Field | Likely Owning Source | Who Can Edit Directly? | Proper Enforcement |
| --- | --- | --- | --- |
| `serviceName` | Creator + service registry | Authorized owner per lifecycle | Validate uniqueness |
| `tenantId` | Tenant/resource registry | Ownership transfer workflow | Never trust self-asserted payloads |
| `ownerTeamId` | Service ownership authority | Approved handover workflow | Audit and recheck grants |
| `environment` | Environment registry / target | Usually immutable per resource | Never flip staging to prod via flag |
| `defaultReplicas` | Template/profile | Team may override within range | Enforce capacity/availability rules |
| `encryptionEnabled` | Security baseline | Tenants cannot relax hard requirements | PEP/API + provider controls |
| `publicEndpoint` | Network/security policy | Per environment/approval | Prevent insecure plans |
| `deploymentImage` | CI/release artifact | CD/GitOps owner | Digests and provenance |
| `storageSize` | Tenant request + profile | Developer within quota/constraints | Validate/reserve delta |
| `costCenter` | Finance/resource registry | Authorized billing workflow | Never self-edit to dodge budgets |
| `operationState` | Workflow/operation store | System-owned | Clients cannot set `SUCCEEDED` |
| `complianceStatus` | Observer/policy evaluator | System-owned | Users cannot self-mark `COMPLIANT` |

### 6.1. Avoiding "Last Writer Wins" on Sensitive Fields

If the portal, GitOps, IaC, and cloud console can all edit `publicEndpoint`, final state depends on whoever wrote last. This is dangerous: GitOps might re-enable an endpoint that a security controller just closed, or vice versa.

Define **field ownership**:

- Desired configuration belongs to Git or an authoritative configuration API.
- Security guardrails cannot be relaxed by the desired-state owner.
- Workers execute only policy-validated specs.
- Controllers detect drift on resources diverging from desired/policy state.
- Emergency overrides follow runbooks with expirations and reconciliation back to the source of truth.

### 6.2. Separating "Proposed" from "Effective"

A developer can **propose** a larger storage profile in a pull request; that does not mean the effective spec has changed. Represent `Proposed → Approved → Applied → Verified`, with explicit decision sources and clear error reporting if blocked.

## 7. Multi-Level Policy Inheritance: Children Never Relax Parents

A multi-tenant IDP typically spans levels:

- **Organization:** data residency, encryption, audit retention, required labels, prohibited services/regions.
- **Product tenant:** allowed golden paths, approved profiles, quotas/budgets, change windows.
- **Team:** preferences, lower quotas, ownership/on-call, staging defaults.
- **Service:** replicas, autoscaling bounds, approved ingress, dependency references.
- **Environment:** production stricter than sandbox for certain rules.
- **Provider/account:** provider limits/IAM/org controls as an extra technical boundary.

### 7.1. Effective Policy Along Boundaries

One way to reason about it:

**EffectiveAllowedSet = ParentAllowedSet ∩ ChildAllowedSet ∩ ResourceConstraints ∩ ProviderCapabilities**

If the parent permits regions `{A, B}` and the child permits `{A}`, the effective set is `{A}`. The child cannot add `C` if the parent forbids it. Note this is a **model for permitted value sets**, not an abstract algorithm covering every policy engine's denies, priorities, exceptions, and obligations.

### 7.2. Defaults Can Be Inherited or Overridden

For example, organization `defaultRegion=A`, product `checkout` `defaultRegion=B`, and both `A` and `B` sit in the parent's allowed list. Developers get `B` if permitted for the product.

However, if the organization **mandates** `region=A` for `restricted` data, the product cannot switch its default to `B` for `restricted` resources and expect `B` to provision. In that case, the **effective default** must resolve to `A` or the request must be explicitly rejected.

### 7.3. Precedence Example Table

| Rule | Organization | Product `checkout` | Team `backend` | Effective Value |
| --- | --- | --- | --- | --- |
| Allowed regions | A, B | A | Unchanged | A |
| Default region | A | A | Wants B | A; B is banned by product |
| Production encryption | Mandatory `true` | Wants `false` | Unchanged | Mandatory `true` |
| Max preview TTL | 72 hours | 48 hours | Wants 96 hours | Max 48 hours |
| Default preview TTL | 24 hours | 12 hours | 24 hours | 24 hours (within max 48) |
| Staging DB profiles | `small`, `medium` | `small` only | Wants `medium` | `small` only |
| Production approval | Required | Required | Wants auto-approve | Still required |
| Min log retention | 30 days | 60 days | Wants 7 days | Min 60 days |

This table illustrates **the difference between defaults and restrictions**. Team defaults apply when inside the valid domain; all upper-level constraints remain binding.

### 7.4. Never Confuse Inheritance with Admin Rights

A tenant-admin authorized to manage product defaults is not automatically allowed to change organization guardrails. Likewise, an SRE authorized to fix production resources is not automatically allowed to alter company security policies.

Implement **RBAC/ABAC for policy administration**, separating who can edit defaults, soft limits, child quotas, entitlements, or mandatory invariants, with dedicated approvals and audits.

## 8. Modeling Rule Types: Mandatory, Bounded Overrides, and Guidance

To avoid ambiguous use of the word "guardrail," assign explicit rule types:

| Rule Type | Role | Override Handling |
| --- | --- | --- |
| **MANDATORY_REQUIREMENT** | Required condition | Deny if unmet; child cannot relax |
| **MANDATORY_PROHIBITION** | Forbidden condition | Deny if present; cannot be added to child allowlists |
| **BOUND_RANGE** | Allows value changes within bounds | Default override valid if within range |
| **ENUM_ALLOWLIST** | Set of valid options | Child may only narrow unless parent explicitly delegates |
| **SAFE_DEFAULT** | Suggested/applied value when omitted | Overridable within allowed domain |
| **RECOMMENDATION** | Non-mandatory advice | Warning or explanatory docs |
| **SOFT_LIMIT** | Warning/review threshold | May require approval per rule |
| **HARD_QUOTA** | Admission-checked capacity bound | Raised only via authorized authority/workflow |
| **CONDITIONAL_REQUIREMENT** | Rule triggered when condition matches | Must evaluate full context |
| **EXCEPTION_ELIGIBLE** | Rule with formal exemption path | Scoped/time-bound/approved; cannot waive non-waivable invariants |
| **AUDIT_ONLY** | Observation to evaluate new rules | Never confuse with enforced deny |

This taxonomy is an internal design suggestion. Not every policy system uses these exact enums; the IDP needs **concrete enforcement mappings and contract tests**.

### 8.1. Can "Default Deny" Be a Mandatory Policy?

"Deny by default" describes behavior when **no valid grant exists**, typically an authorization principle. It can be a mandatory security posture, yet it is not the same concept as "database encryption enabled by default." Every rule must state explicit **conditions**, not rely merely on the word "default."

### 8.2. Guarding Against Unknown and Unrecognized Fields

If an API receives a new field missing from the policy schema, do not blindly ignore it and pass it untouched to the cloud provider. Depending on the contract:

- Reject unknown fields.
- Permit extension fields only inside schema-validated/allowlisted namespaces.
- Log and flag unsupported fields, **never forwarding them straight** to providers.
- Restrict any custom overrides to an approved attribute set.

This matters especially for templates supporting free-form provider parameters or Kubernetes patches.

## 9. Policy-as-Code: Explicitly Expressing Rules and Authority

A configuration structure can separate **defaults**, **bounds**, **immutable controls**, and **governance metadata**.

~~~yaml
# Pseudo policy bundle for the checkout tenant; not tool-specific syntax.
bundle:
  id: org-retail-provisioning
  version: 12
  owner: organization-security
  effectiveFrom: "2026-12-01T00:00:00Z"
  appliesTo:
    tenantTreeRoot: org-retail
  mandatory:
    productionDatabaseEncryption: true
    productionDatabasePrivateOnly: true
    allowedDataRegions: [approved-region-1, approved-region-2]
    requiredResourceLabels:
      - tenantId
      - serviceId
      - environment
      - costCenterId
    plaintextSecretsInGit: forbidden
  configurableBounds:
    previewTtlHours: {min: 1, max: 72}
    stagingReplicas: {min: 1, max: 6}
    stagingDbProfiles: [postgres-small, postgres-medium]
  defaults:
    previewTtlHours: 24
    stagingReplicas: 2
    stagingDbProfile: postgres-small
  governance:
    mandatoryRulesEditableBy: [organization-security-policy-owner]
    defaultDelegation: [product-admin, platform-template-owner]
    exceptionsForMandatory:
      productionDatabaseEncryption: forbidden
      productionDatabasePrivateOnly: forbidden
    rollout: canary-then-general
~~~

### 9.1. Config Syntax Alone Is Not Enforcement

A clean policy file ignored by the API, IaC plan gate, or cloud IAM protects nothing. Distinguish:

- **Authoring:** where policies are written and approved.
- **Distribution:** how versions ship to PDPs/PEPs.
- **Evaluation:** how effective values are computed.
- **Enforcement:** how violations are blocked, obligations applied, or drift flagged.
- **Observation:** how providers are verified to reflect the configuration.
- **Audit:** who changed policies, which rules applied, and what outcomes resulted.

### 9.2. Testing Policies Like Code

Before release, verify both valid and invalid requests:

- Child default selects a region in parent allowlist → permit.
- Child default selects a banned region → reject policy config or request.
- Production `encryption=false` → deny regardless of developer/tenant-admin role.
- Staging TTL 48h within product cap → permit.
- Staging TTL 96h exceeding hard cap → deny.
- Unknown field `customCloudParameters.allowPublic=true` → reject if unschematized.
- Product admin tries to alter mandatory guardrail → authorization deny.
- Rule version corrupted/missing → fail-safe per risk tier.

Tests should assert **decision outputs and provider plans**; tests verifying only that YAML parses provide zero safety guarantee.

## 10. Computing Effective Configuration Before Accepting Operations

An IDP should show developers the **final evaluated configuration**, not just raw template defaults.

### 10.1. Normalize/Validate Cycle

1. Authenticate principal and resolve tenant/resource.
2. Select authoritative template/profile version.
3. Load organization/product/team/resource policies by scope and version.
4. Apply default precedence **only to fields not validly supplied**.
5. Validate field types, enums, ranges, and cross-field constraints.
6. Verify mandatory requirements/prohibitions.
7. Check entitlements, quotas, budgets, and approvals.
8. Generate the **effective spec**, per-field source/provenance, and policy decision.
9. Persist the accepted operation with immutable intent + effective spec/digest.
10. At execution time, verify the plan/provider mapping preserves all constraints.

~~~mermaid
flowchart TD
    Input["Developer request / template parameters"] --> Resolve["Resolve verified tenant, service, environment"]
    Resolve --> Default["Apply versioned safe defaults"]
    Default --> Effective["Candidate effective specification"]
    Parent["Organization mandatory policy"] --> Validate["Validate constraints and cross-field rules"]
    Product["Product/team bounds and entitlements"] --> Validate
    Effective --> Validate
    Validate --> Decision{"All hard rules satisfied?"}
    Decision -->|"No"| Deny["Deny with rule + field + remediation"]
    Decision -->|"Yes"| Quota["Quota / budget / approval gates"]
    Quota --> Persist["Durable operation + effective spec digest"]
    Persist --> Plan["IaC / GitOps / provider plan validation"]
    Plan --> Verify["Observed result / continuous compliance"]
~~~

### 10.2. Distinguishing User Intent, Defaulted Values, and Enforced Values

Example:

~~~json
{
  "request": {
    "environment": "staging",
    "databaseProfile": "postgres-medium",
    "previewTtlHours": null
  },
  "effective": {
    "databaseProfile": {
      "value": "postgres-medium",
      "source": "USER_OVERRIDE",
      "constraint": "PRODUCT_ALLOWLIST"
    },
    "previewTtlHours": {
      "value": 24,
      "source": "ORGANIZATION_DEFAULT",
      "constraint": "PRODUCT_MAX_48_HOURS"
    },
    "encryptionEnabled": {
      "value": true,
      "source": "MANDATORY_ORGANIZATION_POLICY",
      "overrideAllowed": false
    }
  },
  "policy": {
    "decision": "PERMIT_WITH_OBLIGATIONS",
    "bundleVersion": "org-retail-provisioning@v12"
  }
}
~~~

**Pseudo-response**, not an off-the-shelf product API. When storing effective specs, protect secrets, restrict sensitive metadata, and version records. Some fields may be stored solely as references or digests.

### 10.3. Preflight/Preview Endpoints Do Not Replace Admission

A "preview effective config" endpoint improves UX, yet results can turn stale by the time the user clicks Create: grants revoked, quotas spent, policies updated. The backend must **re-evaluate on write**, and may require confirmation if the effective config changed materially. Never grant permanent permits based on a displayed preflight.

## 11. Semantics for Deny, Normalize, Warn, and Approval

A developer-friendly policy produces actionable outcomes, not bare HTTP 403s.

| Case | Appropriate Behavior | Example Explanation |
| --- | --- | --- |
| Caller omits TTL | Apply safe default | "Preview will auto-expire after 24 hours" |
| Caller picks valid TTL | Allow override | "48-hour TTL is within the 72-hour cap" |
| Caller picks out-of-bounds TTL | Deny or route to exception if eligible | "Maximum 48 hours for product checkout" |
| Caller disables mandatory encryption | Deny | "Encryption is an organization mandatory requirement" |
| Caller picks valid profile pricier than default | Warn/cost confirmation if needed | "Projected cost exceeds standard configuration" |
| Caller requests approval-gated prod profile | `WAITING_APPROVAL` | "Requires an authorized approver" |
| Parent policy authority unavailable | `INDETERMINATE` → fail-safe | "Unable to verify approved regions right now" |
| Deployed resource drifts into violation | Compliance finding | "Observed public endpoint violates rule v12" |

### 11.1. Designing Stable Reason Codes

Error example:

~~~json
{
  "error": {
    "code": "MANDATORY_GUARDRAIL_VIOLATION",
    "ruleId": "production.db.encryption",
    "field": "encryptionEnabled",
    "requestedValue": false,
    "requiredValue": true,
    "overrideAllowed": false,
    "message": "Production databases require encryption at rest.",
    "documentationRef": "security/production-database",
    "suggestedAction": "remove-unsupported-override"
  },
  "correlationId": "corr-902"
}
~~~

Never include sensitive policy internals or other tenants' resource lists in errors. CLI, portal, and CI bots can consume the same codes while rendering them differently.

### 11.2. Error Messages Must Not Blame Users for Broken Policy Services

**POLICY_DENIED** differs from **POLICY_EVALUATION_FAILED**. If the backend cannot read rules, do not return "You are not permitted" as a verified conclusion. Surface `SYSTEM_UNAVAILABLE`/`INDETERMINATE` with retryable status, while still **blocking sensitive side effects** when required decisions are missing.

## 12. API Contract: The Backend Is the Control Point

A user may trigger actions from the portal, CLI, or pipelines, yet all must pass through policies with identical semantics.

~~~http
POST /v1/tenants/tnt-checkout/resources HTTP/1.1
Authorization: Bearer <verified-token>
Idempotency-Key: checkout-db-prod-spec-v3
Content-Type: application/json

{
  "serviceId": "checkout/checkout-api",
  "environment": "production",
  "capabilityId": "managed-postgres",
  "profileId": "postgres-ha-approved",
  "region": "approved-region-1",
  "options": {
    "encryptionEnabled": true,
    "publicEndpoint": false,
    "backupRetentionDays": 21
  }
}
~~~

An accepted response may look like:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-902
Content-Type: application/json

{
  "operationId": "op-902",
  "status": "WAITING_APPROVAL",
  "effectiveSpecRef": "spec-902-v1",
  "policyBundleRef": "org-retail-provisioning@v12",
  "approvalRequestId": "approval-217"
}
~~~

Note: **202 should only be returned after intent/operation is durably persisted**. Unapproved requests must not trigger provider side effects requiring approval. If the caller passes `encryptionEnabled=false`, the backend must reject or explicitly normalize per contract, never letting workers guess from defaults.

### 12.1. Idempotency and Scope

A request key should be scoped by actor/tenant/action/target and payload digest. Same key plus same payload returns the same logical operation; same key with different payload conflicts. Two clients using different keys to create the same resource need **logical resource uniqueness/claims** to prevent duplicates.

### 12.2. Server Never Trusts `tenantId` in URL as Permission

AuthN verifies the principal; AuthZ checks principal→tenant grants, service ownership, and action. If a `checkout` developer swaps `tenantId` to `fulfillment`, the IDP must deny even if profiles/guardrails match. **Mandatory controls and tenant permissions are independent checks.**

## 13. When to Place Hard Constraints in Templates, APIs, IaC, and Providers?

Policies must sit where side effects can be observed and blocked.

| Location | What It Can Do | Limitations |
| --- | --- | --- |
| Template registry | Provide safe defaults, schemas, profile IDs | Can be bypassed via API/provider calls |
| Portal/CLI | Explain options, preview effective spec | UX only; not a security boundary |
| Self-service API | AuthZ, mandatory validation, entitlements, quotas | May not yet know exact provider plan |
| Workflow execution | Recheck, apply pinned specs/approvals | Side effects cannot roll back atomically |
| IaC plan policy | Inspect resources to create/change/destroy | Plan may drift before apply |
| CI/CD approval | Control artifacts/deployment targets | Requires secure runners/workload identities |
| GitOps pre-merge/sync | Check desired changes | Existing resources may still drift |
| Kubernetes admission | Block out-of-policy Kubernetes objects/configs | Does not directly cover all cloud managed services |
| Cloud IAM/org policy | Constrain provider rights at write time | Cannot express every business/cost rule |
| Runtime observer | Detect post-create/manual drift violations | Has latency and requires remediation |

### 13.1. Layering Does Not Mean Uncontrolled Duplication

The same rule "production DBs must be private" can be:

- Described in the catalog/profile.
- Validated as an effective spec on the backend.
- Checked for public exposure by the IaC plan gate.
- Blocked via cloud provider permissions or org controls where supported.
- Scanned for drift at runtime.

Each layer plays **a different role**. If one layer drifts in policy version, telemetry/tests must catch it. Do not assume every provider exposes identical primitives to ban public endpoints.

## 14. Time-of-Check and Time-of-Use: Recheck Before Side Effects

An operation may be accepted at 09:00 while the worker calls the provider at 10:00. Meanwhile:

- Security bundle v12 upgraded to v13.
- The tenant was suspended.
- Approvals expired.
- A cloud region was banned for data residency.
- A database profile was deprecated.
- The resource owner changed.
- Prices/quotas/budgets shifted.

### 14.1. Pin Intent, Never Pin Permits Forever

Pin:

- Action and logical target resource ID.
- Effective spec and input digest.
- Template/module versions and IaC plan digest if applicable.
- Approval reference and quota reservation.
- Request-time policy decision evidence.

Yet before **execution side effects**, recheck:

- Current mandatory security restrictions.
- Tenant status and critical permission revocations.
- Approval scope/expiry.
- Quota reservation validity.
- Provider/account/resource owner bindings.
- Plan/apply targets and protected fields.

### 14.2. Pseudocode to Block Post-Acceptance Overrides

~~~ts
// Pseudocode; not an off-the-shelf runnable package.
async function executeResourceOperation(operationId: string) {
  const op = await operations.claimWithLease(operationId);
  const target = await resourceRegistry.getVerified(op.logicalResourceId);

  const policy = await policyAuthority.evaluate({
    phase: "EXECUTION",
    actorRef: op.actorRef,
    tenantId: op.tenantId,
    action: op.action,
    target,
    effectiveSpec: op.pinnedEffectiveSpec
  });

  if (policy.kind !== "PERMIT") {
    return operations.blockWithPolicyReason(op.id, policy);
  }

  await approvals.verifyScopeAndExpiry(op.approvalRef, op.pinnedSpecDigest);
  await quotas.verifyReservation(op.quotaReservationId);

  const plan = await provider.createPlan(op.pinnedEffectiveSpec, target);
  await policyAuthority.requireCompliantPlan(plan, policy);

  // Ensure plan identity/digest remains unchanged at apply time.
  const result = await provider.applyApprovedPlan(plan);
  await operations.checkpointExternalResult(op.id, result);
}
~~~

This pseudocode omits transactions/outboxes, lease fencing, provider idempotency, unknown outcomes, and retry budgets. Design those explicitly for production.

### 14.3. Apply Must Use the Exact Approved Plan

If an IaC plan is evaluated, then state shifts and the pipeline generates a new plan, the old decision **does not automatically cover the new plan**. Bind policy decisions to plan digests/artifacts, triggering re-plan/re-approval whenever inputs or state change.

## 15. Safeguards at GitOps and Kubernetes

Kubernetes/GitOps is a classic case: a developer can edit manifests directly in Git without touching the portal.

### 15.1. Recommended Policy Flow

~~~mermaid
flowchart TD
    Dev["Developer"] --> PR["Git PR changes desired manifest"]
    Portal["Portal / CLI request"] --> Change["Generate approved config/PR"]
    Change --> PR
    PR --> PRGate["Policy-as-code pre-merge gate"]
    PRGate --> Review["Review / approval"]
    Review --> Merge["Merge approved desired revision"]
    Merge --> GitOps["GitOps controller with scoped identity"]
    GitOps --> Admission["Kubernetes admission + RBAC"]
    Admission --> Runtime["Actual workload/resource"]
    Runtime --> Scanner["Continuous compliance observer"]
    Scanner --> Findings["Findings / remediation workflow"]
    Findings -. "PR to source of truth" .-> PR
~~~

A default like `securityContext.runAsNonRoot=true` in a Helm chart helps users. However, if a product prohibits privileged workloads, add **admission policies** and cluster RBAC to reject non-compliant custom manifests even post-merge.

### 15.2. Scoping Kubernetes Policies Properly

Example principles:

- Tenants cannot create privileged pods or out-of-scope `hostPath` mounts.
- Namespaces must carry system-verified owner labels.
- Container images must originate from approved registries.
- Runtime workloads cannot use `cluster-admin` service accounts.
- Network policies must match the isolation tier.
- Production storage resources enforce encryption/data policies where supported.

Use Kubernetes admission policies, policy controllers, or equivalent admission engines; verify **supported scope, fail modes, versions, and live enforcement** inside clusters rather than merely committing YAML to a repo.

### 15.3. Avoiding Controller Conflicts

If GitOps holds a tenant-owned value while a security controller directly patches the same field, they can overwrite each other. **Hard guardrails are best blocked prior to or at admission**, while post-violation remediation should respect field ownership/PR workflows. Reserve direct emergency patches for approved, audited incidents paired with reconciliation plans.

## 16. Providers, IaC, and Secrets: Where Defaults Are Easily Bypassed

Cloud providers typically expose far more parameters than the IDP portal displays. A template may default `encryption=true`, yet an IaC module or provider API may permit `false`. Control the **effective plan and the executor's actual permissions**, rather than trusting forms alone.

### 16.1. Evaluating IaC at Resource-Diff Level

A plan gate should verify:

- Resource kind and logical resource ID.
- Tenant, account/project, environment, and region.
- Encryption, network exposure, backup/retention, and required tags.
- Create, update, replace, and destroy operations.
- Module version, state/backend, and provider credentials.
- Approvals and costs/quotas if capacity changes.
- Approved input/spec digest.

For instance, a user picks an allowed `postgres-small` profile, yet a module update flips `publicAccessible` to `true`. A policy checking only profile names misses this; **plan-level validation** must reject the unsafe result.

### 16.2. IAM Enforces Directly at Write Time

Provider IAM, org policies, resource conditions, and workload identities block residual risks:

- Staging runners cannot alter production DBs.
- Database-provisioning workflows cannot edit organization IAM.
- GitOps controllers are scoped to specific clusters and namespaces.
- Resource deletion actions require dedicated roles with scope/approvals.
- Short-lived credentials and environment-segregated accounts.

Not every provider can natively express every enterprise rule. Map each guardrail to **concrete provider primitives** and test live write paths.

### 16.3. Defaulting to Secret References Is Not Enough

If the backend still accepts `plaintextPassword` and logs it to operations/logs, defaulting UI dropdowns to secret references does not protect data. For sensitive material:

- Constrain schemas to reject raw secrets where banned.
- Mandate approved secret managers/references or workload identities.
- Never store secrets in catalogs, Git, IaC plan outputs, or telemetry.
- Scope read permissions by tenant/service/environment.
- Maintain rotation/revocation and appropriate audit retention.

**Non-overridable secret handling** must be enforced across APIs, IaC, runtime credentials, and permission policies — not just templates.

## 17. Controlled Exceptions and Non-Waivable Limits

Not every non-default value is an exception. A developer raising TTL from 24 to 48 hours **within the permitted range** is just a valid override. Exceptions apply only when crossing a threshold designated as **exception-eligible**.

### 17.1. Classifying Rules by Exemption Eligibility

| Rule | Override Default Allowed? | Exception Eligible? | Who Decides? |
| --- | --- | --- | --- |
| Preview TTL default 24h, max 72h | Yes, within 1–72 | Only if max rule allows | Team/product for default; designated authority for max |
| Staging DB profile `small` | Yes, within allowlist | Possibly per entitlement governance | Product/platform owner within scope |
| Production `encryption=true` | Cannot send `false` | No if classified non-exception | Org policy owner governs root rule |
| Restricted data region allowlist | Pick valid regions only | No if non-waivable legal mandate | Governance/legal/security |
| Staging soft budget warning | Can create within other caps | Can review budget increase | Budget owner |
| Production delete approval | Cannot self-waive | No if mandatory rule | Authorized approver, never requester |

### 17.2. Exceptions Must Bind to the Right Rule and Resource

~~~yaml
# Sample exception strictly for an exception-eligible rule.
exception:
  id: exc-preview-421
  ruleId: preview.ttl.maximum
  tenantId: tnt-checkout
  serviceId: checkout/checkout-api
  environment: staging
  target:
    previewTtlHours: 96
  approvedBy: delegated-platform-approver
  reason: integration-test-window
  effectiveFrom: "2026-12-01T09:00:00Z"
  expiresAt: "2026-12-05T09:00:00Z"
  usageLimit: 1
  safeguards:
    - owner-notification
    - budget-reservation
    - verified-cleanup
~~~

**This example is valid only if** `preview.ttl.maximum` is flagged `exception-eligible` and the approver holds authority to exceed 72 hours. If max TTL is mandatory and non-exception, this exception **must be rejected**. Writing YAML does not manufacture authority.

### 17.3. Never Use One Exception to Bypass Other Rules

A TTL exception does not waive encryption, DB quotas, IAM, or regional restrictions. If a `checkout` actor tries applying an exception to `fulfillment`, the backend must reject it due to **mismatched tenant/resource scope**.

When an exception expires while a preview/database remains active, evaluate retention, cleanup, and resource state. Never auto-delete DBs holding critical data merely because a permission exception expired.

## 18. Approvals Differ from Policy Changes and Break-Glass

Three distinct actions exist:

1. **Approving a request** within an existing rule.
2. **Modifying a policy rule** or allowed value domain under policy administration rights.
3. **Performing an emergency action** when normal paths fail, under dedicated constraints/rights.

### 18.1. Who Can Change What?

| Role | Can Change | Cannot Self-Change |
| --- | --- | --- |
| Developer | User preferences within allowed range | Org mandatory policies |
| Team maintainer | Service/team defaults in scope | Parent hard caps or cross-tenant permissions |
| Product admin | Product defaults, child quotas, delegated entitlements | Data residency, encryption invariants |
| Template owner | Template implementations and reviewed defaults | Global security requirements |
| Budget owner | Budgets/approvals per cost center | Cloud IAM or cryptographic requirements |
| Security policy owner | Security rules per governance | Legal mandates outside delegated scope |
| Platform operator | Audited operation recovery | Turning any `DENY` into `PERMIT` |
| Emergency approver | Emergency actions in predefined scope | Silent bypass of non-exception rules |

### 18.2. Approvals Must Bind to Actual Inputs

Approvals record operation/tenant/action/target, plan or effective spec digest, policy version, expiry, and approver. An approval for `postgres-medium` in staging cannot be reused for `postgres-ha` in production after tampering with the payload.

### 18.3. Break-Glass Is Not a `skipPolicy` Flag

An API parameter `allowUnsafe=true` is not break-glass. Emergency routes require:

- Dedicated authorized identities with tightly bounded durations.
- Explicit action/resource/environment scope.
- Escalation/approval and documented reason.
- Minimal-privilege credentials.
- Tamper-resistant audits even when the portal is down.
- Post-incident review, credential revocation, and restoring desired state to the source of truth.

**Never use emergency routes to break truly non-waivable mandates.** If production recovery conflicts with an invariant, find a compliant recovery path or escalate to an authority empowered to amend the rule, if legally permissible.

## 19. Quotas and Budgets: Frugal Defaults Differ from Hard Limits

Config defaults favor low resource usage, whereas quotas and budgets are separate governance boundaries.

### 19.1. Common Scenarios

- Default preview TTL is 24h, hard max 72h.
- Default PostgreSQL is `small`, allowing `medium` if tenant entitlements/quotas permit.
- Default runner concurrency is 2, max 4 for team staging.
- Soft budget at 80% triggers warnings.
- Hard admission policy blocks new resources if projected cost exceeds approved caps.
- Provider physical quotas may be lower than the sum of all tenant quotas.

### 19.2. Quotas Must Reserve Atomically

Two requests seeing "one slot left" on a dashboard must not both provision resources. Quota systems need consistent **reserve-if-capacity** across involved scopes (organization/product/team/provider pool), with idempotency and reconciliation. Pre-filled defaults or pre-checks do not replace an atomic ledger.

A created resource whose operation `FAILED` may still consume quota. On delete requests, transition to `RELEASING` and release only upon provider proof/conditions. Timeouts do not prove resource absence.

### 19.3. Budgets Do Not Guarantee Actual Invoices Stay Below a Hard Ceiling

Billing lags, and estimates vary with region, storage, egress, backups, and duration. Describe hard budget admission as **limiting requests that increase spend under an approved model**, not an absolute guarantee of invoice totals.

When over budget, permit **safe cleanup/scale-down** per policy. Blocking all APIs leaves resources burning spend with no way to stop them.

## 20. Runtime Compliance: Staying Policy-Compliant Post-Creation

A service deployed safely yesterday can be changed via the cloud console, Git PRs, other pipelines, or provider updates. Thus, compliance must be evaluated against **observed resource state**, not just initial admission outcomes.

### 20.1. Separating Three Status Types

- **Operation success:** resource creation/update met completion criteria when it ended.
- **Runtime healthy:** application/resource satisfies operational readiness checks.
- **Policy compliant:** actual configuration satisfies effective policy based on sufficiently fresh evidence.

A DB can be healthy yet publicly exposed in violation of policy; a compliant DB can suffer performance degradation. Never collapse them into one green badge.

### 20.2. Inspection Loop

~~~mermaid
flowchart TB
    Policy["Effective mandatory policy + bounds"] --> Eval["Compliance evaluator"]
    Desired["Approved desired state"] --> Eval
    Actual["Cloud / Kubernetes observed state"] --> Eval
    Eval --> Result{"Outcome"}
    Result -->|"Compliant"| Record["Record evidence and observedAt"]
    Result -->|"Violation"| Find["Finding: tenant, rule, severity, owner"]
    Result -->|"Unknown"| Stale["Stale alert + bounded retry"]
    Find --> Decision{"Remediation safe?"}
    Decision -->|"Low risk"| Change["Scoped automatic correction"]
    Decision -->|"Requires review"| Approve["Ticket / approval workflow"]
    Decision -->|"Unsafe"| Contain["Contain + manual runbook"]
    Change --> Desired
    Approve --> Desired
    Stale --> Actual
~~~

### 20.3. Choosing Detect, Prevent, or Remediate

| Mode | Example | What to Avoid |
| --- | --- | --- |
| Prevent | Admission blocks privileged pods | Auditing only while still allowing apply |
| Detect | Flags legacy DB lacking backups | Treating detection as already fixed |
| Auto-remediate | Adds non-sensitive labels with clear owner | Overwriting fields owned by another controller |
| Approval-remediate | Migrates DB to encrypted profile | Deleting/recreating data without migration plan |
| Contain | Restricts public exposure during security incident | Using unaudited global root credentials |

If the observer cannot reach the cloud, compliance is **UNKNOWN/STALE**, not `COMPLIANT`. Findings require source, policy version, `observedAt`, logical target resource ID, and owner, while protecting sensitive evidence.

### 20.4. Preventing Controllers from Fighting

GitOps owns desired replicas; if a remediation job directly edits replicas to cut costs, both may overwrite each other infinitely. Define **field ownership**, preferring remediation via the source of truth or PRs. Direct emergency overrides require expirations and reconciliation workflows.

## 21. Migrating Legacy Resources to Mandatory Standards

Enterprises often run legacy resources predating new rules. Making a rule mandatory requires a transition plan rather than flipping on a blanket deny and demanding instant fixes everywhere.

### 21.1. Time-Based Enforcement Modes

| Mode | Applies To | Example |
| --- | --- | --- |
| Prospective | Blocks new non-compliant creates | New DBs must encrypt; legacy DBs tracked for migration |
| Grace period | Starts warnings, enforces deadline | 90 days to adopt new backup standard |
| Immediate | Rapid block/containment for severe risks | Ban new public DBs; remediate existing public endpoints |
| Controlled grandfathering | Legacy resource runs until migration date | Legacy service awaiting controller upgrade |

**Mandatory does not mean every legacy resource is deleted immediately.** Policy owners can establish authoritative transition rules and deadlines; tenants cannot self-relax parent mandates.

### 21.2. Migration Workflow

1. Inventory resources and ownership at the provider, not just catalog indices.
2. Classify data sensitivity, risk, downtime tolerance, and dependencies.
3. Define `effectiveAt`, deadlines, and exception classes if permitted.
4. Run audit-only/shadow checks to estimate blast radius.
5. Enforce new creates via API/plan/admission guardrails.
6. Allow actions moving legacy resources **toward compliance**.
7. For disruptive changes, build migration workflows with backups/cutover/rollback.
8. Verify via observers that resources reach compliant state.
9. Revoke legacy grants/paths and close exceptions per policy.
10. Record audits and DevEx friction for future policy rollouts.

### 21.3. Do Not Block Corrective Actions

An old public DB may violate new public-DB bans. A request flipping it to private is a **corrective change** that should be evaluated on its resulting state — never auto-DENY merely because its initial state is non-compliant. Conversely, requests expanding public access must be blocked.

### 21.4. Data-Bearing Resources Require Real Migration

Managed databases cannot always toggle encryption or regions in place. They may require replication, backups, network cutovers, app testing, credential rotation, and downtime windows. Never use "auto-remediation" to wipe live data.

## 22. Shared Resources and Boundaries Between Owning Tenants and Consumers

A Kafka cluster, artifact registry, observability backend, or ingress gateway may belong to the platform team while serving many product tenants.

### 22.1. Role Separation

- **Owner:** manages lifecycle and cluster-wide configuration per policy.
- **Operator:** delegated authority to run specific operations.
- **Consumer:** uses the resource under grants (topic prefix, namespace, rate limit, TTL).
- **Cost sponsor:** may fund a share of costs without automatically gaining admin rights.

For instance, `checkout` can create Kafka topics prefixed `checkout-` within granted quotas, yet cannot disable cluster encryption. **Consumer preferences** on topic retention must stay within bounds; **cluster mandatory policies** are enforced by owner/organization.

### 22.2. Checking at All Three Phases

- Request: consumer grant, prefix, resource class, and quotas.
- Execution: adapter identity restricted to scoped operations, owner bindings, and target accounts.
- Runtime: observer detects ACL drift, quota overruns, or broker config violations.

A service dependency in the catalog never grants rights to modify a shared resource. Resource-sharing grants require clear scopes, expirations, and audits.

## 23. Controlling Policy Changes: Versioning, Canaries, and Rollbacks

Changing a default can spike costs; a buggy mandatory rule can block every team or permit dangerous resources fleet-wide. Manage policies like production changes.

### 23.1. Change Risk Matrix

| Change | Risk | Mitigation |
| --- | --- | --- |
| Preview TTL default 24 → 12h | Developers lose previews unexpectedly early | Versioning, docs, announced rollout |
| Default DB small → medium | Costs/quotas climb | Cost estimates, canary |
| Narrow allowed regions | Operations blocked, data migration needed | Inventory, `effectiveAt`, migration plan |
| Mandate 14-day prod backups | Legacy resources flagged non-compliant | New-create enforcement + transition |
| Change deny precedence logic | Risk of over-permitting | Contract/security tests, canary, rollback |
| Global IAM policy change | Worker outages or privilege expansion | Scoped rollout and provider validation |
| Remove deprecated profile | Impacts pending workflows | Pin effective specs, deprecation window |

### 23.2. Rollout Process

1. Classify rule type: default, bounded, or mandatory.
2. Confirm owner and edit permissions at the right governance tier.
3. Write unit, integration, and adversarial tests.
4. Simulate/replay historical decisions or run audit-only to gauge impact.
5. Security/product/platform review and approve the policy bundle.
6. Publish immutable version/hash and effective time.
7. Canary in a safe scope; watch denials, errors, and submit-to-ready.
8. Progressive rollout with stop/rollback criteria.
9. Handle in-flight operations and legacy resources per transition rules.
10. Update runbooks, catalog entries, and CLI error guidance.

Shadow evaluation **only observes**; it does not replace hard enforcement. In security emergencies, immediate blocking may be necessary, while still auditing and assessing blast radius.

### 23.3. Policy Version Skew Risks

Worker A runs v12, Worker B runs v13. If an operation executes under a v12 permit while v13 security rules are active, re-evaluate critical changes or use rollout barriers. Store **policy evidence** and handle unknown policy availability by risk tier.

Never silently alter defaults on already accepted operations when workers run late: **pin effective specs**, while **rechecking current mandatory restrictions** before side effects per contract.

## 24. Audits, SLOs, and Developer Experience

To know whether a hard guardrail genuinely protects the system or just creates red tape, measure both correctness and usage outcomes.

### 24.1. Key Audit Fields

- Actor and verified tenant/resource context.
- Template/profile version, user overrides, and resolved defaults.
- Mandatory rule IDs, policy bundle hash, and decision reason.
- Quota/budget/approval references and idempotency scope.
- Operation ID, effective spec digest, and provider plan ID.
- Adapter identity, target account/region, and external IDs.
- Observed resource status, compliance findings, and remediation.
- Exception/break-glass activity with issuer, scope, and expiry.

Never write tokens, secrets, raw customer data, or full sensitive IaC state into audit logs.

### 24.2. Useful Metrics

| Metric | Meaning |
| --- | --- |
| Default adoption | Do template defaults fit developer needs? |
| Allowed override frequency | Which customizations do teams actually require? |
| Mandatory guardrail denial rate | Which rules block requests and why? |
| Policy evaluation error rate | Is the policy system reliable? |
| Unauthorized provider write attempts | Are there bypasses or mis-scoped workers? |
| Policy rollout blast radius | How many tenants did a new rule affect? |
| Runtime compliance coverage/freshness | How many resources have sufficiently fresh evidence? |
| Violation age/severity | How long do violations persist? |
| Exception count/expiry | Are expired exemptions still open? |
| Remediation success/failure | Are fixes safe and effective? |
| Time-to-first-deploy | Do safe defaults speed up onboarding? |
| Submit-to-ready | Do policy gates slow provisioning down? |
| Policy-related support tickets | Are denials explained clearly enough? |

A zero denial rate does not prove good policies if guardrails are bypassed. Conversely, 100% denials is no success either. Measure **fast self-service within safe bounds**.

## 25. Cross-Channel Test Suite to Prove Rules Cannot Be Relaxed

### 25.1. Value Testing Matrix

| Scenario | Expected |
| --- | --- |
| Omitted TTL | Receives versioned default |
| TTL inside bounds | Permitted after checks |
| TTL above parent cap | Denied |
| Product changes default inside allowed domain | Config change permitted |
| Product adds region outside parent allowlist | Policy administration denied |
| Production `encryption=false` | Denied at API and plan/admission |
| New template version has bad default | Rollout/plan blocked |
| Unschematized custom provider parameter | Rejected, not passed through |
| Request swaps `ownerTeamId` to another tenant | AuthZ/binding denial |
| Staging approval reused in production | Denied |
| Policy service unavailable | `INDETERMINATE`, no high-risk fail-open |
| Non-compliant resource corrected | Controlled corrective action |

### 25.2. Bypass Path Matrix

| Entry Point | What to Test |
| --- | --- |
| Portal form | Browser dev tools modifying payload |
| CLI/SDK | Sending fields hidden in UI |
| CI bot | Staging token requesting production |
| Direct API | Forged tenant IDs and target external IDs |
| Git PR | Editing manifests/Helm values to privileged |
| IaC inputs | Custom variable enabling public endpoint |
| IaC plan/apply | Plan hash differing from approved artifact |
| GitOps controller | Applying outside namespace/cluster scope |
| Kubernetes API | Service account trying to bypass admission |
| Cloud console | Operator editing config post-creation |
| Cross-tenant | `checkout` user trying to edit `fulfillment` DB |
| Break-glass | Audited/scoped emergency action respecting non-exception rules |

### 25.3. Async Failures and Races

1. One quota slot left, two concurrent requests → single reservation.
2. User leaves team after 202 → execution recheck per policy.
3. Approval expires before apply → block/re-approve.
4. Provider create timeout after side effect → observe-before-retry.
5. Duplicate queue delivery → zero duplicates.
6. Tenant suspended mid-provisioning → halt future side effects properly.
7. Runtime scanner disconnects → `UNKNOWN`/`STALE`.
8. Remediator and GitOps edit same field → no endless loop.
9. Faulty policy rollout → canary and rollback.
10. Legacy non-compliant resource → zero automatic data deletion.
11. Exception expires → owned re-evaluation/remediation.
12. Resource deleted outside IDP → safe inventory reconciliation and quota update.

**Testing that policy returns `DENY` is insufficient**: prove **zero unauthorized provider side effects** via live inventory/audits in controlled test environments.

## 26. Case Study: Checkout, Fulfillment, and Overridden Configs

### 26.1. Context

Northstar Retail has two product tenants, **checkout** and **fulfillment**, using the IDP for HTTP APIs, managed databases, and previews. Organization rules mandate:

- Mandatory production DB encryption.
- Private endpoints on production DBs.
- `restricted` data only in approved regions.
- Authoritative tenant/service/environment/cost labels.
- Production DB deletion requires approval and retention checks.

Checkout defaults to `postgres-small`, preview TTL = 24h. Fulfillment defaults to `postgres-medium`, TTL = 12h. Organization sets max preview TTL to 72h. Team `checkout-backend` can upgrade staging DBs from `small` to `medium` if budget remains.

### 26.2. Change Scenarios

| Request | Decision | Reason |
| --- | --- | --- |
| Checkout selects staging `medium` | May Permit | Valid default override within profile entitlement |
| Checkout sends production `encryption=false` | Deny | Mandatory non-overridable |
| Checkout picks parent-banned region | Deny | Child cannot widen allowlist |
| Checkout requests preview TTL=96 under non-exception 72 cap | Deny | No valid exception path |
| CI bot alters target account post-acceptance | Conflict/re-evaluate | Immutable intent and account ownership |
| Checkout tries editing `fulfillment` service | Deny | Cross-tenant AuthZ |
| Cloud console enables public endpoint | Runtime violation | Out-of-IDP drift needing detection/remediation |
| Product-admin edits global encryption rule | Deny | Insufficient policy-admin scope |
| Operator rolls back production when portal is down | Authorized emergency route | Must carry scope/audit; never drop hard invariants |

### 26.3. Key Takeaways

- Many non-default selections **are not violations**.
- A template applying a safe default properly does not prove the invariant is enforced.
- Product admin rights do not confer global policy editing rights.
- User permissions on a resource do not make every target state valid.
- After `202`, policy/version/quota/approvals can shift; workers must recheck.
- Runtime observers must catch manual edits that request gates never see.

## 27. Practical Exercise: Designing Policy Bundles

Assume an organization with three product tenants (`checkout`, `fulfillment`, `analytics`), a shared staging Kubernetes cluster, partitioned production DB accounts, and golden paths for HTTP API, PostgreSQL, PreviewEnvironment, and KafkaTopic.

### 27.1. Requirements

1. Tenants cannot waive production DB encryption or private networking.
2. `restricted` data resides only in approved regions.
3. Preview TTL defaults to 24h, max 72h.
4. Staging replicas default to 2, range 1–6.
5. Product `checkout` permits only `small`/`medium` staging DBs.
6. Production destructive actions require approvals and retention checks.
7. Kafka consumers only create topics within prefix/quotas, never delete the cluster.
8. CI bots only create previews for granted repos/tenants.
9. Resources carry authoritative tenant/service/owner/cost labels.
10. Over-budget tenants can still perform safe cleanup/scale-down.

### 27.2. Tasks

1. Classify each condition as default, bounded choice, mandatory, or approval.
2. Build a policy ownership table across organization/product/team/service.
3. Design a YAML schema separating defaults, bounds, and mandatory rules.
4. Define effective configuration merge order and provenance.
5. Specify reason codes for deny, approval, and unknown.
6. Map request/execution/runtime enforcement points.
7. Identify bypass paths if relying solely on the portal.
8. Write policy tests for child region expansion and `encryption=false`.
9. Design atomic quota reservations when two CI jobs race for the last slot.
10. Describe handling when defaults change while operations are pending.
11. Design a scoped TTL exception if permitted; note why it must deny if max is non-exception.
12. Propose a legacy migration plan for unencrypted production DBs.
13. Write a runtime finding schema and remediation decision tree.
14. Establish game-day security + DevEx metrics.

### 27.3. Solution Hints

Organization rules lock encryption, private-only networking, data residency, and labels. Products/teams customize TTL/replicas/default profiles within parent bounds. The API validates actor/tenant, effective spec, and hard constraints. Workers pin specs and recheck mandatory restrictions. IaC plans inspect actual configs, provider IAM constrains accounts, and GitOps/admission block out-of-scope manifests. Runtime scanners catch drift. Exceptions exist only where rules allow and must enforce expiry/approval/audit. Never turn "skip checks" into a normal input field.

## 28. Game Day: Testing Mandatory Rule Bypasses and Bad Default Rollouts

### 28.1. Hypothesis

"When developers or automation submit configurations violating mandatory guardrails across channels, providers never create rule-breaking resources; if a default/template/policy version is faulty, canaries catch and roll it back; runtime drift is detected without auto-deleting data."

### 28.2. Safety Boundaries

- Staging/test accounts only, small resources, separate Tenant A/B identities.
- Zero production customer data.
- Caps on cost, duration, and cloud API calls.
- On-call owner, kill switch, rollback plan, and audits ready.
- Halt immediately on cross-tenant changes, duplicate resources, or production impact.

### 28.3. Steps

1. Submit a request omitting TTL; verify default and provenance.
2. Submit a valid TTL and an out-of-bounds TTL; compare decisions.
3. Send `encryption=false` via CLI/API; verify `DENY` before side effects.
4. Open a Git PR/privileged manifest violating policy; verify gates.
5. Use a staging CI bot to request a production resource; verify provider IAM blocks it.
6. Have a tenant-admin try relaxing a parent mandatory field; verify policy-admin denial.
7. Switch canary default DB profile from `small` to `medium`; measure cost estimates and UX.
8. Publish a broken policy bundle to the test canary only; observe evaluation errors and roll back.
9. Create harmless config drift via cloud console; verify finding/`observedAt`.
10. Disconnect the observer; dashboard flips to `UNKNOWN` rather than `COMPLIANT`.
11. Reconcile quotas, external IDs, resource ownership, and audits; clean up test resources.

### 28.4. Pass Criteria

| What to Prove | Evidence |
| --- | --- |
| Defaults work | Effective spec + source/version |
| Valid overrides work | Accepted within allowed domain |
| Hard constraints hold | Zero out-of-policy provider actions |
| Cross-tenant isolation | No reads/writes outside granted scope |
| Policy-admin boundaries | Child cannot relax parent invariants |
| Canary/rollback works | Fault contained from tenant fleet |
| Runtime drift caught | Findings carry owner, policy version, `observedAt` |
| Fail-safe unknown | No false compliant reporting |
| Operation correctness | Zero duplicates with full trace/audit |
| Developer guidance | Clear reason codes + next actions |

## 29. Common Anti-Patterns

### 29.1. Making a UI Field Read-Only and Calling It Mandatory

APIs/CLIs can still send different values. **Backend and provider enforcement are required.**

### 29.2. A Single `allowOverride` Flag for Everything

Fails to separate editing defaults from relaxing constraints. **Need rule types, allowed domains, and authority models.**

### 29.3. Child Policies Adding Parent-Banned Values

A prohibited region cannot become valid because a product has a large budget. **Need explicit intersection/deny precedence.**

### 29.4. Hard Rules Set to Audit-Only Instead of Prevent

Rules sit in repos while violating resources keep getting created. **Enforce at the right PEPs.**

### 29.5. Safe Templates Paired with Unchecked Provider Plans

A buggy IaC module spins up a public DB. **Require plan validation and least-privilege IAM.**

### 29.6. Admins Editing Everything Due to Technical Privileges

Someone authorized to change defaults is not necessarily authorized to govern security policies. **Enforce separation of duties.**

### 29.7. Exceptions Modeled as a Global `skipPolicy` Flag

Lacks rule ID, scope, expiry, owner, or audit. **Enforce a strict exception contract.**

### 29.8. Break-Glass Implemented as a Shared Root Token

Cannot be attributed, constrained, or cleanly revoked. **Use controlled emergency access.**

### 29.9. Auto-Remediation Deleting Data-Bearing Resources

A finding never justifies destructive data wipes. **Prioritize data safety, owners, and approvals.**

### 29.10. Changing Defaults Mutating Already Accepted Operations

Intent warps when workers grab newer templates. **Pin effective specs.**

### 29.11. Reporting `COMPLIANT` When Observers Lose Data

False safety posture. **Enforce freshness and `UNKNOWN`/`STALE`.**

### 29.12. Using Quotas/Costs to Waive Security Rules

Invalid: extra budget does not unlock restricted regions or cross-tenant rights. **Keep gates independent.**

## 30. Checklist Before Allowing Teams to Customize Golden Paths

1. Which fields are **safe defaults**, bounded overrides, or hard invariants?
2. Who owns and can update **defaults**?
3. Who can modify **constraints**, and are approvals/versioning enforced?
4. Can parent organization rules be relaxed by children? If not, is that tested?
5. Do allowed values/ranges account for cross-field relationships?
6. Are unknown provider parameters rejected or validated?
7. Are tenant/service/environment/region resolved from authoritative sources?
8. Is backend AuthN/AuthZ independent of the portal UI?
9. Do request-time PEPs enforce mandatory rules and quota admission?
10. Do effective specs record value/provenance/version/digest?
11. Are operations accepted only post-durable-commit with idempotency?
12. Do workers recheck critical policies/approvals before side effects?
13. Do IaC plans/applies use exact approved artifacts/targets?
14. Are CI bots blocked from production authority?
15. Are GitOps paths/namespaces/clusters scoped?
16. Do Kubernetes admission and provider IAM genuinely block where possible?
17. Are defaults and mandatory standards updated consistently across channels?
18. Do legacy resources have transition deadlines and migration plans?
19. Do exception scopes/expiries apply only to exception-eligible rules?
20. Is break-glass least-privilege, audited, and followed by post-review?
21. Do runtime observers record `observedAt`/policy version and `UNKNOWN` semantics?
22. Does remediation consider data loss and controller ownership?
23. Are quotas/budgets/permissions evaluated independently rather than collapsed?
24. Do policy bundles have unit, integration, adversarial tests, and canaries?
25. Have cross-tenant API/CLI/CI/Git/provider bypass tests run?
26. Are policy errors distinguished from policy `DENY` in error reporting?
27. Do developers see why fields are locked and how to resolve blocks?
28. Is security/cost/DevEx telemetry sufficient to spot unintended impacts?
29. Are runbooks ready for faulty policy rollouts and stale observations?
30. Is there proof of **zero unauthorized side effects**, beyond isolated policy unit tests?

## 31. Summary

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, **safe defaults** make golden paths effortless and steer developers toward sound configurations; **non-overridable mandatory rules** establish boundaries that tenants and ordinary actors cannot break. One field can carry both a good default and a hard constraint; the distinction lies in **authority, allowed domains, policy precedence, and live enforcement**, not whether a portal control is enabled or disabled.

An effective design follows: **define policy owners and rule types → apply defaults to unspecified fields → constrain overrides within valid domains → reject mandatory violations → persist effective specs and decision evidence → recheck before side effects → enforce across IaC, GitOps, Kubernetes, and provider IAM → reconcile runtime state and remediate under control**.

The goal is not forbidding customization, but **enabling autonomy within clearly understood boundaries**. When developers know what they can customize, what cannot be relaxed, why, at what cost, and how to request valid changes, the IDP protects multi-team data and permissions while maintaining high self-service velocity and strong developer experience.
