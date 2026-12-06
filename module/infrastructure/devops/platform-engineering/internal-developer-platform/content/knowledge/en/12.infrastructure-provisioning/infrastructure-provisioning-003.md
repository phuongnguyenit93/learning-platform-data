# Managing Customizable Parameters and Platform-Controlled Infrastructure Configuration

> **Chapter:** Infrastructure Provisioning  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Context:** An Internal Developer Platform (IDP) is operated as an internal product. Developers use the service catalog, templates, and self-service APIs to create services, request resources, and deploy along standardized golden paths; the platform team maintains guardrails and operational quality.

## 1. The Problem: How Much Self-Service Is Enough?

The **invoice-api** service development team wants to create a staging environment. They know the application needs two replicas, relatively modest memory, inbound calls only from internal services, and a document store. They do not need to know which subnet ID is safe, which encryption key must be used, which cloud account is authorized to create buckets, or which workload identity type has been approved.

If developers must enter every infrastructure parameter, self-service becomes a UI that shifts operational responsibility onto people without full context. Yet if every parameter is locked down, developers have to file tickets every time they increase replicas, change a capacity tier, or add a valid caller.

This lesson focuses on the question: **which parameters may be customized, which values must be platform-controlled, and how does the system enforce that boundary across portal, API, Git, and backends?**

A good design lets developers **describe their needs within supported boundaries**, while keeping security, foundational architecture, consumption limits, and operational decisions under the platform team's control.

### Learning Objectives

After this lesson, learners can:

- Classify parameters by ownership and degree of customizability.
- Design input contracts with data types, valid ranges, default values, policies, and mutability properties.
- Build rules for combining user-supplied values with platform-managed configurations, avoiding silent overrides.
- Apply validation consistently across portal, API, GitOps, and provisioning backends.
- Handle configuration changes, exceptions, drift, errors, versioning, and lifecycle.
- Define testing, observability, and developer experience metrics for self-service capabilities.

## 2. Distinguishing Product Parameters from Infrastructure Configuration

A **product parameter** is an input that the IDP allows users to declare through a published contract—such as compute profile **small**, two to four replicas, or a 90-day data retention level. An **infrastructure configuration** may be a technical value needed to realize that requirement, such as a specific subnet, IAM configuration, encryption rule, instance type, or actual resource name.

The two do not have a one-to-one relationship. One product parameter may map to multiple technical configurations; conversely, a single platform-controlled configuration may serve many services.

For example, a developer selects **exposure: internal**. The platform may create internal DNS, a private load balancer, network policies, and mTLS policies; choosing **internal** does not require exposing every one of those details in the request.

### Five Parameter Groups to Classify Clearly

| Group | Who Decides? | Example | Design Rule |
|---|---|---|---|
| **Direct customization within bounds** | Developer authorized on the service | `minReplicas`, `maxReplicas`, profile, `retentionDays` within allowed range | Has schema, limits, quotas, and cross-checks |
| **Selection from platform presets** | Developer chooses; platform team defines semantics | `small`/`medium`, `internal`/`public-approved`, storage class | Show only presets supported in that environment |
| **Approval-gated exception requests** | Developer proposes; authorized approver reviews | Public ingress for special workloads, quota overrides | Requires justification, scope, expiration, audit, and revocation rights |
| **Platform-controlled** | Platform team and policy engine | Subnets, encryption, default firewalls, IAM roles, KMS keys, governance labels | Reject arbitrary request values; verify at backend |
| **Computed or reference values** | Platform generates from request and actual state | Resource ID, endpoint, workload identity reference, operation ID | Returned via status/outputs, never treated as developer input |

**Secrets** such as passwords, tokens, and private keys are not an ordinary input-parameter group. An IDP should rely on workload identity and a secret manager; when secret configuration is necessary, accept only **authorized references** or use a purpose-built secret provisioning channel.

This classification can vary by product and environment. For instance, **region** may be developer-selectable in dev but locked by data residency policy in production. Customizability is therefore a property of **capability + environment + principal**, and should not be hardcoded onto field names across all cases.

### Do Not Conflate with Application Configuration

An IDP also touches application environment variables, feature flags, deployment parameters, secrets, and runtime settings. These are not automatically **infrastructure configuration**. Distinguish:

- **Infrastructure product parameters:** "I need up to four replicas," "Allow calls only from service B."
- **Platform-decided configuration:** scheduler constraints, encryption keys, default-deny network policies.
- **Team-owned application configuration:** feature flags, business timeouts, business log verbosity.
- **Secret material:** managed via a secret manager/vault and dedicated access permissions.

If an application environment variable can affect infrastructure protections—such as disabling TLS verification—it cannot be treated as completely outside policy merely because it is packaged as application config.

## 3. Principles for Designing Customization Boundaries

**1. Expose needs, not the entire backend.** Inputs should describe desired outcomes in product language. Expose low-level parameters only when target users genuinely need that capability and the platform can support it.

**2. Every field has one decision owner.** One value may be chosen by the developer and another computed by the platform, but it must be clear who can change what and through which mechanism. Two controllers owning the same field risk overwriting each other.

**3. Limits must be enforceable.** UI hints are not enough: APIs, workflows, and backends must enforce appropriate schemas, policies, and permission checks.

**4. Never silently rewrite user intent.** If a request asks for `maxReplicas = 20` but quota only allows 8, return an error and remediation options. Silently changing 20 to 8 and reporting Ready misleads developers about serving capacity.

