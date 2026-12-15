# Zero trust boundary

## 1. Understanding zero trust boundary properly

**Zero trust** is a security design approach in which access is not granted by default merely because a subject is on an internal network, connected over a VPN, or has passed through an access gateway. Decisions must be based on identity, resource, action, policy, and appropriate context.

In this lesson, **zero trust boundary** refers to the logical boundary where a request must be evaluated and permissions enforced before acting on a resource. It is not the name of an appliance, a type of firewall, or an assurance level.

For example, an employee logged in from the office still does not automatically have permission to read every project record. A worker with a valid service identity still does not automatically have permission to process every document referenced in a job.

The design question is:

> Which subject is permitted to perform which action on which resource, under what conditions, for how long, and based on what evidence?

For security requirements design, the chain to connect is:

**Assets and threats → authorization boundary → authoritative information sources → bounded decision → enforcement points → verification evidence.**

This lesson helps you identify that boundary, specify protective behavior, and test normal paths, permission changes, dependency failures, and recovery. The systems, role names, and timeframes in this lesson are hypothetical.

## 2. How do trust boundaries change?

### 2.1. Network location is not the entire basis for authorization

Internal networks, VPNs, network segmentation, and encrypted channels remain useful. They limit reachability or protect communication. However, those properties do not by themselves answer:

- Who is the requesting user or service?
- Do they have permission on the specific object?
- Are they allowed to perform this action?
- Are the permissions and current state still valid?
- Is the returned data within the permitted scope?

A configuration allowing "any address in the internal subnet to read the store" can grant access to accounts or processes with no business need. Identity and action must be evaluated in addition to connectivity conditions.

### 2.2. Trust has scope and expiration

Zero trust does not mean never trusting any attribute. Systems still need authoritative sources to confirm identities, permissions, and data. The key point is that trust must have basis, scope, and conditions.

For example:

- A verified identity source can be trusted to know who the caller is.
- A permission source is still needed to know which projects that person may read.
- A device-posture source can be trusted for a point in time.
- Signal freshness and applicable policy must still be checked.
- A worker identity can be trusted.
- Whether the specific job falls within the authorized scope must still be determined.

Do not label an entire object "trusted" and then infer that all of its attributes are allowed.

### 2.3. A boundary is an access relationship, not just a network perimeter

A boundary can appear at:

| Relationship | What must be evaluated |
|---|---|
| User device → API | Identity, session, device posture, and business permissions |
| API → data service | Service identity, user context, resource, and action |
| API → worker | Authorization scope, expiration, and job state |
| Service → data store | Operation permissions, data scope, and access paths |
| Administrator → policy source | Change authority, step-up authentication, and audit trail |
| System → provider | Responsibilities, identity source, data, and shared permissions |
| Recovery → reopening service | Validity of permissions, configurations, and current state |

In a multi-tenant system, tenant boundaries exist even if data resides on the same machine or in the same database. In an internal application, project boundaries or work scopes can also be logical boundaries.

### 2.4. Protecting by resource and action

Entering the application does not mean reading all data. Reading does not mean modifying, exporting, or administering.

At a minimum, distinguish:

- Subject: user, service, job, or authorized role.
- Resource: record, file, dataset, function, or configuration.
- Action: read, modify, download, export, approve, or change permissions.
- Scope: project, tenant, object group, and field set.
- Conditions: timestamp, permission state, device posture, and related approvals.

Approved public content may allow reading without an identity. Modifying and administering that content still requires a separate policy. Do not turn zero trust into requiring login for every piece of content regardless of purpose.

## 3. Decision and enforcement model

### 3.1. Logical roles

The following functions can be separated for analysis. They may be deployed together or separately depending on the architecture.

| Function | Responsibility |
|---|---|
| Policy Enforcement Point (PEP) | Block, allow, or restrict actions per decision |
| Policy Decision Point (PDP) | Evaluate requests against policies and context |
| Policy Information Point (PIP) | Provide attributes or signals from authoritative sources |
| Policy Administration Point (PAP) | Manage policy creation, approval, and publishing |

