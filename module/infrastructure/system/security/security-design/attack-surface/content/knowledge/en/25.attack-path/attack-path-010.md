# Attack path likelihood: estimating the likelihood of an attack path occurring

**Attack path likelihood** is the degree to which a specific sequence of attack steps is likely to be executed successfully given the system context, adversary, timeframe, and existing controls. An attack path describes how an attacker can move from an initial entry point to a valuable asset or target through steps such as exploiting vulnerabilities, compromising identities, crossing trust boundaries, moving laterally, elevating privileges, and accessing data.

Estimating likelihood helps security teams distinguish purely theoretical attack paths from paths with practical exploitation conditions. A service with a critical vulnerability that is unreachable from the attacker's position and well isolated may carry lower likelihood than a misconfigured public API using an over-privileged credential with no compensating controls. Conversely, a low-probability attack path leading to massive data loss may still require urgent remediation due to very high impact.

Likelihood is neither a certain prediction nor an absolute objective number. It is an evidence-backed assessment tied to assumptions, evidence, time horizons, and uncertainty. Its value lies in explaining why a path is easy or hard to execute, which factors alter the assessment, and which controls can sever the path.

## Attack paths and likelihood in the attack surface

An attack path generally consists of nodes and edges. Nodes can be identities, endpoints, workloads, hosts, cloud accounts, databases, or data. Edges describe the ability to transition from one node to another via a condition such as network reachability, credentials, trust relationships, permissions, vulnerabilities, or business operations.

~~~mermaid
flowchart LR
    A[External attacker] -->|Public endpoint| B[Internet-facing API]
    B -->|Exploit or weak auth| C[Application identity]
    C -->|Overprivileged role| D[Cloud control plane]
    D -->|Read permission| E[Customer data store]
    E -->|Export path| F[Data exfiltration]
    B -.->|WAF / rate limit| X[Preventive control]
    C -.->|Least privilege| Y[Privilege boundary]
    D -.->|Audit / alert| Z[Detection control]
~~~

This diagram is only an example. Each edge requires specific conditions and evidence. For instance, "Application identity can access cloud control plane" must be verified via trust policies, permissions, token issuance, and resource scopes; it cannot be inferred merely from a role name.

### Distinguishing concepts

| Concept | Question |
|---|---|
| Attack path | Which steps must an attacker traverse to reach the goal? |
| Attack path likelihood | Given the current context, how likely is the path to be executed? |
| Impact | If the path succeeds, what is the consequence? |
| Risk | Combined risk derived from likelihood, impact, and context |
| Exploitability | Technical conditions and difficulty of exploiting a specific weakness |
| Exposure | From where can an attacker reach the asset or weakness? |
| Threat capability | Capabilities, access, and resources of the considered adversary group |
| Control effectiveness | How effectively do controls prevent, detect, or limit the path? |

Likelihood is not synonymous with CVSS, severity, or impact. CVSS can assist in assessing the severity of an individual vulnerability, yet cannot independently compute the likelihood of an entire attack path in a specific environment. A vulnerability with high exploitability may still fail to create a path to the target if effective boundaries exist; a chain of multiple minor weaknesses can combine into a feasible path.

## Why estimate likelihood per path?

Evaluating vulnerabilities in isolation can overlook how attackers combine multiple conditions. Permission to read metadata may seem minor on its own, yet if it yields a token, that token assumes another role, and that role reads production data, the chain forms a notable path.

Path-based estimation helps:

- Prioritize chains capable of reaching crown jewels or critical trust boundaries.
- Identify entry points and conditions required for attackers to advance deeper.
- Detect minor permissions or configs that combine into privilege escalation.
- Compare mitigation options by their ability to sever edges or break prerequisites.
- Evaluate the practical effect of MFA, segmentation, least privilege, hardening, and detection.
- Align priorities with threat intelligence and observed exploitation evidence.
- Explain to asset owners why one path must be addressed first.

Path likelihood also prevents over-focusing on raw CVE counts. A system with many high-severity findings that are unreachable may be less urgent than an active path combining misconfiguration, credential exposure, and broad access permissions.

## Build the attack path before scoring likelihood

