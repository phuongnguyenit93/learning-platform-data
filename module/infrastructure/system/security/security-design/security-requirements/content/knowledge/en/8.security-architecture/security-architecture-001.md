# Security architecture requirement

## 1. What is a security architecture requirement?

A **security architecture requirement** is a requirement that defines the protection properties, constraints, and responsibilities that the system structure must satisfy. It affects how components are partitioned, how control points are placed, how permissions are granted, how data is managed, and how the system is operated.

For example:

> Every document read path must check tenant and object permissions before returning content; the browser must not have a storage access path that bypasses this decision.

The requirement above simultaneously affects the API, business services, file storage, service identities, and access configuration. A check in the user interface is not enough to satisfy it.

In security design, the required chain of work is:

**Objectives and assets → threat scenarios → architecture requirements → design decisions → control allocation → verification evidence.**

This lesson helps you:

- Identify security requirements that have architectural significance.
- Distinguish requirements from mechanisms, design decisions, and deployment configurations.
- Write requirements with clear scope, failure conditions, and measurable criteria.
- Allocate responsibilities across components while preserving end-to-end protection properties.
- Link requirements to risks, architecture, testing, and operations.

The identifiers, scenarios, and timeframes in this lesson are hypothetical for illustration. They must be evaluated against business needs before being applied.

## 2. Distinguishing objectives, requirements, decisions, and configurations

| Element | Question | Example |
|---|---|---|
| Security objective | What needs to be protected? | Prevent one enterprise from reading another enterprise's documents |
| Threat scenario | What could break the objective? | A user changes a document ID or uses a direct download path |
| Security requirement | What must the system do and when is it considered met? | Check identity, tenant, and object permissions before every read |
| Architecturally significant requirement | What properties must structure and coordination guarantee? | Every access path, including background jobs and recovery, must preserve the same permission scope |
| Architectural decision | Which structural approach is chosen to satisfy it? | Policy from an authoritative source, enforced at the API and worker |
| Mechanism | By what method is the decision implemented? | Role-based, attribute-based, and object-scoped permission checks |
| Configuration or code | How is it concretely represented in implementation? | Service identity permissions, storage rules, and check points in code |
| Evidence | Why is there confidence the requirement is met? | Behavioral testing, configuration verification, and alternative-path review |

Not every architecture requirement is a "non-functional" statement. A functional rule such as "only assigned personnel may approve" can affect identity, state, storage, and transactions across multiple components.

Conversely, naming a product or mechanism is not by itself a complete requirement. "Use a gateway", "enable encryption", or "have logs" still requires explaining scope, behavior, authoritative sources, and how to verify.

### 2.1. When is a requirement architecturally significant?

A requirement usually needs to be handled at the architecture level if it:

- Affects multiple components or multiple teams.
- Crosses trust, tenant, or organizational boundaries.
- Changes how permissions and data are partitioned.
- Requires coordinating state, timing, or dependency failures.
- Creates major operational, recovery, or deployment constraints.
- Would require significant structural changes if discovered late.
- Carries high impact or requires a high level of evidence.

For example, revoking permissions within 5 minutes can affect caches, tokens, queued jobs, download APIs, and policy publishing. It cannot be handed off solely to a permission-management screen and considered done.

### 2.2. Avoiding overly vague descriptions or locking in technology too early

A good requirement needs to be clear enough to verify while allowing evaluation of suitable options.

| Insufficient phrasing | Clarification |
|---|---|
| The system must be secure | State the assets, unauthorized actions, and properties that must hold |
| Must use a firewall | State the allowed connection paths, identities, and operations that must be blocked |
| Must use encryption | State the data, transit, storage, key usage permissions, and applicable mechanism profile |
| Must use an authorization service | State consistency, policy source, enforcement points, and handling when no decision is available |
| Must have redundancy | State failure scenarios, recovery objectives, and criteria for resuming business operations |

A technology can be a valid constraint if the organization already has a mandatory basis for it. In that case, document the constraint's source, rationale, and impact instead of presenting it as a security objective in itself.

