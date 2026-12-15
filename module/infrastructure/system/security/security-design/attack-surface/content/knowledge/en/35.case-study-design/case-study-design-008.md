# Building Attack Paths

In module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, this lesson belongs to the **Case Study Design** chapter. It guides how to construct a verifiable attack path describing how an actor can move from an initial entry point to a valuable asset or objective. Attack paths tie together assets, exposure points, identities, permissions, data flows, trust boundaries, and weaknesses into a coherent scenario, identifying which controls need hardening and what evidence must be gathered.

## 1. What Is an Attack Path?

An **attack path** is a sequence of steps and conditions an actor can use to reach an objective. Each step typically consists of an asset or state, an action, a required permission or precondition, and an outcome enabling progression to the next step.

An attack path may start from:

- A public endpoint accepting user-controlled input.
- A user account, administrative account, or exposed credential.
- A vulnerable workload, container, server, or dependency.
- A third-party integration, webhook, partner API, or cloud data flow.
- A build/deploy pipeline, registry, repository, or control plane.
- A weakly configured device, internal network, or asset.

The end objective may be sensitive data, a privileged account, a payment system, a database, the cloud control plane, service disruption, or an unauthorized modification of a business workflow.

An attack path is not merely a list of vulnerabilities. A single vulnerability may yield little impact without suitable permissions, network paths, or data. Conversely, several minor weaknesses can chain together into a severe outcome.

## 2. Distinguishing Attack Path, Attack Tree, and Attack Surface

- **Attack surface:** the set of entry points, services, assets, interfaces, and flows exposed to influence from external or lower-trust domains.
- **Attack path:** one concrete sequence traversing points and conditions to reach a goal.
- **Attack tree:** a decomposition of a goal into branching options or alternative conditions.
- **Threat scenario:** a description of actor, motive, context, and potential outcome.

For example, the goal is reading customer data. An attack tree may branch into exploiting an API, compromising admin credentials, or accessing a public backup. Each branch can be modeled as one or more attack paths with distinct evidence and conditions.

## 3. Defining Case Study Scope and Objectives

Before building paths, define assessment scope to avoid extrapolating beyond the data. Explicitly record:

- System, environment, tenant, region, and version being evaluated.
- Assets or objectives to protect.
- Actor types and assumed capabilities: anonymous user, authenticated user, partner, insider, or compromised workload.
- Starting points allowed for consideration and in-scope boundaries.
- Timestamp, data sources, and observation limits.
- Authorized testing activities, if the case study includes empirical verification.

Do not mix production data, staging data, and design diagrams without marking sources. A connection shown in intended architecture might not exist at runtime; a route observed in staging might not be open in production.

## 4. Choosing Objectives and Final Assets

Objectives must be concrete and evaluable. Examples:

- Read customer profiles outside the actor's tenant.
- Perform an administrative action not granted to the principal.
- Access secrets or credentials belonging to another workload.
- Alter payment state or approve a transaction.
- Access a database or object storage from an unauthorized zone.
- Disrupt a critical service or impair monitoring capabilities.

For each objective, specify the final asset, owner, data type, impacted security property, and impact if achieved. Avoid vague goals like "compromise the system" when specific data or actions can be named.

## 5. Identifying Starting Points and Actor Capabilities

The starting point defines the actor's initial position and permissions. Capabilities must be explicit so readers can judge whether the path is feasible.

| Starting Point | Assumed Capabilities to Document |
|---|---|
| Anonymous Internet user | Can send requests to public endpoints; holds no valid account |
| Authenticated user | Holds valid credentials with a specific role and tenant |
| Partner integration | Holds credentials or connectivity granted for a scoped API |
| Compromised workload | Has execution rights inside the workload and its current network/identity rights |
| Insider | Holds an internal account with a defined permission scope |
| Compromised build runner | Can influence artifacts or credentials usable by the runner |

Do not assume an actor holds administrative rights, internal network access, or secret-reading abilities without evidence or an explicitly stated assumption. If an extra condition is required, record it as a separate prerequisite.

