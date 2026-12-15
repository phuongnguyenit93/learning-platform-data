# Detecting Nested Groups in Privileged Access Inventory

## 1. What Are Nested Groups and Why Must PAM Discover Them?

**Nested groups** are relationships in which one group is a member of another group. When an authorization platform applies transitive group membership, an account in a child group can receive permissions through one or more parent groups without appearing in the direct member list of the group granted privileges.

In Privileged Access Management (PAM), inventorying only accounts directly assigned administrative roles misses these privilege-granting paths. A user account, service account, or group managed by an application team can lead to administrative privileges on sensitive infrastructure across multiple group layers.

Illustrative example:

~~~text
svc-deploy
  └─ is a member of Release-Automation
       └─ is a member of Production-Ops
            └─ assigned administrative role on cluster app-prod
~~~

If the environment actually supports and applies group nesting along this grant path, the service account can gain administrative capabilities on the production cluster. Reading only direct members of `Production-Ops` reveals `Release-Automation`, but does not fully answer which accounts lie behind that group.

Lesson objectives:

1. Model group relationships and privilege bindings as a directed graph.
2. Find transitive members while preserving evidence of the path.
3. Handle cycles, multiple paths, identity authority boundaries, and incomplete collection results.
4. Distinguish group membership from effective privileges at the resource.
5. Use discovery results to support least privilege, JIT/JEA, credential management, and incident investigation.

## 2. Three Distinct Questions in Discovery

### 2.1. Who Are the Direct Members?

Direct relationships are facts confirmed by the identity source or target system at collection time:

~~~text
an.ops → Team-Operations
Team-Operations → Server-Maintainers
~~~

Convention in this lesson: arrows point from **member to containing group**. Under this convention, a path from an account to a privileged group represents a membership chain that may need evaluation.

### 2.2. Who Are the Transitive Members?

If the source supports corresponding transitive relationships:

~~~text
an.ops → Team-Operations → Server-Maintainers
~~~

then `an.ops` is an indirect member of `Server-Maintainers`. Path depth in this lesson is the number of membership edges: a direct account has depth 1; the example above has depth 2.

Depth is metadata for explanation and analysis. A single-edge path can still carry very broad privileges; many edges do not by themselves prove higher risk without considering the target resource and granted actions.

### 2.3. Which Privileges Are Actually Enforced?

Even when membership is confirmed, actual privileges still depend on:

- Group type and whether the platform accepts nesting in that context.
- Role or permission assignment point, resource scope, and attached conditions.
- Activation state, duration, or JIT/JEA conditions.
- How the resource authenticates, maps identities, and evaluates authorization.
- Restriction policies, login sessions, tokens, or permission caches in use.

Therefore, record a **candidate path potentially leading to privilege** when you only have membership and assignment evidence. Assert effective privileges only with additional authorization evaluation evidence suited to the resource, time, and context.

## 3. Choosing the Right Starting Point

Nested group discovery in PAM typically starts from identified **privileged assignment points** and expands downward to member groups.

Starting points can include:

| Assignment point | Example scope to record |
|---|---|
| Group granted server administration rights | Specific host or managed host set |
| Group mapped to a database role | Instance, database, or object set |
| Group assigned a platform admin role | Account, project, namespace, or cluster |
| Group permitted to use operational tools | Set of actions, endpoints, or target systems |
| Group with vault credential management rights | Storage area, secrets, or action types |

Do not conclude a group is privileged merely because its name includes "Admin" or "Ops". Evidence of assigned permissions or roles is required. Group names help identify candidates; assignment configurations explain impact.

For example, the same `Server-Maintainers` group might be assigned read access in test and administrative access in production. Reports must keep each assignment point and scope separate rather than collapsing them into a single "admin" label.

### 3.1. Two Complementary Query Directions

- **From privilege to subjects:** start at the granted group, trace down to child groups and member accounts. Suitable for inventorying who has a path to a privileged scope.
- **From subject to privileges:** start at an account under investigation, trace up to parent groups, and match against assignment points. Suitable when investigating an account with suspected credential exposure.

