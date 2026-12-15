# Checking escalation paths in the access tiering model

## 1. What is an escalation path?

In privileged access control, an **escalation path** is a chain of relationships that allows a principal with an initial permission scope to impact a stronger permission, identity, or resource outside design intent.

This chain does not necessarily begin with a software vulnerability. It can be formed from legitimate permissions combined together:

~~~text
Server operations account
  → permitted to edit deployment tool
  → tool can run tasks on identity component
  → task holds permissions to modify trust domain.
~~~

Each relationship individually may be considered operationally convenient. Combined, they can erase the boundary between server administration and control-plane administration.

**Checking escalation paths** means identifying those chains, evaluating conditions for them to take effect, finding evidence, and verifying blocking controls within authorized scope.

The goal of this lesson is supporting defensive evaluation in PAM and access tiering. Results should help answer:

- Who can impact which components?
- Through which direct or indirect permissions?
- Which conditions must hold simultaneously?
- Where is the tier boundary crossed?
- What evidence exists for each edge of the path?
- What must change and how is it verified?

## 2. Concepts that must be separated clearly

| Concept | Meaning | Does not prove by itself |
|---|---|---|
| Has network connectivity | Can reach endpoint over a flow | Has authentication or administrative rights |
| Has credential | Can use an authentication proof | Credential is accepted on all targets |
| Has read permission | Can retrieve a type of data | Can modify or execute code |
| Has configuration permission | Can edit specific attributes | All attributes affect privilege |
| Has host admin permission | Can control host within real scope | Controls all related systems |
| Potential path | Candidate relationship chain needing evaluation | All conditions have been confirmed |
| Configuration-verified path | Related rights and conditions have sufficient evidence in assessed scope | Exploitation occurred or all runtime effects were tested |
| No path found | Collected data yielded no matching chain | No paths exist across the entire system |

Do not equate “a chain exists on a diagram” with “proven system takeover”. Nor treat missing evidence as a blocking control.

Reports must preserve the distinction between denied conditions, untested conditions, and uncollected data.

## 3. Defining tier boundaries and targets to protect

### 3.1. Tiers reflect control scope

Tiering is not just placing servers in differently named groups. Components capable of altering identities, policies, credentials, and execution sources must be identified.

Examples of scopes to consider:

- Identity domain and issuers of authentication proofs.
- PAM, vaults, and signing services.
- Endpoint management platforms or admin workstations.
- Hypervisors and infrastructure hosting sensitive components.
- Deployment tools, images, and pipelines.
- Backups, recovery, and data-protection keys.
- Application servers, databases, and business data.

A server named `monitoring` can still be a high-impact component if its management system distributes code to domain controllers.

### 3.2. Selecting starting points and targets

An assessment should state explicitly:

~~~text
Starting point:
  principal or permission scope assumed already held.

Target:
  out-of-scope identity, permission, or resource requiring protection.

Boundary:
  which control relationships are disallowed by design.

Scope:
  environment, data timestamp, and inspected systems.
~~~

For instance, starting point is application A's server operator group; target is the ability to modify the identity domain's authentication policies.

Do not select only targets labeled “administrator”. Permissions to read secret stores or sensitive data can be high-impact goals even without creating a new admin account.

### 3.3. Considering both humans and workloads

Starting points may be personal accounts, service identities, runners, connectors, or management tools.

Workloads have different credentials and dependencies from humans. Do not assume every edge requires a human performing interactive MFA.

## 4. Building a permission graph

### 4.1. Nodes and edges

A graph may use node types such as:

| Node type | Example |
|---|---|
| Principal | User, service identity, technical account |
| Group or role | Administrative group, deployment role |
| Resource | Server, application, API, control plane |
| Credential or signing capability | Key, secret-retrieval permission, federated identity |
| Execution component | Agent, runner, gateway |
| Policy or artifact | Configuration, script, image, deployment package |
| Trust source | IdP, CA, inventory store, or posture system |

Directed edges express a concrete capability:

~~~text
A is a member of group B.
B has permission to edit attribute X of C.
C distributes artifact D to agent E.
E executes task with privileges F.
A is permitted to retrieve credential G.
G is accepted for account H on target I.
~~~

Do not use a blanket “has permission over” label for every edge. It obscures differences between reading, editing schedules, altering execution code, and granting rights to others.

### 4.2. Attaching conditions and evidence

