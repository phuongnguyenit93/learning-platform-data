# Resource-Based Permissions

## Lesson Objectives

In the **Least privilege** chapter, resource-based permission is the approach of restricting permissions to **the exact resources a subject needs to use**, rather than allowing an action across the entire system.

Within **Privileged Access Management (PAM)**, this approach applies to administrative accounts, service accounts, and workloads acting on sensitive infrastructure. Resource scope must be combined with action sets, time, access conditions, credential management, and permission usage evidence.

After this lesson, you can:

- Describe a permission by subject, action, resource, and condition.
- Distinguish resource-level restriction from policy attachment location.
- Analyze inheritance, wildcards, labels, and paths that expand permission scope beyond expectation.
- Design controls for single-resource, multi-resource, and new-resource creation operations.
- Identify evidence proving whether a permission use stayed within assigned scope.

## 1. Limiting Actions Alone Is Insufficient

Suppose an on-call operator only needs to restart service A in production.

A permission described as "may restart service" does not answer whether that person can act on:

- Service A or every service.
- Production or other environments too.
- One resource scope or the entire organization.
- A fixed resource or every resource created in the future.

These two permissions share the same action type yet differ in blast radius:

| Permission | Scope |
| --- | --- |
| Restart service A in production | One defined resource |
| Restart any service across the entire organization | Many current resources and potentially future resources, depending on policy |

Resource-based permissions narrow the **"on which object"** dimension. They do not by themselves make an action safe. Restarting even a single critical service can still cause an outage if done at the wrong time or too frequently.

## 2. Permission Model: Who, What, Where, Under What Conditions?

An access requirement can be expressed with this tuple:

```text
Subject + Action + Resource + Condition
```

Example:

```text
Subject:   engineer A's administrative identity
Action:    restart service
Resource:  production / application A / order-processing service
Condition: valid task, active permission, accepted access flow
```

| Component | What to specify |
| --- | --- |
| Subject | Human, workload, or principal using the permission |
| Action | Specific capability, including indirect effects if any |
| Resource | Canonical identifier, type, administrative scope, and environment |
| Condition | Time, task, context, state, or supported attributes |

This is a mental model, not a universal policy evaluation algorithm for all systems. Effective permissions still depend on role mechanisms, groups, inheritance, resource policies, and platform constraints.

A permission must be sufficiently narrow on both action and resource. Restricting to one host while still granting full admin rights on that host can exceed the need to restart a single service.

## 3. What Is a Resource in Each Environment?

A resource is the object an operation reads, modifies, or acts upon. Granularity depends on the system.

| Environment | Resource can be | What to check |
| --- | --- | --- |
| Operating system | Host, service, file, directory | Permissions on directories or executable content can create impact beyond one file |
| Database | Instance, database, schema, table, executable object | Ownership, inheritance, and grant rights can expand capabilities |
| Cloud | Resource scope, VM, service, storage bucket, key | Each API may support different resource-restriction granularity |
| Orchestration platform | Management scope, workload, config, secret | Permission to create or edit workloads may allow assuming another identity |
| Vault | A secret, secret group, policy, or credential issuer | Reading an admin secret can open paths to many systems |
| Pipeline | Workflow, deploy environment, artifact, release target | Editing pipelines can impact resources managed by release identity |
| PAM tool | Target account, host set, session profile, task | Scope in the UI must match capabilities on the target system |

A name like "application A" may represent multiple related resources, without meaning they always sit in the same permission inheritance tree.

For example, service A references a secret in a vault. That secret does not automatically become a child resource of service A in the authorization system. Permissions on each object and relationships between them must be checked separately.

## 4. Permission Scope Differs from Where Policies Are Attached

Two questions must be separated:

1. **Is the permission scoped to specific resources?**
2. **Where is the policy attached?**

Policies can attach to an identity, role, resource, or another administrative scope. An identity-attached policy can still permit operations on only one resource. A resource-attached policy can also allow too many subjects to perform broad actions.

| Design | Assessment |
| --- | --- |
| Engineer A's role only allows restarting service A | Resource-scoped if the system enforces properly |
| Data store policy allows all users to read | Attached to resource, yet subject set may be too broad |
| Role named "Application A Operator" allows all resources | Role name does not prove scope |
| UI only displays app A while API accepts any ID | UI restriction is insufficient to protect resources |

Do not equate resource-based permission with a feature named "resource policy" in a specific product.