Both directions require accurate edge direction and source scope. An attribute listing parent groups on an account may exclude transitive memberships, local groups, cross-source relationships, or special platform membership mechanisms.

## 4. Data Model: Preserving Identities, Edges, and Evidence

### 4.1. Identity Nodes

Each node should carry a stable source-provided key paired with its source or management authority identifier:

~~~text
principal_key = source_namespace + immutable_object_id
~~~

Common node types:

- User accounts.
- Service accounts or workload identities.
- Groups.
- Unresolved external principals.
- Local identities at a resource.

Do not merge two nodes solely because of identical display names or mutable addresses. Two domains can both contain a `Production-Ops` group as independent objects. An object deleted and recreated with the same name may also carry a different identifier.

Do not copy every attribute into the discovery store unnecessarily. Prioritize identifiers, object types, states, owners, and fields linking evidence.

### 4.2. Explicitly Typed Edges

| Edge type | Meaning | Used as membership edge for transitivity? |
|---|---|---|
| `MEMBER_OF` | A subject is a member of a group | Yes, if source semantics permit |
| `ASSIGNED_ROLE` | A group or subject is assigned a role at a scope | Bridge to permissions, not a group relationship |
| `CAN_MODIFY_MEMBERS` | A subject can alter group membership | Analyze separately as an impact capability |
| `OWNS` | A subject is recorded as owner | Infer privileges only with corresponding permission evidence |
| `ELIGIBLE_FOR` | A subject is eligible to activate a privilege | Do not treat automatically as active membership or grant |

Do not treat an "owns" edge as a "member of" edge. Likewise, permission to add group members represents an ability to alter future grant paths; it does not prove the subject is currently a member.

### 4.3. Evidence Per Edge

Each membership edge should include:

- Identifiers of the member and containing group.
- Collection source, scan ID, and observation timestamp.
- Relationship kind: direct, returned as transitive by source, or algorithmically derived.
- Relationship status and expiration if provided by the source.
- Protected record or response reference for verification.
- Indicators of missing, conflicting, or unresolved data.

Do not label a derived relationship as "direct." If an API returns only a flattened transitive member list without intermediate edges, you may know an account belongs to the expanded set without having enough evidence to reconstruct the exact group chain leading to it.

## 5. Collecting Data Before Graph Expansion

### 5.1. Paginating and Marking Completeness

For each group, retrieve all member pages permitted by the source. If a page errors, times out, gets rate-limited, or lacks read permissions, the group's status is incomplete.

Distinguish at least four outcomes:

~~~text
COMPLETE_EMPTY       Completely read; group had no members at observation time.
COMPLETE_NONEMPTY    Completely read and has members.
PARTIAL              Only partial data could be read.
UNRESOLVED           Object undetermined or source could not be read.
~~~

Do not turn an access error into an empty list. "Saw no members" and "verified no members exist" are two different conclusions.

Sources may not provide a consistent snapshot across pagination. If a group changes between reading the first and last page, results can miss or duplicate records. When snapshots or data versions are available, save that reference. Otherwise, record the collection time window and consistency limits.

### 5.2. Normalizing Without Losing Semantics

Before traversing:

1. Normalize identifiers per source, preserving management boundaries.
2. Classify users, groups, service accounts, and external objects.
3. Deduplicate edges by identifier and relationship type while keeping needed evidence references.
4. Attach completeness status to each group's read result.
5. Verify whether the source supports group nesting and transitivity in the evaluated context.

Do not convert a string resembling a group name into a verified group node. If the object type or management authority cannot be resolved, keep it unresolved.

### 5.3. Collecting with Appropriate Permissions

Discovery accounts need sufficient read permissions for relationships and assignment points within the agreed scope. Do not default to granting administrative privileges merely for inventory convenience.

Normal nested group discovery does not require reading passwords or private keys of member accounts. If a connector needs credentials, manage them properly and avoid leaking them into logs or graph records.

For sensitive systems, limit query rate and concurrency so inventorying does not degrade services. Results truncated due to query budgets must be marked incomplete.

## 6. Algorithm for Finding Transitive Members

