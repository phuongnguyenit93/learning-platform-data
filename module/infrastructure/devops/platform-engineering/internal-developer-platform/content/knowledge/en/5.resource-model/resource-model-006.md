# Determining Which Attributes Are User-Selected vs. Platform-Managed

In an **Internal Developer Platform (IDP)**, developers need to create services, provision resources, and deploy through standardized *golden paths*, while the platform team handles infrastructure, security, operations, and cost governance. A seemingly small design decision shapes the entire experience: **for each attribute of a platform entity, who gets to choose it, who can change it, and who is accountable for maintaining it?**

Suppose a developer needs PostgreSQL for the booking service. They understand the application's required PostgreSQL version, minimum capacity, target environment, and data classification. They do not necessarily know which VPC, subnet, instance class, IAM role, or backup policy the organization has approved. If the form asks for too many infrastructure fields, the IDP simply mirrors a cloud console. If the form hides fields that determine application correctness, the platform provisions the wrong resource and prevents the developer from meeting real requirements.

This lesson belongs to the **Resource Model** chapter of **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Its goal is designing **attribute control** grounded in product value, accountability, and risk. This is essential for building the service catalog, project templates, self-service APIs, guardrails, and reconciliation—while generating metrics to evaluate developer ergonomics. All field names, API examples, and policies below are **illustrative designs**, not default schemas of Backstage, Kubernetes, or any cloud service.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Classify an attribute as **user-selected**, **user-constrained**, **platform-defaulted**, **platform-controlled**, **derived/computed**, or **observed/status**.
2. Ask the right questions to determine who has the context and authority to choose a value, rather than judging by how “technical” a field name sounds.
3. Design policy matrices by **entity kind**, **environment**, **service class**, **caller role**, and **lifecycle stage**.
4. Distinguish <code>requested</code>, <code>defaulted</code>, <code>effective</code>, and <code>observed</code> values, and know when to expose each to developers.
5. Build request schemas and self-service interfaces that grant freedom within safe bounds without weakening security constraints.
6. Identify attributes that are immutable, directly updatable, workflow-governed, or completely non-editable by users.
7. Design exception request flows with explicit permissions, scope, expiration, and accountability.
8. Evaluate model quality through database provisioning, service deployment, and developer feedback scenarios.

## 2. Scenario: Creating the Booking API from a Form

The booking system includes **System** <code>rental-core</code>, **Service** <code>booking</code>, **Component** <code>booking-api</code>, and environments <code>dev</code>, <code>staging</code>, and <code>production</code>. A developer uses the portal to create an HTTP service and request a database.

A form designed without clear accountability boundaries might expose:

~~~text
Service name:
Repository URL:
Kubernetes cluster:
Kubernetes namespace:
Cloud account:
Subnet:
Security group:
IAM role:
Container image:
CPU request:
CPU limit:
Replica count:
Database engine:
Database major version:
Database instance class:
Backup retention:
Encryption key:
Log destination:
On-call team:
~~~

Each of those fields may be needed by **some technical system**, yet that does not mean the service creator should enter them directly. If the portal lets users fill everything in by default, a typo in a subnet can cut off database access; picking an oversized instance blows through budgets; granting overly broad permissions introduces security risks.

Conversely, if the portal only offers a “Create App” button without asking for database version or messaging semantics, developers may receive infrastructure incompatible with their application.

**The real challenge:** every field must have **meaning to its user**, an **authoritative source**, and **change rules**. A field can sound deeply technical yet still belong to developers (e.g., engine major version); a field can look simple yet require strict platform control (e.g., legally regulated data residency region).

## 3. Six Attribute Control Categories

To design contracts systematically, start with six control classes. This is a **recommended taxonomy**, not a mandatory standard.

| Category | Who decides? | Examples | How it appears in portal/API |
| --- | --- | --- | --- |
| **User-selected** | Developer/owner chooses within general permissions | Display name, description, documentation links | Input/select field with schema validation |
| **User-constrained** | Developer selects from policy-approved values or bounds | Database version, service class, minimum storage | Dropdown/range explaining constraints |
| **Platform-defaulted** | Platform sets a default; developer may override when allowed | Preview TTL, workload size within a class | Shows suggested value and override rules |
| **Platform-controlled** | Platform/operator/policy sets and updates | Cloud account, subnet, IAM trust, mandatory encryption tier | Read-only, usually hidden in standard flows |
| **Derived/computed** | System computes from other inputs and rules | Canonical ID, selected placement, cost estimate | Returned in responses with source and timestamp |
| **Observed/status** | Controller/provider confirms from live systems | Resource instance ID, readiness, deployed revision | Rejected from user spec; displayed as status |

In some designs, <code>platform-defaulted</code> splits into **user-overridable** and **locked default**. What matters more than category count is that every attribute has a **clear owner, explicit write policy, and unambiguous source of truth**.

### 3.1. An Attribute's Category Can Depend on Context

Take <code>replicas</code>:

- A simple staging service might let developers pick any replica count between 1 and 3.
- Critical production workloads may enforce a policy-locked minimum replica count.
- Autoscaled workloads may let developers set **min/max**, while the autoscaler determines live replicas.
- Preview environments might fix replicas at 1 to control costs.

Therefore, never assign control solely by field name <code>replicas</code>. Consider **kind + environment + class + caller role + lifecycle phase + operational mode**.

### 3.2. Source of Truth Differs from Who Can Propose

A developer can **propose** a service class, while the policy engine retains authority to reject it. A developer can select a deployment strategy from a list, while the controller records the **actual applied strategy**. Having permission to edit a field does not mean requests bypass validation.

Separate three permissions:

- **Propose / write desired:** who can submit the desired value?
- **Approve / authorize:** who decides whether that value is permitted?
- **Observe / reconcile:** which system verifies the value has been applied?

This reflects the separation between **user intent**, **platform policy**, and **operational state**.

## 4. Ten Questions for Classifying an Attribute

Before adding a field to a self-service manifest, product owners and engineers should answer:

1. **Who has the right context?** Developers understand compatibility needs; the platform understands network topology and security baselines.
2. **Does the value change application behavior?** Engine versions, queue delivery semantics, and business processing timezones belong to the application.
3. **Does the value affect other tenants or users?** Shared clusters, quotas, org-wide routing, and encryption keys typically require strong constraints.
4. **What risk arises from a wrong value?** Data loss, downtime, leaked secrets, cost spikes, or merely an awkward display name?
5. **Can the choice be automated via policy/capability?** If the platform knows the class and environment, developers need not pick instance types.
6. **Does the value carry legal/contractual obligations?** Data residency must be modeled as a meaningful, strictly enforced constraint.
7. **Is the value stable across provider changes?** <code>minStorageGiB</code> survives migrations better than a cloud-specific SKU.
8. **Can fulfillment be verified after provisioning?** If not, do not promise it as a guaranteed attribute.
9. **What happens when it changes later?** Metadata edit, restart, migration, approval, or resource replacement?
10. **Is there a legitimate exception path?** Rare but valid requirements need a documented, governed override path.

### 4.1. Practical Decision Tree

~~~mermaid
flowchart TD
    A["New attribute"] --> B{"Describes live actual state only?"}
    B -->|"Yes"| OBS["Observed: written by controller/provider"]
    B -->|"No"| C{"Reliably computable from other data?"}
    C -->|"Yes"| DER["Derived: system computes + publishes source"]
    C -->|"No"| D{"Impacts security, tenants, data, or shared infra?"}
    D -->|"Yes"| E{"Expressible as a safe policy constraint?"}
    E -->|"Yes"| SELECT["Allow choosing constraint under policy"]
    E -->|"No"| PLATFORM["Platform-controlled or approval-gated"]
    D -->|"No"| F{"Must developers decide for app correctness?"}
    F -->|"Yes"| USER["User-selected / constrained"]
    F -->|"No"| DEFAULT["Platform default; consider bounded override"]
~~~

This tree is a discussion aid. Real attributes often combine multiple roles: users choose data classification, security owners define protection policies, and controllers verify encryption is enabled. In those cases, **split into distinct fields** instead of overloading one field with every responsibility.

### 4.2. Separating Requirements from Implementation Choices

Example availability requirements:

| Statement | Contract layer | Why |
| --- | --- | --- |
| “The app needs business-critical availability” | User-selected constrained intent/class | Expresses outcome and business criticality |
| “Must isolate failures across availability domains” | Constraint or class property | Meaningful to reliability |
| “Use node pool <code>np-12</code>” | Platform implementation | Tied to current cluster topology |
| “Run on cluster named <code>prod-e1</code>” | Actual/platform placement | May change during platform upgrades |
| “Deployment is running 3 replicas” | Observed status | Measured from runtime, not declared by developers |

All relate to availability, yet belong in different layers; forms should ask for **service tier and constraints**, leaving topology selection to the platform.

## 5. Control Matrices by Resource Type

An IDP should define an **attribute control matrix** for each product. Below are examples for three common journeys.

### 5.1. Creating a Service from a Template

| Attribute | Who chooses / maintains? | Notes |
| --- | --- | --- |
| <code>displayName</code>, <code>description</code> | Developer | Validate length, content, and edit permissions |
| <code>serviceSlug</code> | User-constrained | Unique in scope; renames follow workflow |
| <code>serviceId</code> | Registry-assigned | Immutable; never use repository as ID |
| <code>systemRef</code> | User-selected from permitted systems | Registry validates relationship and owner |
| <code>ownerRef</code> | Usually derived from creator's team; transfer workflow | Users cannot arbitrarily assign unrelated teams |
| <code>templateId</code> | User-selected from approved catalog | Templates must be versioned and supported |
| <code>repositoryName</code> | User-proposed per naming policy | Platform ensures uniqueness and proper permissions |
| <code>repositoryProvider</code> | Platform default; org-dependent | Optionally selectable when approved |
| <code>CI identity</code> | Platform-controlled | Workload identity, least privilege |
| <code>buildArtifactRef</code> | Generated by build system | Prevent arbitrary unverified artifact claims |

During service creation, templates **scaffold repos, CI configs, docs, and default metadata**; the registry preserves logical IDs and relationships. Changing Git providers or repository layouts later leaves the service ID intact.

### 5.2. Provisioning a DatabaseClaim

| Attribute | Control class | Key constraints |
| --- | --- | --- |
| <code>serviceRef</code> | User-selected within granted permissions | Must exist and be within authorized scope |
| <code>environmentRef</code> | User-constrained | Cannot exceed permitted target environments |
| <code>engine.family</code> | User-constrained | Some engines/classes restricted to certain environments |
| <code>engine.majorVersion</code> | User-constrained | Application compatibility and backend capability |
| <code>serviceClass</code> | User-constrained | <code>sandbox</code>, <code>standard</code>, <code>business-critical</code> are examples |
| <code>minStorageGiB</code> | User-constrained | Quotas, capacity, and cost |
| <code>dataClassification</code> | Declared by owner; validated by policy | Misclassifying downward introduces data protection risk |
| <code>consumerRefs</code> | User-constrained | Valid relationships within service/tenant |
| <code>backupPolicy</code> | Driven by service class, upgradable if supported | Cannot disable mandatory production backups |
| <code>dbInstanceClass</code> | Platform-controlled | Mapped from class/capacity and real limits |
| <code>networkSubnet</code> | Platform-controlled | Security/placement profile |
| <code>encryptionKeyRef</code> | Platform-controlled or approved ref | Never accept raw secrets or key material |
| <code>providerResourceId</code> | Observed | Populated only after successful provider provisioning |
| <code>connectionSecretRef</code> | Platform-created and access-controlled | Never return plaintext credentials |
| <code>status.phase</code> | Controller-observed | Rejected if sent in developer request body |

Criteria for <code>dataClassification</code> must be documented. Data owners understand content and purpose, yet cannot unilaterally downgrade classification to bypass policies; data governance verification or approval may be required.

### 5.3. Deploying a Component