An edge needs facts such as:

~~~text
Source and target by stable identifier.
Relationship type and concrete operation.
Resource scope.
Required conditions.
Data source and observation timestamp.
Related configuration or policy version.
Correlatable evidence or reference.
Verification status.
Accountable owner.
~~~

For example, “can edit job” must clarify whether it means editing run schedule or editing executed content. Only one of the two may match the path under evaluation.

### 4.3. Do not splice incompatible edges

An edge valid only in a test environment does not automatically splice with permissions existing only in production. An expired permission does not combine with a new grant appearing afterward.

Principals must also be distinguished. If the next step requires a decision by an independent person not controlled by the initial principal, do not treat that edge as traversed.

The graph must preserve time, scope, and authority conditions rather than merely connecting related names.

## 5. Relationship groups to inspect

### 5.1. Groups, roles, and delegation

Inspect direct membership, nested membership, and permissions allowing alteration of another object's membership or rights.

An account able to edit a privilege-granting group can carry greater impact than a member merely using existing permissions. Inspect both group managers and recipients of group privileges.

Do not assume every policy engine shares identical inheritance, deny rules, or combinations of identity and resource policies. Use the semantics of the system under evaluation.

### 5.2. Identity management and recovery

Permissions such as credential resets, adding authenticators, changing federation settings, or altering authentication sources belong in the graph.

A recovery workflow can become a privilege-granting path if handlers may replace authentication conditions of sensitive identities without commensurate controls.

Do not ask only who can log in with the current password. Ask who can change how sign-in works or who is accepted as that principal.

### 5.3. Secrets, tokens, and signing services

Know who can read secrets, invoke signing functions, edit vault policies, alter credential mappings, or create new issuance requests.

One does not need to extract real secrets to verify read rights in every case. Effective permissions, configuration, and permitted test objects can be used.

A secret-retrieval permission does not prove a completed path: it remains necessary to verify whether the credential is valid, where it is accepted, and what extra conditions apply.

### 5.4. Execution and artifacts

Inspect permissions over scripts, jobs, images, plugins, and package sources executable by stronger components.

Determine whether the principal can alter execution content, download sources, critical parameters, or checks, or only metadata that does not affect the task.

If independent signing or approval exists, evaluate whether that step genuinely binds to the exact deployed artifact and version.

### 5.5. Infrastructure management and recovery

Hypervisors, backups, endpoint management tools, and support consoles can control or extract data from other systems.

State-viewing rights differ from taking snapshots, restoring data, or pushing commands. Each right must be represented accurately.

A “general server” admin group can cross tiers if it controls the hosting platform or manages a sensitive control plane.

### 5.6. Sessions and source environments

A lower environment can affect a high identity if that identity is used there. Examine sign-in location, credential delegation, session artifacts, agent forwarding, and source-machine management rights.

Do not conclude every protocol leaves the same type of credential. Evaluate concrete mechanisms and session-control capabilities even when secrets are not copied.

## 6. Collecting scoped and provenance-tracked data

### 6.1. Start from an inspection question

Example:

> Through which management tools can application A's operations group modify or use identity-domain control privileges?

From that question, determine which systems need configuration reads, which relationship types to extract, and the collector's permissions.

One does not need to scan every endpoint or test credentials everywhere to start building a graph. Inventory, groups, ACLs, policies, and management configurations are usually key inputs.

### 6.2. Distinguish lack of read rights from non-existence of rights

A collector may fail to see roles, nested groups, policies in other systems, or local permissions.

If data is constrained, state explicitly:

~~~text
Collected:
  specific systems and relationship types.

Uncollected or unreadable:
  sources that could affect conclusions.

Timestamp:
  snapshot and window during which data may have changed.
~~~

A collector returning an empty list due to insufficient permissions must not be interpreted as an empty actual permission list.

### 6.3. Protecting assessment data

Permission graphs can reveal an organization's privilege structure and weak points. Manage access rights, exported artifacts, and lifecycle per purpose.

Do not store private keys, passwords, full tokens, or unnecessary credential data. Use object identifiers, appropriate fingerprints, and evidence references.

A hash of a config file helps reconcile collected content yet does not by itself prove the config source is trustworthy if source and collection workflow remain unverified.

## 7. Path finding and feasibility assessment

### 7.1. Path finding is candidate generation

