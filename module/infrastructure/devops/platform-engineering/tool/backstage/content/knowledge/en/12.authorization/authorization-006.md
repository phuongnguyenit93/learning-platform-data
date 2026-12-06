# Evaluating RBAC, ABAC, or External Policy Systems

## 1. The Authorization Problem in a Developer Portal

A developer portal needs to decide who can view, create, modify, or delete which resources. For example, all developers might read the Software Catalog; only owners can update Component metadata; the Platform Team can run templates to create services; an operations group can deploy to production; and deleting namespaces or secrets requires special privileges.

In the **DEVOPS_BACKSTAGE** module, Backstage connects the Software Catalog, ownership metadata, Software Templates, TechDocs, and DevOps integrations. These capabilities carry varying sensitivity levels. Checking only whether a user is signed in can inadvertently allow any account to perform over-privileged actions. An authorization model is needed to determine access by user, group, action, and resource.

Three approaches are commonly considered:

- **RBAC (Role-Based Access Control):** grants permissions through roles; users or groups are assigned to roles, and roles contain sets of permissions.
- **ABAC (Attribute-Based Access Control):** decides based on attributes of the subject, resource, action, and context—for example, user belongs to Platform Team, Component belongs to a managed System, action is deploy, and environment is staging.
- **External policy system:** uses an external policy system to manage or evaluate decisions centrally, then integrates with the Backstage Permission Framework.

These are not mutually exclusive mechanisms. RBAC can serve as the baseline for general permissions; ABAC can add conditions for owner, system, or environment; an external policy engine can enforce combinations across multiple models. The design question is which model fits the organization's complexity, governance scope, operational capacity, and risk profile.

## 2. Backstage Permission Framework Does Not Mandate a Single Model

Backstage provides the **Permission Framework** so plugins can declare permissions and enforce decisions; the policy is chosen by the deployer (integrator). The framework does not require every organization to use RBAC or ABAC.

Key components:

| Component | Responsibility |
| --- | --- |
| Permission | Identifies an action needing protection, e.g., `catalog.entity.read` or template creation permission |
| Permission policy | Receives permission requests and Backstage identity, returns authorization decisions |
| Resource | The object the action operates on, e.g., a Catalog entity |
| Rule | A plugin-owned condition evaluated on a resource, e.g., entity owner belongs to a list of claims |
| Conditional decision | A conditional decision allowing the plugin to check each resource or translate into an efficient query |
| Enforcement point | Usually the backend plugin; responsible for enforcing decisions and withholding unauthorized data |

Overall flow:

```mermaid
flowchart LR
    U[User request] --> PEP[Plugin backend / PEP]
    PEP -->|Permission + user| PF[Backstage Permission Framework]
    PF --> POLICY[PermissionPolicy]
    POLICY --> DEC[ALLOW / DENY / CONDITIONAL]
    DEC --> PEP
    PEP -->|Enforce / filter resource| DATA[(Catalog / plugin data)]
    PEP --> RESP[Response]
```

**Policy decides; plugin enforces.** A correct policy without the plugin calling the permission service or applying conditional filters can still leak data. Hiding buttons on the frontend only improves UI; backend endpoints must still check permissions because requests can be made directly.