### 6.1. Traversing from Privileged Group to Members

From an assignment point, the algorithm traverses downward to containing groups' members. This is the reverse direction of the `MEMBER_OF` arrow in this lesson's model.

Example:

~~~text
Edges stored in graph:
  an.ops → Team-Operations → Server-Maintainers

Collection direction from granted group:
  Server-Maintainers
    → read direct members: Team-Operations
      → read direct members: an.ops
~~~

BFS can find a representative path with the fewest edges by membership hops in the collected graph. DFS can also find reachable subjects; algorithm choice does not replace checking privilege semantics.

The pseudocode below illustrates BFS for **one assignment point**. This is an algorithmic model, not a runnable program or product configuration:

~~~text
discover(binding):
    root = binding.principal_group
    queue = [(root, [root], 0)]
    scheduled_groups = {root}
    evidence_edges = {}
    principal_findings = {}
    gaps = []

    while queue is not empty:
        group, path_to_root, depth = queue.pop_front()

        if depth >= configured_group_expansion_limit:
            gaps.add(group, "DEPTH_LIMIT")
            continue

        result = read_all_direct_members(group)
        preserve_source_evidence(result)

        if result.completeness is not COMPLETE:
            gaps.add(group, result.failure_or_partial_reason)

        for member in result.visible_members:
            edge = MEMBER_OF(member, group)
            evidence_edges.add(edge, result.evidence_reference)
            candidate_path = [member] + path_to_root
            record_observed_path(member, binding, candidate_path)

            if member.kind == GROUP:
                if not nesting_semantics_resolved(member, group, binding):
                    gaps.add(member, "NESTING_SEMANTICS_UNRESOLVED")
                    continue

                if member not in scheduled_groups:
                    scheduled_groups.add(member)
                    queue.push_back(
                        member, candidate_path, depth + 1
                    )

            else if member.kind in {USER, SERVICE_IDENTITY}:
                principal_findings.add(member, binding, candidate_path)

            else:
                gaps.add(member, "UNRESOLVED_PRINCIPAL")

    return principal_findings, evidence_edges, gaps
~~~

Implementation points to preserve:

- Always record an observed edge before skipping an already-scheduled group. Otherwise, alternative paths may be lost.
- A node being in `scheduled_groups` means only that it was queued for processing; it does not mean it was completely read.
- Collection errors must land in `gaps` with status for appropriate retries.
- Across multiple assignment points, keep findings linked to each binding. Previously read membership data can be reused without losing individual scopes, conditions, and privilege origins.
- When hitting a depth limit, do not report complete if unexpanded groups remain.

BFS on a complete graph finds the fewest-edge path. With incomplete or bounded data, call it only the shortest representative path **within the observed subgraph**.

### 6.2. Practical Cost and Limits

On an in-memory graph, basic traversal costs roughly O(V + E), where V is the number of nodes and E is the number of traversed edges. Actual cost also depends on API page counts, network latency, number of bindings, and path storage.

Enumerating every path can be resource-intensive, especially with converging branches or cycles. A pragmatic strategy is:

1. Store all observed edges and evidence.
2. Return one representative path per subject and binding.
3. Support querying additional paths when needed for investigation.
4. Explicitly record path-count or length limits in results.

One representative path suffices to prove an observed relationship chain exists. It does not prove that deleting one edge on that path eliminates every grant path.

## 7. Cycles and Multiple Paths

### 7.1. A Cycle Is Not the Same as an Already-Visited Node

Example of converging branches without a cycle:

~~~text
an.ops → Team-A → Root-Admins
an.ops → Team-B → Root-Admins
~~~

`an.ops` appears twice across different branches. This is not evidence of a loop.

Example of a cycle in group data:

~~~text
Group-A → Group-B
Group-B → Group-C
Group-C → Group-A
~~~

Not every platform allows cycles. Still, collectors should handle cyclic data, malformed inputs, or data aggregated from multiple sources.

A `visited` or `scheduled` set prevents infinite loops, but is not enough to classify cycles. To detect cycles, use DFS tracking the current recursion stack, or find strongly connected components on the collected group graph. Only an edge pointing to a node on the active DFS stack proves a cycle under that check.