## 3. Inputs for forming architecture requirements

### 3.1. Assets and data classification

It is necessary to know what data is protected, who owns it, and where it goes:

- Primary data, metadata, and derived data.
- Logs, exports, replicas, and test environments.
- Identities, credentials, and keys.
- Configurations, permission policies, and recovery information.

Disclosure sensitivity does not replace integrity and availability assessment. Public documents may still need strict control over who can modify them and the ability to restore the correct version.

### 3.2. Data flows, identities, and trust boundaries

An architectural model must answer:

- Who sends the request and which source verifies identity?
- Which components use user permissions and which use service permissions?
- Which tenant and object does the data belong to?
- Where is data interpreted, copied, or passed into broader permissions?
- Which components can change policies or read directly?
- Are there bypass paths through storage, support tools, or recovery?

Being on the same internal network does not automatically create the same trust level. A file in internal storage can still be untrusted input if it originated from a user.

### 3.3. Threats and paths to consequences

Requirements need to connect to meaningful scenarios:

> A user in tenant A changes an object ID; if the API only checks login, tenant B's data may be returned.

From that scenario, the requirement is not merely "authentication is needed". Authorization is needed over action, tenant, object, and output, at all paths that can actually serve data.

Similarly, if a worker can parse user-submitted files, the architecture must consider resource permissions, processing limits, connectivity capabilities, and impact when the parser encounters errors.

### 3.4. Business, operational objectives, and applicable obligations

Other inputs include:

- Acceptable levels of disruption and data loss.
- Timeframes for permission revocation, response, and incident handling.
- Retention, deletion, and sharing-scope requirements.
- Customer commitments and practical obligations.
- Operational capability, team capacity, and resources.
- Assurance level required before a release decision.

An architecture that only works when all dependencies are healthy is insufficient. Failures, changes, incidents, and recovery must also be considered.

## 4. How to specify a security architecture requirement

### 4.1. Minimum components

| Component | Content |
|---|---|
| ID and purpose | Requirement identifier and the risk to address |
| Scope | Data, actions, components, environments, and users |
| Condition | Event or state that activates the requirement |
| Mandatory behavior | What must happen or must be prevented |
| Constraints | Limits on permissions, paths, time, data, or resources |
| Error handling | What happens when identity, policy, logs, or dependencies are missing |
| Responsibilities | Who implements, operates, approves, and verifies |
| Pass criteria | Observable results to reach a conclusion |
| Evidence | Design, configuration, tests, or drills to retain |
| Assumptions and limits | Conditions that must hold and areas not covered by the requirement |

A phrasing template:

> For [asset and scope], when [condition], [system or role] must [behavior]. The limit is [permissions, paths, time, or threshold]. When [failure], it must [response]. Verify by [method], passing when [result].

### 4.2. Quality scenario descriptions

Scenario-based writing helps clarify architectural properties:

| Element | Example |
|---|---|
| Stimulus source | A user with a valid session whose permissions have been revoked |
| Stimulus | Sends a document read request using the old session |
| Environment condition | Service is running with a permission cache |
| Affected scope | Read API, download API, and related enforcement points |
| Response | Do not grant new reads under the revoked permission |
| Measure | Within at most 5 minutes from when the permission management system receives a valid decision |

The 5-minute interval is an example. The entire path of decision propagation, policy updates, caches, and enforcement must be measured. Setting a cache TTL below 5 minutes does not by itself prove the end-to-end requirement is met.

### 4.3. Distinguishing mandatory requirements from adjustment decisions

Mandatory requirements must have a clear source and criteria. If an adjustment is needed, the deviation, risk, plan, and authorized approver must be recorded.

Risk acceptance does not turn an unmet requirement into a met one. Target levels after implementation must also be distinguished from verified results.

## 5. Illustrative scenario: multi-tenant document management

### 5.1. Context and objectives

The system allows multiple enterprises to store, read, and process documents. Each enterprise is a **tenant**. Users can upload files, view metadata, and request background analysis jobs.