| Attribute | Control class | Notes |
| --- | --- | --- |
| <code>componentRef</code> | User-constrained | Only components caller is authorized to deploy |
| <code>environmentRef</code> | User-constrained | Staging and production carry different gates/permissions |
| <code>artifactDigest</code> | Developer/pipeline selects from verified artifacts | Avoid deploying unverified mutable tags |
| <code>workloadClass</code> | User-constrained | <code>standard-http</code>, <code>worker</code>, <code>batch</code> |
| <code>minReplicas</code>, <code>maxReplicas</code> | User-constrained if class supports | Platform enforces minimums/capacity policies |
| <code>actualReplicas</code> | Observed | Determined by autoscaler/runtime |
| <code>cluster</code>, <code>namespace</code> | Platform-controlled | Derived from environment/placement |
| <code>serviceAccount</code>, <code>networkPolicy</code> | Platform-controlled | Least-privilege permissions and connectivity |
| <code>ingressHostname</code> | Platform-assigned or user-proposed under policy | Validate DNS, ownership, and TLS |
| <code>deployedRevision</code> | Observed | Sourced from delivery/runtime, never self-asserted by UI |

These tables help product teams align on **UI**, **contracts**, and **policies** before writing adapters. They also highlight where dedicated workflows are needed: changing owners or picking production hostnames cannot be treated like editing a plain text field.

## 6. Attributes Vary by Environment, Service Class, and Lifecycle

Control rules must be **context-aware**, not a static <code>editable: true</code> flag permanently attached to a field name.

### 6.1. Examples by Environment

| Attribute | Preview/dev | Staging | Production |
| --- | --- | --- | --- |
| Database class | Often allows sandbox | Standard per policy | Often restricted to production-certified classes |
| TTL | Developer-chosen within bounds | Per lifecycle/cost policy | Usually no arbitrary self-destruct TTL |
| Storage | Small quota, self-expandable | Within team quota | Changes require impact review |
| Backups | Per class, no guarantee on synthetic data | Recovery-testable configuration | Mandatory compliance with data policy and recovery objectives |
| Public exposure | Usually disabled by default | Per allowlist | Through managed gateway/domain/TLS |
| Deploy approval | Can be automatic | Automatic with checks | Based on criticality and release policy |
| Replica policy | Allows low replicas | Sized for testing | Enforces minimums matching SLO/capacity |

High criticality in production does not mean developers lose control over every attribute. They still choose revisions or rollout intent within permissions while the platform enforces appropriate guardrails.

### 6.2. Mutability Across Lifecycle Stages

At **create** time, developers choose engine family and major version. Once a database holds live data, changing engine family is no longer a simple config edit; it may require migration and approvals.

Define a baseline lifecycle behavior table for fields:

| Field | On create | On update | On retire/delete |
| --- | --- | --- | --- |
| Canonical ID | Server-assigned | Immutable | Retained for audit, never reused |
| Display name | User-selected | Renamable | Preserved in audit history |
| Database version | Chosen within capabilities | Via upgrade/migration workflow | No longer actionable once deprovisioned |
| Minimum storage | Chosen within quota | Expandable per policy; shrinking requires data review | Governed by retention/deprovision |
| Owner | Derived from context/bounded choice | Verified ownership transfer | Owner still responsible for data disposition |
| Placement backend | Platform-selected | Movable via controlled migration | Deprovisioned by provider per policy |
| Resource status | Reported by controller | Reconciled by controller | Verified deleted by controller |

### 6.3. Difference Between Action Permission and Approval Authority

A developer can **request a storage increase**, while exceeding team quota requires an approver. One team can **propose an ownership transfer**, which completes only after the receiving team accepts. Contracts can expose:

- <code>canRequest</code>: is the user allowed to submit a request?
- <code>allowedValues</code>: valid options in the current context.
- <code>requiresApproval</code>: which conditions trigger approval?
- <code>effectivePolicy</code>: which policy governs the outcome?
- <code>canApplyDirectly</code>: can it execute without a multi-step change workflow?

Never show an input as “editable” in the UI only for the API to consistently reject it due to missing permissions. Portals should query current capabilities/permissions to guide users down valid paths.

## 7. Data Contract Design: Desired, Effective, and Observed

A common error is storing a single <code>spec</code> and overwriting it with platform-chosen defaults. Developers then lose visibility into what they requested versus what the platform actually applied.

A clean design separates:

- **Requested spec:** values submitted and owned by the user.
- **Effective spec:** resolved values after defaults, policies, normalization, and accepted selections.
- **Planned implementation:** how the platform intends to fulfill it (can remain internal).
- **Observed status:** values confirmed by controllers from providers/runtimes.

Example request:

~~~yaml
# Example contract, not an off-the-shelf product schema
apiVersion: idp.example/v1
kind: DatabaseClaim
metadata:
  name: booking-data
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/staging
  engine:
    family: postgresql
    majorVersion: "16"
  class: standard
  capacity:
    minStorageGiB: 20
  data:
    classification: internal
  consumerRefs:
    - component:org-rental/booking-api
~~~

Condensed response after admission and successful provisioning:

~~~yaml
apiVersion: idp.example/v1
kind: DatabaseClaim
metadata:
  id: claim-7f2a
  name: booking-data
  generation: 1
  tenant: org-rental
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/staging
  engine:
    family: postgresql
    majorVersion: "16"
  class: standard
  capacity:
    minStorageGiB: 20
  data:
    classification: internal
  consumerRefs:
    - component:org-rental/booking-api
effectiveSpec:
  engine:
    family: postgresql
    majorVersion: "16"
  class: standard
  capacity:
    allocatedGiB: 25
  backup:
    policyRef: backup-policy:staging-standard
  network:
    profileRef: network-profile:private-staging
status:
  phase: Ready
  observedGeneration: 1
  resourceInstanceRef: resource-instance:org-rental/ri-a125
  conditions:
    - type: Provisioned
      status: "True"
      reason: ProviderConfirmed
    - type: ConsumerAccessReady
      status: "True"
      reason: BindingVerified
~~~

Here, the platform allocates 25 GiB to satisfy a **minimum** of 20 GiB because the backend provisions in discrete tiers. This is valid **provided the contract defines storage as a minimum**, exposes the allocated size, and stays within the user's cost/quota bounds. If the field had meant “exactly 20 GiB”, silently changing it to 25 GiB would be wrong.