Per Backstage documentation, the permission framework lets policies be written in code, use approaches like RBAC/ABAC, or integrate external authorization providers. See [Permissions Overview](https://backstage.io/docs/permissions/overview/) and [Permission Concepts](https://backstage.io/docs/permissions/concepts/).

## 3. Types of Permissions to Distinguish

Before selecting a model, classify the actions:

### Basic permission

Basic permissions do not depend on a specific resource. For example:

- Allowing access to an administration page.
- Allowing initiation of a type of Software Template.
- Allowing reading an aggregated deployment status list.

Policies usually return a definitive `ALLOW` or `DENY`.

### Resource permission

Resource permissions are tied to a specific resource. For example:

- Reading `component:default/payments-api`.
- Deleting a Catalog entity.
- Viewing details of a specific deployment.

Decisions can depend on resource attributes—for instance, only a Component's owner can edit its metadata. Plugins can define rules and return conditional decisions so the backend applies conditions to resources.

### Actions and Resources Do Not Always Map One-to-One to a Single Permission

A workflow such as running a Software Template may require different permissions across steps: creating a task, reading the template, publishing a repository, and registering an entity. Checking only a permission on the “Create” button does not guarantee all subsequent backend actions are protected.

When designing a policy, list actual actions and executing endpoints. Do not infer permissions from UI page names or frontend routes alone.

## 4. RBAC: Role-Based Access Control

RBAC groups permissions into **roles**. Users or Groups are assigned roles; holders receive the permissions defined by those roles.

Example role model for Backstage:

| Role | Typical permissions | Assigned group/users |
| --- | --- | --- |
| `developer` | Read Catalog, view TechDocs, create services from approved templates | Developers |
| `service-owner` | Read and update metadata for owned Components | Service owners |
| `platform-engineer` | Manage templates, integrations, and portal configurations | Platform Team |
| `release-manager` | Run release workflows or promote staging per policy | Release Team |
| `security-auditor` | Read compliance reports and audit metadata | Security Team |
| `portal-admin` | Administer policies and privileged configurations | Designated admin group |

Example simple role mapping:

```text
user:default/alice  -> role:default/developer
group:default/platform-team -> role:default/platform-engineer

role:default/developer:
  - catalog.entity.read
  - scaffolder.template.parameter.read

role:default/platform-engineer:
  - catalog.entity.read
  - scaffolder.template.create
  - scaffolder.template.parameter.read
```

This is an illustrative model, not the default RBAC configuration syntax of Backstage core. Role schemas, permission mappings, and Group assignment methods depend on the chosen RBAC plugin or role management system.

### When Is RBAC Suitable?

- The organization has relatively stable functional teams.
- Most permissions can be described with a small set of understandable roles.
- Auditable grant/revoke processes are needed.
- Administrators want to adjust permissions without modifying policy code per endpoint.

### Advantages

- Easy to explain to users and administrators.
- Easy to review roles and user/group mappings.
- Can enforce least privilege via small, duty-separated roles.
- Fits well when permissions align primarily with job functions.

### Limitations

- Role explosion: the number of roles grows rapidly when representing every combination of owner, project, environment, and action.
- Users holding multiple roles may receive unexpectedly broad permissions if role-merging semantics are not clearly defined.
- Per-resource permissions like “edit only Components owned by my team” typically require conditions or supplementary ABAC.
- Inaccurate or stale membership in the Identity Provider/Catalog can misgrant permissions to an entire group.

## 5. RBAC in the Backstage Ecosystem

The Backstage Permission Framework is policy-agnostic. To manage roles via UI and configuration, consider the community **RBAC** plugin in Backstage Community Plugins.

The backend package is currently maintained in the community plugins workspace:

```text
@backstage-community/plugin-rbac-backend
```

The RBAC plugin integrates with the Permission Framework and supports role management, policy mapping, and conditional permissions according to the plugin's capabilities. It is not an RBAC engine automatically enabled in every Backstage installation. You must install the package, register the backend module, configure policy administrators, and verify which permissions are supported by target plugins.

New backend system example registering the RBAC backend:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-permission-backend'));
backend.add(import('@backstage-community/plugin-rbac-backend'));

backend.start();
```

When using the RBAC plugin, do not simultaneously register the allow-all policy module as the active policy if the goal is for RBAC to control decisions. Follow the installation instructions for your exact version of the community plugin.

The RBAC plugin does not automatically make every third-party plugin fully authorized. Plugins must declare and enforce permissions. Before adopting it, check the list of permissions supported by plugins, how roles are assigned to users/groups, and semantics when one person holds multiple roles.

Reference [Backstage Community Plugins — RBAC](https://github.com/backstage/community-plugins/tree/main/workspaces/rbac).

## 6. ABAC: Attribute-Based Access Control

ABAC evaluates decisions based on attributes associated with a request:

- **Subject attributes:** user identity, Group membership, department, clearance, or employment status.
- **Resource attributes:** owner, System, Domain, lifecycle, classification, or resource environment.
- **Action attributes:** read, update, delete, publish, deploy, or approve.
- **Context attributes:** time, network zone, risk level, ticket/change approval, or system state.

Example policy:

> Developers may read Components in the Catalog. Only members of a Component's owning Group may edit metadata. Only Release Managers may deploy to production, and only with a valid change approval.

Simple logical representation:

```text
ALLOW update(component)
WHEN user.groups CONTAINS component.owner

ALLOW deploy(service, environment)
WHEN user.roles CONTAINS "release-manager"
 AND environment.name != "production"

ALLOW deploy(service, environment)
WHEN user.roles CONTAINS "release-manager"
 AND environment.name == "production"
 AND change.approval == "approved"
```

This is pseudocode to explain attributes; it is not an executable policy language inside Backstage.

### When Is ABAC Suitable?

- Access depends on owner, namespace, System, environment, or classification.
- Users belong to multiple groups and resources have multiple attributes to combine.
- Fine-grained policies are needed without creating roles for every attribute combination.
- Decisions depend on context or state that changes over time.

### Advantages

- Expresses contextual and resource-specific permissions.
- Reduces the need to proliferate roles per project/team/environment.
- Aligns naturally with Software Catalog ownership and service lifecycle permissions.
- Can combine attributes from multiple sources such as Catalog, identity directory, and change management.

### Limitations

- Complex policies are harder to explain and test than RBAC.
- Outcomes depend on attribute quality and freshness.
- Requires authoritative sources for owner, Group membership, environment, and approvals.
- Can add heavy overhead if the policy must call many systems or load all resources to evaluate.

## 7. Applying ABAC with Rules and Conditional Decisions in Backstage

Backstage Permission Framework supports resource rules and conditional decisions. The plugin owning a resource defines rules because it understands its schema and how to query its data. The policy can combine those rules with user attributes to construct conditions.

For example, only owners may read a Catalog entity. The Catalog backend provides ownership-related conditions; the policy retrieves the user's `ownershipEntityRefs` and returns a conditional decision.

```ts
import {
  AuthorizeResult,
  isResourcePermission,
} from '@backstage/plugin-permission-common';
import {
  catalogConditions,
  createCatalogConditionalDecision,
} from '@backstage/plugin-catalog-backend/alpha';
import {
  PermissionPolicy,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';
import { UserInfoService } from '@backstage/backend-plugin-api';

export class OwnershipPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ) {
    if (isResourcePermission(request.permission, 'catalog-entity')) {
      const ownershipRefs = user
        ? (await this.userInfo.getUserInfo(user.credentials)).ownershipEntityRefs
        : [];

      return createCatalogConditionalDecision(
        request.permission,
        catalogConditions.isEntityOwner({ claims: ownershipRefs }),
      );
    }

    return { result: AuthorizeResult.DENY };
  }
}
```

This example focuses on expressing ownership; a complete policy must handle other permissions, inject `UserInfoService` via the corresponding backend module, and verify `alpha` APIs against your Backstage version. Do not use this snippet as a complete production policy without adding allow/deny branches for all application permissions.

### Why Do Conditional Decisions Matter?

Suppose the Catalog has tens of thousands of entities. If the policy had to load every entity into memory to find those owned by the current user, cost and leak risk would soar. Conditional decisions allow the policy to return conditions using Catalog rules; the Catalog backend knows the entity schema and can translate conditions into suitable queries/filters.

The policy only specifies conditions; the plugin must still apply conditions properly before returning data. For custom-built plugins, define resource references, rules, condition exports, and enforcement logic. Never assume every plugin supports owner-based ABAC just because Catalog does.

## 8. External Policy System: Using a Centralized Policy Engine

When an organization already operates a centralized policy system or has governance requirements extending beyond Backstage, an **external Policy Decision Point (PDP)** can be integrated. The Backstage permission backend or policy module acts as an adapter / Policy Enforcement Point (PEP), sending authorization requests to the engine and translating results back into Permission Framework format.

An external policy system might be:

- OPA (Open Policy Agent) with Rego policies.
- Cedar or a Cedar-based policy service.
- An enterprise authorization system operated internally by the organization.
- A policy service tied to IAM, governance, or entitlement management.

Backstage core does not bundle a universal pre-built OPA/Cedar connector for every organization. You must write or install an appropriate adapter mapping identity, permissions, resource attributes, and decision formats. Simply configuring an engine URL does not automatically switch Backstage over to using it.

```mermaid
flowchart LR
    U[Backstage user] --> PL[Plugin backend / PEP]
    PL --> PB[Backstage Permission Backend]
    PB --> AD[Custom PermissionPolicy adapter]
    AD -->|Subject + action + resource + context| PDP[External policy engine]
    PDP -->|Permit / Deny / obligations| AD
    AD -->|Backstage decision| PB
    PB --> PL
    PL --> DATA[(Resource data)]