The document set **DOC-ARCH-001** may contain sensitive information. Data owners confirm the purpose, authorized users, and output scope. Application, platform, and operations teams hold technical responsibilities as assigned.

Protection objectives:

- Users only read or modify documents within their granted scope.
- Background jobs do not use service permissions to exceed business permissions.
- File contents do not cause the worker to behave outside design.
- Logs, replicas, and recovery do not create broader access paths.
- When failures occur, the system preserves permission boundaries and recovers within approved targets.

### 5.2. Component relationship diagram

```mermaid
flowchart TB
    U["User"] --> A["Document API"]
    A --> I["Identity source"]
    A --> P["Policy and permission source"]
    A --> D[("Metadata store")]
    A --> F[("File store")]
    A --> Q[("Queue")]
    Q --> W["Analysis worker"]
    W --> P
    W --> F
    W --> D
    A --> L[("Audit log store")]
    W --> L
    D --> B[("Backup")]
    F --> B
```

Arrows represent primary usage or data-transfer relationships. The diagram does not replace a detailed DFD, deployment diagram, or administrative-path model; those artifacts must add response directions, identities, data, and corresponding boundaries.

The illustrative design chooses file access through an API with permission checks. If another download mechanism is used, such as a link carrying temporary download permissions, that path's scope, expiration, forwardability, and revocation must be specified separately.

### 5.3. Distinguishing operational planes

| Operational plane | Content | Risks to watch |
|---|---|---|
| Data processing | Reading, writing, downloading files, searching, and background jobs | Returning wrong tenant, extra fields, improper input handling |
| Protection control | Identities, policies, permissions, keys, and security configurations | Changing authoritative sources, opening permissions, or disabling controls |
| Administration and operations | Deployment, support, backup, recovery, and incident handling | Privileged access paths bypassing normal limits |

An account that only needs to operate a worker does not inherently need to modify policies, manage keys, or delete logs. Operational planes may reside on the same platform, but responsibilities and permissions must still be separated.

## 6. Illustrative architecture requirement set

### 6.1. Identity and authorization

**AR-ID-01 — Distinct identities for users and services.** Every protected operation must be bound to a verified identity. APIs, workers, and administrative components use identities with separate scopes; do not share a single administrative credential across all components. Permission administration operations must use personal identities and multi-factor authentication per scenario policy.

**Allocation points:** identity source, API, worker, platform configuration, and administrative paths.

**Verification:** test sessions missing conditions, wrong-scope identities, and service permissions on unauthorized resources. Verify permissions in configuration as well, not just UI flows.

**AR-AUTHZ-01 — Control every access path in scope.** Every read, modify, search, download, or job-creation operation must check subject, action, tenant, object, and related dataset from an authoritative source. Permission to call a function does not inherently include permission over all objects.

**Allocation points:** API, business services, worker, storage policies, and alternative access paths.

**Verification:** use hypothetical accounts and tenants; swap object IDs, mix tenants in batch requests, test extended relationships and direct paths. No out-of-scope data is returned or modified.

### 6.2. Policies and permission changes

**AR-POLICY-01 — Consistent and versioned policy source.** Enforcement points must use policies published from an authoritative source with version and scope. Client-asserted permissions or tenants must not be used as the sole basis.

When a valid decision cannot be verified, do not default to allow. The scenario allows using cached policy for up to 60 seconds from a valid confirmation; expired caches must not auto-renew with stale state.

**Verification:** disconnect the policy source in a test environment, use expired entries and wrong versions. Compare actual decisions at each enforcement point.

**AR-REVOKE-01 — End-to-end bounded revocation.** Within at most 5 minutes from when the permission management system receives a valid revocation decision, all new requests and newly started jobs in scope must no longer be granted under the old permission, including when using existing sessions or tokens.

**Verification:** measure from receipt timestamp to behavior at the API, worker, and download paths; test caches, queued jobs, and update-propagation failures.

Policies for in-flight jobs or already-started download streams must be specified separately by business needs. This requirement must not be interpreted as the ability to recall data that has already reached a recipient.