## 5. Identifying Resources with Trustworthy Identifiers

### 5.1. Display Names Are Not Always Enough

A resource may have:

- A mutable display name.
- A path or scoped name.
- A stable system-assigned identifier.
- An environment, region, or owning unit.
- A resource version or generation.

When designing policy, know which field the system uses to identify objects. If names can collide across environments, writing only "database-a" may be insufficient.

### 5.2. Do Not Directly Trust Client-Declared Scope

Callers may send resource IDs, tenant IDs, environments, or labels. The enforcement system must verify the subject is permitted to act on the actual corresponding resource.

For example, an API whose path contains `tenant_id` should not assume the user belongs to that tenant simply because they supplied that value. Relationships between subject and scope must be determined from trusted sources and checked server-side.

### 5.3. Canonicalize Before Deciding Permissions

If a system supports aliases, relative paths, links, or multiple names pointing to the same object, controls must evaluate against the actual resource per platform mechanics.

The goal is avoiding checking permissions against one name while executing against another object. Do not build custom naive string-matching rules and treat them as equivalent to the system's resource resolution mechanism.

### 5.4. Deleted and Recreated Resources

A name- or path-based policy may apply to a newly created resource reusing the same name, depending on the identity model.

Clarify intent:

- Should permissions follow one specific resource instance?
- Or follow a slot or functional name, even when the resource is replaced?

Both can be valid needs, but related impacts and lifecycles must be understood.

## 6. Inheritance and Hard-to-See Broad Scopes

Someone may lack direct permission on service B yet still hold permission via a parent level or group.

Conceptual check flow:

```text
Direct permissions on resource
              +
Permissions via roles, groups, or inheritance
              +
Resource policies and trust relationships
              +
Platform conditions, boundaries, and evaluation rules
              |
              v
Effective capability on target resource
```

Plus signs in the diagram denote sources to examine, not an assertion that permissions add under a single universal algorithm.

Questions to ask:

- At what level is the role granted?
- Do permissions inherit down to child resources?
- Do new resources automatically fall into scope?
- Do restriction policies apply to that action and service?
- Is there a path to assume another principal to act?
- Does deleting a local binding actually remove capability?

Narrowing one policy does not guarantee narrowing effective permissions if another policy still grants the same capability. Evaluate the overall result per actual platform mechanics.

## 7. Wildcards and Dynamic Resource Sets

### 7.1. Wildcards Expand Scope per System Rules

A name pattern can cover more resources than expected, including resources created later. Syntax and matching behavior vary by product.

Before using wildcards, determine:

- Which portion of the identifier is matched.
- Whether it crosses environments or owning units.
- Who can create resources with matching names.
- Whether permissions auto-expand as new resources appear.
- Whether any action forces broad scope due to API limitations.

Do not treat every wildcard as wrong. A dynamic resource group can be a legitimate need, provided appropriate boundaries and lifecycle governance exist.

### 7.2. Labels and Attributes Must Be Protected

Policies can rely on attributes like application, environment, owning team, or data tier if the system supports them.

If subjects can edit labels used as grant conditions themselves, they can alter the set of resources they are allowed to use. Therefore, examine:

- Who can assign and edit attributes.
- Where attributes originate.
- Whether they can be missing or inconsistent.
- What happens when a resource changes owner or environment.
- Whether attribute changes are audited and take effect timely.

A condition like "may administer resources labeled team A" is only meaningful when label management permissions are also controlled.

## 8. When APIs Do Not Support Desired Resource Scoping

Not every action supports per-object permissions. Some systems only allow restricting certain operations at broader administrative scopes.

Verify this rather than writing a policy that looks narrow but is not enforced as intended.

Options may include:

- Using smaller administrative scopes if supported by the platform.
- Separating resources by environment or trust boundary.
- Providing a narrow task interface via an intermediary service.
- Redirecting the need to another action with suitable scoping.
- Documenting an exception, tightening time bounds, and increasing monitoring.

An intermediary service does not solve the issue if it accepts arbitrary resources and always executes using strong credentials. The service itself must authenticate callers, verify permissions on the actual target, and protect its configuration against unauthorized edits.

### Enumeration Permissions Also Need Separate Assessment

A list operation may return info across a broad scope even when reading or editing individual resources is restricted.

Check what data is exposed via lists, error messages, or side channels. Filtering lists in the UI after returning all data to the client does not protect that data.