Names help assign responsibility; each function is not required to be a separate product or network service.

```mermaid
flowchart LR
    S["Requesting subject"] --> E["PEP: enforce permissions"]
    E -->|"Permitted action"| R["Resource"]
    E -->|"Request decision"| D["PDP: evaluate policy"]
    D -->|"Scoped decision"| E
    I["PIP: attribute and signal sources"] --> D
    A["PAP: policy administration"] --> D
```

An essential requirement is that the PEP lies on every path that can actually affect the resource. If a path to the store lacks equivalent controls, the diagram does not prove end-to-end protection properties.

### 3.2. Inputs to a decision

A decision may need:

| Input group | Example | Source to verify |
|---|---|---|
| Subject | Identity, session state, authentication method | Identity and session management source |
| Business scope | Project, tenant, roles, and assigned tasks | Authoritative permission source |
| Resource | Owner, classification level, project relationship | Resource management system |
| Action | Read, modify, export, or administer | Server-side interface and semantics |
| Device | Management state, protection signals, and assessment timestamp | Approved device-posture source |
| Context | Time, approvals, incident state, or anomaly signals | Sources defined in policy |
| Policy | Version, scope, and effective timestamp | Policy governance and publishing mechanism |

Not every action uses every signal. The organization must identify which signals are genuinely needed for a decision and how to handle missing or stale ones.

An IP address can be a context signal, but is not by itself an identity or role. Client headers also do not by themselves prove a device is managed or a user belongs to a group.

### 3.3. Outputs must be bounded

A decision should not merely be "allow the whole session" when the actual need is narrower. It must specify:

- Applicable subject and resource.
- Permitted actions, object set, and field set.
- Conditions that must remain satisfied.
- Expiration or re-evaluation point.
- Policy version and relevant evidentiary source.
- Additional obligations, such as logging events or masking fields.

For example, permitting viewing document status does not inherently permit downloading the original or exporting the whole folder.

### 3.4. Re-evaluating on events and actions

Zero trust does not inherently require multi-factor authentication on every packet. Choose evaluation points matching the resource, action, and risk.

Points may include:

- Start of a session or request.
- Performing a sensitive action.
- Background job starting execution.
- Permission, device, or policy changes.
- Expiration of a decision or cached entry.
- Before reopening data after recovery.

The design must specify what is re-checked and bound how long old permissions remain usable.

## 4. Properties to guarantee at boundaries

### 4.1. Identity does not substitute for permission

A valid token or authenticated channel only establishes the caller's identity within protocol scope. The system still needs permissions on the specific resource and action.

Similarly, service authentication does not automatically allow a service to read all technically reachable data.

### 4.2. Least privilege and delegation context

When a service acts on behalf of a user, distinguish:

- Which service is executing?
- Which user or process initiated?
- What may be done on which data?
- Are the basis and expiration still valid?

A worker should not use broad technical rights to turn every reference in a message into a business permission.

### 4.3. No bypass paths

Check APIs, download paths, direct queries, admin tools, read replicas, background jobs, and recovery. Paths may use different mechanisms, but must preserve corresponding protection properties.

A well-configured gateway is insufficient if the data store still lets users read directly out of scope.

### 4.4. Observability of decisions and drift

It is necessary to know who requested, which resource, which action, the outcome, and which policy was used. Logs must not become full copies of sensitive data.

Observability supports investigation and policy tuning, but does not replace preventive controls. "No alerts" also does not prove no violations occurred if detection mechanisms are unverified.

## 5. Illustrative scenario: internal document portal

### 5.1. Context and classification

An organization manages documents by project. Employees work from the office or remotely. The service has read, download, and export APIs plus background processing workers.

Documents are classified by illustrative convention:

- **Public:** only versions approved for publication.
- **Internal:** only people with valid identity and project permissions may read.
- **Restricted:** in addition to project permissions, additional conditions defined in policy must be satisfied.