**5. Safe defaults must have clear provenance and versions.** Developers need to know which values come from defaults and when default updates affect existing resources.

**6. Updatability is part of the contract.** A field may be customizable at creation time but immutable afterward, or changeable only via migration. Document this behavior before exposing forms to users.

**7. Both intent and outcome must be observable.** Distinguish requested configuration, effective configuration, and actual applied state.

**8. Exceptions are a formal operational path.** Rare cases requiring policy overrides must have approvals, justification, expiration, and inspection; do not add an "advanced" toggle that disables all controls.

## 4. Building a Customization Matrix for Compute, Network, and Storage

A practical design step is running a workshop across developer representatives, platform engineers, security, and operations to build an **ownership matrix**. Below is an example for infrastructure provisioning capabilities:

| Topic | Developer May Choose | Platform Controls | Why Separation Matters |
|---|---|---|---|
| Compute | `small`/`medium` profiles, replica counts within quota, supported workload types | Node pools, baseline image/runtime, placement policy, service account policy | Protects cluster capacity and consistency |
| Autoscaling | Min/max bounds and supported metrics | Autoscaler engine, system ceiling limits, shared safety configs | Prevents one service from exhausting resources |
| Network exposure | `internal` or `public` within authorized capabilities | VPC/subnets, gateways, minimum TLS, WAF, baseline network policies | Preserves network boundaries and default protections |
| Service connectivity | List of allowed callers/targets in the catalog | Identity, enforcement policies, mTLS, and egress controls | Avoids opening the entire network for a narrow need |
| Storage | Storage class, capacity, retention within allowed ranges | Encryption, key management, public-access block, backup baseline | Protects data and operational obligations |
| Region | List of regions approved for the workload | Prohibited regions, sensitive-data placement, account mapping | Ensures data residency and compliance |
| Logging/metrics | Observability profile or acceptable application log levels | Mandatory audit logs, baseline metrics, system log retention policies | Prevents disabling operational evidence |
| Ownership | Valid team/service/cost center represented by the requester | Verification permissions, owner binding, mandatory chargeback labels | Prevents claiming another owner to bypass quotas |

This is an **example policy matrix**, not a universal default rule. Choosing public exposure in staging, for instance, might be prohibited altogether, allowed after approval, or available under a controlled profile.

The matrix should also include columns for **mutability status** (update in place, requires restart, may require resource replacement, immutable), **data risk**, and **exception approver**.

### Example of a Compute Decision

Suppose the catalog defines:

- **small:** requests 500 millicores CPU and 1 GiB RAM per replica; limits follow published runtime rules.
- **medium:** requests 1 vCPU and 2 GiB RAM per replica.
- Team `commerce` has a quota ceiling of 8 vCPU and 16 GiB request memory for staging.

A request for **medium, 4 replicas** consumes 4 vCPU and 8 GiB RAM in compute requests, which must be added to already-consumed resources when checking quota. CPU/memory limits may differ from requests and must be controlled separately. If the cluster lacks capacity even when a request fits within quota, the failure is an **actual provisioning capacity issue**, not a sign that the input policy is wrong.

## 5. Designing a Versioned Input Contract

An effective contract describes **type**, default, allowed values, boundaries, mutability, required fields, dependencies, owner, and user guidance. Portal/CLI interfaces can be partially generated from that metadata, but the contract definition cannot live solely in frontend code.

### Example Developer-Provided Request

This is an **illustrative schema for a hypothetical IDP**, not a built-in product API:

~~~yaml
apiVersion: platform.example.org/v1
kind: ServiceEnvironment
metadata:
  name: invoice-api-staging
spec:
  ownerTeam: billing
  environment: staging
  compute:
    profile: small
    minReplicas: 2
    maxReplicas: 4
  network:
    exposure: internal
    allowedCallers:
      - checkout-api
  storage:
    class: object-private
    retentionDays: 90
    versioning: true
~~~

The manifest expresses only the necessary choices. It omits:

- Raw subnet IDs, cluster admin roles, cloud account IDs, or raw firewall IDs.
- Encryption key names, arbitrary IAM policies, or root permissions.
- Physical bucket names, private endpoint IDs, or access keys.
- Toggles to disable auditing, disable encryption, or skip network policies.

Values omitted from the request **do not mean they are left unconfigured**: the platform selects them according to policy, environment profiles, and actual backend state.

### Example Metadata for a Single Field

~~~yaml
apiVersion: platform.example.org/v1
kind: ParameterDefinition
metadata:
  capability: container-service
  contractVersion: "v1"
  name: maxReplicas
spec:
  path: spec.compute.maxReplicas
  type: integer
  min: 1
  max: 10
  default: 3
  required: false
  owner: developer
  mutability: update-in-place
  visibility: developer
  ui:
    label: Maximum replicas
    help: Also subject to team quota and actual capacity
  validation:
    greaterThanOrEqualTo: spec.compute.minReplicas
  policyRefs:
    - policies/team-compute-quota
~~~

This template is also an **illustrative convention**: fields such as `owner`, `mutability`, `validation`, and `policyRefs` require clear specifications and evaluators in a real IDP. Users must never be allowed to submit this parameter definition alongside a request to grant themselves permissions.

A catalog field usually needs more metadata than just a min/max range. For example, `minReplicas >= 2` for production workloads with high-availability goals; the replica ceiling also depends on team quota; autoscaling cannot exceed backend capacity. Therefore:

- **Static validation** checks types, ranges, enums, and structure.
- **Cross-field validation** checks relationships between fields.
- **Contextual policy** checks team, environment, data class, and requester permissions.
- **Runtime validation** checks quotas/capacity and the existence of dependent resources.

### JSON Schema to Block Arbitrary Structures

Portions of the spec can be validated with JSON Schema. The following example uses JSON Schema 2020-12 syntax for the **compute section**:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["profile", "minReplicas", "maxReplicas"],
  "properties": {
    "profile": {
      "type": "string",
      "enum": ["small", "medium"]
    },
    "minReplicas": {
      "type": "integer",
      "minimum": 1,
      "maximum": 10
    },
    "maxReplicas": {
      "type": "integer",
      "minimum": 1,
      "maximum": 10
    }
  }
}
~~~

Here, **additionalProperties: false** blocks users from slipping in fields like `privileged`, `hostNetwork`, or `arbitraryNodeSelector` inside the compute object. However, this schema **does not yet** check `maxReplicas >= minReplicas` or team quotas; those checks must live in a semantic/policy validation layer or be modeled with appropriate additional mechanisms.

Blocking unknown fields catches typos and narrows policy-bypass paths. A clear API/versioning extension strategy is needed so evolving contracts do not break clients.

## 6. Mandatory Platform-Managed Configurations

The platform team should maintain **configuration baselines**, typically tied to golden paths, environment profiles, or approved implementations.

~~~yaml
# Example internal platform-managed configuration; developers do not submit this file
apiVersion: platform.example.org/v1
kind: EnvironmentBaseline
metadata:
  name: staging-standard
  version: "3"
spec:
  allowedRegions:
    - region-a
  compute:
    workloadIdentityRequired: true
    privilegedContainersAllowed: false
    runtimeClass: standard
  network:
    defaultDenyIngress: true
    defaultDenyEgress: true
    minimumTlsVersion: "1.2"
    publicExposureAllowed: false
  storage:
    encryptionRequired: true
    publicAccessBlocked: true
    backupProfile: standard-staging
  governance:
    auditEnabled: true
    costAllocationRequired: true
~~~

Region names and baseline syntax are illustrative only. Some policies are enforced at the cluster, cloud organization, or network layer rather than configured directly inside a single unified YAML file. The contract must state the **intended protective outcome**, without assuming a single flag works identically on every backend.

Configurations commonly controlled by the platform include:

**Identity and permissions:** target account/tenant, IAM roles, workload identity, granted scopes, technical principal names, and credential rotation mechanisms.

**Runtime security:** security contexts, runtime classes, admission policies, allowed workload types, base image update mechanisms, and system limits.

**Network baseline:** subnets, firewalls, routing, gateways, TLS, internal DNS, default-deny rules, and boundaries between environments/tenants.

**Data protection:** encryption, key management, mandatory minimum retention, backup baselines, access restrictions, and deletion policies.

**Governance:** system-verified owner/cost-center labels, audit logs, provenance metadata, telemetry, and compliance status.

Avoid a dangerous loophole: developers must not be able to supply a `platformControlled` field to overwrite the baseline. Ownership must be verified using **trusted data sources and caller identity**, never by a client-declared flag.

## 7. Precedence Order for Defaults, Overrides, and Policies

A common design mistake is saying "developer values win" or "policy always overrides" without defining what happens during a conflict.

Separate three steps:

1. **Apply defaults:** When a developer omits a customizable field, apply defaults from the contract/environment/team preset in a published order.
2. **Honor explicit choices:** If the developer supplies a valid value, use that value instead of the default.
3. **Enforce mandatory constraints:** Policies define allowed value sets and add platform-managed configurations. If a user choice conflicts with policy, **reject the request**—never silently coerce it into another value.

The computation flow can be pictured as follows:

~~~text
candidate =
    contractDefaults
    + environmentDefaultsForAllowedFields
    + authorizedTeamPreset
    + explicitDeveloperChoices

validateSchema(candidate)
validateCrossFieldConstraints(candidate)
authorizeRequesterAndTeam(candidate)
enforceMandatoryPolicies(candidate)
enforceQuotaAndCostGuardrails(candidate)

effectiveConfiguration =
    mapAllowedChoices(candidate)
    + platformOwnedBaseline
    + generatedAndResolvedReferences

verifyNoOwnershipConflict(effectiveConfiguration)
persistDesiredStateAndVersionSnapshot(effectiveConfiguration)
~~~

The plus signs in the pseudocode represent **rule-based merging**, not arithmetic addition. Lists, nested structures, and null values must have **explicit merge rules**. For instance, is the `allowedCallers` list replaced wholesale or merged by ID? Leaving this unspecified can cause an update request to drop required call permissions or accidentally grant extra access.

### Value Provenance Table

| Effective Attribute | Example Value | Source | Changeable by Developer? |
|---|---|---|---|
| `compute.profile` | small | Request | Yes, within profile list |
| `compute.maxReplicas` | 4 | Request | Yes, subject to quota |
| `compute.minReplicas` | 2 | Environment default or request | Yes, if still policy-compliant |
| `network.defaultDeny` | true | Platform baseline v3 | No |
| `network.allowedCallers` | `[checkout-api]` | Validated request | Yes, within allowed scope |
| `network.subnet` | resolver-selected subnet | Platform implementation | No |
| `storage.encryption` | enabled | Mandatory platform policy | No |
| `storage.resourceRef` | `storage://…` | Platform provisioner output | No; provisioning result |