### 6.3. Component isolation and resource limits

**AR-ISOLATE-01 — Limit worker permissions and impact.** The worker only has read, write, and connection permissions necessary for the authorized job; it has no permission to change policies, administer the log store, or read out-of-scope secrets. File contents must not specify commands or resource targets outside design.

In the scenario, each analysis job is limited to 60 seconds of processing and 256 MiB of memory. Exceeding limits must stop or reject with a clear status without allowing other jobs to escalate privileges.

**Verification:** use hypothetical inputs exceeding limits, attempt to access ungranted resources, and observe blast radius. Also verify typical valid inputs still process normally.

Resource limits do not by themselves prove a parser is safe. They must be combined with least privilege, only actually needed features, and component management.

**AR-NET-01 — Only allowed access paths exist.** The file store and metadata store only accept operations from designed identities and connection paths. Users have no direct access path bypassing permission checks. Administrative permissions must not be granted merely because a component resides on an internal network.

**Verification:** test paths from user devices, API, worker, and administrative tools; compare connection configurations with identity permissions. A correct network layer does not replace data-permission checks.

### 6.4. Data, keys, and replicas

**AR-DATA-01 — Limit outputs and protect the full scope.** The API and worker only produce outputs according to the allowed field set. New fields in the storage model do not automatically appear in responses, reports, or logs. Temporary files, indexes, read replicas, exports, and backups must have corresponding classification, owners, and handling requirements.

**Verification:** add a hypothetical field not approved for output, check relational data and receiving destinations. Cross-check the flow inventory against actual configurations.

**AR-CRYPTO-01 — Protect data together with key usage permissions.** Transit, storage, and backups in scope must use encryption mechanisms according to the approved design profile. The profile must define the mechanism, configuration, destination verification method, key management location, using identities, and recovery plan.

Storage administration permission does not inherently include permission to read plaintext data if not granted. Secret material must not be written into public source code, logs, or asset records.

**Verification:** check configurations and permissions, test identities not authorized to decrypt or not meeting connection conditions; check replicas as well.

### 6.5. Logging and privilege changes

**AR-AUDIT-01 — Cross-component audit trail.** Access decisions, jobs, and privilege changes must include correlation ID, identity, tenant from a trusted source, action, appropriate object, timestamp, outcome, and policy version when relevant. Do not log tokens, entire files, or unnecessary private data.

Permissions to read, write, modify, and delete logs must be assigned. Privilege expansion operations must not confirm success before a durable audit trail exists. If the remote collector is unavailable, an approved plan must be used or privilege expansion rejected; emergency revocation flows must have a plan that does not depend entirely on a remote log destination.

**Verification:** generate valid, denied, and failed events; check prohibited data, log-store permissions, and behavior when log collection is unavailable. Test privilege expansion and revocation separately.

### 6.6. Recovery preserving protection properties

**AR-RECOVER-01 — Recover business operations and correct policies.** In the approved scenario, the RPO target is at most 15 minutes and RTO is at most 4 hours. Perform verification quarterly and after major changes affecting recovery.

Before opening access, verify integrity, valid policy source, current permissions, revocation decisions, cancellation states, and data with deletion decisions. If evidence is insufficient, do not automatically open under old state.

**Verification:** recover in an isolated environment, measure data and end-to-end time, test revoked permissions and old jobs; record results and dependencies.

RPO is the acceptable data rollback level. RTO is measured from the moment an incident renders the selected business function unavailable until that function operates and passes acceptance checks.

The design must define how dependencies such as keys, identities, and configurations are bootstrapped. Do not let data recovery be possible only via a secret located inside the yet-undecrypted data itself.

## 7. Allocating requirements while preserving end-to-end properties

An architecture requirement can be decomposed into multiple component requirements. Ensure their composition actually satisfies the original requirement.

