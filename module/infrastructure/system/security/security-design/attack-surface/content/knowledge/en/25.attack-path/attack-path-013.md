# Path validation: verifying attack paths with controlled evidence

Path validation is the process of verifying whether an attack path is actually feasible within a defined scope, environment, and timeframe. An attack path is typically built from many nodes and edges: principals, resources, permissions, secrets, services, network routes, policies, and transition actions. Each edge may hold individually while the entire chain remains infeasible due to a missing condition, an intervening blocking control, or stale evidence. Conversely, a seemingly unrelated path may become feasible when an indirect permission or trust relationship is overlooked.

Path validation turns a risk hypothesis into a reproducible conclusion. Verification must answer: what is the starting point, what is the target, what conditions govern each step, how are effective permissions computed, which controls are active, where was evidence collected, and can the path be proven without causing unintended impact?

Within the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, path validation bridges attack path discovery and remediation decisions. The goal is to confirm or refute each edge, explicitly flag unknowns, distinguish blocked paths from untested paths, measure blast radius, and supply sufficient evidence for owners to prioritize remediation. Results must record scope, timeframe, test identities, policy versions, and limitations of conclusions.

## 1. What is path validation?

Path validation is the systematic verification of nodes, edges, preconditions, and trust boundaries along an attack path. Validation can use configurations, policies, effective permissions, logs, simulators, test identities, canary resources, or behavioral testing in an approved environment.

Validation does not merely ask "does a vulnerability exist?" It must verify all conditions for an attacker to progress from source to target:

- Is the starting point reachable within the threat model?
- Can the initial principal execute the first edge?
- Does the edge produce a new identity, permission, or data?
- Does the next component trust or accept the output of the preceding edge?
- Do tenant, audience, network, approval, time, and state conditions align?
- Does any control block the path before the target?
- Do conclusions hold for the current configuration and evaluated environment?

A path can be rated confirmed, blocked, partially validated, potential, or inconclusive. Do not collapse these states into a single "vulnerable" label.

### 1.1. Validation vs. discovery and remediation

| Activity | Primary question | Output |
|---|---|---|
| Discovery | Which nodes, permissions, relationships, and paths exist? | Candidate attack paths |
| Path validation | Which paths are feasible, blocked, or lack sufficient evidence? | Evidence-backed path status |
| Risk assessment | Which paths require priority remediation? | Risk ranking and residual risk |
| Remediation | What must change to sever or constrain the path? | Control/configuration changes |
| Revalidation | Did the change actually sever the path? | Verified closure or remaining paths |

A discovered path is not automatically exploitable. Likewise, a path marked blocked does not mean the entire attack surface is safe; alternative paths to the same target may still exist.

## 2. Node, edge, and precondition validation model

Path validation must start from an unambiguous graph. Nodes represent principals or resources; edges describe relationships or transition actions; preconditions specify conditions that must hold for an edge to operate.

~~~mermaid
flowchart LR
    Source["Starting point"] --> E1["Edge 1: permission"]
    E1 --> N1["Intermediate identity"]
    N1 --> E2["Edge 2: trust / access"]
    E2 --> N2["Intermediate resource"]
    N2 --> E3["Edge 3: privileged action"]
    E3 --> Target["Target"]
    Evidence["Evidence set"] -. validates .-> E1
    Evidence -. validates .-> E2
    Evidence -. validates .-> E3
    Control["Control / guardrail"] -. may block .-> E2
~~~

To validate a path, check each edge and the linkage between them. If edge 1 produces a token whose audience mismatches edge 2, the chain cannot continue even though both services exist. If edge 2 requires approval that the initial caller cannot obtain, the path is blocked at that condition.

### 2.1. Node profile

A node should record:

- Unique ID and node type: user, group, role, workload, host, secret, service, database, or resource.
- Owner and administrative domain.
- Tenant, account, project, namespace, environment, or region.
- Status and observation timestamp.
- Privilege level or sensitivity.
- Relevant identity/context.
- Data source and reliability.

### 2.2. Edge profile

An edge should record:

- Source principal or node and destination node.
- Action: read, write, assume, impersonate, execute, delegate, modify, or access.
- Resource/action scope.
- Authentication and authorization conditions.
- Network, time, approval, and context conditions.
- Mechanism producing the transition.
- Controls restricting or blocking it.
- Evidence and collection timestamp.
- Validation result and confidence.