## 6. Modeling Nodes and Edges

An attack path can be represented using **nodes** and **edges**:

- **Node:** an asset, principal, state, network zone, data item, or privilege reached by the actor.
- **Edge:** an action or condition enabling transition from one node to the next.

Each edge should document:

1. Action or weakness exploited.
2. Prerequisites and required permissions.
3. Involved protocol, endpoint, or data flow.
4. Trust boundary crossed.
5. Controls preventing or detecting the action.
6. Observed evidence and confidence level.

Example diagram:

```mermaid
flowchart LR
    A[Internet user] -->|Request to public API| B[Public API]
    B -->|Weak object authorization| C[Cross-tenant record access]
    C -->|Sensitive data query| D[Customer database]
    D -->|Response includes private fields| E[Data disclosure]
    style C stroke-width:3px
```

This diagram is an illustrative hypothesis. When used in a real case study, each node and edge must link to concrete assets, endpoints, policies, logs, or evidence. Do not highlight an edge as a confirmed vulnerability if it remains only a hypothesis.

## 7. Building the Path Step by Step

A practical method:

1. Select the objective and final asset.
2. List reachable starting points within scope.
3. Identify assets and principals reachable from the starting point.
4. Trace network flows, APIs, identities, data flows, and granted permissions.
5. Identify conditions enabling transition to the next node: vulnerabilities, weak configs, overly broad permissions, misplaced trust, or unchecked business operations.
6. Document existing controls and evaluate whether they block the edge.
7. Continue to the objective or stop when no grounded path remains.
8. Create alternative paths if multiple ways reach the same objective.
9. Re-verify chain continuity: each edge must take input from the prior node under clear conditions.
10. Assess confidence, exploitability, impact, and chain-breaking measures.

Do not connect two nodes simply because they sit in the same network or cloud account. You must demonstrate the route, permission, trust relationship, or data mechanism that actually enables the transition.

## 8. Analyzing Trust Boundaries and Privilege Transitions

Attack paths often cross multiple boundaries: Internet to edge, edge to application, application to data, workload to cloud control plane, or tenant to tenant.

At each boundary, identify:

- Sender identity and how the receiver verifies it.
- Audience, scope, role, and resource permissions passed across.
- Which data is considered untrusted and where it is validated.
- Whether delegation or service-to-service trust mechanisms exist.
- Whether a principal can gain higher privileges or widen tenant scope.
- Whether network controls and application controls are independent or interdependent.

An internal service is not implicitly trustworthy. If an intermediary service receives client requests and uses high-privilege credentials to query a database, inspect for confused deputy risk: the service might act on the client's behalf without verifying the original principal's rights.

Document every privilege transition, such as anonymous to authenticated, user to service account, workload to cloud role, or operator to control plane. An edge increasing privileges often carries heavy weight for the path's overall severity.

## 9. Gathering Evidence and Separating Hypotheses

Each step requires an evidence source. Classification:

- **Observed:** directly seen in configs, logs, traces, requests/responses, or authorized test outputs.
- **Confirmed:** verified in the specific environment and conditions with reproducible evidence.
- **Inferred:** deduced from related architecture, permissions, or behavior without direct verification.
- **Assumed:** condition assumed to construct the scenario; must be labeled clearly and never presented as fact.
- **Unknown:** insufficient data to conclude.

An evidence table may include:

| Path Element | Evidence Source | Status | Confidence | Gap to Verify |
|---|---|---|---|---|
| Public API route | Gateway configuration and access logs | Observed | High | Confirm all regions |
| Object authorization | Policy/code review and controlled testing | Confirmed or Inferred | Per evidence | Check other roles |
| Service-to-database access | Network rules and workload identity | Observed | High | Check credential rotation |
| Sensitive fields returned | Sanitized response capture | Confirmed | High | Determine record scope |

Never include intact tokens, passwords, private keys, or personal data in case studies. Use masked values, synthetic IDs, and correlation IDs. Protect logs, snapshots, and architecture docs as they can reveal internal structure.

