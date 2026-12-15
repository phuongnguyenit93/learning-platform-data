# Detecting Inherited Permissions in Privileged Access Inventory

## 1. What Are Inherited Permissions?

**Inherited permissions** are permissions applied to an object due to its relationship with another scope or object, according to the platform's authorization mechanism. A resource can be affected by permissions assigned at a parent level even if direct configuration at the resource does not list the granted subject again.

Conceptual example:

~~~text
Organization
  └─ Operational unit: Platform-Ops group assigned administrative privileges
       └─ Payments project
            └─ Server app-pay-03
~~~

If the authorization mechanism allows permissions assigned at the operational unit to propagate down to child resources, members of `Platform-Ops` can administer `app-pay-03` without a direct assignment on the server itself.

In Privileged Access Management (PAM), inspecting only permissions at the target resource misses these grant paths. Consequences include missing accounts in inventory scope, misassessing least privilege, incomplete revocation, or being unable to explain why a session performed a privileged operation.

Lesson objectives:

1. Distinguish direct permissions, inherited permissions, and permissions obtained through identity relationships.
2. Identify grant origins, applicable scopes, and conditions propagating permissions down to resources.
3. Collect sufficient evidence to classify potential vs. effective privileges.
4. Handle missing data, resource hierarchy changes, and semantic differences across systems.
5. Use discovery results to narrow privileges, deploy JIT/JEA, and support audits and incident response.

## 2. Relationships Easily Confused with One Another

### 2.1. Resource-Based Inheritance

Permissions are assigned at one scope and can apply to resources residing beneath that scope:

~~~text
Platform-Ops group
  → assigned role at Project-Pay
    → role applies to VM-Pay-03 inside Project-Pay
~~~

The central question is: **which assignment points at parent levels are impacting this resource?**

### 2.2. Permissions Through Groups

An account receives permissions because it is a direct or indirect member of a group:

~~~text
linh.ops → Team-SRE → Platform-Ops → role at Project-Pay
~~~

This is an identity relationship path. It can combine with resource inheritance, yet does not replace analyzing resource scope.

A complete path may include both sides:

~~~text
linh.ops
  → Team-SRE
  → Platform-Ops
  → role assignment at Project-Pay
  → scope propagating down to VM-Pay-03
~~~

To explain `linh.ops`'s privileges on `VM-Pay-03`, you must substantiate both the identity chain and the scope chain.

### 2.3. Copied or Template-Created Permissions

A deployment tool may copy the same permission configuration down to multiple resources. Another mechanism may initialize permissions on a new object from parent folder defaults.

That does not mean objects continue receiving changes from the original source. Distinguish:

| Mechanism | Relationship to source | Discovery question |
|---|---|---|
| Live platform-enforced inheritance | Permissions depend on parent inheritance rules or scopes | Which source is currently impacting the target? |
| Copy of direct permissions | Permissions became independent configuration at the target | Does the copy still maintain a live link to the source? |
| Default permissions at object creation | Applied at creation time per specific mechanism | Do existing objects automatically receive subsequent changes? |
| Tool-synchronized configuration | Tool re-applies permissions on schedule or events | Which config source and sync run produced the current state? |

Do not conclude inheritance exists merely because two resources share identical permission lists. Conversely, a permission entry displayed on a resource may be a representation of inherited rights, not a direct assignment.

### 2.4. Composite Roles and Permission-Management Capabilities

A role can include permissions of another role per platform semantics. This is a relationship between role definitions and must be expanded separately from parent–child resource relationships.

A subject able to edit parent-level policies can also create permissions for themselves or others. Policy modification capability is a path impacting privilege, yet does not mean the subject currently holds every data permission on child resources.

## 3. Effective Privileges Are Not Just a Simple Union

In a simple additive model, permissions from multiple sources combine. However, platforms may also enforce limits, conditions, deny rules, permission boundaries, or non-inheritance mechanisms.

Therefore, do not use "direct permissions plus parent permissions" as a universal evaluator across all systems. Determine the semantics of each source and resource type.

A neutral way to describe this is:

~~~text
Decision for an operation
  = evaluated by platform mechanism against:
      identity and authentication context,
      relevant permission grant sources,
      applicable scopes and conditions,
      relevant restriction policies,
      privilege and session state at evaluation time.
~~~

For example, adding a narrow role on a child resource does not necessarily replace a broad role from a parent level. If the platform combines those permissions additively, the subject still retains the broad inherited permissions.