### 7.1. Exposing Value Provenance

To build trust in resolved outcomes, record provenance:

~~~json
{
  "field": "effectiveSpec.backup.policyRef",
  "value": "backup-policy:staging-standard",
  "source": "platform-policy",
  "policyRef": "database-standard-v2",
  "resolvedAt": "2026-12-01T08:00:00Z"
}
~~~

For user-supplied fields, record <code>source=user-request</code>; for defaulted values, <code>source=platform-default</code>. Full provenance is unnecessary for trivial fields, but invaluable for security, cost, and compatibility fields.

### 7.2. Distinguishing Omitted, Null, and Explicit Values

These three payloads can mean completely different things:

~~~yaml
# A: omitted; platform applies class default
spec:
  backup: {}
---
# B: proposes disabling backup (likely rejected by policy)
spec:
  backup:
    enabled: false
---
# C: explicitly requests a published policy
spec:
  backup:
    policyRef: backup-policy:standard
~~~

If <code>null</code> is accepted, define explicitly whether <code>null</code> means “clear override”, “unspecified”, or “disable feature”. Never leave data-impacting changes to parser defaults. APIs should specify clear semantics for <code>PATCH</code>, field masks, or dedicated state-transition endpoints.

### 7.3. Never Copy Observed State Back into Requested Spec

If an autoscaler currently runs 5 replicas, that does not mean the developer requested 5. If a backend migrates regions within an approved group, never rewrite the developer's <code>environmentRef</code> into a specific cluster name. Keep **intent**, **applied decisions**, and **live observations** separate for clean audits and reconciliation.

## 8. Capability and Policy APIs Driving Dynamic Forms

Forms must not hardcode valid options in frontend code. A user authorized in both staging and production may see different eligible classes; quotas and provider capabilities also evolve over time.

Reference endpoint:

~~~http
GET /api/v1/capabilities/database-claims?serviceRef=service%3Aorg-rental%2Fbooking&environmentRef=environment%3Aorg-rental%2Fstaging HTTP/1.1
Authorization: Bearer <access-token>
~~~

Response **filtered by permissions and context**:

~~~json
{
  "apiVersion": "idp.example/v1",
  "kind": "DatabaseClaim",
  "environment": "staging",
  "fields": {
    "spec.engine.family": {
      "control": "user-constrained",
      "allowedValues": ["postgresql"],
      "required": true
    },
    "spec.engine.majorVersion": {
      "control": "user-constrained",
      "allowedValues": ["15", "16"],
      "required": true
    },
    "spec.class": {
      "control": "user-constrained",
      "allowedValues": ["sandbox", "standard"],
      "default": "standard"
    },
    "spec.capacity.minStorageGiB": {
      "control": "user-constrained",
      "minimum": 1,
      "maximum": 100,
      "unit": "GiB"
    },
    "spec.providerAccount": {
      "control": "platform-controlled",
      "visible": false
    }
  },
  "evaluatedAt": "2026-12-01T08:00:00Z",
  "policyVersion": "database-policy-v2"
}
~~~

This illustrates dynamic UI/contract metadata. **Do not treat the returned choices as an eternal permit**: policies, quotas, and capabilities can change before the user clicks Create. The server must revalidate the payload at submission and before risky execution steps.

### 8.1. A Schema-Valid Request Can Still Fail Authorization

Example:

~~~yaml
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/production
  class: business-critical
~~~

A developer might submit a syntactically valid request yet lack permission to provision production databases. The API must reject via **authorization**, regardless of whether the frontend hid the option. Never rely solely on UI checks, because scripts or CLIs call the API directly.

### 8.2. Response When a Locked Field Is Submitted

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json

{
  "error": {
    "code": "FIELD_PLATFORM_MANAGED",
    "message": "The providerAccount attribute is managed by the platform.",
    "fieldErrors": [
      {
        "path": "spec.providerAccount",
        "reason": "READ_ONLY_FIELD"
      }
    ],
    "nextActions": [
      "Remove the field from the request manifest",
      "Check supported region/placement options if you have special requirements"
    ],
    "requestId": "req-7f2a"
  }
}
~~~

Depending on API conventions, client-submitted locked fields may return 400 or 422; what matters is **never silently trusting client values** and returning a clear reason. Never disclose internal account names or network details to unauthorized callers.

## 9. Machine-Readable Schemas Should Reflect Permissions and Lifecycles

Separate schemas into **input schema**, **output schema**, and **policy metadata**:

- **Input schema** defines fields developers may send for a given operation.
- **Output schema** describes platform responses, including computed and observed fields.
- **Policy metadata** specifies allowed values, approvals, and defaults by identity, class, environment, and time.
- **Transition contract** specifies which fields are mutable and which changes require workflows.

Simplified schema:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "DatabaseClaimCreateSpec",
  "type": "object",
  "required": ["serviceRef", "environmentRef", "engine", "class"],
  "additionalProperties": false,
  "properties": {
    "serviceRef": { "type": "string", "minLength": 1 },
    "environmentRef": { "type": "string", "minLength": 1 },
    "engine": {
      "type": "object",
      "required": ["family", "majorVersion"],
      "additionalProperties": false,
      "properties": {
        "family": { "const": "postgresql" },
        "majorVersion": { "type": "string", "pattern": "^[0-9]+$" }
      }
    },
    "class": {
      "type": "string",
      "enum": ["sandbox", "standard", "business-critical"]
    },
    "capacity": {
      "type": "object",
      "additionalProperties": false,
      "properties": {
        "minStorageGiB": { "type": "integer", "minimum": 1 }
      }
    }
  }
}
~~~

This schema intentionally **omits** <code>cloudAccount</code>, <code>subnet</code>, <code>resourceInstanceId</code>, and <code>status</code> from input. Setting <code>additionalProperties: false</code> on relevant objects helps reject unexpected fields.

**Important note:** annotations like <code>readOnly</code> in OpenAPI/JSON Schema are not self-enforcing authorization controls. The server must still verify write permissions, separate request DTOs from internal domain models, and block controller-owned fields. Serializing the same model for both input and output easily introduces **mass assignment** vulnerabilities on fields like owner, status, or tenant.