Chains can be searched from starting principals to sensitive targets. However, concatenating edges yields only candidates until conditions are evaluated.

Illustrative logic:

~~~text
Initialize states from starting principals.

For each outgoing relationship:
  verify permission type and system semantics;
  retain conditions, scope, and evidence source;
  prune branches with conditions confirmed unreachable;
  keep branches lacking data separately as indeterminate;
  transition to another principal only with basis for that privilege transfer.

If target reached:
  return path with conditions and verification level.

If bounded by depth, time, or data:
  report limits; do not conclude exhaustive check.
~~~

This is evaluation logic, not exploit code.

### 7.2. Conditions must be able to coexist

A path may require simultaneously:

- Active grant.
- Unrevoked credential.
- Reachable target.
- Independent approval.
- Matching artifact version.
- Approved source device.
- Role holding permissions at execution time.

If conditions conflict or cannot all be satisfied by the evaluated principal, the path is infeasible under that model. If unknown, keep status indeterminate.

### 7.3. Shortest path is not always highest priority

A path with few edges yet well-enforced independent controls may be less urgent than a longer path that is always active and touches many targets.

Prioritization must consider:

- Target impact.
- Certainty of edges.
- Number of principals sharing that starting point.
- Conditions and detectability.
- Standing scope or duration.
- Cost and operational impact of remediation.

Do not use edge count alone as a risk metric.

## 8. Verifying safely and correlatably

### 8.1. Prioritize configuration and effective permissions

Start with:

- Reading relevant policies and ACLs.
- Checking effective permissions via supported mechanisms.
- Reconciling groups and roles against authoritative sources.
- Verifying task-running accounts and target scope.
- Inspecting approval workflows and version bindings.
- Cross-checking prior legitimate activity logs.

A confirmed configuration permission does not by itself prove all runtime conditions. When needed, verify further in a lab or with test objects inside permitted scope.

### 8.2. Representative testing

Test groups, artifacts, or targets carrying the same policy class can be used to observe outcomes, using synthetic data and test-assigned privileges.

One does not need to reset real administrative credentials, extract production secrets, or alter identity components merely to prove an edge when other evidence already suffices for conclusions within scope.

If a test can alter state, scope, owner, recovery plan, and stop conditions must be defined in the assessment procedure.

### 8.3. Explicitly state conclusion levels

An internal label set might be:

| Status | Meaning |
|---|---|
| `POTENTIAL` | Candidate chain exists; conditions remain unverified |
| `CONFIG_VERIFIED` | Related permissions and configuration conditions reconciled |
| `SAFE_TEST_VERIFIED` | Representative behavior safely verified in stated scope |
| `BLOCKED_UNDER_TESTED_CONDITIONS` | A blocking condition verified under defined context |
| `UNKNOWN` | Insufficient data or unable to confirm |
| `OUT_OF_SCOPE` | Outside current assessment scope |

Labels must be used consistently. `SAFE_TEST_VERIFIED` in a lab does not automatically prove all production configs match the lab. `BLOCKED` in one scenario does not prove alternative paths are all blocked.

## 9. Running example: deployment rights crossing tier boundaries

### 9.1. Context

The `App-A-Operators` group may administer only application A's member servers. Design forbids this group from controlling identity components.

However, the group holds a role on a shared deployment tool. That tool manages both application agents and an agent on a component belonging to the identity control plane.

Candidate graph:

~~~mermaid
flowchart LR
    U["App-A-Operators"] -->|Assigned role| R["Deployment tool management permission"]
    R -->|Needs verification of editable attributes| J["Job for control plane"]
    J -->|Must pass release condition| F["Release gate"]
    F -->|If granted execution| A["Agent on identity component"]
    A -->|Effective rights need verification| D["Trust domain configuration"]
~~~

The diagram has not yet concluded the path is valid. Two critical edges still requiring verification are job-editing rights and agent permissions, plus conditions at the release gate.

### 9.2. Verifying the configuration-permission edge

Review must determine whether the group's role can:

- Only view job status.
- Change schedule without changing content.
- Change artifacts or artifact sources.
- Alter commands or execution-affecting parameters.
- Alter target set or execution account.
- Edit or bypass approval conditions.

Each capability yields a different conclusion. Do not treat a “job administrator” label as sufficient proof for all of them.

### 9.3. Verifying the release gate

Suppose the job requires an independent person to approve the exact artifact and version. Verify:

1. Can the job editor self-approve?
2. Can approvers or approval rules be changed?
3. Does the decision bind to the content actually deployed?
4. Can the artifact be altered after approval?
5. Do other APIs or jobs bypass that gate?
6. Do retries or rollbacks use the exact approved scope?

If an independent gate genuinely blocks the initial principal from reaching release under verified conditions, that is a blocking condition on that path.

If these questions remain unchecked, status is indeterminate. Do not treat an “approval required” icon on the UI as proof of completion.

### 9.4. Verifying account and agent

The agent may run with broad rights or only be callable for a constrained task set. Actual permissions and ability to alter trust-domain config must be established.

Do not assume every agent on a sensitive host holds the same rights. Nor overlook rights to edit code or tools the agent uses.

Evidence must trace from job to exact agent and account rather than merely matching two similarly named components.

### 9.5. Scoped conclusions

Different outcomes are possible:

~~~text
Case A:
Group can only view jobs.
Content-modification edge does not exist in verified data.
This candidate path does not complete under those conditions.

Case B:
Group can edit artifacts yet cannot release past the independent gate.
Path is blocked under verified conditions.
Other release paths still require evaluation.

Case C:
Group can edit content and release condition is not independent as designed.
Execution account holds permissions impacting the control plane.
An out-of-scope control path is configuration-verified.

Case D:
Cannot read release policy or agent account.
Insufficient data to conclude whether path is blocked or complete.
~~~

These conclusions do not assert someone used the path to attack. Establishing actual activity requires additional logs and event evidence.

## 10. Checking PAM as part of the graph

PAM controls privileges yet itself contains privileged relationships.

### 10.1. Usage rights differ from configuration rights

Distinguish permissions to:

- Request a session.
- Approve requests.
- Edit entitlements.
- Change target lists or account mappings.
- Read credentials.
- Edit vault policies.
- Install plugins or administer connectors.
- Edit evidence storage locations and access rights.

Someone holding only a server operations role who can edit mappings to directory admin credentials can create an unintended path.

### 10.2. Gateways and connectors

Gateways can reach targets and use credentials on users' behalf. Gateway control permissions must sit inside the same evaluation scope.

Separating secret folders is insufficient if an administrative role can still alter all policies or invoke all signing capabilities.

A connector shared across tiers requires examination of management sources, runtime permissions, networking, plugins, and reachable secret scope.

### 10.3. Approvals and JIT

MFA or approvals can serve as blocking conditions, yet only when applied to the right principal, task, and scope.

Ask who can edit workflows, swap approvers, or create out-of-band grants. Someone able to alter conditions themselves and then use the access cannot be considered blocked by those very conditions.

JIT bounds duration yet does not remove all escalation paths. If a principal can always re-grant themselves access, evaluate that ability as an independent edge.

### 10.4. Existing credentials and sessions

An edge removed in new-grant configuration may leave valid traces in tokens, tickets, certificates, or open sessions.

Assessment must distinguish:

~~~text
Ability to receive new permissions.
Ability to continue using granted permissions.
Ability to use credentials outside PAM.
Activity or changes already made on targets.
~~~

Do not conclude a path was completely severed merely because a grant was deleted from a list.

## 11. Selecting controls to cut impact paths

### 11.1. Addressing permissions or dependencies creating paths

Options may include:

- Splitting administrative roles by target scope.
- Removing rights to edit out-of-duty privileged objects.
- Using separate identities and credentials.
- Separating runners, agents, gateways, or management zones.
- Restricting where credentials may be used.
- Binding independent approvals to exact artifacts and scopes.
- Protecting image sources and update tools.
- Narrowing effective permissions on targets.
- Reducing privilege-holding duration via appropriate mechanisms.

Choose based on verified edges and operational impact. Do not initiate a larger change than necessary if an incorrect delegation can be fixed precisely.

### 11.2. Do not cut only one visible path

If the group retains another path via backups or support tools, fixing the deployment job does not solve everything.

After changes, rebuild relevant graph portions and check alternative paths. Conclusions must bind to evaluated data and scope rather than extrapolating to the entire system.

### 11.3. Avoid changing permissions in ways causing operational outages

A service identity may serve many consumers. Replacing or locking credentials requires a plan to identify consumers, verify operations, and recover within scope.

Do not use a stronger identity to “quickly fix” arising errors. Understand which permission is genuinely missing and grant the exact task.