Likewise, do not assume every deny rule overrides every allow rule, or that a direct assignment always overrides an inherited one. Precedence can depend on policy type, evaluation order, object type, and action. Discovery must store applicable semantics instead of guessing from names.

### 3.1. Conclusion Levels to Keep Separate

| Conclusion level | Minimum evidence |
|---|---|
| Assignment exists at parent level | Assignment, subject, role, and source scope read |
| Potential inheritance path to target | Resource relationship and matching propagation mechanism exist or await verification |
| Permission evaluated as allowed | Evaluation performed for defined action, subject, and context with required inputs |
| Operation was executed | Activity evidence at the corresponding resource |
| Insufficient data | Gaps in policies, role definitions, identities, scopes, or context |

An executed operation proves capability in that instance; it does not automatically prove every other permission of the role. Simulated results must also be separated from execution outcomes in a real session.

## 4. Accurately Identifying the Resource Tree or Graph

### 4.1. Do Not Infer Inheritance From Names or Display Paths

Two resources sharing a name prefix do not necessarily have a parent–child authorization relationship. A "production" label or a path in a management UI likewise does not prove inheritance scope.

Retrieve management relationships from authoritative sources:

- Resource identifier.
- Parent scope identifier.
- Relationship type and resource type.
- Authorization mechanism applied over that relationship.
- Observation timestamp or configuration version.

Keys should combine the object's stable identifier with its management authority. Paths can change on renames or moves; they work for display but should not serve as the sole identifying evidence.

### 4.2. Not Every Containment Relationship Propagates Privileges

An organizational folder, resource group, and management catalog may serve different purposes. Distinguish "belongs to" from "lies within policy application scope."

Data models should separate:

~~~text
CONTAINS              Organizational or resource management structure.
POLICY_SCOPE_REACHES  Policy scope able to apply down to a resource.
ASSIGNED_ROLE         Subject assigned a role at a scope.
MEMBER_OF             Identity membership relationship.
CAN_MODIFY_POLICY     Capability to alter authorization configuration.
~~~

Use `CONTAINS` to infer permissions only when the platform is known to treat that edge type as a permission propagation path in the case under review.

### 4.3. Boundaries Between Systems

Control-plane resource management rights do not inherently equal data-read rights or administrative access inside the resource. Depending on the platform, these layers may be independent, partially related, or bridged by operations enabling transition from one layer to another.

For example, someone permitted to manage VM configuration may not necessarily have OS login rights via the same mechanism. If they can alter configuration to gain inside-host privileges, record that impact capability separately with specific evidence.

For PAM, you must know which action types a grant path enables: infrastructure management, data operations, credential usage, or identity management. Lumping all of them into "admin" erases the scope needed for JEA controls.

## 5. Required Data to Collect

### 5.1. Role Assignments and Role Definitions

Each assignment should retain at least:

| Data | Purpose |
|---|---|
| Assignment ID | Distinguishes grant points and traces change origin |
| Assigned subject | Links to account, group, or service identity |
| Role or permission set | Identifies actions that may be granted |
| Source scope | Identifies which object the privilege originates from |
| Downward propagation rule | Shows whether privileges propagate, to which object types, and how far |
| Conditions | Restrictions by resource, time, context, or attributes |
| Status and duration | Separates standing, eligible, active, and expired |
| Source and timestamp | Evaluates freshness and evidence cross-checking |

Store version references or role-definition content hashes whenever possible. The same role name can carry a different action set after an administrator edits its definition.

A role named "Operator" is insufficient to determine privilege level. Inspect actions such as modifying policies, issuing identities, reading secrets, running commands, changing sensitive settings, or manipulating critical data relative to job scope.

### 5.2. Restriction Policies and Inheritance Break Points

Depending on the platform, collect:

- Flags or settings protecting an object from a type of inheritance.
- Depth limits or object-type limits on receiving privileges.
- Rules applying only to children, only at target, or only to one resource type.
- Deny policies or related restrictions.
- Conditions on identity, device, network, time, or resource attributes.
- Dedicated target-level authorization configs.

Not every system has all these mechanisms or applies the same precedence. Field names in a discovery model should be mapped only after understanding source semantics.

If restriction policies cannot be read, you can still record the observed grant path, yet lack basis to conclude actions will be allowed.

### 5.3. Identities, Status, and Membership Paths