```

### Advantages

- Policies can be shared across Backstage, API gateways, CI/CD, and other applications.
- Organizations can reuse standardized policy languages, tooling, tests, audits, and governance.
- Decouples policy lifecycle from Backstage deployment lifecycle.
- Suits environments with many applications needing unified access decisions.

### Limitations

- Adds operational components: availability, network, latency, scaling, and version compatibility.
- Requires an adapter mapping identity/attributes/permissions between the two systems.
- The external engine may return policy results that Backstage plugins cannot enforce directly, especially when filtering resource lists.
- Must define behavior when the engine times out, is unavailable, or returns an invalid response.
- Policy debugging becomes distributed across Backstage, the adapter, and the engine.

## 9. Comparing RBAC, ABAC, and External Policy Systems

| Criterion | RBAC | ABAC | External policy system |
| --- | --- | --- | --- |
| Decision unit | Roles and permission mappings | Subject/resource/action/context attributes | Policies managed outside Backstage |
| Understandability | High when role count is small | Medium to low if rules grow complex | Depends on policy language and tooling |
| Owner/resource permissions | Needs conditions or scoped roles | Natural, well-suited | Expressible if engine receives sufficient attributes |
| Environment/context permissions | Possible via separate roles, but increases role count | Well-suited | Well-suited if external engine supports it |
| Governance | Role admins and memberships | Data/policy owners and attribute governance | Policy platform team and engine operations |
| Performance | Usually easy to cache by role/mapping | Depends on attribute count and evaluation strategy | Adds network hop and latency |
| Auditability | Easy to audit role assignments | Requires explaining rules/attributes leading to decision | Centralizable audit if engine supports it |
| Key risks | Role explosion, stale membership | Wrong/stale attributes, harder-to-test policies | Engine outage, mapping bugs, adapter/enforcement mismatch |
| Best fit | Mid-sized orgs, function-based access | Ownership/resource/context-driven access | Orgs with a shared authorization platform |

There is no single winner for every situation. A small organization may start with simple RBAC plus a few ownership conditions; an organization with many applications and centralized audit requirements may need an external PDP; a portal whose access centers on Catalog ownership can use ABAC/conditional rules inside Backstage without adding an external engine.

## 10. Hybrid Model: RBAC as Foundation, ABAC for Conditions

In many developer portals, a hybrid model is easier to govern than forcing one mechanism for every permission:

- RBAC determines **which functional group can perform which type of action**.
- ABAC/conditions determine **on which specific resource that action can be performed**.
- An external policy engine is used when sharing decisions across multiple apps or enforcing enterprise-wide governance.

Example Component edit permission:

```text
Step 1 — RBAC:
  user must have role service-maintainer