## 10. Assessing Likelihood and Exploitation Conditions

A path may span many steps; if one edge is impossible, the entire chain can break. For each edge, assess:

- Can the actor reach the entry point?
- Are accounts, user interaction, special privileges, or timing conditions required?
- Can required data reach the code path or service?
- Do existing controls block, throttle, or detect the action?
- Are conditions stable across environments and versions?
- Does it rely on a rare event or transient state?

You can describe path feasibility qualitatively as high, medium, low, or undetermined, with rationale. Avoid mechanically summing scores if edges are interdependent. A single precondition can alter the likelihood of multiple steps simultaneously.

## 11. Assessing Impact and Priority

Impact must tie to the end objective and asset scope:

- Confidentiality: what data can be read or exported?
- Integrity: what configurations, transactions, states, or data can be modified?
- Availability: which services or workflows can be disrupted?
- Privilege: which roles or permissions can the actor obtain?
- Blast radius: how many tenants, workloads, regions, or dependent systems are affected?
- Detectability: does the activity generate sufficient logs/alerts for detection?
- Recovery: can permissions be revoked, data restored, or components isolated quickly?

Prioritize paths by reachability, evidence confidence, achieved privilege level, and final asset value. Fewer steps do not always mean higher danger than longer paths; a long chain crossing several controls may be harder to exploit, yet could lead to the control plane or especially sensitive data.

## 12. Case Study Example: From Public API to Cross-Tenant Data

Suppose a SaaS platform has a public API, profile service, workload identity, and shared multi-tenant database. The case study goal is to evaluate whether a logged-in user can read profiles belonging to another tenant.

**Scope and starting point:** an anonymous Internet user is not assumed to have internal access. The chosen starting point is a valid user account belonging to tenant A.

**Hypothesis path:** user A calls the profile lookup endpoint and substitutes `profileId` with an ID belonging to tenant B. The API validates the token, yet may only enforce function-level permissions without binding the object to the tenant. The service queries the database using a workload identity able to read multiple tenants. If the response serializer returns profile fields without filtering by principal, tenant B's data may be returned.

```mermaid
flowchart TD
    U[User authenticated in tenant A]
    API[Public profile API]
    AUTH[Token validation]
    OBJ[Object authorization check]
    SVC[Profile service identity]
    DB[(Shared multi-tenant database)]
    R[Response serializer]
    DATA[Other tenant data]
    U --> API --> AUTH --> OBJ
    OBJ -. missing tenant binding .-> SVC
    SVC --> DB --> R --> DATA
```

In the diagram, the dashed edge represents the hypothesis of missing object authorization control. Confirm it only after policy/code review and controlled testing on synthetic data. If authorization binds `tenantId` from the principal and the database query enforces tenant scoping, this path breaks at that edge.

**Evidence to collect:** API contract, access logs, principal/tenant context, authorization policy, query scope, response DTO, and test results using two test accounts in two separate tenants. Never use real customer data to test privilege bypasses.

**Chain-breaking measures:** enforce per-profile authorization by principal and tenant, restrict queries at the data layer, never accept client-supplied tenant IDs as authoritative, test response minimization, and audit cross-tenant access.

## 13. Documenting Paths in a Case Study

A path record should contain these fields:

| Field | Content |
|---|---|
| Case ID | Case study identifier |
| Objective | Goal or final asset |
| Scope | System, environment, tenant, and timeframe |
| Actor profile | Initial capabilities and privileges |
| Entry point | Starting endpoint, identity, workload, or asset |
| Path sequence | Ordered list of nodes and edges |
| Preconditions | Conditions required for each step |
| Trust boundaries | Boundaries and privilege transitions |
| Weakness/control | Weaknesses and existing controls at each edge |
| Evidence | Source, timestamp, status, and confidence |
| Impact | CIA, privileges, data, and blast radius |
| Feasibility | Likelihood of the path occurring and rationale |
| Mitigation | Controls that break or reduce the path |
| Owner and status | Assignee, finding, and remediation status |