Data owners approve purpose, field sets, roles, and authorized user groups. Platform and application teams hold technical responsibilities as assigned.

These labels are scenario conventions, not inherently carrying legal classification meaning.

### 5.2. Architecture and boundaries

```mermaid
flowchart LR
    U["Employee device"] --> A["Access API: PEP"]
    A --> S["Document service: PEP"]
    S --> M[("Metadata and project scope")]
    S --> F[("File store")]
    S --> Q[("Queue")]
    Q --> W["Worker: scope check"]
    W --> M
    W --> F
    S --> L[("Audit log")]
    W --> L
```

The diagram depicts primary usage relationships. Identity sources, policies, device signals, and administrative paths are analyzed separately per the decision model above. Real architecture must also reflect related response paths, configurations, backups, and recovery.

| Boundary | Decision to enforce |
|---|---|
| Device → API | Identity, session, action, device posture, and initial permissions |
| API → document service | Service identity and business permissions on the specific resource |
| Service → worker | Initiator, authorization scope, expiration, and job state |
| Service or worker → store | Permitted identity, operation, and data scope |
| Administration → policy | Change authority, step-up auth, and evidence |
| Recovery → opening data | Valid policy and current permissions before serving |

### 5.3. Illustrative access policy

| Action | Conditions chosen in the scenario |
|---|---|
| Read public document version | Exact approved version; edit and admin rights remain separate |
| Read Internal document | Valid identity, project read permission, and document within that scope |
| Read Restricted document | Internal read conditions plus managed-device signal verified by an authoritative source no older than 15 minutes |
| Export Restricted document | Separate export permission, device posture met, and MFA evidence within the last 10 minutes |
| Change permission policy | Granted admin role, step-up authentication, scoped approval, and audit trail |
| Worker acting for user | Valid service identity and authorization decision for exact initiator, resource, action, and expiration |

The 15-minute and 10-minute marks are hypothetical. They are not default rules of zero trust.

If a mandatory signal has expired when the worker runs, the worker must not reuse it indefinitely. The job must fetch fresh basis, transition to waiting, or deny per defined policy. This can affect user experience and processing time, so it must be designed from the start.

### 5.4. Key threat scenarios

1. An employee in project A changes a document ID to read project B.
2. An account on VPN receives broad permissions without object checks.
3. Client self-asserts healthy device status or export role.
4. Worker uses storage permissions to process references outside the initiator's rights.
5. Cached decisions continue allowing after permissions or device state change.
6. Users read the store directly, bypassing the PEP.
7. Restoring old configuration revives revoked permissions or jobs.

The model must identify conditions and evidence for each scenario; do not assume they have already occurred.

## 6. Verifiable security requirements

Specify using the template:

> At [boundary, resource, and action], when [condition], [component] must [behavior]. Limit is [scope or time]. When basis is missing, it must [response]. Evidence includes [outputs], passing when [outcome].

### 6.1. Identity and context sources

**ZT-ID-01 — Identity verification.** The API and services must verify sessions or credentials per chosen protocol, including authoritative issuer, audience, validity, and appropriate authenticity. Service identities must be verified separately from delegated user identities.

**Verification:** test expired sessions, wrong issuer or wrong audience, unauthorized service identities, and self-asserted role fields. Do not grant permissions merely because the connection arrives from an internal network.

**ZT-CONTEXT-01 — Signals with provenance and freshness.** Project permissions, document classification, and device posture signals must come from designated sources. For Restricted documents, device signals older than 15 minutes or from unverified sources do not meet conditions. Client fields must not substitute for those sources.

**Verification:** simulate missing, stale, invalid signals, and client-modified values. Compare responses against per-action policies.

Device signals are a bounded decision basis. A healthy report does not prove a device cannot be compromised.

### 6.2. Resource-level permissions and anti-bypass

**ZT-AUTHZ-01 — Action and scope checks.** Every read, modify, download, export, or admin operation must check subject, action, project, object, and related dataset. Read permission does not include export or modify. New fields do not automatically appear in outputs.