A path cannot be evaluated if its steps, conditions, and target are not clearly described. A path should begin from a concrete attacker profile or entry point and end at a meaningful target.

### Path components

- **Initial access:** starting position or privilege, such as Internet, user account, VPN, endpoint, or repository.
- **Prerequisite:** condition that must exist before executing the next step.
- **Technique/action:** action such as exploit, phishing, token theft, trust abuse, or lateral movement.
- **Intermediate asset:** intermediate service, host, identity, queue, control plane, or workload.
- **Privilege transition:** change in privileges or trust context.
- **Target asset:** data, management system, production environment, or business function.
- **Success condition:** observable state indicating the attacker achieved the objective.
- **Control:** preventive, detective, or responsive control affecting the edge.

### Describing verifiable edges

A good edge should specify:

| Field | Content |
|---|---|
| From / To | Source node and destination node |
| Action | What the attacker must execute |
| Required access | Network, identity, role, or session needed |
| Preconditions | Vulnerability, misconfiguration, or trust condition |
| Evidence | Log, policy, scan, test, or configuration reference |
| Control | Active preventive/blocking/detective measures |
| Time window | Timeframe during which the condition is active |
| Confidence | Certainty level of the evidence |
| Owner | Team responsible for verification |

Never create an edge solely because two services have connectivity. Network connectivity does not imply permission to read data; permission to call an API does not imply permission to perform every action; and an existing identity does not imply an attacker can compromise or use that identity.

## Factors influencing likelihood

Likelihood should be analyzed across multiple interrelated factors. Not every path requires the exact same factor set, yet an assessment must explicitly state which factors make the path easier or harder.

### 1. Entry point reachability

Examine whether the attacker can reach the entry point from the Internet, partner networks, user endpoints, VPNs, other tenants, or internal environments.

Signals increasing likelihood:

- Public endpoints or lacking appropriate authentication.
- Management services exposed to untrusted networks.
- APIs permitting multi-tenant access without clear boundaries.
- DNS, routing, or firewalls opened wider than intended.
- Devices or accounts remotely accessible with weak controls.

Signals decreasing likelihood:

- Verified network segmentation.
- Private endpoints and appropriate egress allowlists.
- Access gateways requiring strong identity and device posture.
- Entry point unreachable from the evaluated attacker profile.

Do not conclude "unreachable" based solely on a network diagram. Cross-check routes, firewalls, security groups, DNS, proxies, and scoped reachability tests.

### 2. Ease of exploitation

Assess whether exploits are public, require authentication, require user interaction, complexity, environmental conditions, and repeatability.

Evidence may include:

- Vendor advisories and descriptions of exploitation conditions.
- Exploit maturity and observed exploitation activity.
- Version, configuration, and exposure check results.
- Controlled testing on a replica or staging environment.
- Threat intelligence data with source and timestamp.

The existence of a PoC does not mean every system is easily exploited. Verify exact versions, configurations, feature flags, network reachability, and prerequisites for the target asset.

### 3. Ability to compromise or use identities

Many paths depend on an attacker obtaining credentials or tokens. Evaluate:

- MFA and phishing resistance.
- Whether credentials reside in repositories, logs, images, or artifacts.
- Token lifetimes, audiences, scopes, and binding.
- OIDC trust conditions and workload identity policies.
- Service account permissions and impersonation capabilities.
- Secret rotation, revocation, and detection.
- Ability to use credentials from different devices or networks.

Do not treat an exposed secret as a complete path without verifying whether it is still valid, matches the audience, and holds target permissions. Conversely, short-lived credentials can still form a severe path if an attacker can continuously mint tokens.

### 4. Permissions and trust relationships

Paths succeed more easily when permissions are broad or trust boundaries are loose:

- Wildcard permissions or excessive admin rights.
- Cross-account role trusts without constrained principals.
- Service accounts able to impersonate other identities.
- Owner or tenant context controlled by clients.
- Role assignments lacking approvals or expirations.
- Network services able to invoke control planes without extra checks.
- Database roles authorized to read multiple unrelated schemas.

Assess both direct permissions and permissions inheritable through groups, role chaining, delegation, federation, and policy combinations.

### 5. Target and data discoverability