### 9.1. Designing Update Schemas

Create and update rarely share **identical edit permissions**. Engine version may be selectable at creation, yet later changes require an upgrade operation; owner changes go through transfer workflows; resource IDs are immutable.

Define explicitly:

~~~text
CreateDatabaseClaim:
  engine.majorVersion: writable (constrained)
  class: writable (constrained)
  minStorageGiB: writable (constrained)
  providerAccount: forbidden

UpdateDatabaseClaim:
  minStorageGiB: writable with quota check
  engine.majorVersion: upgrade workflow only
  data.classification: governed change workflow
  providerAccount: forbidden
  status: forbidden
  id: immutable
~~~

Exposing a generic <code>PATCH</code> endpoint does not mean every field is patchable. The server must enforce field-level authorization after resolving identity and context.

## 10. Platform Defaults: Reduce Effort While Staying Transparent

Good defaults cut down decision fatigue. However, defaults are only helpful when users know **what was chosen** and **under what conditions defaults change**.

### 10.1. Common Default Types

| Type | Example | Rule |
| --- | --- | --- |
| **Context default** | Environment inferred from active workspace | Display clearly to prevent mis-deployments |
| **Product class default** | <code>standard</code> database gets default backup policy | Publish characteristics and limits |
| **Policy-enforced value** | Encryption always enabled for confidential data | Disallow overrides violating policy |
| **Calculated default** | Baseline replicas derived from class and estimated load | Document how to adjust/bound if needed |
| **Operational default** | Log/metrics destination per environment | Can be read-only, must be inspectable |
| **Temporary environment default** | Preview gets 48-hour TTL | Display expiration time and renewal permissions |

**“Default” does not mean “ignorable”**. An omitted request field can still result in consequential platform behavior. Effective specs should surface the resolved value so developers never guess.

### 10.2. When Defaults Change

Suppose the <code>standard</code> policy increases backup retention from 7 to 14 days. Two strategies exist:

- **Snapshot-at-create:** existing resources keep 7 days until explicitly migrated/updated.
- **Continuously-managed:** controllers roll out the new policy to existing class resources via defined workflows.

Neither is universally right. The platform team must publish **per-version semantics**, impact, and change processes. In production, altering retention affects cost, compliance, and data; never apply silently if policies demand explicit control.

### 10.3. When Users Are Allowed to Override

Permit overrides when they deliver clear value and the platform can enforce boundaries. For example, developers might pick a 24–72 hour TTL for preview environments while being forbidden from disabling auto-expiry altogether.

Override rules should include:

1. Value boundaries (enums/ranges).
2. Role and environment permissions.
3. Quota and budget checks.
4. Update/rollback rules.
5. Audit records.
6. Clear responses showing whether the override was accepted or blocked.

## 11. Immutability and Mutability Rules per Attribute

Models should distinguish **immutable**, **mutable metadata**, **conditionally mutable**, **workflow-only**, and **observed-only**.

| Change classification | Meaning | Examples |
| --- | --- | --- |
| **Immutable** | Cannot change after creation; create a new entity if needed | Canonical ID, kind |
| **Mutable metadata** | Directly editable within permissions | Display name, description, documentation links |
| **Conditionally mutable** | Editable when quota/role/phase conditions hold | Minimum storage, replica bounds |
| **Workflow-only** | Changed via approval/migration workflows | Owner transfer, data region, engine major version |
| **Observed-only** | No user write API | Actual replicas, provider ID, Ready conditions |

An attribute not being directly editable does not mean developers cannot change it. They can submit a **change request** showing expected impact, and the platform executes the appropriate workflow.

### 11.1. Example: Requesting Upgrade from PostgreSQL 15 to 16

If the database serves production, a direct patch:

~~~http
PATCH /api/v1/database-claims/claim-7f2a
Content-Type: application/json

{
  "spec": {
    "engine": {
      "majorVersion": "16"
    }
  }
}
~~~

may be **disallowed** if the contract mandates version upgrades through a dedicated workflow. The API should return an error with next actions:

~~~json
{
  "error": {
    "code": "FIELD_REQUIRES_WORKFLOW",
    "fieldErrors": [
      {
        "path": "spec.engine.majorVersion",
        "reason": "UPGRADE_OPERATION_REQUIRED"
      }
    ],
    "nextActions": [
      {
        "action": "CREATE_UPGRADE_REQUEST",
        "target": "/api/v1/database-upgrades"
      }
    ]
  }
}
~~~

Upgrade workflows check compatibility, backups, downtime impact, rollback plans, and approvals. Never treat every edit to <code>spec</code> as harmless or instantaneous.

### 11.2. Avoiding Races During Edits

If two callers expand storage or edit ownership simultaneously, enforce **optimistic concurrency** with ETags/generations:

~~~http
PATCH /api/v1/database-claims/claim-7f2a
If-Match: "generation-4"
Content-Type: application/json

{
  "spec": {
    "capacity": {
      "minStorageGiB": 40
    }
  }
}
~~~

If the version changed, the server returns <code>412 Precondition Failed</code> instead of clobbering newer edits. Enforce both field-level authorization and version checks inside the appropriate transaction boundary.

## 12. Where Should Guardrails Live?

For field-level controls, distinguish **three enforcement layers**:

- **Portal/CLI:** helps users see which fields are available and why others are locked.
- **API server:** authoritative enforcement of schemas, identity, policies, field-level authorization, and concurrency.
- **Controller/adapter:** re-evaluates relevant constraints at execution time and verifies observed state.

Disabling an input in the frontend is never a security boundary; attackers or scripts call APIs directly. Moreover, policies can shift between request acceptance and controller execution. High-risk constraints must be re-verified.

### 12.1. Context-Aware Policy Model

Illustrative policy expression:

~~~text
canWrite(field, caller, object, action, environment) =
  field is declared writable for action
  AND caller has permission on object and environment
  AND proposed value is within allowed domain
  AND object lifecycle permits the change
  AND quotas and data policies are satisfied
  AND required approval exists when applicable
~~~

Outcomes should distinguish:

- <code>ALLOWED</code>: operation is valid.
- <code>DENIED_BY_PERMISSION</code>: caller lacks authority.
- <code>INVALID_VALUE</code>: value outside permitted domain.
- <code>POLICY_CONSTRAINT_VIOLATION</code>: violates data/region/quota policies.
- <code>WORKFLOW_REQUIRED</code>: requires dedicated workflow.
- <code>UNSUPPORTED_CAPABILITY</code>: no backend satisfies it.
- <code>CONFLICT</code>: state/revision changed concurrently.

Every denial needs a **clear reason and remediation path**. Never leave users guessing valid values by trial and error.

### 12.2. Mandatory API Test Scenarios

| Request | Expected outcome |
| --- | --- |
| Developer submits <code>status.phase=Ready</code> | Rejected; controllers own status |
| Developer submits <code>tenant=other-org</code> | Verify identity and reject out-of-scope access |
| Selecting a cloud instance class outside policy | Reject undeclared contract field |
| Selecting a PostgreSQL major version with no supporting backend | Capability error; never silently pick another version |
| Disabling database backups in production | Rejected by policy or non-overridable class |
| Increasing storage beyond quota | Rejected or routed to quota request; never over-allocate |
| Setting owner to a team that did not accept handover | Disallowed; route to ownership transfer workflow |
| Staging deployment pointing to production database | Cross-environment binding check rejects |
| Caller resends idempotency key with different payload | Conflict error; no duplicate created |
| Policy changes after API accepted request | Controller re-evaluates mandatory constraints before acting |

Tests must exercise **direct API calls**, not just portal UI clicks.

## 13. Designing the UX: Hiding Complexity in the Right Places

A well-designed form reduces default decisions without sacrificing explainability.

### 13.1. Basic Mode for Developers

Example “Provision database” journey:

1. Choose an authorized **service**.
2. Choose a permitted **environment**.
3. Choose a compatible **PostgreSQL version**.
4. Choose a **database class** with documented behavior.
5. Choose **minimum storage** and **data classification**.
6. Review **expected applied values**, quotas, sourced cost estimates (if available), and deletion policy.
7. Submit, receive an operation ID, and track to Ready.

Cloud accounts, subnets, IAM, backup jobs, and monitoring agents are handled by the platform. Developers can still inspect authorized details under **operation details** when troubleshooting.

### 13.2. Advanced Mode for Authorized Users

For specialized requirements, surface:

- Placement preferences across approved regions/providers.
- Specialized workload classes.
- Compatibility features or extensions listed in the capability catalog.
- Extended capacity bounds within policy limits.
- Links to exception requests and impact assessments.

Advanced mode **never bypasses policy**. It unlocks legitimate options for authorized teams with special needs instead of pushing them outside the IDP.

### 13.3. Explaining Why a Value Is Locked

Instead of a bare “Cannot edit”, show:

> **Backup policy: Staging Standard** — platform-managed by the selected class. If you need higher recoverability, select another class or submit a change request.

This ties the constraint back to the **product contract**, without requiring developers to decipher Terraform module names or internal IAM policies. If a field is locked due to missing permissions, the UI can offer a link to request access per organizational processes.

## 14. Field Ownership Is an Operational Responsibility, Not Just UI

Whoever governs a field is also responsible for keeping its data accurate.

| Field group | Authoritative source | Freshness verification |
| --- | --- | --- |
| User request | Authenticated manifest/portal/API | Spec generation, audit |
| Team owner | Directory + ownership workflow | Resolve ref, active team check |
| Policy/defaults | Platform product policy/catalog | Policy version and review schedule |
| Capabilities | Backend adapters/capability registry | CheckedAt, provider state |
| Placement | Planner/controller | Plan ID and resource mapping |
| Provider external ID | Provider/controller | Reconciled resource inventory |
| Deployment revision | CI/CD and runtime | Observed digest/revision |
| Health/Ready | Controller/observability | Last observed at + conditions |
| Cost estimate | Cost model/provider pricing feed | Timestamp, region, and assumptions |

If a field is **platform-managed** yet nobody checks for drift or updates it when backends change, locking the field in the UI achieves nothing operationally.

### 14.1. Drift Between Effective and Observed

Suppose the effective spec requires backups on the staging database, yet an operator disables backups directly in the provider console. The controller must detect the divergence and enforce policy:

~~~mermaid
flowchart TD
    DES["Requested + Effective Spec"] --> RECON["Controller reconciles"]
    RECON --> OBS["Read Provider/Runtime"]
    OBS --> DECIDE{"Live attributes meet contract?"}
    DECIDE -->|"Yes"| READY["Condition met / Ready"]
    DECIDE -->|"No"| RISK{"Safe to auto-remediate?"}
    RISK -->|"Yes"| FIX["Reconcile per policy"]
    FIX --> RECON
    RISK -->|"No"| BLOCK["Degraded / Alert / Approval"]
    BLOCK --> REVIEW["Operator investigates and resolves"]
~~~

Do not auto-remediate every drift; temporary incident mitigations may need manual approval first. Still, status must clearly reflect that **the contract is currently unmet**. An existing resource instance does not prove every policy remains intact.

### 14.2. Claimed vs. Applied Differences

If a developer requests <code>minStorageGiB=20</code> and the platform provisions 25 GiB, both numbers are useful. If a developer declares data as synthetic yet the actual resource holds confidential data, the catalog needs mechanisms to inspect and correct classifications rather than blindly trusting manifest labels.

Sound metadata tracks **declared source**, **observed source**, **confidence**, and **conflict resolution accountability**.

## 15. Escape Hatches: Handling Rare Requirements Responsibly

No standard attribute set fits every workload. For instance, a service may need a PostgreSQL extension not yet included in standard classes, or a specialized network placement.

Rather than opening raw provider parameters to all requests:

~~~yaml
# Illustrates a scoped exception request
apiVersion: idp.example/v1
kind: PlatformException
metadata:
  name: booking-db-extension-request
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/production
  fieldPath: spec.engine.extensions
  requestedValue: postgresql-extension-x
  reason: "Can extension cho logic tim kiem"
  ownerRef: team:org-rental/team-rentals
  expiresAt: "2027-03-31T00:00:00Z"
  fallbackPlanRef: docs:booking-db-migration