Users should be able to view **effective values** and **value sources** whenever those sources are safe to disclose. Do not expose internal cloud accounts or sensitive details; displaying "network baseline v3 applied" instead of the underlying policy implementation is sufficient.

### Omitted, Null, and Partial Updates

On creation, "omitting a field" usually means using the default; on update, "omitting a field" may mean keeping the existing value. **Null** may mean clearing an override to revert to the default, or it may be an invalid value. The API must specify this explicitly per method:

- **Create:** distinguish required fields from optional/defaulted ones.
- **Replace (PUT or full desired spec replacement):** the request describes the entire desired configuration.
- **Patch:** specify operations for updating, clearing, or resetting to defaults.
- **GitOps:** desired state and behavior when deleting a field from a manifest must stay consistent with the contract version.

Do not assume every API follows the same rules for null or patch.

## 8. Layered Validation and Actionable Error Messages

A friendly portal can validate early and display inline hints on forms, but **authoritative validation must run in a trusted backend**.

~~~mermaid
flowchart TD
    UI["Developer Portal / CLI / Git"] --> API["Platform API: identity authentication"]
    API --> SCHEMA["Schema and data types"]
    SCHEMA --> SEM["Cross-field constraints"]
    SEM --> AUTH["Authorization by team, resource, environment"]
    AUTH --> POLICY["Policy: security, data, region, quota"]
    POLICY --> RESOLVE["Resolve implementation + platform baseline"]
    RESOLVE --> PLAN["Preflight / plan / backend guardrails"]
    PLAN --> APPLY["Apply / reconcile"]
    APPLY --> VERIFY["Verify effective config & publish status"]
    SCHEMA -->|Invalid| ERR["Rejected with fieldPath + reason"]
    SEM -->|Invalid| ERR
    AUTH -->|Invalid| ERR
    POLICY -->|Invalid| ERR
    RESOLVE -->|Unsatisfied| ERR
    PLAN -->|Unsafe| ERR
~~~

### Validation Tiers and Typical Errors

| Tier | Error Example | Appropriate Action |
|---|---|---|
| Structural | `replicas` is a string instead of an integer, unknown field | Report field location and accepted type |
| Cross-field | `minReplicas = 5` while `maxReplicas = 3` | State the `min <= max` rule |
| Permission | User from another team attempts to edit environment | Report missing permission and how to request access |
| Environment policy | Staging prohibits public ingress | Specify valid exposure and exception workflow |
| Quota | Increasing replicas would exceed CPU quota | Show quota, current usage, and alternative profiles |
| Backend compatibility | Storage class does not support requested retention | Suggest a supporting class or report missing capability |
| Update risk | Changing class forces replacement of a data-bearing volume | Block apply and require a migration plan |
| Actual state | Backend lacks capacity after preflight passed | Place operation in failed/retrying state with clear retry policy |

Hypothetical API response example:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json

{
  "code": "PARAMETER_POLICY_VIOLATION",
  "fieldPath": "spec.network.exposure",
  "requestedValue": "public",
  "allowedValues": ["internal"],
  "policyRef": "staging-network-v3",
  "message": "Staging only supports internal endpoints for this capability.",
  "remediation": "Select internal or submit a scoped exception request."
}
~~~

Messages should help developers **fix the request immediately whenever possible**. When an error involves permissions or resources the requester is not allowed to see, return just enough information for support while avoiding exposure of internal network names, accounts, and sensitive policies.

Passing input validation does not guarantee provisioning success: capacity can change, providers can timeout, or a plan may be blocked because it replaces a resource. The API must distinguish **Rejected (invalid request)** from **Failed/Degraded (execution or resource-state problem)**.

## 9. UX Design: Helping Users Understand Limits Up Front

A good developer experience is not simply a form with fewer fields. Users need to understand **what they may choose, why other options are locked, what will happen, and how to change it later**.

### Suggestions for the Developer Portal

**Contextual fields.** After selecting staging, the form displays only permitted profiles and regions. For production, add notices about `minReplicas`, backups, approvals, or change procedures.

**Explained defaults.** For example: "minReplicas = 2 (per staging baseline v3)." Avoid silently filling values in ways that are hard to spot.

**Locked fields with reasons.** No need to expose real subnet IDs; display "Internal network: managed by Platform Networking."

**Pre-creation/pre-edit impact preview.** For `medium` x 4 replicas, show resource and cost estimates, and warn about disruptions or volume replacements if applicable.

**Consistent validation.** CLI and GitOps must receive the same error codes and `fieldPath`, without forcing users into the portal to understand why a request was rejected.

**Links right where needed.** Attach contract docs, policies, and support channels to individual fields. When an exception is needed, users should know who approves it, what conditions apply, and how it expires.

**Show requested/effective/observed.** A configuration item can show that the developer requested `maxReplicas` 4, the system accepted that value, and the backend currently observes the autoscaler allowing up to 4. These three values are not always equal while reconciling.

### One API, Multiple Self-Service Channels

Portal, CLI, and GitOps should rely on the **same schema and the same admission/policy engine**. The UI can use metadata to render forms, but must never be the sole place blocking system fields.

If the portal hides `spec.network.subnet` while the direct API accepts it, the platform has created a guardrail bypass. Likewise, a GitOps controller must go through the same authorization and policy checks; never treat a reviewed pull request as sufficient reason to skip enforcement at apply time.

## 10. Preventing Overrides of Platform-Controlled Configuration

This is a central engineering concern of this lesson: **how do we ensure platform-owned fields remain platform-managed after deployment?**

### Separating the Input Model from the Execution Model