**Verification:** use projects A and B with synthetic data; test ID swapping, batch requests, extended relationships, read-only permissions, and disallowed field sets. Inspect response contents, not just UI state.

**ZT-ENFORCE-01 — Every impact path has corresponding controls.** The file store and metadata store only accept operations from permitted identities and connection paths. Users have no direct path bypassing the design's policies. Admin paths, read replicas, and support tools must have separate permission scopes.

**Verification:** test user, API, worker, and admin identities on every inventoried path. A passing result at the gateway is insufficient to conclude the store is protected.

### 6.3. Delegation to services and background jobs

**ZT-DELEGATE-01 — Do not substitute service rights for user rights.** Jobs must bind initiator, project, resource, action, required data version, job ID, and expiration. The worker verifies source and context before execution; expired decisions or missing mandatory signals must not default to allow.

**Verification:** test out-of-project references, modifying scope after queuing, invalid job sources, redelivery, and expired signals. Check what data is actually read, created, and returned.

Broad storage permissions on the worker do not make every message in the queue a valid request.

### 6.4. Decision expiration, caching, and revocation

**ZT-POLICY-01 — Versioned and bounded decisions.** PEPs must know the scope and policy version of decisions in use. In the scenario, cached decisions expire in at most 60 seconds and must not exceed remaining validity of the session, approval, or mandatory signals.

Cache keys must distinguish attributes affecting decisions, including subject, action, resource, scope, and relevant context. A decision for one document must not apply to another document.

**Verification:** test changing resource, action, project, policy version, and signal freshness while cached entries exist. Expired entries must not auto-renew from stale sources.

**ZT-REVOKE-01 — Bounding old permissions for new actions.** Within at most 5 minutes from when the permission management system receives a valid revocation decision, new requests and newly started jobs must not be granted under old permissions, even using existing sessions or tokens.

The scenario chooses to let already-accepted downloads finish within their initial scope. Residual risk of in-transit or received data is documented separately; this requirement must not be interpreted as an ability to recall already-downloaded copies.

**Verification:** revoke while jobs are queued and after files are created; test new requests with old sessions, check every PEP and update milestones. Measure end-to-end, not just cache TTL.

### 6.5. Observability and policy administration

**ZT-AUDIT-01 — Tracing critical decisions.** Reading Restricted documents, exporting, changing permissions, and creating or denying jobs must emit events with correlation ID, identity, relevant resource, action, timestamp, outcome, and policy version when relevant. Do not log tokens, entire documents, or unnecessary device data.

Permissions to edit or delete logs must be assigned separately. Senders must not spoof subjects using unverified data.

**Verification:** generate valid, denied, and failed event sequences; inspect logged data, correlation capability, and log-store permissions.

**ZT-ADMIN-01 — Protecting decision sources.** Only granted roles may alter identity sources, policies, verification keys, or admin rights. Changes must have rationale, versioning, appropriate approvals, and audit trails. Do not use shared admin accounts in place of traceable identities.

**Verification:** test unauthorized roles, out-of-scope policy changes, and publishing invalid versions. Check both direct admin paths and rollback mechanisms.

### 6.6. Recovery without restoring default permissions

**ZT-RECOVER-01 — Verifying state before reopening services.** After recovery, reconcile current permissions, revocations, cancellations, and expirations against valid policy sources before opening documents or re-running jobs. If basis is insufficient, do not automatically grant under old configurations.

**Verification:** restore a backup from before a revocation, cancellation, or project change; test old sessions, jobs, and download paths. Document current-state sources and conditions for reopening the service.

## 7. Allocating controls across the flow

An end-to-end property usually requires coordination across multiple places:

| Property | Coordinated work |
|---|---|
| Read only within scope | Identity source, permission source, resource metadata, PEPs at API and data paths |
| Signals remain valid | Providers, timestamps, caches, decisions, and consumption points |
| Worker stays within permissions | Job creator, scope binding, runtime policy checks, and storage rights |
| Timely revocation | Decision receipt, propagation, stale-decision expiration, and enforcement on all paths |
| Evidentiary trail | Component events, request correlation, and log-store protection |
| Recovery preserves policies | Dependency restoration, permission reconciliation, and pre-open checks |