### 11.4. Prioritize high-fan-out edges

A central management permission may sit on many paths to many targets. Addressing that edge can eliminate more cross-tier relationships than fixing individual servers separately.

However, evaluate operational impact and recovery capability of central components. Graph benefits do not eliminate operational change risk.

## 12. Re-verifying after remediation

### 12.1. Reconciling desired and actual state

Confirm:

1. Permissions or relationships changed at the right authoritative source.
2. Configuration-receiving points updated.
3. Caches and replicas handled per semantics.
4. Issued privileges and existing sessions evaluated separately.
5. Legitimate work continues operating within needed scope.
6. Related alternative paths checked.
7. Exceptions and remaining work have owners.

An API returning success for a policy edit does not prove every agent or gateway has applied it.

### 12.2. Reuse the same assessment question

If the original question was whether the server operator group can impact the control plane through the deployment tool, re-verification must answer that exact question with fresh data.

Do not substitute a weaker check like “users do not see the button in the UI”. Backend APIs or configuration permissions may still remain.

### 12.3. Distinguish cutting new edges from handling past activity

Fixing permissions to block new actions does not automatically reverse deployed artifacts, created accounts, or retrieved secrets.

If evidence or suspicion exists that a path was used, assess past activity under incident-response procedures and keep that work distinct from policy changes.

## 13. Documenting a finding

Illustrative content template:

~~~yaml
# Report data template; not executable configuration.
finding:
  id: TIER-PATH-EXAMPLE-027
  objective: prevent_member_server_role_from_controlling_identity_plane
  start_subject: approved_server_operator_group
  target: reviewed_identity_control_plane
  status: CONFIG_VERIFIED
  assessed_scope: named_environment_and_snapshot

path:
  - relation: assigned_role
    evidence: evidence-reference-01
  - relation: can_modify_relevant_deployment_content
    evidence: evidence-reference-02
  - relation: release_condition_not_independent_in_assessed_scope
    evidence: evidence-reference-03
  - relation: execution_identity_can_change_protected_configuration
    evidence: evidence-reference-04

limits:
  runtime_effect_not_tested_on_production: true
  alternative_paths_require_separate_review: true

remediation:
  owner: assigned_control_owner
  intended_change: split_release_authority_and_target_scope
  validation: recheck_relations_and_safe_representative_behavior
~~~

A readable report needs additional explanation:

- Basis establishing this is unintended.
- Conditions required for the path to take effect.
- Impact if a principal traverses the path.
- Source and freshness of evidence.
- What remained untested.
- Proposed changes and impacts requiring management.
- Re-verification outcomes and open items.

Avoid placing secrets, dangerous commands, or data directly usable to access systems into widely distributed reports.

## 14. Managing exceptions and assessment limits

### 14.1. Accountable exceptions

A cross-tier relationship may be retained temporarily for operational need. If so, record:

- Principal and resource scope.
- Purpose.
- Specific permission or relationship.
- Residual risk.
- Enforceable compensating conditions.
- Authorized approver.
- Owner and remediation deadline.
- Re-verification conditions.

An “accepted risk” line does not remove the path from the graph. It needs tracked status and should not be counted automatically as a satisfied boundary.

### 14.2. Limits must accompany conclusions

Example:

~~~text
Evaluated:
  permissions on deployment tool and managed targets in snapshot.

Not evaluated:
  out-of-scope backup stores, other identity sources, and unreadable agents.

Conclusion:
  identified path is blocked under verified conditions;
  insufficient basis to conclude zero cross-tier paths remain.
~~~

This phrasing helps recipients understand which decisions the results can support.

### 14.3. Unknown status needs an owner

`UNKNOWN` should not be ignored indefinitely. It may require extra read permissions, owners providing configurations, or another verification method within authorized scope.

However, do not perform changes or intrusive tests unilaterally merely to flip an unknown state to known. Select methods commensurate with the question and assessment authority.

## 15. Maintaining checks as systems evolve

Graphs reflect a dataset at one point in time. The following events can create new paths:

- Adding roles, groups, or members.
- Changing ACLs, trusts, or delegations.
- Adding targets, agents, or connectors.
- Expanding deployment tool scope.
- Changing pipelines, images, or artifact sources.
- Changing administrative devices and support tools.
- Adding identity sources, CAs, or federation.
- Changing backup and recovery plans.
- Creating emergency exceptions.
- Changing credential issuance and storage methods.