Step 2 — ABAC:
  component.spec.owner must match one of user's ownershipEntityRefs

Step 3 — Context:
  component.lifecycle must not be deprecated

Result:
  ALLOW only when all required conditions pass
```

Example deploy permission:

```text
RBAC:
  user belongs to release-manager role

ABAC:
  target environment is staging OR
  (target environment is production AND service owner is approved)

External policy (optional):
  change ticket is approved and deployment window is open
```

In real designs, explicitly define whether condition combination semantics are **AND** or **OR**. For example, if a user belongs to two roles and each role carries a condition, an RBAC plugin may merge conditions using plugin-specific semantics; do not assume conditions are always ANDed. Verify documentation and tests of the plugin in use.

## 11. Deciding Between an External Policy Engine and an Internal Policy

An external policy engine makes sense when at least one clear need exists:

- Multiple applications outside Backstage need the same policy set.
- Policies are managed by a governance/security team independent of the portal team.
- Centralized auditing, versioning, approvals, policy testing, and rollout are required.
- Attributes must be combined from IAM, CMDB, ticket/change management, or risk engines.
- The organization already operates a mature policy platform.

If you only need to control a few actions in Catalog and Scaffolder, a custom `PermissionPolicy` or the RBAC plugin can be simpler. A new engine introduces operational dependencies; without clear sharing or governance needs, that cost may outweigh the benefits.

### Architecture Questions

| Question | Impact on decision |
| --- | --- |
| How many apps need the same policy? | One app can use an internal policy; many apps favor an external PDP |
| Do permissions depend on owner and resource metadata? | Requires ABAC/conditional rules or an external engine receiving resource attributes |
| Who changes policies? | Platform team, security team, or delegated role admins |
| How should policies behave when the external engine is unavailable? | Must define fail-closed and degraded-mode behavior |
| Is explain/audit for deny reasons required? | Choose an engine/adapter with safe decision tracing |
| Do plugins already support permissions? | If not, enforcement must be integrated before policies take effect |
| Can Groups/attributes be synced reliably? | Attribute quality determines ABAC/RBAC quality |

## 12. Designing an Adapter for an External PDP

When integrating OPA or another engine, the Backstage adapter should perform these steps:

1. Receive `PolicyQuery` and user identity from the Permission Framework.
2. Normalize the subject into a verified entity reference and verified ownership/group attributes.
3. Map permissions to stable actions, e.g., `catalog.entity.read`, `scaffolder.task.create`.
4. Fetch needed resource attributes from plugin/resource APIs following least-privilege principles.
5. Send authenticated requests to the PDP over internal network/TLS.
6. Translate `permit` to `ALLOW`, `deny` to `DENY`, and conditional results into conditional decisions compatible with the plugin's rules.
7. Log safe decision metadata for auditing without logging tokens or sensitive data.

Adapter pseudocode:

```ts
class ExternalPdpPolicy implements PermissionPolicy {
  constructor(private readonly pdp: PolicyDecisionClient) {}