Calling a remote PDP at every step is not mandatory. Local logic or time-bounded decisions can be used, provided authenticity, scope, freshness, and revocation compliance are proven.

Control layers relying on the same unverified attribute do not create independent protective layers.

## 8. Error handling and balancing with availability

### 8.1. Do not use "fail-open" as the default

If the system fails to fetch policy and allows all internal requests, the boundary loses effect precisely when dependencies have issues.

Specify behavior per situation:

| Situation | Response to define |
|---|---|
| Identity source unavailable | Which sessions still have sufficient basis to use, when to stop; do not invent identities or skip verification |
| PDP unavailable | Use only still-valid cached decisions within permitted scope; once expired, grant no new permissions under that decision |
| Device signal missing or stale | Do not treat as healthy; enforce action policy, including waiting, denying, or approved supplemental workflows |
| Revocation updates interrupted | Stop granting if committed revocation bounds can no longer be guaranteed |
| Resource metadata unverifiable | Do not treat resource as public or within caller's scope |
| Remote log destination failing | Apply durable logging fallback or restrict operations per policy; do not silently lose mandatory trails |
| Invalid policy version | Refuse to apply and handle drift; do not pick an arbitrary version |

A "fresh" cached decision can still be wrong if upstream sources are stale. Evaluate freshness across the entire source chain, not just cache duration at the PEP.

### 8.2. Designing to reduce disruption

Redundancy, policy distribution, local verification, bounded caching, and dependency recovery can be used. Evaluate each option for:

- Policy authenticity and versioning.
- Freshness of mandatory attributes.
- End-to-end revocation time.
- Behavior under network partitions.
- Observability of inconsistent states.
- Scope of functions still allowed to serve.

Not all functions need to stop together. For example, approved public documents may have a separate serving policy while reading Restricted documents lacking signals must be blocked.

### 8.3. Emergency access has its own boundary

An emergency procedure may be needed to restore the system. It must be designed beforehand rather than becoming a way to turn off all PEPs.

An illustrative specification:

> Only designated incident-response roles may activate emergency privileges via approved verification mechanisms. Each activation must bind to an incident ID, identity, rationale, resource set, and expiration timestamp. Privileges last at most 30 minutes, with audit trail and notification; an authorized person independent of the user must complete review within 24 hours of activation.

Verify authentication sources, auto-expiration, scope, and observability even when primary dependencies are unavailable. Emergency rights do not automatically permit bypassing all data limits or mandatory obligations.

### 8.4. Protecting admin paths and context sources

An unauthorized change to a policy or device-assessment source can corrupt many decisions at once. Thus, examine:

- Who can alter authoritative sources and verification configs.
- Who can publish, roll back, or delete policies.
- How configs differing from approved versions are detected.
- Whether an administrator can self-open permissions.
- Integrity, freshness, and accountability of signal sources.

Rolling back a policy must not restore revoked memberships or permissions merely because they existed in old state. Distinguish rolled-back configuration from current permission state.

### 8.5. Limiting context collection

Device, location, and behavioral signals can be sensitive data. Collect only attributes needed for policy, identifying controllers, authorized readers, and retention periods.

Do not attach full device telemetry to every request or every log. Appropriate references, attribute outcomes, and timestamps suffice as long as decision verification remains possible.

A "low risk" label or automated score also requires provenance, meaning, and limits. Do not use it as a blanket guarantee for all actions.

## 9. Verifying zero trust boundaries

### 9.1. Requirements and evidence matrix