## 9. One Operation Can Involve Multiple Resources

Resource limits must cover all affected objects, not just the most prominent resource in the request.

| Operation | Resources to analyze |
| --- | --- |
| Copy data | Source read, target written, related protections |
| Restore backup | Source backup, target environment, resources that may be overwritten |
| Deploy application | Artifact, target workload, execution identity, related configs and secrets |
| Attach a role or identity | Subject receiving it, role, resource or workload receiving permissions |
| Transfer data elsewhere | Source, destination, export permissions, and allowed conditions |

For example, permitting backup restoration of application A should not inherently allow restoring into any environment. A less-protected destination can create an unintended path to data.

Similarly, permission to deploy onto workload A must be examined alongside the ability to select a strong identity the workload will use. Constraining workload name while allowing arbitrary identity selection can create indirect privilege.

### Creating New Resources

Non-existent resources may not yet have final IDs. Creation permissions typically need evaluation at the parent scope, resource type, and creation conditions supported by the platform.

Restrict the ability to choose:

- Which environment to create in.
- Which identity or permissions to attach.
- How authorization attributes are set.
- Which data or secrets the resource relates to.
- How permissions and policies inherit.

Creation permission must not implicitly become permission to create a resource bearing an admin identity or freely picking labels to gain extra permissions.

## 10. Example: Resource-Based Operational Permissions for Application A

Suppose an operator only needs to view status and restart service A in production.

An intent-level description may look like below. This **is not configuration for a specific product**:

```yaml
grant:
  subject: engineer-a-admin
  purpose: operate-application-a

resource_scope:
  environment: production
  resource_ids:
    - service-application-a-production

capabilities:
  - view-approved-service-status
  - restart-fixed-service

conditions:
  valid_task: required
  access_lifetime: bounded
  target_resolution: verified-by-enforcement-service

evidence:
  correlate:
    - request-id
    - subject-id
    - canonical-resource-id
    - effective-action
    - target-session-id
    - result
```

This specification must be translated into actual enforcement mechanisms.

### Expectation Matrix

| Request | Expectation by task |
| --- | --- |
| View service A status in production | Allowed when conditions are met |
| Restart service A in production | Allowed when conditions and operational limits are met |
| Restart service B | Out of scope |
| Edit config or program of service A | Not granted from this operational task alone |
| Read system-wide admin secrets | Not part of need |
| Self-grant additional roles | Not part of need |
| Continue receiving permissions after task ends | Outside assigned duration |

"Not part of need" is a design requirement, not proof the system already denied it. Check other roles, inheritance, and direct access paths to determine effective permissions.

## 11. Checking Permissions at the Point of Execution

A conceptual flow for an administrative service:

```text
1. Authenticate calling subject.
2. Determine actual action.
3. Resolve target resource by canonical identifier.
4. Gather context from trusted sources.
5. Evaluate effective permissions on all related resources.
6. If permitted, execute within the newly accepted scope.
7. Log subject, action, resource, result, and correlation IDs.
```

This flow does not replace the target system's authorization mechanism. If multiple layers exist, ensure they neither create bypass paths nor interpret resources differently.

### Avoid Checking One Object and Using Another

If permissions are checked on resource A while parameters, aliases, or configs subsequently steer the operation to B, the initial check fails to protect B.

Bind the decision to the actual target and protect resolution. When resources or attributes can change between check and execution, use suitable platform mechanisms, such as check-at-operation-time or version preconditions where supported.

### Do Not Rely Solely on the UI

Hiding buttons or filtering lists helps user experience, yet APIs and target systems must still verify permissions. Callers need not use the designed UI.

### Do Not Check Only at Credential Issuance

Credentials can persist after context changes. Understand when the target system evaluates scope, expiration, and conditions, along with revocation or blocking capabilities.

## 12. Combining with JIT/JEA, Vault, and Rotation

### JIT: Narrowing the Permission Usage Window

Resource-based permissions answer "on which resource"; Just-in-Time adds "for what time window."

A permission scoped solely to application A yet held permanently may still exceed the needs of a brief task. When the task finishes, handle permissions, credentials, and sessions per actual system behavior.

### JEA: Narrowing Actions

Just Enough Administration helps limit operations to what the task needs. Combine:

```text
Right subject
    + Right action
    + Right resource
    + Right conditions and time
```