~~~

This illustrates a **capability exception request**, not an automatic extension toggle. The workflow evaluates compatibility, security, provider support, ownership, operational impact, and expiration.

### 15.1. When Should an Exception Graduate to a Core Product Feature?

If multiple teams repeatedly ask for the same extension or workload pattern, it signals the **platform product is missing a common requirement**. The product owner should assess:

- User count and business impact.
- Security and operational risks.
- Ongoing maintenance cost of the capability.
- Ability to run conformance tests across backends.
- Whether to introduce a new class or public feature flag.

An overused escape hatch signals that golden paths are falling short. Exception metrics should guide product improvements, not merely penalize teams with distinct needs.

## 16. Cost and Quota Governance via Attribute Controls

A primary reason not to let developers pick arbitrary instance sizes is **cost and capacity governance**. Yet if the platform hides all financial impact, teams cannot take ownership of their usage.

A balanced approach:

1. Developers pick a **service class** and **minimum storage/load**.
2. The platform computes placement, actual SKU, and cost estimate from available backends.
3. The API displays **sourced, timestamped estimates with assumptions** prior to confirmation if supported.
4. Policy checks quotas/budgets and triggers approvals when limits are exceeded.
5. Controllers tag instances with owner and cost center to reconcile actual spend.
6. The portal alerts when usage or spend approaches class thresholds so developers can adjust intent.

**Never present estimated costs as an exact invoice.** Prices vary by provider, region, usage, taxes, and enterprise agreements. Without reliable pricing feeds, display **relative tiers** or prompt for a cost review rather than inventing numbers.

### 16.1. Minimums, Preferred Targets, and Maximum Caps

A single <code>storageGiB</code> field is often ambiguous. For some products, model explicitly:

~~~yaml
capacity:
  minStorageGiB: 20
  preferredStorageGiB: 30
  maxCostPerMonth:
    amount: 100
    currency: USD
~~~

This is a **semantic example**, not a default capability. If budget constraints are supported, the planner must define what happens when minimum capacity and maximum budget conflict: fail clearly, request budget approval, or suggest another class. Never silently provision below the requested minimum.

## 17. End-to-End Example: From Template to Running Resource

A developer selects an HTTP service template, creates <code>booking-api</code>, requests a database, and deploys to staging.

~~~mermaid
sequenceDiagram
    actor DEV as Developer
    participant UI as Portal / Template
    participant API as Self-service API
    participant POL as Policy + Capability
    participant CAT as Catalog / Desired
    participant CTRL as Controller
    participant PROV as Provider / Runtime
    DEV->>UI: Select service, environment, class
    UI->>API: Fetch allowed fields/defaults
    API->>POL: Check context and permissions
    POL-->>UI: Permitted choices
    DEV->>UI: Submit DatabaseClaim
    UI->>API: Request + idempotency key
    API->>POL: Revalidate all fields
    POL-->>API: Allowed
    API->>CAT: Write requested/effective + operationId
    API-->>DEV: Accepted + operationId
    CTRL->>CAT: Read desired state
    CTRL->>PROV: Provision per placement/policy
    PROV-->>CTRL: Resource instance + observed
    CTRL->>CAT: Write binding, conditions, status
    DEV->>API: Query operation/resource
    API-->>DEV: Effective values + Ready/Failed
~~~

What the developer **chooses** in this journey: authorized service, environment, class, engine version, minimum capacity, and consumers. What the platform **manages**: IDs, provider accounts, networking, IAM, instance sizing, class backup policies, secret/bindings, and observed status. Elevated actions route through published dedicated workflows.

### 17.1. Transparent Response Contract

A response prior to provisioning completion might show:

~~~json
{
  "operationId": "op-booking-db-01",
  "phase": "Accepted",
  "requested": {
    "engineVersion": "16",
    "class": "standard",
    "minStorageGiB": 20
  },
  "effective": {
    "engineVersion": "16",
    "class": "standard",
    "backupPolicy": "staging-standard",
    "networkProfile": "private-staging"
  },
  "managedFields": [
    "providerAccount",
    "subnet",
    "iamRole",
    "resourceInstanceId",
    "status"
  ],
  "links": {
    "operation": "/api/v1/operations/op-booking-db-01"
  }
}
~~~

**Accepted is not Ready.** Effective fields at admission may still represent a **planned target**; if placement or quota shifts, the platform re-evaluates. Where attributes may adjust during provisioning, distinguish **planned effective** from **applied/observed** and record provenance.

## 18. Anti-Patterns and Consequences

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Exposing every cloud API field in forms | High cognitive load, provider lock-in | Create intent contracts and classes |
| Hiding app compatibility fields | Provisions incompatible engines/protocols | Allow choosing version/semantics within capabilities |
| Locking fields only on the frontend | Direct API calls still mutate sensitive fields | Enforce in API server and controllers |
| Using a global <code>editable</code> flag | Wrong permissions across environments, roles, or phases | Make decisions context-aware |
| Overwriting requested spec with defaults/provider values | Loses original intent, breaks audits | Separate requested/effective/observed |
| Treating <code>readOnly</code> annotations as authorization | Mass assignment and unauthorized status tampering | Separate request DTOs + policy write checks |
| Allowing overrides of mandatory backup/encryption | Policy violations and data loss | Block overrides against guardrails |
| Letting users edit owner team arbitrarily | Breaks accountability, permissions, and audits | Ownership transfer workflows |
| Changing database engines via plain PATCH | Outages or failed migrations | Upgrade/change workflows |
| Leaving defaults undocumented | Surprises around retention/TTL/costs | Expose effective spec and provenance |
| Using provider ID as service ID | Infrastructure moves break links | Stable logical IDs |
| Rejecting all non-standard requirements | Shadow infrastructure and poor UX | Governed escape hatches |
| Allowing raw overrides for any request | Golden paths lose safety guarantees | Scoped features/classes and time-bound exceptions |
| Tracking only form completion % | Masks runtime failures | Measure time to usable, drift, and support load |
| Not re-checking policies at execution | Provisions non-compliant resources after policy changes | Revalidate at high-risk steps |