| End-to-end requirement | Component work | What to verify when combined |
|---|---|---|
| No cross-tenant reads | API identifies subject; policy defines scope; service filters objects; store limits read paths | No other path returns data before or outside the decision |
| Revocation within 5 minutes | Decision issuance, update propagation, cache expiration, checks at API and worker | Total time and failure branches meet the limit |
| Worker stays within scope | API binds job; queue restricts producer; worker checks; store enforces permissions | Metadata cannot be altered to expand permissions |
| Accurate audit trail | Components emit events; collection system is protected; operators have correlation | Chain can be linked and log-loss cases are handled |
| Safe recovery | Data backup; dependency restoration; policy reconciliation; business verification | Does not reactivate permissions, files, or jobs contrary to current state |

Each piece of work needs an owner, interface, and evidence. Do not merely write "API and platform share responsibility" without work boundaries.

A shared mechanism also requires centralized impact assessment. A failing policy source can affect many functions; the architecture needs defined resilience, monitoring, and degradation behavior.

## 8. Evaluating options and recording architectural decisions

### 8.1. One requirement can have multiple options

For example, AR-AUTHZ-01 does not inherently mandate a single product or service. Options to consider include:

| Option | Points to evaluate | Required evidence |
|---|---|---|
| Permission logic in each component | Low latency, but risk of policy drift and missed paths | Consistency, version management, and enforcement-point coverage |
| Centralized permission decision service | Easier policy-source management, but creates runtime dependency | Availability, latency, failure behavior, caching, and revocation |
| Centralized policy source, distributed enforcement | Balances management and enforcement points, but requires distribution control | Authenticity, versioning, update latency, and stale-copy handling |
| Additional limits at the data store | Increases ability to prevent bypass paths, but depends on data model and identity | Protection scope, special permissions, and interaction with application logic |

Options can be combined. Checking only at the gateway is usually insufficient if the gateway lacks the basis to determine object-level permissions or if other paths to data exist.

Similarly, multi-tenant data can be organized in shared stores or separated at different levels. Decisions must weigh isolation risks, operations, recovery, administrative permissions, and provability rather than relying solely on a slogan about separation.

### 8.2. Balancing security with availability and operations

Several trade-offs must be stated explicitly:

- Network permission checks on every request increase dependencies and latency.
- Permission caching supports availability but creates a window where stale permissions remain valid.
- Strong isolation can increase the number of identities, configurations, and operational tasks.
- Detailed logs support investigation but can create copies of sensitive data.
- Overly broad failure controls can halt unrelated functions.

The design must preserve mandatory requirements and choose bounded behavior. For example, when the permission source is unavailable, only still-valid cached decisions may be used per approved policy; do not open all data just to keep the service running.

For approved public content, a separate cache-serving policy may exist. Do not extrapolate from that case to allow returning protected data when evidence is missing.

### 8.3. Architecture decision record

A short decision record can be used:

```text
Decision ID: ADR-SEC-001
Problem:
    Keep document read permissions consistent across API, worker, and storage.

Related requirements:
    AR-AUTHZ-01, AR-POLICY-01, AR-REVOKE-01, AR-NET-01.

Chosen option:
    Authoritative, versioned policy source;
    enforcement at relevant data access points;
    caching within the stated expiration;
    storage opens no direct path to users.

Rationale:
    Decisions are needed per object and tenant,
    while controlling dependencies and revocation time.

Considered options:
    Check only at gateway;
    independent permission logic without a consistency mechanism.

Consequences:
    Policy version management is required,
    along with verification of alternative paths, failures, and update times.

Assumptions:
    The access-path inventory and permission source are maintained.

Required evidence:
    Permission, failure, caching, and revocation tests;
    storage configuration reconciliation and design review.

Review triggers:
    New download path, tenant-model change,
    policy-source change, or caching-mechanism change.
```

This is an example of record content, not a conclusion that the option has been implemented or verified.

## 9. Verifying architecture requirements

### 9.1. Traceability table