Checks upon change must be combined with lifecycle reviews. One initial assessment does not automatically protect boundaries across all future configurations.

Relationships can be compared across snapshots to detect new edges or expanded scopes. Note that changes in collection coverage can also produce differences; do not treat every newly appearing edge in a report as a newly granted permission.

If the graph contains control cycles between supposedly separated groups, assess whether they genuinely form independent boundaries. Per-edge conditions must still be preserved when analyzing cycles.

## 16. Verifying the assessment process

| Scenario | Required outcome |
|---|---|
| Nested group creates unintended permission | Relationship represented with evidence source |
| Principal holds view-only, no edit rights | Does not create false control edge |
| Can edit schedule but not task content | Impact types distinguished accurately |
| Effective independent release gate | Blocking condition recorded with inspected scope |
| Principal can swap approver or release rule | Approval not treated as independent blocker |
| Collector lacks read permission | Data not interpreted as zero permissions |
| Rights in two different environments | Not spliced into same-scope path without basis |
| Two conditions do not coexist in time | Path not concluded simultaneously valid |
| Grant revoked yet token or session remains | Remaining effective parts tracked separately |
| Target outside PAM menu still has admin API | Not overlooked because UI hides it |
| One edge fixed yet path via backup remains | Not concluded all paths cut |
| Search depth or time limit reached | Assessment reported incomplete |
| Safe test ran only in lab | Do not infer all production matches lab |
| New permissions added post-snapshot | Change-evaluation or scoped-alert mechanism exists |
| Evidence no longer retrievable | Do not retain confirmation level beyond available data |

Trackable metrics include counts of unintended paths by verification state, central permissions creating many paths, unowned `UNKNOWN` items, overdue exceptions, and finding remediation time.

Do not measure solely the count of paths found by a tool. Changes in collection methods, node counts, or modeling rules can raise path counts without corresponding to a real increase in risk.

## 17. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Inspecting only admin group membership | Misses indirect control rights | Evaluate ACLs, tools, credentials, and recovery |
| Labeling every edge “admin” | Loses permission semantics | Record operation, scope, and conditions |
| Network reachability treated as permission | Creates baseless paths | Verify authentication and authorization too |
| Diagram treated as proven exploit | Exceeds evidence | Distinguish candidates, configuration, and verified behavior |
| No path found treated as absolute safety | Masks data gaps and search limits | Bind conclusions to scope |
| MFA treated as blocking all paths | Overlooks sessions, workloads, and policy-edit rights | Identify exact points where MFA applies |
| Approvals unchecked for independence | Principal may self-edit or self-approve | Assess authority and version binding |
| Fixing rights only in UI | APIs or other config sources may remain | Check authoritative enforcement points |
| Revoking grant ends old validity | Tokens, credentials, or sessions persist | Track per-layer lifecycle |
| Exceptions dropped from graph | Loses risk tracking | Retain relationship and time-bound acceptance state |
| Direct testing on sensitive components prematurely | Creates disproportionate impact | Use appropriate configurations and representative checks |
| Closing findings with critical `UNKNOWN` items | Overstates conclusion | Assign owner and record unresolved items |

## 18. Applied exercise

A team separates server admin accounts from domain admin accounts. Group-review tools find no server admins inside privileged directory groups. However:

- The server admin group manages a tool updating agents across multiple server types.
- Several agents run on identity components.
- The tool includes an approval step, yet who can edit workflows is unclear.
- A shared vault connector serves both scopes.
- Backup stores were absent from collected data.
- After removing a role, several old sessions remained active.

Develop an assessment plan:

1. Which starting points, targets, and boundaries must be defined?
2. Which nodes and edge types must enter the graph?
3. Which attributes do tool-management permissions actually allow editing?
4. What evidence is required to deem the approval gate independent?
5. How can the connector and backup stores affect conclusions?
6. Which edges are confirmed and which remain `UNKNOWN`?
7. Which changes should be prioritized to reduce cross-tier relationships?
8. How should new grants, old sessions, and alternative paths be re-verified?
9. How should the report be phrased when backup data is missing?

An outcome meeting its goal must explain the permission chain, conditions, evidence, and limits. Checking escalation paths holds value when it reveals real control boundaries and helps verify that permission changes genuinely reduced unintended impact capabilities.