## 19. Practice: Deciding Ownership per Field

**Context:** the platform team is rolling out “Create HTTP service and staging database” to three development teams. They have standardized the service catalog, templates, team-based permissions, and basic service classes. One team wants to choose replica counts; a second wants a PostgreSQL extension; the third wants to place its database in a specific cloud region.

### 19.1. Exercise A — Field Classification

Classify each field below into the six categories from Section 3, explain why, and note contexts that could alter permissions:

| Field | Your classification | Questions to answer |
| --- | --- | --- |
| <code>service.displayName</code> | ... | Does it affect operations or permissions? |
| <code>service.ownerRef</code> | ... | Has the new owner accepted? |
| <code>database.majorVersion</code> | ... | Does the application have compatibility needs? |
| <code>database.instanceClass</code> | ... | Can it be mapped from class and quotas? |
| <code>database.backupPolicy</code> | ... | What do class and environment mandate? |
| <code>database.providerResourceId</code> | ... | Who confirms it from the provider? |
| <code>database.dataClassification</code> | ... | Who understands the data and approves protection levels? |
| <code>deployment.artifactDigest</code> | ... | Has the artifact been built and verified? |
| <code>deployment.actualReplicas</code> | ... | Controlled by autoscaler or caller? |
| <code>deployment.namespace</code> | ... | Do developers need to know exact topology? |
| <code>environment.allowedRegions</code> | ... | Is this policy or user preference? |
| <code>status.Ready</code> | ... | What is the verification source? |

### 19.2. Exercise B — Designing Manifests and Policies

Developer request:

> “Booking service running in staging, PostgreSQL 16, at least 20 GiB, standard class. Internal data. I want two API replicas and permission to use the database.”

Design:

1. A <code>DatabaseClaim</code> manifest containing only fields the developer is allowed to send.
2. A deployment intent manifest with <code>artifactDigest</code>, environment, and valid replica policy.
3. An effective spec response where the platform picks network/backup profiles without user input.
4. Two policies: block requests directly submitting <code>providerAccount</code>, and block staging-to-production bindings.
5. An error envelope with field path, code, and next action when the requested PostgreSQL version is unsupported in staging.
6. A process if the developer needs an extension or region outside the approved list.
7. A workflow for changing major version on a database holding production data.
8. Three metrics to evaluate whether the new form lowers developer friction.

### 19.3. Reference Answers

**Display name:** user-selected; validate format. **Owner:** derived from context or chosen from eligible teams; changes go through transfer workflows. **PostgreSQL version:** user-constrained; API/adapter checks capabilities. **Instance class, namespace, provider ID:** platform-controlled or observed. **Backups:** platform-applied per class/environment; allow upgrades if supported. **Data classification:** declared by owner, validated/approved by policy/data governance. **Artifact digest:** caller chooses from verified builds; delivery/runtime confirms deployed digest. **Actual replicas and Ready:** observed-only.

When staging does not yet support the requested version, return <code>UNSUPPORTED_CAPABILITY</code>, field <code>spec.engine.majorVersion</code>, valid options if caller is authorized to see them, and an exception request path. Never silently switch versions. If a region is governed by data residency, never move providers merely to optimize cost.

A solid starter metric set: **time to usable resource**, **% of requests completing without manual intervention**, and **% of field/policy errors resolved via self-service**. Cross-check against exception counts, support tickets, and developer feedback to improve the catalog.

## 20. Self-Check Questions

**Question 1.** Is an attribute selected in the portal automatically accepted by the API?  
**Hint:** No. The API must verify identity, permissions, policies, quotas, and backend capabilities; the portal only guides selections.

**Question 2.** PostgreSQL major version is a technical field. Should the platform always choose it automatically?  
**Hint:** No. Version impacts application compatibility, so developers usually need to choose within supported capabilities.

**Question 3.** Should <code>status.phase=Ready</code> appear in a create request?  
**Hint:** No. That is observed state updated by controllers after verification.

**Question 4.** When a user omits backup policy, the platform applies a default. Should the applied value be shown to the user?  
**Hint:** Yes, especially when it impacts recoverability, data, or cost.

**Question 5.** A developer wants to lower classification from confidential to internal to use a cheaper class. Should that be allowed via a simple field edit?  
**Hint:** No. Data semantics, permissions, and proper approval workflows must govern it.

**Question 6.** A staging service moves to another cluster. Must its service ID or environment ID change?  
**Hint:** No, if logical identity remains unchanged; runtime mappings are platform-managed.

**Question 7.** Is <code>minStorageGiB=20</code> fulfilled with 25 GiB by the backend automatically an error?  
**Hint:** No, provided the contract defines a minimum, costs/quotas allow it, and the effective value is published.

**Question 8.** Why isn't <code>readOnly: true</code> in a schema sufficient to protect status?  
**Hint:** Annotations do not replace server-side authorization and separating input/output schemas.

**Question 9.** A field is editable on creation, yet disallowed in standard PATCH updates. Is this good design?  
**Hint:** Yes. Engine versions, regions, and owners often require dedicated change/migration workflows.

**Question 10.** Whenever a requirement falls outside standard classes, should raw cloud config be opened to all developers?  
**Hint:** No. Use capabilities/classes or governed escape hatches with permissions, scope, audits, and lifecycle plans.

## 21. Key Takeaways

When designing the **Resource Model** of an IDP, the critical question is not just “which fields does an entity have?”, but **who has authority to decide each field's value at each moment**, **how that value is validated**, and **who maintains it as infrastructure evolves**.

Developers should choose attributes meaningful to their applications: capabilities, compatible versions, environments, service tiers, capacities, and business constraints within permissions. The platform governs shared decisions around placement, networking, identity, security baselines, provisioning, and live state. Attributes bridging both sides require **bounds, transparent defaults, approvals, and change workflows**.

Clear attribute boundaries ensure the **service catalog** holds accurate data, **templates** generate compliant specs, **self-service APIs** enforce policies consistently, and **golden paths** minimize the infrastructure knowledge developers must memorize. Separating requested, effective, and observed state further supports operations, audits, cost control, and reliable measurement of developer experience.