For group subjects, identify which accounts lie behind the group. For JIT privileges, determine whether the subject is merely eligible or has activated, expiration time, and attached conditions.

A disabled account may block new logins without proving all issued sessions or credentials are unusable. Keep identity status and session status as separate fields.

Service accounts must link to workloads, accountable subjects, and tasks using the privileges. An account lacking a clear owner remains an inventory item; do not exclude it due to missing operational metadata.

### 5.4. Completeness and Timing

A discovery run might read resource structure at 09:00, permissions at 09:03, and group membership at 09:05. If changes occurred in between, conclusions do not necessarily represent one consistent snapshot.

Record:

~~~text
scan_id
collection_started_at
collection_finished_at
source_observation_time
source_version_or_snapshot_reference
per_scope_completeness
collection_errors_and_gaps
~~~

If the source supports snapshots, versions, or change-detection tokens, use them to reduce drift. Otherwise, explicitly state the observation window and consistency limits.

## 6. Discovery Workflow From a Sensitive Resource

### Step 1: Define Target and Permission Question

Choose a specific resource and action to evaluate. Example:

~~~text
Target: VM-Pay-03
Subject: svc-report
Question: can it perform VM administrative operations?
Time/context: session or request defined in the review.
~~~

For broad inventories, you can start from all resources in the assigned scope, while keeping outputs traceable to each target and permission type.

### Step 2: Read Authoritative Scope Relationships

Walk from the resource upward through parent scopes relevant to the authorization mechanism. Do not stop at one parent level if the platform lets higher-level permissions propagate down.

In graphs with multiple relationship types, expand only semantically valid edges. If the source model requires a tree yet data shows a cycle, record a structural error or unverified data; do not continue treating it as a valid tree.

### Step 3: Collect Relevant Assignments and Policies

Read direct permissions at the target and permissions at parent scopes, along with necessary restriction policies. Track pagination, access errors, rate limits, and unresolvable data.

A "no assignments" result is valid only when the corresponding source and scope were completely read. An error response or truncated page list is not proof that no privileges exist.

### Step 4: Evaluate Propagation Paths Down to Target

For each assignment, check:

1. Does the target fall inside the scope where the assignment actually applies?
2. Is the resource type eligible to receive permissions under that rule?
3. Are there depth limits, inheritance breaks, or propagation conditions?
4. Is the privilege active, eligible only, or expired?
5. Through what evidence does the subject under review connect to the assignee?
6. Is there missing data that could alter the conclusion?

Do not ignore an assignment merely because it sits far above the resource. Organization-level permissions can be far broader than direct host-level permissions.

### Step 5: Evaluate Privileges by Action and Context

When data is sufficient, use the platform-appropriate evaluation mechanism. Keep clear whether results come from static analysis, system policy evaluation, or real operation evidence.

If data is insufficient, return an undetermined conclusion instead of picking "allowed" or "no privilege." Still retain proven grant paths for review.

### Step 6: Preserve Provenance and Gaps

A finding should show:

~~~text
Who → via which identity/group → which assignment
    → from which source scope → via which inheritance rule
    → to which target resource → what action set
    → what state/conditions → based on evidence from when
~~~

Gaps must bind to the affected source, object, and question. A generic "scan failed" label fails to tell reviewers which conclusions remain usable.

## 7. Collector Pseudocode

The snippet below illustrates processing structure, not runnable code or product configuration. Evaluation functions must be mapped to source semantics.

~~~text
discover_inherited_access(target, subject, context):
    topology = read_authoritative_policy_ancestors(target)
    gaps = collect_topology_gaps(topology)
    candidate_paths = []
    policy_inputs = []

    scopes = unique([target] + topology.relevant_ancestors)

    for scope in scopes:
        assignments = read_all_assignments(scope)
        constraints = read_relevant_constraints(scope, target)

        preserve_evidence(assignments, constraints)
        gaps += assignments.gaps + constraints.gaps
        policy_inputs += constraints.visible_policies

        for assignment in assignments.visible_items:
            identity_match = resolve_subject_relation(
                subject, assignment.principal, context
            )

            propagation = evaluate_scope_propagation(
                assignment, topology, target
            )

            if identity_match == NO or propagation == NO:
                record_nonapplicable_reason(assignment)
                continue

            if identity_match == UNKNOWN or propagation == UNKNOWN:
                gaps += unresolved_evidence(assignment)

            role = read_role_definition(assignment.role_reference)
            gaps += role.gaps

            candidate_paths += {
                assignment,
                role,
                identity_match,
                propagation,
                source_scope: scope,
                target,
                evidence_references
            }

            policy_inputs += assignment

    assessment = platform_specific_authorization_assessment(
        subject,
        target,
        context,
        candidate_paths,
        policy_inputs,
        gaps
    )

    return {
        candidate_paths,
        assessment,
        completeness: derive_coverage(gaps),
        gaps
    }