Attackers must know where an asset lives, how to address it, and access conditions. Asset inventories, naming conventions, metadata endpoints, error responses, public bucket listings, or API enumeration can lower discovery effort. However, never rely on hard-to-guess IDs or resource names as a primary control.

### 6. Controls

Distinguish:

- **Preventive controls:** block edges or prerequisites, such as MFA, patching, network segmentation, least privilege, and admission policies.
- **Detective controls:** detect behaviors, such as auditing, anomaly detection, EDR, SIEM, and alerts.
- **Responsive controls:** reduce dwell time or fallout, such as credential revocation, host isolation, key disabling, and incident runbooks.

Controls lower likelihood by blocking paths, enabling earlier detection, or making persistence harder. However, detective controls do not automatically prevent a path from occurring. Assess coverage, latency, alert quality, and real response capability.

### 7. Attacker capability and objective

Define the attacker profile clearly:

- Unauthenticated Internet attacker.
- Authenticated low-privilege user.
- Internal employee or contractor.
- Partner with trusted connectivity.
- Attacker who already compromised a workload or service account.
- Group with high resources, skill, and persistence capability.

Likelihood varies by profile. A path requiring internal VPN access may be hard for an Internet attacker yet feasible via a compromised contractor account. Do not collapse all attackers into a single generic assumption.

## Assessing likelihood per step and for the full path

Multi-step paths must be analyzed conditionally. If one mandatory step has low probability, it can act as a bottleneck; however, do not simply multiply probabilities when steps are dependent or share a common cause.

### Qualitative approach

An easy-to-use qualitative scale:

| Level | Interpretation | Typical indicators |
|---|---|---|
| Very low | Difficult in current context; rare prerequisites or strong boundaries | Unreachable from attacker profile; requires multiple special conditions; tested effective controls |
| Low | Possible but requires substantial conditions or skill | Limited exposure, hard exploit, strong identity, or multiple verification steps |
| Medium | Practical execution path with several common prerequisites | Reachable endpoint, some missing controls, or relatively broad permissions |
| High | Easily reachable with known execution techniques and weak/missing controls | Public exposure, reliable exploit, easily obtained credentials, broad target permissions |
| Very high | Actively exploited or nearly direct path for the attacker profile | Confirmed exploitation in similar/target environments; conditions nearly ready |

This scale must be calibrated to the organization. Every level needs criteria and evidence expectations so two teams do not assign different levels to the same path.

### Assessing each edge

Each edge can be evaluated across these dimensions:

| Evaluation dimension | Question |
|---|---|
| Reachability | Can the attacker reach this step? |
| Prerequisite availability | Are required conditions common or rare? |
| Exploit maturity | Is the technique known, repeatable, or still theoretical? |
| Required skill/resources | What skill, tooling, time, or privileges are needed? |
| Identity barrier | Do MFA, token binding, approvals, or device trust impede it? |
| Control strength | Do controls block or detect the edge in practice? |
| Evidence quality | Is there runtime/test evidence, or only design assumptions? |
| Time sensitivity | Do conditions currently exist and remain active? |

Then identify which edges are mandatory prerequisites, which can be substituted, and which are parallel branches. A path with multiple alternative branches can still carry high likelihood even if one specific edge is difficult to exploit.

### Do not mechanically multiply probabilities

If steps were independent and probabilities accurately estimated, multiplication could serve as a reference model. In practice, steps are frequently dependent:

- A single leaked credential can simultaneously unlock multiple subsequent steps.
- A single control like MFA can affect multiple edges at once.
- A successful exploit can provide privileges or information making subsequent steps easier.
- Steps may share a single prerequisite or be affected together by one incident.
- Attackers can choose among multiple alternative branches.

Therefore, do not take step scores and multiply them to produce a falsely precise probability. For complex paths, attack graphs, conditional scenarios, or explained qualitative assessments are usually more appropriate.

## Calibrated scoring models

An organization may use a scorecard for consistency. A scorecard is a decision-support aid, not statistical probability unless calibrated against appropriate data and models.

Example 1–5 scale per factor:

| Factor | 1 point | 3 points | 5 points |
|---|---|---|---|
| Reachability | Unreachable in scope | Reachable across constrained boundary | Public or easily reachable |
| Exploit maturity | No feasible method | Technique exists with conditions | Reliable exploit or confirmed exploitation |
| Prerequisite | Multiple rare conditions | Some achievable conditions | Common or already present conditions |
| Identity barrier | Strong auth and effective binding | MFA present with gaps | Credentials/tokens easily obtained or weak controls |
| Privilege transition | Bounded and separated privileges | Partial expansion capability | Easy high-privilege or cross-boundary access |
| Control effectiveness | Tested preventive controls | Partial controls or uneven coverage | Missing controls or easy bypass |

Scores 2 and 4 can represent intermediate states. The organization must specify which dimensions are mandatory, how missing data is handled, and how scores are calibrated using incident/test history.

### Example aggregation approach

A simple rule set can be used:

- Assign levels per factor using the rubric.
- Identify mandatory prerequisites and alternative edges.
- Base path level on bottleneck edges and presence of alternative branches.
- Increase level when reliable exploitation evidence exists.
- Decrease level only when preventive controls are verified on the exact path.
- Record confidence and uncertainty separately.

Never mechanically average all scores. One very difficult mandatory edge can constrain a path, yet a parallel bypass branch can keep the path easy. A strong ingress control is meaningless if an attacker has another initial access route.

## Likelihood, impact, and risk

Likelihood answers "how likely is this to happen?" Impact answers "if it succeeds, what is the consequence?" Risk combines both factors alongside organizational context.

Examples:

| Path | Likelihood | Impact | Assessment |
|---|---|---|---|
| Public API to already-public marketing data | High | Low | Check for abuse, though data impact is limited |
| Internal account to production admin via role trust | Medium | Very high | Likely high priority due to impact |
| Vulnerability on isolated host with no route to critical data | Low | Medium | Handle according to exposure and changeability |
| Exposed CI credential able to publish images and deploy to production | High while credential is valid | Very high | Urgent remediation and supply chain investigation |

Never use a likelihood-impact matrix while ignoring uncertainty, control dependencies, asset criticality, and time. A low-likelihood path with catastrophic impact may still demand strong preventive controls. A high-likelihood, low-impact path still needs rate limits or abuse controls.

## Confidence and uncertainty

Confidence describes how trustworthy the evidence backing an assessment is. It is not likelihood. Two paths both rated high likelihood may have different confidence if one was verified by test/runtime evidence while the other rests solely on diagrams and assumptions.

### Suggested confidence scale

| Level | Interpretation | Typical evidence |
|---|---|---|
| High | Multiple independent, recent sources matching the path | Runtime configuration, audits, controlled tests, and owner confirmation |
| Medium | Some reliable evidence with remaining gaps | Config snapshots and partial telemetry; full path not yet tested |
| Low | Mostly based on assumptions or outdated docs | Diagrams, old scans, or unverified descriptions |

Document clearly:

- Assumptions about the attacker profile.
- Timestamp and environment of evidence collection.
- Unobserved assets or edges.
- Sampling, log gaps, and collector failures.
- Untested or potentially bypassable controls.
- Stale or unverified threat intelligence.
- Unevaluated alternative branches.

When evidence is missing, do not automatically assign low likelihood. Assign a conservative provisional rating or mark "unknown" until more evidence is gathered. Unknown is a valid state that reveals blind spots to the organization.

## Evidence used to calibrate likelihood

### Exposure and reachability

- Network topologies, route tables, firewalls/security groups.
- DNS, WAF, proxies, load balancers, and egress configurations.
- Internet exposure scans and asset inventories.
- Reachability testing within approved scope.

### Vulnerability and exploitability

- Version and patch inventories.
- Vulnerability advisories, vendor bulletins, and exploit maturity.
- Scan results, configuration checks, and test results.
- Evidence of prerequisites and exploitation conditions.

### Identity and privilege

- IAM policies, trust relationships, and role assignments.
- MFA, conditional access, token audiences/scopes/lifetimes.
- Service accounts, workload identities, and secret exposure.
- Audit events, access reviews, and privilege graphs.

### Control effectiveness

- Preventive control test results.
- Alert coverage, detection latency, and incident history.
- EDR/identity/network telemetry.
- Firewall denials, policy evaluations, and admission decisions.
- Incident exercises and response runbook tests.