Never use vague descriptions like "has admin access" without specifying the exact principal, action, resource, and conditions.

## 3. Defining hypotheses to test

Before running tests, translate the path into a verifiable hypothesis. A good hypothesis states starting point, conditions, actions, and expected outcomes.

Example:

~~~text
For principal Developer-A in the staging environment,
if the principal can modify workflows of repository R,
the workflow executes under deployment identity D,
and D has permission to update policies of project P,
then modifying the workflow can cause the pipeline to execute actions
with higher privileges than Developer-A's direct permissions.
~~~

Break this hypothesis into independent questions:

1. In which branches/environments does Developer-A have permission to edit workflows?
2. Can that modification be merged or triggered?
3. Does the workflow receive deployment identity D?
4. Does the trust policy constrain repository, branch, environment, and audience?
5. Which policies in project P can D update?
6. Does an independent approval or guardrail sever the path?

Never start with high-impact actions. Gather configurations, effective permissions, and read-only evidence first; execute behavioral checks only in an approved test environment.

## 4. Scope, authorization, and safety rules

Path validation can touch identities, data, management systems, and production control planes. Every exercise requires explicit boundaries.

Before testing, document:

- Authorized systems, tenants, accounts, projects, namespaces, and environments.
- Starting identity and target identity/resource.
- Authorized APIs, endpoints, hosts, services, or control planes.
- Permitted techniques: read-only review, simulator, test requests, canary, or controlled execution.
- Prohibited actions: altering production privileges, extracting real secrets, stopping services, deleting data, or disabling audits.
- Testing schedule, points of contact, and emergency stop procedures.
- Rate, load, and data limits.

Never infer authorization to test from technical access. Having an account able to call an API does not mean a tester is permitted to execute privilege escalation in production.

### 4.1. Safety principles

- Prefer reading configurations and effective permissions before testing behavior.
- Use test accounts, test roles, test tenants, and synthetic data.
- Use canary resources instead of real secrets or real data.
- Never attempt to compromise nodes, extract credentials, modify production IAM, or disable logging without explicit approval.
- Never execute actions that cannot be rolled back or could cause disruption.
- Stop if real data, out-of-scope impacts, or unexpected behaviors are encountered.
- Record precisely which tests were executed and which were not.

## 5. Evidence quality

Conclusions are only as reliable as the underlying evidence being relevant, fresh, sourced, and traceable.

### 5.1. Evidence types

| Evidence | Examples | Value |
|---|---|---|
| Configuration | IAM policies, RBAC bindings, workflows, service configs | Shows configured state |
| Effective permission | Policy simulator, access reviews, permission evaluations | Shows combined permissions in context |
| Runtime observation | Request outcomes, audit events, process identities | Shows actual behavior |
| Network evidence | Routes, firewalls, NetworkPolicy, proxy configs | Verifies reachability and boundaries |
| Identity evidence | Group memberships, token claims, role assumptions | Verifies principals and trust |
| Change history | Deployments, policy versions, commits, approvals | Verifies timing and change origin |
| Negative tests | Denied requests, policy denies, blocked connections | Proves controls block under test conditions |
| Owner confirmation | Purpose and workflow confirmations | Adds context; does not replace technical evidence |

### 5.2. Assessing reliability

Evaluate:

- **Source:** did evidence come from an authoritative system or a copy?
- **Freshness:** when was it collected, and was it after the latest change?
- **Scope match:** does it match the exact account, tenant, environment, and principal?
- **Completeness:** does it include all policies, inherited roles, resource policies, and conditions?
- **Integrity:** could evidence have been altered or lack provenance?
- **Reproducibility:** can someone else repeat the same verification?
- **Correlation:** do pieces of evidence share the same timeframe, identity, and request context?

Screenshots without context, policy exports missing inherited permissions, or logs lacking request IDs can be helpful yet are insufficient to prove an entire path.

### 5.3. Evidence is not credentials

Never put tokens, passwords, private keys, cookies, secret values, or customer data into reports. Use secret references, principal IDs, hashed token identifiers, request IDs, and policy versions. If raw evidence contains secrets, store it in a separately access-controlled vault and link only by reference.

## 6. Validation statuses and confidence