| Scenario | Primary requirements | Required evidence |
|---|---|---|
| User on VPN reads out-of-project document | ZT-ID-01, ZT-AUTHZ-01 | Identity and object-permission check results, no grant by network location |
| Client self-asserts healthy device or export role | ZT-CONTEXT-01, ZT-AUTHZ-01 | Verified attribute sources and testing self-asserted values |
| Mandatory signal expires | ZT-CONTEXT-01, ZT-POLICY-01 | Source timestamps, decision expirations, and deny/wait behavior |
| Decision for document A reused for B | ZT-POLICY-01 | Cache key tests and resource/action bindings |
| Worker receives out-of-scope reference | ZT-DELEGATE-01 | Job contract, service rights, runtime context checks |
| Revoked permission still used via old session | ZT-REVOKE-01 | Timing measurements across all PEPs and newly started jobs |
| User enters store via another path | ZT-ENFORCE-01 | Store configs, identities, and direct-path testing |
| Unauthorized policy-source change | ZT-ADMIN-01 | Approvals, versioning, logs, and unauthorized-role testing |
| Recovery brings back old permissions | ZT-RECOVER-01 | Drills, current permission source, and testing old sessions/jobs |
| Cannot link decisions to actions | ZT-AUDIT-01 | Correlated event chains and relevant policy metadata |

The table is an illustrative plan, not a report that requirements have been met.

### 9.2. Testing both allows and denials

Blocking everything does not prove the system meets business needs. The plan must cover:

1. Authorized users receive exact documents and field sets.
2. Unauthorized users are blocked.
3. Read permissions do not turn into export or admin rights.
4. Missing or expired mandatory signals trigger policy-compliant responses.
5. Permission changes are not defeated by old sessions, tokens, or caches.
6. Admin, storage, and background paths create no undocumented exceptions.
7. Logs do not copy unnecessary sensitive content.
8. Recovery preserves current permission limits.

Test data and accounts need clear expected results. Use synthetic data and inspect actual returned content rather than looking only at UI messages.

### 9.3. Examining environment and scope

Evidence must record:

- Verified boundaries, actions, and resources.
- Identity, attribute, and policy sources used.
- Versions, configurations, expirations, and timestamps.
- Environment, identities, test data, and differences from production.
- Results, deviations, assumptions, and untested areas.
- Executor, reviewer, and follow-up decisions.

An API test does not automatically cover workers or admin tools. A report on the identity service does not prove document policies are configured correctly.

For high-consequence resources, consider independent review and deeper threat-driven testing. Assurance comes from reasoning and evidence, not from a "zero trust" label.

### 9.4. Conditions for conclusions

Conclude per requirement and scope:

- Substantiated with stated assumptions.
- Insufficient evidence.
- Not met.
- Needs re-verification due to changes.

If a path still allows out-of-scope access under temporary authorized acceptance, keep the technical result accurate. Risk acceptance does not turn that path into a proven compliant boundary.

## 10. Applying and maintaining across the system lifecycle

### 10.1. Rolling out with clear scope

A practical sequence:

1. Select specific target resources and actions.
2. Inventory subjects, identities, attribute sources, and access paths.
3. Document current policies, actual permissions, and network-based assumptions.
4. Describe boundaries, PEPs, decisions, and responsibilities.
5. Specify valid, denied, failure, permission-change, and recovery cases.
6. Choose mechanisms, prepare evidence, and verify within scope.
7. Monitor drift, business impact, and residual risk.
8. Expand once dependencies and operational capacity are understood.

Placing a new PEP while keeping broad legacy paths must be recorded as a transitional state with risk, owner, and deadline. Do not declare completion just for adding a gateway.

### 10.2. Assigning responsibilities

| Role | Typical responsibilities |
|---|---|
| Resource owner | Confirm purpose, classification, recipients, and protection requirements |
| Policy owner | Approve rules, attribute sources, and change conditions |
| Identity or signal source team | Maintain authenticity, freshness, and delivery interfaces |
| Application and platform teams | Enforce, manage service identities, configs, and failure behavior |
| Operations team | Monitor, handle drift, recovery, and emergency privileges |
| Verifier | Assess behavior, evidence, and limits |
| Risk authority | Decide on residual risk within delegated scope |