### Threat context

- Threat intelligence with source, timestamp, and reliability.
- Confirmed exploitation activity in the industry or similar environments.
- Assumed attacker objectives and capabilities.
- Exposure frequency to attackers and target value.

Evidence must tie to a specific path edge. A system-wide scan report does not prove an edge is reachable; an alert does not prove an attacker bypassed a control.

## Attack graphs and alternative branches

An attack graph represents multiple paths that can lead to the same target. It surfaces convergence points, highly connected nodes, and controls capable of severing multiple paths at once.

~~~mermaid
flowchart TD
    INTERNET[Internet attacker] --> API[Public API]
    PHISH[Compromised employee] --> IDP[Identity provider session]
    API --> APP[Application workload]
    IDP --> VPN[Remote access]
    VPN --> ADMIN[Admin workstation]
    APP --> ROLE[Cloud workload role]
    ADMIN --> ROLE
    ROLE --> DATA[Production data]
    ROLE --> KMS[Key management]
    KMS --> DATA
    DATA --> GOAL[Data exfiltration]
~~~

In this example, there are two initial access paths: a public API and an employee account. Both can converge on the workload role. Patching only the public API does not eliminate the identity provider path; strengthening MFA alone does not fix overly broad workload permissions. Attack graphs highlight shared controls such as shrinking role permissions, restricting KMS access, and controlling egress.

### Cut sets and control points

A cut set is a set of nodes/edges that, if effectively blocked, prevents modeled paths from reaching the target via those routes. A control at a convergence point can mitigate more paths than a control guarding a single entry point.

Examples:

- Restricting a workload role's permissions can block multiple converging initial access paths.
- Separating admin identities from workload identities limits using one credential across multiple boundaries.
- Egress allowlists can curb data exfiltration even if an attacker reads data.
- Immutable backups and separation of duties reduce the impact of data destruction paths.

Do not assume a cut set is absolute. Attackers may find alternative nodes or edges; re-check for new paths after architectural changes and test controls.

## Example: from CI credential to production data

A CI pipeline is authorized to publish container images and uses a workload identity to deploy to production. If credentials or workflows are compromised, an attacker can alter artifacts, deploy malicious code, and use the workload's permissions to access data.

### Hypothesized path

1. Attacker gains write access to the repository or workflow.
2. Attacker modifies the pipeline or build inputs.
3. CI runs the workflow using an identity authorized to publish.
4. Malicious artifact is signed or pushed to the registry.
5. Deployment pipeline accepts the artifact and deploys it.
6. Workload uses a service identity authorized to read data.
7. Attacker controls the workload and extracts data.

### Step-by-step assessment

| Step | Required condition | Required evidence | Controls affecting likelihood |
|---|---|---|---|
| Repository compromise | Write permission or stolen token | Branch protection, audits, identity events | Phishing-resistant MFA, protected branches, reviews |
| Workflow tampering | Can edit workflows or build inputs | Workflow history, code reviews, policies | CODEOWNERS, signed commits, protected environments |
| CI identity abuse | Workflow receives publish privileges | OIDC trust policy, token claims, IAM audits | Subject/audience restrictions, short-lived tokens |
| Artifact substitution | Can publish unapproved artifacts | Digests, signatures, provenance, registry audits | Attestation verification, immutable digests |
| Unauthorized deployment | Deployment accepts invalid artifacts | Admission events, deployment manifests | Admission policies, approvals, environment separation |
| Workload data access | Runtime identity has data read access | IAM policies, DB audits, runtime identities | Least privilege, resource scope, segmentation |
| Exfiltration | Workload can send data externally | Egress logs, proxies, DLP, storage audits | Egress allowlists, alerts, response controls |

### Overall assessment

Suppose the repository is well protected, yet the CI identity has a broad trust condition, the registry allows mutable tags, and deployment checks only tags. The path may still rate medium or high depending on attacker profile, because one CI flaw can bypass multiple steps.

If the workflow identity is restricted to protected branches, artifacts require valid provenance and signatures, deployment uses immutable digests, and the workload only has read permissions on a small dataset, path likelihood drops substantially. Still, check other routes such as runner compromise, dependency substitution, secrets in build logs, and registry admin permissions.