Each edge and the overall path require distinct statuses. One confirmed edge does not make the entire path confirmed if the next edge remains unverified.

| Status | Meaning | How to use |
|---|---|---|
| Confirmed | All key conditions of the edge/path verified in scope | Usable as evidence for risk decisions |
| Blocked | A verified control blocks the edge/path under test conditions | Record control, location, and conditions |
| Partially validated | Some edges verified, others lack sufficient evidence | Do not conclude on the entire path |
| Potential | Indicators exist, yet major hypotheses remain | Gather additional evidence |
| Inconclusive | Evidence conflicts, is missing, or tests cannot conclude | Document reasons and next steps |
| Not tested | Validation not performed | Never interpret as blocked |
| Out of scope | Outside authorized boundaries | Document reason and owner |

### 6.1. Confidence

Three levels can be used:

- **High:** authoritative, recent, in-scope, reproducible evidence; key preconditions verified.
- **Medium:** most evidence aligns, with one condition or dependency not directly tested.
- **Low:** relies heavily on assumptions, stale data, or non-authoritative sources.

Confidence describes certainty of the conclusion, not severity. A high-impact path with low confidence may still warrant urgent verification.

### 6.2. Path status is not just the final edge's status

A path consists of sequential edges. If the first edge is confirmed, the middle edge is potential, and the final edge is not tested, the overall path cannot be marked confirmed. Record each edge's status and the overall path status according to the chain's required conditions.

## 7. Verifying identities and effective permissions

Attack paths often depend on identity context. Verify actual principals and aggregated permissions, not merely roles displayed in a UI.

Check:

- Subject, actor, client, and workload identities.
- Group memberships, nested groups, and dynamic groups.
- Direct and indirect role assignments.
- Resource-based policies and identity-based policies.
- Trust policies, delegation, impersonation, and federation.
- Permission boundaries, session policies, deny rules, and conditions.
- Tenant, project, account, namespace, and resource scopes.
- Token issuer, audience, scope, expiration, and authentication context.
- Permissions active only within specific time windows or approvals.

### 7.1. Verifying indirect permissions

If principal A can alter configurations consumed by workload B, verify both A's write permissions and B's execution permissions. Do not conclude A can deploy simply because A can edit a pipeline file; check triggers, branch protections, runners, approvals, secret availability, and deployment identities.

### 7.2. Verifying denies and precedence

An allow policy may be overridden by an explicit deny, permission boundary, organization policy, or condition. Conversely, a resource-based policy or delegated trust may grant an allowance invisible in the identity policy. Evaluate effective permissions using exact platform semantics.

## 8. Checking network reachability and trust boundaries

Reachability is an important precondition, yet does not equate to ability to access data or execute actions.

Distinguish:

- Route exists to host/service.
- Connection can open to port.
- TLS and peer identity are verified.
- Request is authenticated.
- Principal is authorized.
- Resource and action fall within scope.

Verify routes across ingress, gateways, service meshes, firewalls, security groups, NetworkPolicies, private endpoints, bastions, and direct backend paths. Check for proxy bypasses or separate management ports too.

Do not conclude an edge is blocked merely because one firewall rule looks like a deny. Inspect rule ordering, sources/destinations, stateful behavior, routing, IPv4/IPv6, alternate interfaces, and other network policies.

## 9. Validation at the application and API layer

For API paths, verify authorization layers in order:

1. Endpoint/function authorization.
2. Object/record authorization.
3. Field/property authorization.
4. Tenant/organization boundaries.
5. Business workflows and state transitions.
6. Permissions in nested resources, exports, search, and background jobs.

### 9.1. Positive and negative testing

Testing requires both an authorized principal and an unauthorized principal. Testing only a valid user fails to prove the server blocks other callers. Testing only a 403 fails to prove a valid user can still conduct business operations.

Example:

| Principal | Resource | Action | Expected result |
|---|---|---|---|
| Owner | Own object | Read | Allow |
| Other user | Object not owned | Read | Deny |
| Support with ticket | Permitted field | Read | Allow per policy |
| Support without ticket | Restricted field | Read | Deny |
| Standard user | Role field | Update | Deny |
| Approved admin | In-scope policy | Update | Allow and audit |

### 9.2. Checking secondary API paths