Limiting resource alone while keeping full rights on that resource may not achieve least privilege. Conversely, a narrow action applied organization-wide can also create broad impact.

### Vault and Credentials

If the PAM UI displays only resource A yet issues credentials valid on A and B, credential holders may have capabilities beyond the UI scope.

Ensure you:

- Narrow permissions at target systems.
- Restrict out-of-band credential use where appropriate.
- Govern secret retrieval policies by subject and task.
- Control copies, rotation, and revocation.
- Determine what already-issued credentials or open sessions can still do.

Putting an overly broad credential into a vault does not make that credential's permissions narrower.

## 13. Evidence to Keep for a Resource-Based Decision

A useful record can include:

| Group | Information |
| --- | --- |
| Subject | Initial human or workload, target principal |
| Request | Purpose, task ID, requested action |
| Resource | Canonical identifier, type, environment, administrative scope |
| Decision | Outcome, policy source or relevant version |
| Execution | Actual action, actual resource, time, outcome |
| Lifecycle | Permission, credential, session durations and revocation results |
| Related changes | Modified roles, labels, policies, owners, or trust relationships |

Not every platform provides every field. Identify cross-check sources and gaps rather than treating a single "access allowed" line as sufficient.

During investigations, current config may differ from config at event time. Change histories of permissions and resource attributes explain why an action was once allowed.

Evidence can contain sensitive details. Restrict viewing rights, protect against unauthorized modification or deletion, and avoid logging full credentials or unnecessary data.

## 14. Pre-Narrowing Analysis Practice

A workflow can include:

1. **Define the task.** State subject, action, and desired outcome.
2. **List related resources.** Include source, target, secrets, identities, and parent scopes if any.
3. **Check API restriction capabilities.** Confirm supported resource granularity.
4. **Evaluate all granting paths.** Inspect roles, groups, inheritance, resource policies, and trust relationships.
5. **Design scope and conditions.** Choose appropriate identifiers, attributes, and durations.
6. **Confirm legitimate tasks.** Essential work still succeeds.
7. **Confirm boundaries.** Actions outside assigned resources, environments, or actions are not open via another path.
8. **Transition and revoke old permissions.** Handle credentials, sessions, and dependencies.
9. **Monitor changes.** Re-review upon resource creation, label changes, team transfers, or workflow edits.

When validating the design on real systems, test same-named resources in other environments, newly created resources, parent-inherited rights, and multi-resource operations with distinct sources and targets.

Do not rely solely on usage history to delete every permission absent from a short observation window. Periodic work, recovery, and rare incidents may not have occurred. Combine usage data with business needs and permission owners.

## 15. Self-Assessment Scenario

A team has an "Application A Operator" role with this design:

- The UI displays only application A.
- Target credentials still hold admin rights across all apps in production.
- Operational API accepts a resource ID from the client without checking permissions on that ID.
- Resources labeled `team-a` fall into scope; operators can edit labels themselves.
- Permissions expire in PAM, while API sessions have a separate lifecycle left unhandled.

### Analysis

**Role name and UI do not create real scope:** credentials remain broad.

**Missing target check:** client-supplied resource ID is not checked against the subject's permissions.

**Self-modifiable attributes:** users themselves decide which resources satisfy grant conditions.

**Mismatched lifecycles:** expiration in PAM does not prove target sessions lost operational capability.

### Improvement Direction

- Constrain credentials and effective permissions to needed resources where platform supports it.
- Check actions against canonical identifiers at enforcement points.
- Protect permissions to assign and edit attributes used in policies.
- Inventory rights from groups, parent scopes, and other principals.
- Define handling of credentials and sessions upon task end.
- Correlate evidence between request, decision, and actual resource.
- If APIs lack needed scoping, design compensating boundaries and document limitations clearly.

Renaming roles or adding UI filters does not address broad underlying permission paths.

## 16. Key Takeaways

- Resource-based permissions restrict affected objects, complementing action and time limits.
- Permission scope differs from policy placement. Evaluate effective permissions rather than merely reading role names.
- Identifiers, inheritance, wildcards, labels, and resource-creation rights can all shift scope.
- One operation can involve multiple resources; inspect source, target, and used identities or secrets.
- Checks must bind to actual resources at enforcement points, not just UIs or client-declared parameters.
- PAM designs must prove **which subject may perform which action, on which resource, under what conditions, and how permissions were revoked**.