If the graph is incomplete, "no cycle detected" does not mean "no cycle exists in the source."

### 7.2. Multiple Paths Make Revocation Prone to Gaps

Suppose:

~~~text
svc-backup → Backup-Team → Production-Admins
svc-backup → Legacy-Ops  → Production-Admins
~~~

Removing `svc-backup` from `Backup-Team` removes only one path. The account can still receive privileges via `Legacy-Ops` if that path remains enforced by the platform.

Remediation reports must cross-check all observed paths as well as direct assignments. When discovery is incomplete, do not confirm "no longer privileged" solely because the representative path disappeared.

## 8. Cases Requiring Separate Evaluation

### 8.1. Dynamic Groups

For dynamic groups, membership is determined by rules or attributes rather than solely manual membership edits. Discovery must distinguish:

- The rule defining membership.
- The member set already evaluated by the source.
- Evaluation timestamp or update lag if known.
- Permissions to modify rules or attributes affecting membership.

Do not re-evaluate a group expression yourself against incomplete data and treat the result as authoritative state. If the source has not provided the member set or freshness cannot be determined, record that limit.

Modifying an account attribute can change dynamic group membership. This is a capability impacting a grant path and should be analyzed alongside attribute-edit permissions; it is not an existing membership edge at scan time.

### 8.2. Local Groups on Resources

A local administrative group can contain a group from a central identity source:

~~~text
an.ops → Directory/Team-Ops → Host/app-03/Local-Administrators
~~~

Collecting only the central directory misses the final edge without reading appropriate configuration on the target host. Conversely, inventorying only local groups misses the members inside `Directory/Team-Ops`.

Keep the target host identifier in the local group's key. Two groups with the same name on two different hosts are two distinct authorization objects.

### 8.3. Relationships Across Domains, Tenants, or External Sources

A group can contain subjects from another management domain or external reference objects. Results should preserve the original identifier and resolution status of that subject.

Do not assume all sources can expand one another. Trust relationships, read capabilities, identity mapping, and group-type restrictions may differ. If an external group cannot be resolved, record "unknown branch remaining" instead of dropping the branch from reports.

An unresolved stopping point needs an accountable owner or team to supply missing data. If that branch sits beneath a group with very broad privileges, the evidence gap itself becomes a priority item.

### 8.4. Eligible vs. Active Privileges

In a JIT design, an account may be eligible to activate a role or group without holding active permissions yet. Discovery should separate states:

~~~text
Eligible: can request or activate under conditions.
Active: relationship or grant currently active within time limit.
Expired/Revoked: temporary privilege expired or revoked per source.
Unknown: insufficient data to determine status.
~~~

Do not merge `Eligible` and `Active` into a single "currently an admin" list. Conversely, a list of currently active privileges does not reflect the full capability to activate privileges.

Results should retain activation conditions, timestamps, and evidence sources where available. If approval requires an approver, step-up authentication, or task constraints, that information clarifies the distance from eligible privilege to usable privilege.

### 8.5. Stale Sessions, Tokens, and Permission Caches

Membership changes in an identity source do not guarantee all open sessions immediately receive the change. A resource may continue using an earlier privilege context until refreshed or terminated per its mechanism.

Therefore, point-in-time membership discovery and active privileged session discovery are complementary datasets. After removing a membership edge, determine which sessions or credentials may still carry old privileges.

### 8.6. Group Editing and Credential Management Rights

Someone authorized to add members to an admin group can create a new grant path even if not currently in that group. This is a question of **ability to alter privileges**, distinct from **current membership**.

Similarly, a subject able to read or use credentials of a privileged account can operate under that account's identity. Analyzing credential-access edges gives PAM visibility into more paths to privilege, but they should not be labeled as nested membership.

A clear report separates at least:

1. Membership paths leading to assignment points.
2. Ability to modify groups or authorization configuration.
3. Ability to use credentials of privileged identities.
4. Active privileged sessions or grants.

## 9. End-to-End Example: Finding Indirect Privileges of a Service Account