Do not test only the primary endpoint. Check GraphQL resolvers, batch APIs, exports, reports, webhooks, events, mobile endpoints, internal APIs, caches, and search indexes. A path blocked in REST may still be open via another consumer.

### 9.3. Validation without exposing data

Use synthetic objects and canary fields. You do not need to read real data to prove an API leaks out-of-scope fields. For negative tests, verify responses, audit metadata, and side effects; avoid storing responses containing secrets in evidence.

## 10. Validation in cloud IAM

Cloud permissions often depend on multiple policies and conditions. Use platform policy simulators or access analyzers when available, ensuring correct principals, resources, actions, contexts, and timing.

Questions:

- Can the principal assume the role?
- Does the trust policy restrict source principal, subject, audience, and external ID?
- Does the role have permission to create or edit other policies?
- Do resource-based policies open access outside the account?
- Are permission boundaries/organization guardrails applied?
- Which identities can read secrets or decrypt KMS keys?
- Are there cross-account or cross-project paths?
- Do permissions exist only within a session or approval window?

### 10.1. Policy simulators

Simulators evaluate policies against chosen inputs. Explicitly record:

- Principal and session context.
- Action and resource ARN/identifier.
- Condition keys and input values.
- Policy set evaluated by the simulator.
- Any policies or resources omitted from the model.
- Timestamp and configuration version.

Simulators do not automatically prove all runtime paths, token exchanges, or network conditions. Allow/deny outcomes apply strictly to the modeled inputs and policies.

## 11. Validation in Kubernetes and containers

Verifying Kubernetes paths requires combining RBAC, admission policies, pod specifications, service accounts, node identities, networking, and runtime.

Check:

- Which verbs and resources does the user/service account hold?
- Can Pods be created specifying another service account?
- Can Secrets or TokenRequests be read?
- Do admission policies block privileged mode, hostPath, and capabilities?
- Do workloads have host namespaces or node access?
- Do service account tokens have appropriate audiences and expiries?
- What scopes do node roles and cloud workload identities hold?
- Can kubelet, metadata endpoints, or the control plane be reached from Pods?

### 11.1. Inspect configurations first

Read RBAC bindings, Roles/ClusterRoles, Pod security contexts, volume mounts, service accounts, admission configurations, and NetworkPolicies. If behavioral testing is needed, use a dedicated namespace and node pool with test identities holding zero production rights.

### 11.2. Distinguishing control plane and data plane

Permission to create workloads does not equate to permission to modify the cluster control plane. Permission to exec into a Pod does not equate to node access. Each step requires specific preconditions such as runtime isolation, host mounts, service account permissions, or node credentials. Avoid extrapolating from a single setting.

## 12. Validation in CI/CD and supply chain

A pipeline can bridge source modification rights and deployment rights. Validation must trace source changes to execution identities and target resources.

Check:

- Repository permissions, branch protections, and required reviews.
- Workflow triggers and token permissions per job.
- Runner trust, ephemeral lifecycles, and isolation.
- Secret access from forks or untrusted branches.
- Workload identity bindings and audiences.
- Artifact provenance, signatures, and source revisions.
- Environment approvals and deployment permissions.
- Ability of pipelines to modify IAM, RBAC, or audit controls.

Never test by injecting malicious code into production pipelines. Use test branches and runners, canary artifacts, and simulated deployment targets. If only configurations prove a path, clearly note that runtime execution was not tested.

## 13. Validating credential paths and secret access

Credential paths require verifying both permission to read the secret and the privileges represented by that credential.

Check:

- Which principals can list/read/decrypt secrets?
- Which services, environments, and tenants consume the secret?
- What scope, audience, expiry, or client binding does the credential carry?
- Are rotation and revocation enforced?
- Do secrets appear in logs, artifacts, backups, or environments?
- From which networks or hosts can consumers exercise the credential?

Use canary secrets with harmless rights to verify access paths. Never retrieve production secrets just to prove a principal can read secrets. If policies allow reading yet real credentials were not fetched, record separately "secret access permission confirmed" and "credential use not tested."

## 14. Verifying controls that sever paths

A control counts as severing an edge only when evidence proves it operates effectively in the exact context.

Examples:

- MFA severs a path only if the principal must complete that challenge and an attacker holds no pre-authenticated session/token.
- NetworkPolicy severs a path only if traffic has no alternate route or namespace exception.
- Approval severs a path only if the requester cannot self-approve or bypass.
- Permission boundaries sever a path only if applied to the principal/resource and the principal cannot edit the boundary.
- Token audience restrictions sever a path only if the resource server actually validates the audience.
- Logging supports only detection; it does not automatically block paths.

### 14.1. Preventive, detective, and compensating controls

| Control type | Role | Can conclude path is blocked? |
|---|---|---|
| Preventive | Stops action or transition step | Yes, if enforcement conditions are verified |
| Detective | Detects action or event sequence | No; reduces detection time only |
| Responsive | Revokes, isolates, or rolls back post-event | Does not stop initial step; limits impact |
| Compensating | Reduces risk while root cause remains unfixed | Only if scope and effectiveness suffice to block the specific edge |

Never mark a path blocked merely because a SIEM alert, EDR, or incident response procedure exists. Those measures detect or remediate after the escalation step has already occurred.

## 15. Negative testing and denial checks

Negative tests verify that insufficiently privileged callers cannot perform a transition. Inspect both responses and side effects.

Examples:

- Request returns 403 yet still enqueues a background job.
- API returns an error yet partially writes transaction data.
- Gateway denies yet the backend endpoint is directly callable.
- UI hides an action while the API still permits it.
- Policy denies in one region while another resource has separate rules.
- Role is revoked yet old sessions/tokens are still accepted.

A negative test passes only when the action is denied at the enforcement point with zero unintended side effects. Record status codes, audit events, test database state, queue events, and downstream calls as needed.

## 16. Checking time, state, and race conditions

An edge may be usable only during a time window or specific business state.

Factors:

- Role assignments with expirations or activation windows.
- Just-in-time elevation and approval windows.
- Token expiries, refresh rotations, and revocation propagation.
- Disabled accounts with uninvalidated active sessions.
- Membership changes with uninvalidated caches.
- Workflows transitioning state between request and execution.
- Races between revocation and resource access.
- Background jobs executing after caller permissions were revoked.

Never induce real-impact race conditions in production. Use test harnesses, mock clocks, test identities, and resettable environments. Record the policy snapshot timestamp and action execution timestamp.

## 17. Reproducibility and chain of custody

Validation outputs must allow others to understand and reproduce findings without receiving credentials or sensitive data.

Record:

- Path ID and version.
- Starting principal and test identity.
- Simulated target resource or protected identifier.
- Environment, tenant, account, region, and namespace.
- Policy/configuration version or commit.
- Start/end timestamps and timezone.
- Test cases, non-sensitive inputs, and expected results.
- Redacted outputs, request IDs, and audit correlations.
- Tools/versions used for evaluation.
- Executor and independent reviewer.
- Limitations, assumptions, and untested portions.

Evidence can be hashed or stored in an access-controlled repository. Never paste tokens, passwords, private keys, or sensitive payloads into tickets, chats, or general reports.

## 18. False positives, false negatives, and limitations

### 18.1. False positives

A path appears to exist yet is actually blocked by:

- Explicit denies or policy boundaries omitted from the graph.
- Branch protections or mandatory approvals.
- Mismatched audience/subject conditions.
- Missing network routes.
- Secrets not mounted into the workload.
- Resources belonging to different tenants/accounts than assumed.
- Permissions active only in test environments.

### 18.2. False negatives

A path is missed because:

- Inspecting only direct roles, overlooking inherited/transitive permissions.
- Failing to check service accounts, delegated trusts, or background workers.
- Overlooking alternate APIs, exports, GraphQL, or direct backend routes.
- Stale inventory data or missing resources.
- Omitting resource-based policies or cross-account trusts.
- Overlooking pipeline and secret chaining.
- Testing only valid principals, not low-privilege principals.

### 18.3. Stating limitations on conclusions

If production could not be tested, write "runtime production path not exercised" rather than "not exploitable." If a simulator does not model networking, write "network reachability not covered." If an owner asserts an approval process without evidence, write "approval process reported, not independently verified."

## 19. Post-validation risk assessment

Validation provides confidence and feasibility conditions; risk assessment must incorporate impact and blast radius.

Evaluation dimensions:

- Likelihood of attaining the starting point.
- Number and difficulty of preconditions.
- Number of confirmed edges.
- Target criticality.
- Attainable privilege level.
- Tenant/account/service scope.
- Ability to create extra identities or alter roots of trust.
- Detectability before the target is impacted.
- Revocation/rollback speed.
- Evidence confidence and freshness.

### 19.1. Prioritizing remediation

High priority applies when:

- Path is confirmed and reaches administrative privileges or restricted data.
- An edge allows creating further privileges or altering security controls.
- A shared identity spans multiple services/tenants.
- Current controls detect only after the attacker reaches the target.
- Credentials/tokens are long-lived and hard to revoke.

Potential paths to critical targets can be prioritized for rapid verification. Never downgrade priority solely for lacking exploit proof if configuration evidence indicates a high-likelihood path.

## 20. Revalidation after remediation

After fixes, retest the exact edge and alternative paths.

Workflow:

1. Record remediation change, owner, commit/change ID, and timestamp.
2. Verify the new configuration is deployed to the right environment.
3. Recompute effective permissions and trust relationships.
4. Repeat positive tests to ensure legitimate functionality still works.
5. Repeat negative tests to prove under-privileged callers are blocked.
6. Check alternate paths and direct access.
7. Check caches, tokens, sessions, and policy propagation.
8. Verify audits and alerts continue working.
9. Update edge statuses and path status.
10. Record residual risk, assumptions, and next review date.

Never close a path merely because a policy file was edited. Verify runtime picked up the policy, resource servers enforce it, and old privileges no longer work via caches/sessions/tokens.

## 21. Practical example: verifying a path from developer to deployment identity

A team discovers a candidate path: a developer has permission to modify workflows; the pipeline runs with a deployment identity; that identity can assume a deployment role; the role has permission to modify production resources.

### 21.1. Splitting the path into edges

| Edge | Hypothesis | Required evidence |
|---|---|---|
| E1 | Developer edits workflow | Repository permissions, branch rules, reviews |
| E2 | Workflow executes the change | Triggers, runner config, protected environments |
| E3 | Pipeline receives deployment identity | Workload identity binding, token audience |
| E4 | Identity assumes role | Trust policy, effective permissions |
| E5 | Role modifies production | Action/resource policies, simulator, or test |

### 21.2. Validation approach

1. Read repository permissions and branch protection using read-only access.
2. Verify workflow triggers and whether fork pull requests receive secrets.
3. Inspect runner configuration and deployment identity binding.
4. Check whether the trust policy constrains repository, branch, environment, and audience.
5. Use a policy simulator to verify the role's actions/resources.
6. Check production approvals and whether approvers are independent.
7. If runtime verification is needed, use a test repository, test identity, and test project.

### 21.3. Sample conclusion

Suppose E1 and E3–E5 are verified via authoritative configurations; E2 was not executed because production workflows are out of test scope. Do not report the entire path as confirmed. Mark E1, E3, E4, and E5 confirmed; E2 partially validated or inconclusive; and the overall path potential/partially validated depending on the missing condition. Recommend testing E2 in staging or verifying approvals/triggers via audit evidence.

If remediation adds independent approvals and environment-scoped identity constraints, revalidate both E2 and E3 to prove the transition was severed.

## 22. Path validation record

A validation report should include:

| Field | Content |
|---|---|
| Validation ID | Identifier for the validation exercise |
| Path ID/version | Attack path and graph version |
| Scope | Systems, tenants, accounts, environments, and timeframe |
| Starting point | Principal/test identity and initial permissions |
| Target | Privileged resource/action |
| Edge results | Status of each edge and preconditions |
| Evidence references | Configs, logs, simulator outputs, test results, and change IDs |
| Controls | Preventive, detective, responsive, and compensating |
| Confidence | High/medium/low per criteria |
| Path status | Confirmed, blocked, partially validated, potential, inconclusive |
| Risk | Likelihood, impact, blast radius, and residual risk |
| Limitations | Untested or out-of-scope items |
| Remediation | Owner, change ID, and due date |
| Revalidation | Tests to repeat and closure criteria |
| Reviewer | Executor and independent verifier |

## 23. Controlled path validation workflow