| Risk or objective | Requirement | Enforcement point | Primary evidence |
|---|---|---|---|
| User reads another tenant's document | AR-ID-01, AR-AUTHZ-01 | API, service, storage, and download path | Identity, object, tenant, and configuration tests |
| Old permissions persist too long | AR-POLICY-01, AR-REVOKE-01 | Permission source, distribution, cache, API, worker | Timestamps and behavior after revocation, including under failures |
| Worker uses broad permissions or affects other jobs | AR-ISOLATE-01 | Identity, execution environment, and resources | Out-of-scope permission tests, inputs exceeding limits |
| Storage accessed bypassing API | AR-NET-01 | Connectivity, storage policies, and identities | Direct-path, service-permission, and admin-permission tests |
| Data appears in unintended outputs | AR-DATA-01 | Response contracts, worker, logs, and replicas | Field, relational-data, and destination checks |
| Stored data read without permission | AR-CRYPTO-01 | Storage, transit, and key usage permissions | Configuration, testing identities not authorized to decrypt |
| Missing audit trail or untraceable privilege change | AR-AUDIT-01 | Log-emitting components, log store, admin flows | Event chain, log permissions, and collector-loss scenarios |
| Recovery revives old permissions or data | AR-RECOVER-01 | Backups, dependencies, policies, and service-opening process | End-to-end drill, data, timing, and current permissions |

This matrix helps spot requirements lacking an enforcement point or evidence. It does not by itself replace verification activities.

### 9.2. Selecting methods by property

- **Design review:** examine boundaries, assumptions, alternative paths, and responsibility allocation.
- **Configuration inspection:** confirm permissions, connection paths, expirations, keys, and protection mechanisms.
- **Behavioral testing:** confirm valid cases, unauthorized cases, failures, and state changes.
- **Integration testing:** verify components compose properly, especially end-to-end permissions and timing.
- **Drills:** verify recovery, coordination, and conditions for reopening the service.
- **Operational observation:** detect configuration drift, overdue tasks, and invalidated assumptions.

A unit test can prove a function handles selected inputs. It does not by itself prove production configurations, service identities, and bypass paths satisfy the requirement.

### 9.3. Cases to test

For the document scenario, the plan must include:

1. Authorized users reading, modifying, and processing their own documents.
2. Users in another tenant, with read-only permissions, or whose permissions were revoked.
3. Batch APIs, search, download paths, and direct storage paths.
4. Queued, running, redelivered jobs, and jobs with modified references.
5. Unavailable policy, expired cache entries, and invalid versions.
6. Unavailable log destination during privilege expansion or revocation.
7. Worker exceeding resources or attempting to use ungranted permissions.
8. Recovery from a state prior to revocation, cancellation, or deletion.

All verification must have authorized scope, test data, and expected results. Use appropriate synthetic data instead of putting real sensitive data into reports.

### 9.4. Conclusions and assurance levels

Conclusions should distinguish:

| Outcome | Meaning |
|---|---|
| Substantiated within scope | Evidence supports the requirement on the stated version, environment, and assumptions |
| Insufficient evidence | Cannot conclude, even if no violation was observed |
| Not met | Deviation from mandatory criteria exists |
| Re-evaluation needed | Changes have invalidated the relevance of existing evidence |

High-impact boundaries generally require higher coverage, depth, and independent review. If labels like low, medium, and high assurance are used, the organization must define corresponding evidence; an assurance-level label does not substitute for records.

Do not use results from one path or one tool to conclude the entire architecture is secure. Limitations must feed into release decisions and residual risks.

## 10. Maintaining requirements across the development lifecycle

### 10.1. Version and responsibility management

Maintain links among:

- Requirements and their originating sources.
- Threat models, data, and boundaries.
- Architecture decisions.
- Components, configurations, and implementing teams.
- Verification plans, results, and deviations.
- Acceptance decisions with validity conditions.

Business owners confirm objectives and impacts. Architects and engineering teams analyze options. Operational control owners maintain practical conditions. Authorized decision-makers decide on residual risk.

### 10.2. Change impact analysis

Changes requiring re-examination include:

- Adding an API, store, index, output, or provider.
- Changing the tenant model, identity, or permission mechanism.
- Changing cache, token, or revocation expirations.
- Adding asynchronous processing, parsers, or worker permissions.
- Changing log, key, backup, or recovery configurations.
- Changing download paths or granting support-admin permissions.
- Incidents or evidence invalidating assumptions.

A new download path can render AR-AUTHZ-01 and AR-NET-01 insufficiently evidenced. A key change can affect both AR-CRYPTO-01 and AR-RECOVER-01.

Impact analysis must identify which evidence remains usable and which must be redone. There is no need to repeat every activity without cause, but old conclusions must not be kept for changed parts.

### 10.3. Observing operational drift

Indicators to monitor include:

| Indicator | Meaning to clarify |
|---|---|
| Access path missing from the model | A requirement or enforcement point may be missing |
| Actual permissions differ from design | Confirm whether the change is valid or a drift |
| Revocation time exceeds target | Inspect the entire update chain and caches |
| Missing or unlinkable logs | Investigation evidence and observability assumptions are affected |
| Recovery fails criteria | Requirements, design options, or dependencies need adjustment |
| Expired exceptions | Decision can no longer serve as basis to continue |

Metrics need scope, denominator, measurement source, and an owner. The number of written requirements does not by itself reflect the architecture's compliance.

## 11. Common mistakes

| Mistake | Consequence | Correction |
|---|---|---|
| Naming a tool instead of a requirement | Unclear what the tool must protect | Write behavior, scope, failure handling, and pass criteria |
| Writing requirements only per component | End-to-end properties are missed | Decompose and verify composition |
| Gateway handles all authorization | Misses object data or paths bypassing the gateway | Place controls where sufficient basis exists and cover all paths |
| Internal means no verification needed | Compromised service or valid account exceeds scope | Separate identity from action permissions |
| One shared admin identity | Hard to limit permissions and trace actions | Issue separate identities, scopes, and responsibilities |
| Cache TTL equals revocation target | Ignores propagation and processing time | Measure end-to-end, test failures and stale entries |
| Encryption is enough | Over-privileged users still read plaintext | Combine data permissions, keys, and output limits |
| Log as much as possible | Creates copies of sensitive data | Log structured events with only necessary data |
| Dependency failure defaults to allow | Loses protection boundaries during incidents | Define failure and degradation behavior per function |
| Having backups satisfies recovery | Missing keys, policies, or business checks after restore | Run drills measuring data, time, and permissions |
| Design approval means requirements are met | No evidence of actual implementation | Trace to configurations, tests, and operations |
| Risk acceptance marks requirement as met | Record misrepresents reality | Keep deviations, exceptions, and decisions separate |
| Changing architecture while keeping old evidence | Conclusions are no longer valid | Perform impact analysis and re-verify |

## 12. Practice exercise

A system allows employees to upload records, search documents, and request workers to generate previews. Data belongs to multiple units, with some published and some restricted to authorized groups.

Tasks:

1. Identify assets, owners, data flows, and trust boundaries.
2. Write three scenarios covering out-of-scope reads, worker privilege escalation, and restoring stale policies.
3. Specify at least one requirement each for identity, authorization, data, logging, and recovery.
4. For each requirement, document failure conditions and pass criteria.
5. Allocate requirements to components along with accountable owners.
6. Compare two permission enforcement options, stating dependencies and trade-offs.
7. Write a short architecture decision record with assumptions and review triggers.
8. Build a traceability table from risks to requirements, decisions, enforcement points, and evidence.
9. Describe the impact of adding a direct download path from storage.

Self-check:

- Can requirements be verified without guessing the author's intent?
- Does any component hold broader permissions without business constraints?
- Have all relevant data paths and recovery states been considered?
- Is behavior clear when policy, logs, or keys are unavailable?
- Are conclusions bounded by version, environment, and evidence?

Security architecture requirements provide the foundation for technical decisions to jointly protect an objective. When scope, responsibilities, failure behavior, and evidence are clearly connected, teams can implement, verify, and maintain security properties across the system.