## Example: path from public API to another tenant's data

A public API provides a report export feature. An attacker authenticated as tenant A submits tenant B's tenant ID. If the backend uses the tenant ID from the request instead of verifying membership, the attacker can read tenant B's data.

Likelihood factors:

- Endpoint is public and easily reachable.
- Attacker only needs a standard account, no admin privileges.
- API accepts tenant ID from the client.
- Query lacks tenant-scoped authorization.
- Response returns full data.
- No alert exists for cross-tenant access.

The path has few prerequisites and is easily repeatable, so likelihood can be high. Effective controls must enforce tenant context server-side and row-level authorization in the backend. A WAF or rate limit can help slow abuse, yet does not fix the underlying authorization flaw.

Evidence to collect includes the API contract, code path, tenant membership source, query plan, authorization decisions, access logs, tests with two synthetic tenants, and audit events. Never attempt to access real out-of-scope tenant data.

## Distinguishing pre-control and post-control likelihood

Inherent likelihood describes the path before accounting for existing controls or under a baseline assumption. Residual likelihood describes remaining likelihood after accounting for deployed controls with verified effectiveness.

Not every organization needs two separate scores, but if used, define them clearly:

- **Inherent likelihood:** path conditions without counting the evaluated controls.
- **Residual likelihood:** path conditions after real controls.
- **Target likelihood:** level the organization aims to reach after remediation.

Reduce residual likelihood only when evidence demonstrates the control operates on the exact edge. A configured policy not enforced at runtime is not an effective control. An existing alert with no owner or timely handling is likewise insufficient to materially lower likelihood.

## When must likelihood be updated?

Likelihood changes over time. Stale assessments lose validity when:

- An asset becomes public or moves to another network zone.
- New exploits appear or active exploitation is confirmed.
- Credentials, tokens, or keys are exposed.
- IAM trusts, roles, or permissions change.
- Vendors, partners, integrations, or service accounts are added.
- Controls are disabled, bypassed, misconfigured, or lose coverage.
- Deployments, images, schemas, or feature flags change.
- Attacker profiles and threat intelligence evolve.
- New incidents, near misses, or red team/pentest results arise.
- An alternative path is discovered.

Set review cadences based on criticality and volatility. Paths to production control planes, identity providers, payments, key management, or sensitive data need more frequent reviews. Change events can trigger immediate reassessment without waiting for the scheduled review.

## Designing an attack path likelihood inventory

Each path needs a traceable record:

| Field | Content |
|---|---|
| Path ID | Stable identifier |
| Path name | Descriptive name of target and trajectory |
| Objective | Data/system/action the attacker wants to achieve |
| Attacker profile | Initial access and assumed capabilities |
| Start node | Initial entry point |
| Target node | Final asset/objective |
| Nodes and edges | Sequence of steps, prerequisites, and actions |
| Required access | Network, identity, role, and tokens |
| Evidence | Configs, audits, scans, tests, and threat intel |
| Existing controls | Preventive, detective, and responsive |
| Likelihood | Assessment level and rationale |
| Confidence | High, medium, low, or unknown |
| Impact | Consequence if the path succeeds |
| Residual risk | Risk level post-controls |
| Alternatives | Alternative branches or bypasses |
| Owner | Team managing the path/nodes |
| Mitigation | Controls to implement |
| Review trigger | Changes requiring reassessment |
| Last verified | Timestamp when evidence was verified |

Do not store just a score. Rationale, evidence, assumptions, and owners are what enable others to verify or update the assessment.

## Process for discovering and assessing attack path likelihood

### 1. Select target and attacker profile

Identify critical assets, attacker objective, and starting point. Clearly specify whether the attacker is external, authenticated user, insider, partner, or has already compromised a workload.

### 2. Build the attack graph

List nodes, edges, prerequisites, identities, trust boundaries, and alternative branches. Retain only paths with explainable technical and business conditions.

### 3. Verify reachability and prerequisites

Cross-check network routes, endpoints, IAM, tokens, resource policies, vulnerabilities, and runtime state. Explicitly distinguish verified conditions from remaining assumptions.