1. **Select candidate path:** pick a path with a clear target and starting point.
2. **Confirm scope:** check systems, identities, tenants, environments, and testing authorization.
3. **Normalize graph:** nodes, edges, preconditions, trust boundaries, and controls.
4. **Formulate test hypothesis:** explicitly state actions, conditions, and expected outcomes.
5. **Gather baseline:** config versions, effective permissions, identities, and audit sources.
6. **Verify read-only:** inspect policies, configs, routes, memberships, and simulators.
7. **Pick safe tests:** test identities, canary resources, negative tests, or staging.
8. **Run edge tests:** step by step, log outputs, and stop if leaving scope.
9. **Evaluate controls:** verify whether controls actually block edges or merely detect.
10. **Assign statuses:** confirmed, blocked, partial, potential, or inconclusive.
11. **Assess risk:** impact, blast radius, confidence, and residual risk.
12. **Report:** evidence references, assumptions, limitations, owners, and remediations.
13. **Revalidate:** retest after changes and check alternate paths.

## 24. Testing checklist

| Case | Expected result |
|---|---|
| Starting identity defined | Principal, role, tenant, and environment backed by evidence |
| Target defined | Specific privileged resource and action |
| Every edge has preconditions | No ambiguous transitions |
| Effective permissions calculated | Includes inherited/resource policies and conditions |
| Network reachability checked | Distinguishes routing, authentication, and authorization |
| Policy simulator used | Inputs, policy coverage, and limitations recorded |
| Positive tests | Authorized principals still execute intended actions |
| Negative tests | Under-privileged principals blocked with no side effects |
| Approval controls | Requesters cannot self-approve or bypass |
| Token/session state | Expiry, audience, revocation, and caches considered |
| Secret paths | Uses canaries, never extracts real secrets |
| CI/CD paths | Uses test branches/runners/environments |
| Kubernetes paths | Uses test namespaces/nodes without impacting production clusters |
| Evidence integrity | Includes source, timestamp, scope, and reference |
| Control classification | Distinguishes preventive from detective/responsive |
| Path status | Never marked confirmed while unverified edges remain |
| Remediation | Includes owner, change ID, and validation plan |
| Revalidation | Positive/negative tests and alternate paths verified |

Record test identities, path IDs, edge IDs, policy versions, request IDs, timestamps, and outcomes. Never include tokens, passwords, private keys, secret values, or real customer data in reports.

## 25. Common mistakes

- **Equating discovery with validation:** candidate paths are not necessarily feasible.
- **Testing only the final edge:** overlooking conditions and trust boundaries in earlier steps.
- **Treating simulators as full runtime proof:** simulators model only supplied inputs and policies.
- **Equating network reachability with authorization:** an open port does not grant permission to act.
- **Marking blocked because alerts exist:** detective controls do not block edges.
- **Marking not tested as blocked:** lack of testing is not evidence of a block.
- **Omitting timestamps and versions:** evidence can become invalid after policy updates.
- **Using screenshots alone:** lacks source, scope, and reproducibility.
- **Using real secrets as proof:** introduces additional credential exposure risk.
- **Testing directly in production without scope:** risks unintended impact.
- **Ignoring alternate paths:** severing one edge does not mean the target has no other paths.
- **Closing paths upon file edits:** runtime, caches, tokens, and sessions may still hold old privileges.
- **Omitting limitations:** readers may over-interpret conclusions.
- **Skipping positive-case revalidation:** remediation may break legitimate workflows.

## 26. Self-check

1. How does path validation differ from discovery and remediation?
2. Which preconditions and evidence does an edge require?
3. Why must every edge be verified rather than checking only the target?
4. How do confirmed, blocked, partially validated, and inconclusive differ?
5. Which evidence is authoritative and how is freshness evaluated?
6. What can a policy simulator prove and what can it not prove?
7. Why must negative tests verify side effects?
8. How do you distinguish preventive controls from detective controls?
9. When should canary resources be used instead of real secrets or real data?
10. What should you do when an edge cannot be tested in production?
11. How do you evaluate confidence, blast radius, and residual risk?
12. Which components must be revalidated after remediation before closing a path?

Once you can answer these questions, you can validate an attack path edge by edge and precondition by precondition, collect sourced and timestamped evidence, test safely within scope, separate proven facts from unknowns, and confirm remediation genuinely severed the path. A solid path validation conclusion tells reviewers precisely what was tested, what was not tested, why the conclusion is trustworthy, and what step comes next.