Suppose the `app-prod` management system accepts transitive group membership per the relationships below. `Production-Admins` is assigned the cluster admin role; the assignment was collected separately.

### 9.1. Input Data

| Member | Containing group |
|---|---|
| `an.ops` | `Oncall-Ops` |
| `svc-deploy` | `Release-Automation` |
| `Oncall-Ops` | `Production-Admins` |
| `Release-Automation` | `Production-Admins` |
| `svc-deploy` | `Legacy-Operations` |
| `Legacy-Operations` | `Production-Admins` |
| `External-Support` | `Production-Admins` |

The source currently cannot read members of `External-Support`.

~~~mermaid
flowchart LR
    A["an.ops"] --> O["Oncall-Ops"]
    S["svc-deploy"] --> R["Release-Automation"]
    S --> L["Legacy-Operations"]
    O --> P["Production-Admins"]
    R --> P
    L --> P
    E["External-Support: unexpanded"] --> P
    P --> B["Admin role: app-prod"]
~~~

Arrows run from member to parent group; the final edge connects the group to the assignment point.

### 9.2. Results Matched to Evidence Level

| Subject | Observed path | Conclusion |
|---|---|---|
| `an.ops` | `an.ops` → `Oncall-Ops` → `Production-Admins` | Observed membership path to assigned group |
| `svc-deploy` | Via `Release-Automation` and `Legacy-Operations` | At least two paths; both must be addressed in remediation |
| Members of `External-Support` | Unknown | Incomplete branch; cannot conclude full list of privileged subjects |

If authorization config at `app-prod`, membership states, and applicable conditions are verified within the same context, privilege conclusions can be elevated for those paths. However, inability to read `External-Support` still prevents concluding that the subject list of the entire root group is complete.

### 9.3. Sample Finding Record

The following data is an example of a finding, containing no credentials:

~~~json
{
  "finding_id": "finding-0042",
  "scan_id": "scan-discovery-18",
  "subject": {
    "source": "directory-prod",
    "object_id": "principal-8b2",
    "type": "service_identity",
    "display_name": "svc-deploy"
  },
  "binding_id": "binding-app-prod-admin",
  "target_scope": "cluster/app-prod",
  "representative_path": [
    "directory-prod/principal-8b2",
    "directory-prod/group-release",
    "directory-prod/group-prod-admins"
  ],
  "membership_depth": 2,
  "alternate_path_observed": true,
  "membership_evidence": "OBSERVED_DIRECT_EDGES",
  "authorization_assessment": "CANDIDATE_PRIVILEGE_PATH",
  "root_coverage": "PARTIAL",
  "coverage_gaps": [
    {
      "object_id": "directory-prod/group-external-support",
      "reason": "MEMBERSHIP_NOT_READABLE"
    }
  ],
  "observed_window": {
    "started_at": "2026-11-26T09:00:00+07:00",
    "finished_at": "2026-11-26T09:04:00+07:00"
  }
}
~~~

`root_coverage` describes collection completeness beneath the root, without invalidating edges actually observed. A finding with a clear path can simultaneously belong to an overall incomplete scan.

In implementation, include evidence references per edge, binding version or status, and condition evaluation. The sample above omits those fields to clarify how conclusions are represented.

### 9.4. Remediation Direction in PAM

For `svc-deploy`, the operations team must verify actual job duties. If the pipeline only needs to deploy one application, cluster-wide admin rights may exceed need.

One adjustment path is granting a role tailored to deployment operations at the required scope, tying privileges to job runs, and resolving both legacy membership paths. Before changing, inventory where the account is used, job schedules, and dependencies to avoid operational disruption.

Do not automatically vault the account and rotate credentials based solely on seeing it in the graph. Discovery defines scope and risk; onboarding and rotation also require knowing how applications fetch credentials, update mechanisms, and error handling.

## 10. Classifying and Prioritizing Discovery Results

Not every nested group is an error. Group nesting can help separate responsibilities and manage permissions by team. The goal is clarifying permissions, accountable owners, and controllability.

Priority can be assessed across dimensions:

| Evaluation dimension | Practical question |
|---|---|
| Impact | What does the assignment point allow on which resources? |
| Subject scope | How many human, service, or external accounts have paths? |
| Purpose | Do privileges serve current work with an accountable owner? |
| Persistence | Are privileges standing or active only under time-bound grants? |
| Modifiability | Who can add members, edit rules, or alter the assignment point? |
| Assurance | Are appropriate authentication, session limits, and action monitoring present? |
| Evidence level | How far is the path confirmed and which branches remain unreadable? |

Situations commonly warranting priority:

- Groups from less sensitive environments nested into production admin groups.
- Groups with large member sets or undetermined owners beneath very broad privilege points.
- Service accounts with admin rights exceeding job scope and using long-lived credentials.
- Unresolved external subjects sitting in paths to sensitive resources.
- Decommissioned accounts still appearing on membership paths.
- Group membership managers able to alter grant paths without proper workflow controls.

Nesting depth can make explanation and review harder, yet should not be the sole risk score. A single-level group containing all employees and granted admin privileges can be more severe than a well-controlled multi-level chain.

## 11. Remediation and Post-Change Verification

### 11.1. Before Making Changes

Each proposal must clearly state which edge or assignment point will change, affected subjects, and work that must continue functioning.

For a shared group, removing a child group can impact multiple service accounts and scheduled jobs. Confirm owners, maintenance windows, and rollback plans appropriate to the change.

Options may include:

- Narrowing the role or resource scope at the assignment point.
- Separating administrative groups from groups used for ordinary collaboration.
- Removing unneeded membership paths after verifying dependencies.
- Moving standing privileges to activation conditions or appropriate JIT grants.
- Restricting operation sets via JEA rather than limiting duration alone.
- Tightly controlling group membership modification rights and retaining change evidence.

Choose options based on platform enforcement capabilities. Do not mistake renaming a group or adding a "JIT" label for actually changing privileges.

### 11.2. After Making Changes

Verification must answer specific questions:

1. Have membership edges or assignment points changed in the authoritative source?
2. Do any other known grant paths remain?
3. Were critical sources completely read during verification?
4. Have target resources applied the change per their mechanism?
5. Do old sessions or credentials need termination, revocation, or rotation?
6. Does legitimate work still function within the new privilege scope?

Do not take a single failed API call as sole proof that an account lost privileges. That failure could stem from networking, authentication, or resource unavailability. You need evidence directly tied to privilege evaluation, combining authorization and session state appropriately.

Nor should a single successful check be taken as proof that the entire JEA scope is correct. Test both allowed operations and actions that ought to be denied in the defined context.

## 12. Maintaining Discovery Results Over Time

### 12.1. Distinguishing Stale and Current Observations

A record saying "saw edge at 09:00" does not mean the edge still exists at 15:00. Reports should display observation time, last confirmed time, and latest state.

If a prior scan saw an edge but the subsequent scan had missing data, there is not yet grounds to conclude the edge was removed. Retain "observed previously, not yet re-verified" instead of switching automatically to "does not exist."

A possible state model:

~~~text
OBSERVED_CURRENT       Confirmed in current collection run.
OBSERVED_PREVIOUSLY    Seen previously, not yet re-confirmed.
REMOVAL_CONFIRMED      Appropriate evidence confirms relationship ended.
UNKNOWN                Insufficient data to determine.
~~~

These states serve evidence and data freshness; they do not replace the authorization system's `Active` or `Eligible` states.

### 12.2. Full Scans and Incremental Updates

Full scans establish a baseline and uncover gaps. Incremental updates or change events help quickly spot added memberships, dynamic rule edits, or assignment modifications.

Event streams can break or miss events without cursor, time-interval, and processing-state tracking. Therefore, reconciliation appropriate to source reliability is needed rather than assuming no events received means unchanged data.

Changes requiring re-evaluation can include:

- Adding or removing membership edges.
- Changing roles or scopes at an assignment point.
- Altering dynamic group rules or relevant attributes.
- Activating, extending, or revoking grants.
- Changing identity linking relationships across sources.
- Deleting or recreating objects with the same display name.