### 4. Evaluate each edge

Examine exposure, exploit maturity, required skill, identity barriers, privilege transitions, control effectiveness, and validity windows. Do not generalize one weakness across all nodes.

### 5. Estimate full-path likelihood

Identify mandatory prerequisites, dependencies, alternative branches, and bottlenecks. Use a qualitative rubric or calibrated scorecard; do not multiply scores mechanically.

### 6. Record confidence and uncertainty

Assess evidence quality, sampling, recency, coverage, assumptions, and gaps. If data is insufficient, record unknown or a provisional rating with explanation.

### 7. Assess impact and select controls

Evaluate target consequences, identify cut points, and select preventive/detective/responsive controls. Prioritize controls that sever multiple paths or reduce privileges at convergence points.

### 8. Test, record, and update

Use scoped testing to verify edges/controls, update the inventory, residual likelihood, owner, and review triggers. Reassess when topology, identity, exploits, or threat context change.

## Testing and verification after remediation

Testing must prove the path is blocked or likelihood dropped according to rationale:

- Initial access tested from the in-scope attacker profile.
- Reachability and trust boundaries verified via configuration and runtime.
- Exploitation prerequisites checked on relevant versions/environments.
- Identities, tokens, roles, and permissions tested under real principals.
- Controls tested on the exact edge rather than only inspecting config.
- Alternative branches and bypasses reviewed.
- Detection verified with proper events, alerts, owners, and response times.
- Credential revocation, isolation, or response actions drilled when needed.
- Evidence includes timestamp, source, version, and confidence.
- Residual likelihood explained after control verification.
- Impact and risk assessed separately.
- Path inventory includes owner, mitigation, and review triggers.

Execute in test environments or within approved testing scope. Never exploit production, extract real credentials, move laterally, or access customer data to prove likelihood without explicit authorization.

## Common misconceptions

- **High severity equals high likelihood.** Severity describes seriousness; likelihood also depends on exposure, prerequisites, attackers, and controls.
- **A PoC exists means the path is guaranteed to succeed.** Verify versions, configurations, reachability, and prerequisites.
- **No incidents means low likelihood.** Telemetry may be missing or intrusions undetected.
- **One hard edge makes the entire path hard.** Alternative branches or existing prerequisites may exist.
- **Averaging edge scores equals path likelihood.** Dependencies and bottlenecks can distort averages.
- **Detective controls prevent paths from occurring.** Detection can shorten dwell time, yet does not necessarily block initial steps.
- **MFA makes every identity path safe.** Token theft, workload identities, session hijacking, and privilege delegation still require review.
- **Network connectivity proves data access permission.** Reachability and authorization are distinct conditions.
- **Scores are statistical probabilities.** Scorecards are usually relative rubrics, not calibrated probabilities.
- **Low likelihood means no action needed.** High impact or high uncertainty may still require controls.
- **Assess once and use forever.** Attack paths change as assets, identities, exploits, and controls evolve.
- **One control blocking a path on a diagram suffices.** Controls must be tested and bypasses/alternate paths investigated.

## Self-check

1. How does attack path likelihood differ from vulnerability severity and impact?
2. Which nodes, edges, and prerequisites does an attack path require?
3. Why does the attacker profile change likelihood?
4. Which factors affect reachability, exploitability, and identity barriers?
5. Why should edge probabilities not be multiplied mechanically?
6. Distinguish likelihood from confidence.
7. How do attack graphs and cut sets help select controls?
8. How do inherent likelihood and residual likelihood differ?
9. What evidence helps verify a path from CI credentials to production data?
10. Which events should trigger a likelihood reassessment?

## Conclusion

Attack path likelihood estimates the plausibility of an attacker traversing a chain of conditions to reach a target in a specific context. Reliable assessments describe attacker profiles, nodes, edges, prerequisites, reachability, identity, exploit maturity, controls, and alternative branches. Use fresh evidence, record confidence and uncertainty, separate likelihood from impact, and place controls where they sever multiple paths. When attack graphs and inventories stay aligned with asset, identity, exploit, and telemetry changes, organizations can prioritize remediation based on real attack paths rather than isolated findings alone.