~~~

### 7.1. Three States in Preliminary Evaluation

`resolve_subject_relation` and `evaluate_scope_propagation` should distinguish:

- **YES:** appropriate evidence confirms the relationship under consideration.
- **NO:** sufficient basis shows the relationship or applicability does not exist for the question scope.
- **UNKNOWN:** insufficient data to decide.

If parent groups or inheritance flags cannot be read, do not return `NO` merely because nothing was found. If an assignment at a verified scope does not cover the resource, you can exclude that path with an explicit rationale.

`UNKNOWN` at one source does not always render every conclusion worthless. It lowers certainty for affected questions. Evaluators need to know whether missing data could add permissions, restrict permissions, or affect both.

### 7.2. Reusing Data Without Losing Context

Resource hierarchies and role definitions can be cached to reduce queries. Cache keys should include source, identifier, and appropriate version or TTL.

Do not reuse an old group membership set for every point-in-time query, or reuse a test-environment permission decision for a production resource merely because role names match.

When traversing large numbers of resources top-down, track each assignment together with its propagation scope. A `visited` set based solely on resources can drop a second privilege source reaching the same target if the algorithm does not retain full policy state.

## 8. End-to-End Example: Service Account Inheriting Parent Privileges

### 8.1. Hierarchy and Assignments

Suppose a platform has these mechanics:

- Permissions at a management unit apply down to underlying projects and VMs.
- Assignments in the example apply additively.
- No additional restriction policies exist in the verified scenario data.
- Role `Infra-Operator` in the example permits managing VM configuration and running several sensitive operational actions.

These are scenario-specific assumptions, not universal rules for all platforms.

~~~text
Org-01
  └─ Unit-Core
       └─ Project-Pay
            └─ VM-Pay-03
~~~

Assignments:

| ID | Subject | Role | Scope | Propagation |
|---|---|---|---|---|
| `asg-01` | `Platform-Ops` | `Infra-Operator` | `Unit-Core` | Applies down to eligible projects and VMs |
| `asg-02` | `svc-report` | `Metrics-Reader` | `VM-Pay-03` | At target only |
| `asg-03` | `Emergency-Ops` | `Infra-Operator` | `Project-Pay` | Eligible for workflow-controlled activation only |

Collected identity relationships:

~~~text
svc-report → Reporting-Services → Platform-Ops
linh.ops   → Platform-Ops
~~~

### 8.2. Why Inspecting Target-Only Permissions Misses It

If an auditor reads only direct configuration on `VM-Pay-03`, they see `svc-report` holds `Metrics-Reader`. From that, they might wrongly conclude the account only reads metrics.

When linking both identity and resource sides:

~~~mermaid
flowchart LR
    S["svc-report"] --> G1["Reporting-Services"]
    G1 --> G2["Platform-Ops"]
    G2 --> A["asg-01: Infra-Operator"]
    A --> U["Unit-Core"]
    U --> P["Project-Pay"]
    P --> V["VM-Pay-03"]
    S --> D["asg-02: Metrics-Reader at target"]
    D --> V
~~~

The path via `asg-01` is the broader privilege source. Under the assumed additive semantics, `asg-02` does not reduce privileges inherited via `asg-01`.

This finding matters for PAM because `svc-report` may be operated as a metrics-reading account while its credentials actually lead to infrastructure administration capabilities.

### 8.3. Do Not Merge Eligible Privileges Into Active Privileges

`asg-03` shows `Emergency-Ops` has an activation path, not proof of active privileges. Reports must keep conditions, activation duration, and status evidence when evaluating privileges at a specific point in time.

If an `Emergency-Ops` member activated a grant, link that grant to `Project-Pay` scope and how permissions propagate down to `VM-Pay-03`. If the grant expired while an old session persists, examine session status separately per platform mechanics.

### 8.4. Traceable Finding Sample