Roles can combine in small organizations, yet conflicts such as self-opening privileges or self-approving one's own changes must be addressed.

### 10.3. Events requiring re-evaluation

- New API, download path, integration, or replica.
- Changing identity, permission, device, or policy sources.
- Changing project, tenant, or classification models.
- Changing token, signal, decision, or cache expirations.
- Adding workers, service permissions, or asynchronous jobs.
- Changing log sources, admin configs, or recovery.
- Incidents or evidence invalidating an assumption.

Determine which evidence remains valid and what must be redone. Do not keep conclusions for a new path just because it sits on the same network or comes from the same dev team.

### 10.4. Monitoring indicators

Track:

| Indicator | Accompanying details to record |
|---|---|
| Access paths lacking suitable enforcement points | Resource, owner, and remediation plan |
| Decisions using expired sources or signals | Time source, blast scope, and action |
| Actual revocation time | Start timestamp, PEPs, and failure conditions |
| Service permission drift | Designed rights, actual rights, and approvals |
| Expired emergency privileges or exceptions | User, resource, expiration, and review outcome |
| Evidence invalidated after changes | Version, cause, and re-verification plan |

PEP counts or MFA-enabled account percentages reflect only part of the picture. They do not by themselves prove all boundaries are met.

## 11. Common mistakes

| Mistake | Consequence | Correction |
|---|---|---|
| Inside VPN means every action is trusted | Legitimate users or compromised processes have excessive scope | Check permissions per subject, resource, and action |
| Zero trust means dropping network controls | Unnecessarily widens reachability | Retain connectivity limits as an additional layer |
| Re-authenticating every packet | Hard to operate without clear objective | Choose events, expirations, and actions needing evaluation |
| Valid token equals full permission | Reading or operating out of scope | Separate authentication from authorization |
| One gateway is enough | Stores, workers, or admin create bypass paths | Inventory all impact paths and corresponding controls |
| Client self-asserts device posture | Signals are easily forged | Verify provenance and freshness |
| One decision serves all resources | Caching spreads permissions | Bind decision keys to influencing inputs |
| Internal workers are fully trusted | Service rights substitute for initiator rights | Bind authorization scope and validity |
| Missing PDP defaults to allow | Boundary vanishes during incidents | Specify caching, expiration, and degradation per policy |
| Collecting as much context as possible | Increases sensitive data and management burden | Collect only needed signals with permissions and retention |
| Rollback or recovery preserves old rights | Revoked permissions return | Reconcile current state before opening access |
| Zero trust label implies high assurance | Lacks basis per requirement | Argue and verify by scope and version |
| Logging means violations are blocked | Confuses detection with prevention | Keep purposes distinct and verify each layer |

## 12. Practice exercise

An internal portal has public documents, project documents, and Restricted documents. Employees access from office or remotely. Workers generate exports, while the support team holds temporary admin rights.

Tasks:

1. Identify subjects, resources, actions, and attribute sources for each flow.
2. Draw PEPs along with decision and policy-administration points.
3. Explain why office location or VPN is insufficient as permission basis.
4. Write policies for reading, exporting, administering, and background processing.
5. Specify required signal freshness, decision expiration, and revocation target.
6. Specify behavior when identity, policy, or device sources are unavailable.
7. Write tests for cross-project access, stale signals, post-revocation sessions, and direct store paths.
8. Add emergency privilege and old-backup recovery scenarios.
9. Build a traceability table from threats to boundaries, requirements, enforcement points, and evidence.

Self-check:

- Are any permissions granted merely for being "internal"?
- Are any attributes trusted solely because the client sent them?
- Do any decisions outlive their mandatory basis?
- Do workers use broad rights to execute out-of-scope requests?
- Are there paths lacking corresponding controls?
- Do conclusions state clearly what was verified and remaining limits?

Zero trust boundary has value when permissions are explicitly granted, bounded, and enforced on the actual path to resources. Designs must preserve those properties when permissions change, dependencies fail, and systems recover.