A design can maintain three logical objects:

1. **RequestSpec:** contains only fields in the developer contract.
2. **ResolvedSpec:** adds defaults, baseline version, mappings, identity, and platform-computed parameters.
3. **ObservedState:** actual state from backends and verified conditions.

~~~mermaid
flowchart LR
    A["RequestSpec: developer-owned fields"] --> B["Validate + authorize"]
    P["Platform baseline / protected policy"] --> C["Resolve effective config"]
    B --> C
    C --> D["ResolvedSpec + version snapshot"]
    D --> E["IaC / managed API / controller"]
    E --> F["ObservedState + conditions"]
    F --> G["Drift / policy check"]
    G -->|Remediate per policy| E
    F --> H["Service catalog + developer status"]
~~~

Example:

~~~yaml
# Illustrative status returned by Platform API; not an input manifest
status:
  contractVersion: "v1"
  baselineVersion: "staging-standard-v3"
  observedGeneration: 7
  phase: Ready
  effective:
    compute:
      profile: small
      minReplicas: 2
      maxReplicas: 4
    network:
      exposure: internal
      securityProfile: platform-standard
    storage:
      class: object-private
      encryption: platform-managed
  outputs:
    serviceRef: service://billing/invoice-api-staging
    storageRef: storage://billing/invoice-api-staging/invoices
  conditions:
    - type: PolicyApplied
      status: "True"
    - type: ResourcesReady
      status: "True"
~~~

**Never return raw secrets** in effective configuration or status. Some backends may still need sensitive parameters during provisioning; use a dedicated secret channel, control read access, and keep sensitive data out of inappropriate logs/traces/state.

### Field Ownership at the Backend

If Terraform manages a bucket policy, another controller should not simultaneously edit that same policy without attribute-level separation. If GitOps manages a Deployment spec, direct edits in the cluster can be overwritten by reconciliation.

In Kubernetes, **Server-Side Apply** provides field ownership to help detect and handle some conflicts between field managers, though it does not replace permission design, admission policies, or cross-tool ownership strategies. With Terraform, protect state and manage boundaries across different root modules/workspaces.

A pragmatic rule: **every attribute has one authoritative source of desired state, and all other edit paths must go through published processes**.

### Drift Detection

Drift occurs when actual state diverges from desired state—for instance, an administrator enables public access directly in the cloud or edits replicas in the cluster. Distinguish:

- **Policy-violating drift:** e.g., a bucket becomes public under a private contract; the system must alert/remediate under safety-first rules.
- **Temporary operational drift:** e.g., an SRE scales up replicas during incident response, backed by a ticket and expiration time.
- **Backend/controller lag:** actual values have not yet matched desired due to capacity or a failed reconcile.
- **System-generated differences:** provider-assigned resource IDs/endpoints are not necessarily drift if the contract only governs output state.

Avoid tug-of-war loops: if an SRE makes an emergency change and GitOps immediately reverts it, both systems are "right" according to their own sources while prolonging the incident. A break-glass policy or controlled process to record temporary changes in the source of truth is required.

## 11. Managing Post-Provisioning Parameter Changes

Not all fields can be changed with the same level of safety. The catalog should record **mutability** at the field or field-group level.

| Change Type | Example | Operational Requirement |
|---|---|---|
| **In-place within bounds** | `maxReplicas` 4 → 6 when quota permits | Validate, reconcile, and verify autoscaler |
| **Requires rollout or restart** | Changing compute profile alters requests/limits | Deployment plan, health checks, rollback capability |
| **Requires re-provisioning or migration** | Switching volume type, moving data region | Data assessment, downtime, backup, and cutover |
| **Create-only** | Certain immutable storage modes or regions | Reject update, guide toward creating a new resource |
| **Platform-only changes** | KMS policies, IAM baselines, runtime security | Policy release workflow, canary, and compliance |
| **Time-bounded exception** | Opening an egress destination for incident handling | Special privilege, reason, TTL, revocation, and audit |

**Do not treat changing from one value to another as safe merely because types and ranges are valid.** For instance, changing storage class can force resource replacement and data loss if the backend lacks migration. An update request must validate the **state transition**, not only the validity of the new desired spec.

### Versioning and Default Changes

Manage separately:

- **Contract version:** schema version and field semantics at the developer interface.
- **Baseline/policy version:** governance rules controlled by the platform.
- **Implementation version:** IaC module, adapter, or executing controller.
- **Resource generation:** revision of the desired spec for a resource.

Suppose the platform team changes the default `maxReplicas` from 3 to 5. If an existing service never declared `maxReplicas`, rules must specify whether it **keeps effective 3 per its old snapshot** or **actively adopts 5 during an upgrade**. Changing a default must never silently trigger an unexpected fleet-wide scaling wave.

For **security baselines**, some mandatory updates may need to apply to existing resources as well. Rollout mechanisms, notifications, exceptions, and emergency conditions must be defined explicitly rather than assuming every value stays pinned forever.

### Safe Upgrade Flow

A sample update flow:

1. Construct the new desired spec and identify changed fields.
2. Check update permissions by team/resource/environment.
3. Validate schema, policy, quota, and cross-field constraints.
4. Compute the new effective config and compare it with the old effective config.
5. Classify impact: in-place, rollout, replace, migration, or forbidden.
6. Generate a plan, warn about data/availability impacts, and obtain approvals if needed.
7. Apply via an idempotent provisioner, updating operations and observable conditions.
8. Confirm Ready only when results satisfy the contract; persist versions and provenance of effective values.