Example text-form step sequence:

```text
Path ID: AP-CASE-014
Objective: Read profile data outside actor tenant
Start: Authenticated user in tenant A

1. Request public profile endpoint with a client-controlled profile ID
2. API validates token but object authorization is not yet confirmed
3. Profile service queries shared database using workload identity
4. Query scope may omit tenant binding
5. Response serializer may return fields beyond caller permission

Required evidence:
  - API contract and route
  - token principal and tenant context
  - object authorization policy
  - query predicate and response schema
  - controlled cross-tenant test result

Target impact: unauthorized disclosure of tenant B profile data
```

This is a hypothetical scenario used to structure investigation. Only transition an edge to confirmed when backed by real evidence.

## 14. Identifying Chain-Breaking Points and Control Recommendations

A path can be broken at multiple locations. Prioritize controls at edges that eliminate multiple branches or directly protect the final asset:

- Reduce exposure or remove unnecessary endpoints.
- Verify identity and audience at the receiving service.
- Enforce object, function, tenant, and action authorization.
- Restrict service identities, scopes, and database permissions.
- Validate data, schemas, and business states server-side.
- Segment networks and restrict egress to curb lateral movement.
- Minimize responses and control caching.
- Protect secrets, revoke credentials, and monitor anomalies.
- Increase logging/auditing at key edges without logging sensitive data.

Recommendations should tie to specific edges, owners, priority levels, completion criteria, and retest methods. Avoid generic advice like "improve security" without identifying which control renders the path infeasible.

## 15. Verifying Attack Paths

Verification must stay within authorized scope. Use configuration review, code review, logs/traces, policy evaluation, and controlled testing. For each edge:

1. Confirm source and target nodes exist in the same scope, version, and timeframe.
2. Verify routes, permissions, trust relationships, or data flows allow the transition.
3. Test preconditions with approved test data and principals.
4. Inspect logs, traces, or responses to determine whether the edge actually occurs.
5. Check path-breaking controls and potential bypasses via equivalent paths.
6. Document pass/fail outcome, evidence, confidence, and testing limitations.

Never arbitrarily exploit production, access out-of-scope data, or cause service disruption. If penetration testing is needed, use a test environment or an approved plan with clear guardrails.

## 16. Common Mistakes When Building Attack Paths

- Connecting systems purely because they share a network without proving a route or permission.
- Treating all internal data as trustworthy and ignoring trust boundaries.
- Assuming an actor holds unproven privileges or credentials.
- Mixing multiple environments or tenants into one path without distinction.
- Presenting a hypothesis as a confirmed vulnerability.
- Ignoring preconditions, existing controls, or alternative paths.
- Evaluating only the exploit step without identifying the final asset and impact.
- Putting secrets, tokens, or real data into diagrams and reports.
- Proposing generic controls without specifying the edge to break and how to retest.

## 17. Attack Path Building Checklist

- [ ] Objectives and final assets are concretely defined.
- [ ] Scope, environment, tenant, and timeframe are clearly stated.
- [ ] Actor profile and initial privileges are grounded.
- [ ] Entry points and nodes/edges are listed in sequence.
- [ ] Each edge specifies action, prerequisites, permissions, and trust boundaries.
- [ ] Weaknesses and existing controls are described at each step.
- [ ] Evidence distinguishes observed, confirmed, inferred, assumed, and unknown.
- [ ] Exploitability, impact, and blast radius are evaluated.
- [ ] Alternative paths and chain-breaking conditions are considered.
- [ ] Recommendations include owner, priority, completion criteria, and retest method.
- [ ] Testing obeys scope and protects evidence data.
- [ ] Case study is updated when architecture, permissions, or exposure change.

## Conclusion

Building attack paths connects entry points, permissions, data flows, trust boundaries, and weaknesses into an evaluable sequence. A strong path clarifies the goal, actor capabilities, conditions per step, evidence, and controls able to break the chain. Separating hypotheses from verified facts keeps the case study credible and turns it into testable attack-surface reduction actions.