  async handle(request: PolicyQuery, user?: PolicyQueryUser) {
    const subject = user
      ? await resolveVerifiedSubject(user)
      : { kind: 'anonymous' };

    const decision = await this.pdp.evaluate({
      subject,
      action: request.permission.name,
      resource: mapResourceAttributes(request.permission),
    });

    if (decision.effect === 'permit') {
      return { result: AuthorizeResult.ALLOW };
    }

    return { result: AuthorizeResult.DENY };
  }
}
```

This is illustrative pseudocode, not directly compilable implementation: `resolveVerifiedSubject`, `mapResourceAttributes`, and `PolicyDecisionClient` must be implemented for your actual engine, plugins, and schemas. The example only maps permit/deny; if ABAC filtering on resource lists is needed, the adapter must translate results into compatible conditions/rules or design per-resource query APIs. You cannot return an arbitrary condition string and assume Backstage plugins will understand it.

### Fail-Closed and Availability

If the PDP fails to respond, times out, or returns an invalid payload, the safe default behavior for sensitive operations is **deny**. Never fail open to allow-all just to keep the portal running. Public read endpoints can be classified separately from write/deployment operations, but every exception must be explicitly designed and tested.

Reduce operational risk by:

- Short timeouts and bounded retries; avoid unbounded retries inside user requests.
- Circuit breakers and health monitoring for the PDP.
- Caching decisions only when TTL, policy versions, identity changes, and resource changes are well understood.
- Never caching `allow` results longer than permission lifecycles or ownership changes.
- Logging decision ID, policy version, normalized subject reference, and permission name; avoid storing sensitive attributes.
- Ensuring the PDP cannot be invoked with arbitrary URLs or user-controlled credentials.

## 13. Identity and Attribute Data Determine Policy Quality

Both RBAC and ABAC depend on identity. If the sign-in resolver maps users incorrectly or Group memberships are stale, policies can grant wrong access even when code logic is flawless.

Backstage identity can provide:

- `userEntityRef`: entity reference of the signed-in user.
- `ownershipEntityRefs`: the User and Groups the user belongs to per the identity resolver.

Resource attributes can come from the Catalog, such as `spec.owner`, `spec.system`, `metadata.namespace`, `metadata.tags`, or lifecycle. Context can come from deployment targets, change tickets, or backend-verified environment details.

Principles:

- Choose a canonical source for Users/Groups and sync membership within SLA.
- Never trust attributes sent from the frontend when the backend can look them up from a trusted source.
- Never use display names as keys; use stable entity references.
- Verify owner references resolve to real Groups/Users.
- When a user leaves a group or a service changes owner, update data and invalidate caches promptly.
- Do not use user-editable `metadata.tags` as security attributes without governance/review.

## 14. Testing and Governing Policies

A good policy must be tested like critical business code. Minimum test suite should cover:

| Scenario | Expectation |
| --- | --- |
| User has role and resource has matching owner | Allow |
| User has role but is not the owner | Deny or conditional filter excludes resource |
| User lacks role | Deny |
| Group membership is missing/stale | Do not grant access based on unverified membership |
| Resource has no owner | Deny or handle via approved exception |
| Policy engine timeout | Fail closed for sensitive operations |
| Permission unrecognized by policy | Default deny or explicitly defined behavior |
| User holds multiple roles | Merged result respects semantics without privilege escalation |
| Owner changes | Old permissions revoked within SLA |
| Direct backend API request | Enforcement identical to UI calls |

Beyond policy unit tests, write integration tests covering the permission backend and plugin enforcement. Test both basic permissions and resource permissions / conditional decisions. Frontend `RequirePermission` or UI hiding does not replace backend tests.

### Change Governance

- Policy changes require review by data owners/security/platform according to blast radius.
- Record policy versions, test results, and change rationale.
- Maintain rollback procedures to restore permissions after misconfiguration.
- Periodically review unused roles, departed group members, and privileged grants.
- Monitor deny rates, policy evaluation latency, PDP errors, and unusual rejected requests.
- Never log access tokens, private data, or full resource payloads to explain decisions.

## 15. Maturity-Based Rollout Roadmap

A practical rollout can progress from simple to advanced:

**Phase 1 — Permission inventory:** list actions, resources, endpoints, and plugins; enable the Permission Framework and ensure plugins enforce permissions. Never assume all backend endpoints are already protected.

**Phase 2 — Baseline RBAC:** create a small set of functional roles such as `developer`, `service-owner`, `platform-engineer`, and `portal-admin`. Sync membership from trusted Groups, test role assignments, and audit.

**Phase 3 — Resource-based ABAC:** add conditions for owner, System, lifecycle, and environment. Use plugin-owned conditional decisions/rules to filter resources efficiently.

**Phase 4 — External PDP when needed:** integrate a centralized engine if multiple applications need shared policies or governance requires it. Build the adapter, timeouts/fail-closed behavior, decision auditing, and sync tests.

**Phase 5 — Continuous governance:** review access periodically, measure policy quality, handle stale attributes, verify ownership changes, and audit privileged permissions.

Do not deploy an external policy engine from day one. Add components only when operational or governance requirements clearly justify the cost.

## 16. Checklist and Completion Criteria

Before selecting and deploying an authorization model for Backstage, confirm:

- [ ] Permissions are inventoried by action and resource, including backend endpoints.
- [ ] Plugins actually enforce permissions; buttons are not merely hidden on the frontend.
- [ ] RBAC roles are defined by function, with owners, grant/revoke processes, and periodic reviews.
- [ ] Risks of role explosion and multi-role combination semantics are evaluated.
- [ ] ABAC uses only attributes from trusted sources with clear schemas and freshness.
- [ ] Resource rules/conditional decisions are supported by plugins and applied efficiently to data.
- [ ] Sources of truth for User, Group, owner, System, and environment are established.
- [ ] An external PDP is chosen only when shared policies or centralized governance are clearly needed.
- [ ] External engine adapters map subject/action/resource accurately and handle permit/deny/conditional compatibly.
- [ ] PDP timeout/unavailable/invalid responses fail closed for sensitive operations.
- [ ] Unit/integration tests cover allow, deny, conditional, stale attributes, multiple roles, and direct API access.
- [ ] Auditing, policy versioning, monitoring, rollback, and review processes are in place.
- [ ] Sensitive permissions across Catalog, Scaffolder, SCM, CI/CD, and cloud integrations are verified.

Learners complete the topic **Authorization — Evaluating RBAC, ABAC, or External Policy Systems** when they can explain Backstage's Permission Framework, compare the pros and cons of the three options, design a combined RBAC and ABAC model based on ownership/resources, and determine when an external PDP is warranted. The goal is protecting **DEVOPS_BACKSTAGE** self-service flows under the principle of least privilege, in a testable and auditable way.

## References

- [Backstage Permissions — Overview](https://backstage.io/docs/permissions/overview/)
- [Backstage Permissions — Concepts](https://backstage.io/docs/permissions/concepts/)
- [Backstage Permissions — Getting Started](https://backstage.io/docs/permissions/getting-started/)
- [Backstage Permissions — Writing a Policy](https://backstage.io/docs/permissions/writing-a-policy/)
- [Backstage Permissions — Frontend Integration](https://backstage.io/docs/permissions/frontend-integration/)
- [Backstage Community Plugins — RBAC](https://github.com/backstage/community-plugins/tree/main/workspaces/rbac)
- [Backstage PermissionPolicy API](https://backstage.io/api/stable/interfaces/_backstage_plugin-permission-node.index.PermissionPolicy.html)