## 12. Exception Policies and Execution Permissions

Even a strict environment needs an escape hatch for valid cases outside the golden path. For example, a team needs **time-bounded public ingress for an experimental service**, whereas staging defaults to internal-only.

Rather than adding a `disablePolicy: true` toggle, design an approved exception object:

~~~yaml
# Example approval outside the developer's request
apiVersion: platform.example.org/v1
kind: PolicyException
metadata:
  id: exc-2026-042
spec:
  resourceRef: service://billing/invoice-api-staging
  policy: staging-public-exposure
  allowedValue: public
  approvedBy: platform-security
  reason: Controlled partner integration testing
  expiresAt: "2026-12-15T00:00:00Z"
  conditions:
    - ingressViaManagedGateway
    - tlsRequired
    - auditRequired
~~~

This is an **illustrative structure** only. Real approval records must be created or verified inside a trusted system; a client cannot submit an object with a self-populated `approvedBy` field and have it accepted.

A good exception answers: **who requested it, why, who approved it, which resource, which value, until when, who revokes it, and how to verify it is still valid?**

For update permissions, distinguish:

- **Developer:** edits catalog-authorized fields within their team's resource scope.
- **Team admin:** manages owners, allocated quotas, or more sensitive configurations per policy.
- **Platform operator:** modifies baselines, mappings, and operates provisioners; does not automatically hold rights to bypass data procedures.
- **Security/compliance approver:** approves exceptions as assigned.
- **Automation identity:** holds least-privilege permissions needed for pipelines, never personal tokens.

Use context-aware RBAC/ABAC and enforce permissions across **all read/create/update/delete operations**. Read permissions on outputs must also be controlled because endpoints and references can sometimes contain sensitive information.

## 13. Calculating Quotas, Costs, and Cross-Parameter Impacts

Parameters can be valid individually yet invalid together. For instance:

- `maxReplicas` cannot be validated solely against a ceiling of 10 if the `medium` profile needs 2 vCPU per replica and the team only has 8 vCPU of quota left.
- `region` may be valid for compute, yet the storage class in that region lacks encryption or the committed backup tier.
- `public exposure` may be allowed for a template, yet forbidden for a workload handling sensitive data.
- `retentionDays` may fall within schema min/max, yet fall short of the mandatory minimum for that data profile.

Simplified quota-check pseudocode example:

~~~text
requestedCompute = profileRequestedCpu * desiredReplicas
projectedTeamUsage = currentReservedCpu + requestedCompute - oldReservedCpu

if projectedTeamUsage > teamCpuQuota:
    reject(QUOTA_EXCEEDED)

if requestedRegion not in allowedRegionsForDataClass:
    reject(DATA_RESIDENCY_POLICY)

if storageClass lacks requiredRetentionSemantics:
    reject(CAPABILITY_NOT_SUPPORTED)
~~~

This is only logical estimation for quotas. Real systems may calculate requests/limits, oversubscription, autoscaling, reserved resources, or shared resources under different rules. Actual **capacity** can also change between validation and provisioning. Do not treat a preliminary calculation as proof that resources are guaranteed to provision.

### When Should Cost Appear?

Before creation or update, the portal/API can show an **estimate** based on profile, region, usage duration, and storage class. During operation, costs should be allocated by owner/team and alerts fired when budgets are exceeded.

Estimated cost is not the same as the final bill, since actual usage, traffic, and storage growth can vary. Economic guardrails should publish clear rules: alert-only thresholds, creation-blocking thresholds, and approval-required cases. Never silently downgrade a profile to squeeze a request into budget, as that can break application SLOs.

## 14. End-to-End Example: Same Service in Staging and Production

Suppose the **web-api** template allows different portions of configuration between staging and production:

| Field | Staging | Production |
|---|---|---|
| `compute.profile` | `small` or `medium` | `small`, `medium`, `large` per granted quota |
| `compute.minReplicas` | 1–5 | Minimum 2 for published service tiers |
| `compute.maxReplicas` | 1–10 and not less than min | Per quota/capacity and HA tier |
| `network.exposure` | `internal` | `internal`; `public` via approved gateway/profile |
| `network.allowedCallers` | Pick valid service identities | Pick valid identities, stricter policy |
| `storage.retentionDays` | Per class and staging policy | Per production data policy |
| `storage.encryption` | Mandatory, platform-controlled | Mandatory, platform-controlled |
| `auditEnabled` | Mandatory, non-customizable | Mandatory, non-customizable |

This is a **classification example**, not a rule set for a specific organization. The goal is to illustrate that **the same field name** can carry different limits and constraints across environments.

### Scenario A: Valid Update

A developer requests raising **maxReplicas from 4 to 6** in staging; the catalog allows up to 10, and team quota has headroom. The Platform API generates a plan to update autoscaling using the current network/storage baseline, then reconciles and verifies the outcome.

While unfinished, status should show **Updating**; only when the backend confirms the new spec should it return **Ready**. If the backend lacks capacity, the operator can report **Degraded** or **Failed** per contract while existing replicas continue running. Do not assume the workload is down simply because an update operation failed.

### Scenario B: Rejected Update

A developer sets **network.exposure: public** in staging, which only permits internal. The API returns a policy error at `fieldPath`, explains allowed values, and points to the exception process. The system **does not silently change public to internal and provision**, because that result does not match the developer's new intent.

### Scenario C: Attempting to Modify a Platform-Owned Field

A developer adds a block like this to the request:

~~~yaml
spec:
  network:
    exposure: internal
    subnetId: custom-subnet-123
  platform:
    auditEnabled: false
    allowPrivilegedContainers: true
~~~

The API must reject **subnetId**, **platform.auditEnabled**, and **allowPrivilegedContainers** if they are not part of the input contract. It must also prevent malformed client structures from dropping the baseline during merging; therefore, use a strict schema and build the resolved config from an allowlist of fields rather than merging raw client YAML directly into provider configurations.

### Scenario D: Platform Policy Change

The platform team upgrades **staging-standard-v3** to **v4** to strengthen TLS protection and add auditing. This is a platform-orchestrated change: verifying which backends satisfy v4, running tests, rolling out via canary, managing incompatible changes, and publishing effective status in the service catalog.

Developers do not manually copy baseline fields into their manifests, but they must receive notices whenever changes affect connectivity, downtime windows, or required preparation steps.

## 15. Failure Modes to Design Against Up Front

| Mistake | Consequence | Prevention |
|---|---|---|
| Merging raw requests with provider config | Clients inject privileged fields | Contract-versioned field allowlist; separate typed models |
| UI-only validation | CLI/API/GitOps bypass policies | Backend admission and authorization |
| Changing defaults without version pinning | Existing resources change behavior unexpectedly | Effective snapshots and default-upgrade policies |
| Auto-clamping out-of-quota parameters | Developers assume capacity that does not exist | Reject with limits and remediation options |
| Ignoring cross-field relationships | `minReplicas > maxReplicas`, retention conflicts with class | Semantic validation and contextual policies |
| Allowing post-creation edits on every field | Unintended database/volume replacement | Mutability rules, plan review, migration |
| Two controllers editing network policies | Drift loops, lost or overly open permissions | Clear field-ownership boundaries |
| Showing secrets as "effective config" | Credential leaks via API, logs, and dashboards | Secret references, output filtering, access control |
| Exceptions without TTL | Risky configurations persist forever | Exception objects with owner, expiry, and audit |
| Allowing policy updates without observation | Backend reports apply success while policy is inactive | Conditions, compliance checks, and actual-state tests |
| Using `ownerTeam` field to authorize access | Users claim another team for quota/permissions | Bind owner to trusted identity and policies |
| No handling for unknown fields | Typos ignored, users assume config took effect | Strict schema and specific `fieldPath` errors |

In asynchronous provisioning systems, error handling must preserve **idempotency**: retrying a request after a timeout must not create duplicate environments. Mid-flight failures must also record remaining resources and a safe retry/compensation plan. For stateful data, rollback must never default to deleting everything just created.

## 16. Testing Strategy for Parameter Boundaries

The quality of a customization contract must be tested like a product API. It is not enough to verify that a form submits or that `terraform plan` completes.

### Recommended Test Matrix

| Scenario | Expected Outcome |
|---|---|
| Valid field within range and authorized | Request accepted and value preserved |
| Out-of-range value | Error returned with `fieldPath` and bounds |
| Client submits a `platformOwned` field | Rejected, never passed down to backend |
| Team lacks environment permission | Rejected before creating resources |
| `minReplicas` greater than `maxReplicas` | Semantic validation error |
| Schema-valid bounds exceeding quota | Appropriate policy/quota error |
| Region violating data policy | No silent fallback to another region |
| Public exposure in prohibited environment | Rejected or routed to formal exception |
| Contract default version change | Existing resource behavior matches snapshot/migration rules |
| Update risking volume replacement | Warning/plan generated; blocked without preconditions |
| Duplicate request on retry | No duplicate resources provisioned |
| Backend hasn't applied policy yet | Do not report Ready prematurely |
| Admin edits resource outside control plane | Drift detected and handled safely |
| Portal, CLI, GitOps with identical input | Identical policy decisions and error semantics |

Tests can be organized into:

1. **Unit tests:** schema, defaulting, merging, field ownership, cross-field validation.
2. **Policy tests:** case tables across teams, environments, regions, permissions, and data classes.
3. **Contract tests:** verify resolver/provisioner turn allowed inputs into correct effective configs and outputs.
4. **Integration tests:** verify real network rules, encryption, identity, and quotas in backends.
5. **Upgrade tests:** verify contract/baseline bumps do not break resources or alter semantics incorrectly.
6. **Failure-injection tests:** test timeouts, retries, partial failures, drift, and interrupted operations.

A crucial test is **proving forbidden actions fail**: attempt to submit raw IAM policies, encryption-disabling fields, or private subnet IDs through every channel. Hiding fields in the portal does not prove the API is secure.

### Property-Based Reasoning

Beyond specific test cases, invariants can be defined:

- No developer request may set `auditEnabled = false` if the baseline mandates auditing.
- No request outside a valid exception may create a public bucket.
- No valid update may leave `maxReplicas` less than `minReplicas`.
- Every provisioned resource has a verified owner and traceable mapping/contract version.
- Effective configuration contains only allowed fields or rule-generated platform fields; no client-injected ad-hoc fields.

These invariants guide test matrices and targeted fuzzing, especially as schemas and profile combinations expand.

## 17. Observability, Auditing, and Developer Experience Measurement

The IDP must show developers **request status**, **effective configuration**, and **completion progress**. Operations teams must be able to inspect who changed which field, under which contract and policy version.

An operation should record at minimum:

- Request ID, caller, owner/team, and environment.
- Contract version, baseline version, implementation/mapping revision.
- Developer-requested field changes and validation/authorization outcomes.
- Plan and impact level, plus exception approvals if any.
- Provisioning status, observed generation, conditions, and safe output references.
- Timestamps, error/cause codes, support info, and retry history.

Audit logs must have access controls and dedicated retention policies; **never log secrets** merely to increase traceability.

### Useful Metrics

| Metric | Meaning | Suggested Action |
|---|---|---|
| **First-pass validation success** | How many requests are accepted on the first try | Improve metadata, forms, and field docs |
| **Policy rejection by field** | Which fields get rejected most often | Review limit discoverability and product needs |
| **Self-service completion rate** | How many routine changes finish without tickets | Assess golden-path maturity |
| **Exception frequency / expiry compliance** | Demand outside standards and on-time revocation rate | Improve profiles or approval workflows |
| **Drift rate on protected fields** | How many platform-owned configs are edited out-of-band | Strengthen ownership and runtime policies |
| **Change failure rate** | How many valid updates fail provisioning or operations | Strengthen validation/plans/rollbacks |
| **Time to Ready p50/p95** | Latency from accepted request to ready effective config | Optimize provisioners and observability |
| **Developer satisfaction** | Clarity of defaults, limits, and rejection reasons | Refine UI and contracts |

Separate **policy rejections**, **user input errors**, **missing capabilities**, and **backend errors**; lumping everything into a single "failure rate" prevents teams from knowing whether to fix UX or operations.

If a field is repeatedly requested beyond its limits, investigate two possibilities: developers do not understand the constraint, or **the platform product is missing a useful capability**. Measurement is not only for raising request success rates—it also tells the platform team whether a new demand belongs on the golden path.

## 18. Case Study Exercise and Suggested Solution

A team building **document-processor** wants self-service for a worker that reads an internal queue and writes PDFs to object storage. Initial requirements:

- Run 1 to 3 replicas.
- Moderate CPU capacity; scale workload by queue depth.
- Receive no Internet traffic.
- Retain output files for 60 days; data must be encrypted.
- In staging, the team wants to choose a specific bucket name and subnet ID out of habit from a legacy system.

Design a **parameter contract** with three parts: developer-owned, platform-owned, and generated outputs. Then determine:

1. Which fields can be chosen directly, and which only via profiles?
2. Why might passing a raw subnet ID and physical bucket name be rejected?
3. With `minReplicas = 1` and `maxReplicas = 3`, what validation is needed if the worker type allows at most two concurrent jobs by policy?
4. When changing `retentionDays` from 60 to 30, can it apply immediately if existing data is bound by retention periods?
5. When the platform updates encryption policy, what source of desired state and observation proves the new configuration is active?

### One Design Approach

**Developer-owned:** service name, verified owner, environment, worker profile, valid min/max replicas, subscription to an authorized queue, `object-private` storage type, and retention within allowed range.

**Platform-owned:** region/network placement, subnets, workload identity, encryption, public-access block, queue/bucket bindings, audit policies, and monitoring. If the system needs a stable bucket identifier, expose a **logical storage name** in the request, and let the platform generate a collision-free physical resource name following conventions.

**Generated outputs:** service/queue/storage references, provisioner status, access-permission conditions, and operation ID. Never expose access keys.

For **maxReplicas = 3**, verify whether "at most two concurrent jobs" constrains replica count or worker/queue consumer concurrency. Do not blindly equate the two concepts: one replica might process multiple jobs, or a worker might be idle. The contract must clarify the concurrency model; only block `maxReplicas > 2` if that is genuinely the published rule.

For **retention 60 → 30**, determine whether it refers to lifecycle expiration or minimum immutable retention, and whether the change affects existing data. If it would cause premature data deletion, block it or require a governed workflow matching data commitments.

## 19. Acceptance Checklist for Parameter Management Capabilities

- [ ] Catalog clearly publishes customizability for each capability, profile, and environment.
- [ ] Each field has type, range, default, owner, mutability, and semantic documentation.
- [ ] Input model and platform-controlled configuration are two separate data domains.
- [ ] API rejects unknown fields, raw provider configurations, and platform-owned fields.
- [ ] Defaulting/merge/null/patch follow consistent, versioned rules.
- [ ] Policies for permissions, quotas, data residency, networking, encryption, and auditing are enforced on the backend.
- [ ] Cross-field, environmental, and backend constraints are verified before provisioning.
- [ ] Invalid decisions return errors with code, `fieldPath`, and remediation action.
- [ ] Requested, effective, and observed configurations can be viewed/reconciled under appropriate permissions.
- [ ] Templates, portal, API, CLI, and GitOps enforce the same contracts and policies.
- [ ] Every change is classified as in-place, rollout, replace, migrate, or forbidden.
- [ ] Drift handling, emergency overrides, time-bounded exceptions, and auditing are defined.
- [ ] Secrets are excluded from outputs, logs, traces, and user-facing configs.
- [ ] Tests cover field-bypass attempts, cross-field rules, policies, runtime effects, updates, and migrations.
- [ ] Metrics measure self-service completion, rejections, drift, config changes, and developer experience.

### Conclusion

Managing customizable parameters is a **product design decision**, not merely defining a few YAML fields. Developers need self-service tailored to their needs via the service catalog, templates, and APIs. The platform team needs to retain control over configurations that affect security, operations, cost, and reliability.

When contracts explicitly state what can be chosen, what is generated, policy boundaries, update semantics, and effective-config provenance, the platform can scale self-service while maintaining standardized deployment paths and consistent operability.