~~~json
{
  "finding_id": "inheritance-008-01",
  "scan_id": "scan-24",
  "subject": {
    "source": "directory-prod",
    "object_id": "svc-report-id",
    "type": "service_identity"
  },
  "target": {
    "source": "infra-control",
    "resource_id": "vm-pay-03-id"
  },
  "identity_path": [
    "svc-report-id",
    "reporting-services-id",
    "platform-ops-id"
  ],
  "source_assignment": {
    "assignment_id": "asg-01",
    "scope_id": "unit-core-id",
    "role_id": "infra-operator-id",
    "role_version": "rev-7"
  },
  "resource_path": [
    "unit-core-id",
    "project-pay-id",
    "vm-pay-03-id"
  ],
  "propagation_assessment": "CONFIRMED_FOR_RESOURCE_TYPE",
  "authorization_assessment": "STATIC_POLICY_ANALYSIS",
  "assignment_state": "ACTIVE",
  "coverage": "COMPLETE_FOR_DECLARED_SOURCES",
  "observed_window": {
    "started_at": "2026-11-26T09:00:00+07:00",
    "finished_at": "2026-11-26T09:06:00+07:00"
  }
}
~~~

This condensed sample does not list individual actions and evidence references. In implementation, include them so reviewers know precisely which conclusions are supported.

`COMPLETE_FOR_DECLARED_SOURCES` means only that declared sources and scopes for the finding were completely read. It does not guarantee every grant mechanism across the entire organization was inventoried.

### 8.5. Appropriate Remediation Direction

If `svc-report` only needs to read metrics, operations must verify whether its membership in `Reporting-Services` and that group's membership in `Platform-Ops` serve any other purpose.

Options to consider after inventorying dependencies:

1. Remove the membership path routing a metrics account into an infrastructure operations group.
2. Separate groups by purpose instead of using one group for multiple privilege types.
3. Move the `Infra-Operator` assignment to a smaller scope if `Unit-Core` is overly broad.
4. Use task-scoped privileges or JIT/JEA for work needing temporary privileges.
5. Verify all other grant paths before concluding privileges were reduced.

Do not immediately delete `asg-01` solely because one unsuitable account was found. That change could impact the entire operations team, other services, and child resources beyond `Project-Pay`.

## 9. Special Scenarios

### 9.1. Objects Blocking One Inheritance Type

An object may block receiving one permission type from a parent while still inheriting constraints or other policy types. Identify which mechanism the break applies to.

Do not use a single "inheritance disabled" flag in a unified model to conclude all parent authorization relationships no longer apply. Store the source, policy type, and scope of the break point.

If the platform allows converting inherited permissions into direct copies, disabling inheritance may leave copied permissions intact on the resource. Discovery must inspect post-conversion state, not just the inheritance flag.

### 9.2. Permissions Applying Only to Children or Specific Object Types

An assignment may not apply to the source object itself yet apply to children. Another assignment may apply only to folders, VMs, or one specific object type.

Reports must capture that scope. Storing only source and target while dropping object-type rules can produce false findings for resources in the same tree that do not belong to the granted type.

Flag names and multi-level propagation rules must match the system's mechanics. Do not directly reuse one system's ACL logic for another system's IAM policies.

### 9.3. Moving or Restructuring Resources

Moving a resource to another parent scope can change which permission sources apply. However, the extent of change and whether old permissions persist or disappear depend on the platform.

Discovery must reconcile:

- Parent relationships before and after.
- Assignments at the old and new scopes.
- Direct permissions remaining at the target.
- Conversion or copying rules if present.
- Sessions, tokens, and caches that may still carry pre-move state.

Changing a display path is insufficient to prove permissions changed. Conversely, modifying policy scope can impact many resources even when their display names stay unchanged.

### 9.4. New Resources Appearing Under Broadly Privileged Scopes

A group assigned permissions at a parent level may automatically gain access to child resources created in the future if inheritance applies.

Thus, impact scope is not merely the list of currently existing resources. Record structural expansion capability and review creation of new resources under those scopes.

However, do not assert every new resource receives permissions if object types, conditions, or creation templates govern inheritance. Evaluate per resource type and applicable rules.

### 9.5. Conditions Based on Mutable Attributes

A permission may apply only when a resource bears matching tags or attributes. If attributes are missing at observation time, the condition cannot automatically evaluate to true.

Permission to modify attributes can affect whether conditions are satisfied in the future. Store that capability as a separate impact path rather than turning it into proof the permission is already active.

### 9.6. Credentials, Vaults, and Inherited Permissions