If a parent group receives a new assignment, many downstream accounts can be affected without any change on the accounts themselves. Recomputing impact solely from recently modified accounts will miss this case.

### 12.3. Inventory Quality Metrics

| Metric | Meaning |
|---|---|
| Percentage of assignment points with completely read member trees | Measures coverage at privileged roots |
| Count of unresolved groups or subjects | Highlights branches still lacking evidence |
| Data freshness by source and scope | Indicates how long ago observations were made |
| Count of indirect paths to privileged access | Supports reviewing scale and explainability |
| Count of findings with per-edge evidence | Evaluates traceability of conclusions |
| Count of unreconciled privilege changes | Tracks lag between events and inventory state |

Define the denominator of each metric. If assignment points have not been fully inventoried, "100% of groups read" within a small list does not mean the entire environment is covered.

## 13. Mistakes Leading to Wrong Conclusions

| Mistake | Consequence | Fix |
|---|---|---|
| Reading only direct members | Misses accounts in child groups | Expand graph per source semantics |
| Reversing edge direction | Traces the wrong set of objects for the question | Fix `MEMBER_OF` direction and traversal direction explicitly |
| Merging objects by name | Mixes identities across domains or recreated objects | Use stable identifiers paired with source |
| Treating every visited node as a cycle | Misreports converging branches | Use proper cycle detection |
| Stopping at depth limit and reporting complete | Hides unexplored branches | Preserve truncation status and gaps |
| Treating read errors as no members | Creates a false sense of security | Distinguish verified empty from missing data |
| Inferring effective privilege from membership alone | Ignores conditions and target resource mechanisms | Separate membership evidence from privilege evaluation |
| Removing one path and closing the finding | Leaves access via alternate paths | Cross-check alternate paths and direct grants |
| Merging `Eligible` with `Active` | Misrepresents privilege state at reporting time | Store state and duration separately |
| Treating an admin-named group as sufficient evidence | Over-reports or misses real privileges | Verify assignment points and scopes |

## 14. Applied Exercise

Given these relationships:

~~~text
user-a   → Team-A
svc-job  → Team-A
Team-A   → Ops-Core
user-a   → Team-B
Team-B   → Ops-Core
Ops-Core → administrative privilege on cluster-01
Partner  → Ops-Core
~~~

`Team-A`, `Team-B`, and `Ops-Core` were completely read, but read permission was lacking for members of `Partner`. The platform has been confirmed to apply transitivity to the stated membership edges.

Perform on paper or with a synthetic data model:

1. List the observed paths from `user-a` and `svc-job` to the assignment point.
2. Mark depth by membership edges, separating the assignment edge.
3. Explain why the full subject list of `Ops-Core` remains incomplete.
4. Identify which conclusions need additional evidence on roles, conditions, and sessions.
5. Propose how to narrow privileges of `svc-job` if it only needs to update one task.
6. State what evidence is needed after removing `user-a` from `Team-A`.

Analysis guide:

- `user-a` has two known membership paths; `svc-job` has one known path.
- Each path from an account via `Team-A` or `Team-B` to `Ops-Core` has two membership edges.
- The `Partner` branch could not be read, so you cannot assert all accounts beneath `Ops-Core` are known.
- Removing `user-a` from `Team-A` still leaves the path via `Team-B`.
- To conclude `user-a` no longer holds privileges on `cluster-01`, you must also check other assignment points, data completeness, and privileges held in related sessions or credentials.

You can extend the exercise by adding an edge creating a cycle between two groups, then describing how the algorithm stops while preserving all observed edges. Do not assume real systems permit cycles merely because synthetic data includes this scenario.

## 15. Takeaways

Nested group discovery is tracing membership paths that can lead a subject to a privileged assignment point. A useful result preserves accurate identifiers, edge directions, privilege scopes, observation timestamps, and step-by-step evidence.

In PAM, the value of discovery lies in explaining who can access sensitive resources and why. Conclusion quality depends on both the paths found and the branches left unreadable. Only from that foundation can you narrow privileges, move to JIT/JEA, manage credentials, and verify revocation on solid evidence.