A group may inherit permissions to use secrets or manage storage areas through a vault's parent scope. Discovery must determine whether that means viewing metadata, using credentials, reading secret values, or editing policies.

Never read or export secrets just to prove inherited access exists. Use authorization metadata, appropriate evaluation mechanisms, and protected activity evidence.

If inherited privileges allow using an admin account's credentials, impact can extend beyond the vault itself. Link that account to related resources and sessions while keeping vault permissions and target-account permissions separate.

## 10. From Discovery to PAM Controls

### 10.1. Accurately Defining Onboarding Scope

An account absent from direct admin lists can still be privileged via inheritance. PAM onboarding scope must rest on actual capabilities and privilege paths, not just account names or where roles are assigned.

For service accounts, discovery must link privileges to where credentials are used and dependent jobs. Vaulting credentials or changing rotation schedules requires app update plans and operational confirmation; inheritance findings feed into that planning.

### 10.2. Least Privilege Must Consider Every Grant Source

A narrow role at the target does not guarantee least privilege if broad parent-level permissions still apply. Before adjusting, list all relevant grant sources and actual actions required.

You do not necessarily delete every parent permission. A general read permission at a parent level may have a clear purpose while sensitive write actions are granted more narrowly. The goal is a job-appropriate, explainable privilege set.

### 10.3. JIT/JEA Must Eliminate Standing Bypass Paths

If an account receives JIT privileges for one session while retaining a standing administrative path from the organization level, JIT grant expiration does not remove underlying admin power.

Check:

~~~text
Did the temporary grant expire?
Does a standing inheritance path still exist?
Are there privileges via other groups, roles, or credentials?
Do active sessions still use prior privileges?
~~~

JIT limits duration of one grant source. JEA limits actions and resources of that source. Inherited-privilege discovery uncovers other sources that could defeat both limits.

### 10.4. Monitoring Changes at Parent Levels

One change at a parent level can affect many child resources. Monitoring assignment additions, role-definition expansions, condition edits, or hierarchy moves detects privilege changes earlier than watching target objects alone.

When a change event arrives, recompute impact across the affected graph region. If the event stream breaks, maintain an unreconciled state and resynchronize using the source's mechanism.

## 11. Evidence for Audits and Incident Response

### 11.1. A Finding Must Tell the Full Privilege Story

The evidence package should answer:

| Question | Evidence to keep |
|---|---|
| Who has a path to privilege? | Subject ID and relevant group or delegation relationships |
| Where does the privilege originate? | Assignment ID, source scope, and assigned principal |
| Why does it reach the target? | Scope relationships and downward propagation rules |
| What can be done? | Role definition, actions, and object scopes |
| What constraints exist? | Conditions, break points, restriction policies, and grant state |
| When does the conclusion hold? | Observation timestamps, versions, and collection window |
| Was the privilege used? | Reliably linked operation or session logs |
| What remains unknown? | Unreadable sources, resolution errors, and impact on conclusions |

Do not store credentials, private keys, or secret values in discovery records. Privilege structures are also sensitive; evidence stores must control viewer, modification, and export permissions.

### 11.2. When an Account Is Suspected of Compromise

To assess blast radius, trace from the account to related groups, assignments, and parent scopes, then identify child resources where privileges can apply.

Separate three conclusion layers:

1. **Potentially reachable:** matching privilege path in collected data.
2. **Evaluated as permitted:** decision for a defined action and context.
3. **Observed activity:** operation or session evidence at the resource.

Do not infer every reachable resource was impacted. Conversely, missing logs are insufficient to confirm a resource was untouched if logging coverage or retention is incomplete.

After revocation, identify alternate privilege sources, still-usable credentials, and active sessions. Deleting an assignment does not undo actions already taken or persistent changes created by the account.

## 12. Verification After Reducing or Revoking Privileges

Execute changes within the evaluated scope, then verify both configuration and operational state:

1. Confirm assignments, group memberships, or inheritance rules changed in the authoritative source.
2. Re-collect affected parent scopes and resources.
3. Check alternate paths leading to the same actions.
4. Verify the target resource received the new state per platform mechanics.
5. Handle remaining sessions, tokens, credentials, or permission caches.
6. Verify legitimate work still functions within the new scope.
7. Retain evidence and remaining exceptions.

A request failing due to networking does not prove privileges were revoked. A request denied in one context also does not prove every other grant path disappeared.

Conversely, an assignment vanishing in a failed scan is not proof it was deleted. Distinguish "confirmed ended" from "not re-observed yet."

If permission cleanup or session termination cannot be completed, keep remediation open with an accountable owner. Never close a finding solely because a config-deletion call returned success.

## 13. Data Quality and Operational Metrics

A discovery program must track both coverage and explainability rather than counting privileged accounts alone.

| Metric | Meaning and limits |
|---|---|
| Percentage of resources with complete relevant scope chains | Indicates how well evaluable hierarchy is visible |
| Percentage of scopes with complete assignments and policies read | Reflects collection quality, not just successful requests |
| Count of unresolved inheritance paths | Highlights gaps needing resolution |
| Count of accounts privileged from multiple sources | Supports reviewing excess rights and revocation |
| Freshness by source | Indicates how old observed states are |
| Time to detect parent-level changes | Evaluates responsiveness to privilege scope expansion |
| Percentage of findings with step-by-step evidence | Evaluates auditability and reproducibility of conclusions |

Denominators must be disclosed. If only a subset of resources or authorization systems is known, completeness within that subset does not represent the entire infrastructure.

For unreadable sources, record errors and their effect on conclusions. Do not polish coverage rates by dropping hard-to-collect sources silently.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Reading permissions only at the target | Misses permissions from parent scopes | Collect relevant scope chains per source mechanics |
| Treating every containment link as propagation | Creates nonexistent privilege paths | Separate management structure from policy propagation semantics |
| Assuming child rights override parent rights | Misses additive permissions | Evaluate actual combination rules |
| Applying one deny-precedence rule to all systems | Miscomputes effective privileges | Map evaluators by policy type and platform |
| Merging copies with live inheritance | Editing source leaves target permissions intact | Track provenance and live-link status |
| Storing only role names | Loses actual actions and definition edits | Store definition references and versions |
| Treating unreadable data as zero privilege | Produces false safety conclusions | Retain undetermined status and gaps |
| Ending only JIT grants | Standing rights or old sessions persist | Reconcile all privilege sources and session state |
| Deleting broad parent rights without impact assessment | Disrupts multiple resources and services | Map subjects, scopes, and dependencies before changing |
| Equating infrastructure management with data permissions | Over-reports or misses impact paths | Separate action types and authorization layers |

## 15. Applied Exercise

Suppose an environment has the structure:

~~~text
Org-A
  └─ Folder-Prod
       ├─ Project-Pay
       │    └─ Database-Pay
       └─ Project-Logs
            └─ Storage-Logs
~~~

Exercise assumptions:

- Group `Shared-Ops` is assigned infrastructure management rights at `Folder-Prod`, propagating down to corresponding projects.
- `svc-logs` is a member of `Shared-Ops`.
- `svc-logs` is directly assigned read-only rights on `Storage-Logs`.
- A restriction policy exists at `Project-Pay`, but the current collection run could not read its contents.
- No data exists yet on issued sessions or tokens.

Answer:

1. Which privilege source is missed if you read only `Storage-Logs` configuration?
2. Does the read-only assignment at `Storage-Logs` automatically cancel broader privileges?
3. Can you conclude `svc-logs` manages every object inside `Project-Pay`?
4. What additional evidence is needed to evaluate privileges for a specific action?
5. After removing `svc-logs` from `Shared-Ops`, what must be verified?
6. If `svc-logs` only serves log collection, what least-privilege design fits?

Analysis guide:

- You must inspect the assignment at `Folder-Prod` and membership path leading to `Shared-Ops`.
- Impact of the read-only assignment depends on combination rules; do not treat it as a replacing restriction.
- The unreadable restriction policy leaves conclusions on `Project-Pay` incomplete.
- Infrastructure management rights do not automatically prove data-read access on `Database-Pay`.
- Revoking group membership must accompany checking other privilege sources and related session/credential state.
- `svc-logs`'s privileges should bind to the scope and actions truly needed for log collection; for temporary admin tasks, consider separate JIT/JEA grants.

## 16. Takeaways

Inherited privilege discovery means tracing the reach of assignment points down to target resources under exact authorization mechanics. You must link identity, assignment, source scope, propagation path, actions, and conditions at evaluation time.

In PAM, a valuable conclusion explains where privileges come from, what alternate paths exist, and what remains unverified. Only from there can you accurately inventory privileged accounts, narrow scopes, deploy JIT/JEA, and prove revocation with evidence across relevant systems.
