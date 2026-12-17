# Preparing a Security Design Review

A system can pass code review and functional testing yet still carry architectural flaws from the very beginning: a service using an administrative database account, client tokens forwarded across multiple services without permission checks at the point of use, sensitive data passing through a queue with no retention policy, or a fallback mechanism that automatically opens access when the authentication service encounters an error. These issues are difficult to fix once real data, multiple integrations, and thousands of users are already in place.

A **security design review** is the activity of examining a proposed design or an architectural change to identify assets that need protection, trust boundaries, attack paths, assumptions, and decisions that could create risk before the cost of change becomes high. **Preparing a security design review** is the work of turning an initial idea into a sufficiently clear set of information so participants can inspect it and make evidence-based decisions rather than relying on gut-feel discussions.

In the **Design review** chapter of the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module, this lesson focuses on how to prepare a high-quality review by applying least privilege, secure defaults, defense in depth, failing securely, identifying trust boundaries, and minimizing the attack surface. You do not need to build overly long documents; you need the **right information**, the **right participants**, and the **right risk questions**.

## 1. Learning Objectives

After this lesson, learners can:

1. Determine when a security design review is needed and choose the timing for the review before a critical decision is locked in.
2. Prepare the scope, security objectives, assets, data, actors, trust boundaries, and data-flow diagrams for an architectural change.
3. List assumptions, dependencies, security requirements, abuse cases, and failure scenarios as inputs for threat modeling.
4. Describe architectural alternatives, residual risks, and trade-offs across security, availability, operations, and cost.
5. Organize documentation, evidence, and questions for participants; distinguish review conclusions from risk acceptance decisions.
6. Complete a readiness checklist before the review session and turn conclusions into action items with owners and verification criteria.

## 2. What Does a Security Design Review Check?

The goal is not to prove that the system is "100% secure," nor is it to try to add as many security tools as possible. The review evaluates **whether the design satisfies the defined security objectives against plausible abuse scenarios**, while clarifying limitations and residual risks.

| Review question | Required input to prepare | Example expected outcome |
| --- | --- | --- |
| What are we protecting? | Inventory of assets, data, business workflows, and impact levels | Know which customer data must not be exported across tenants |
| Against whom, and against what? | Actors, attacker capabilities, abuse cases | Do not consider only well-meaning users making accidental mistakes |
| Where are the trust boundaries? | Component diagram, data paths, permissions, and network topology | Distinguish client, gateway, worker, data stores, and third-party partners |
| What permissions are granted? | IAM, roles, service identities, API actions | Prove that the worker does not need database admin privileges |
| What is the default behavior on failure? | Timeout, fallback, retry, and stale-cache behavior | Do not turn a PDP error into `ALLOW` |
| Is there defense in depth? | Independent enforcement points | Hiding a UI button does not replace API authorization |
| How can it be proven? | Planned tests, telemetry, runbooks, and acceptance criteria | Cross-tenant scenarios are denied at both API and worker |
| Who accepts the risk? | Decision log, owner, expiration, and conditions | Exceptions are approved by the proper authority |

Design review complements, and **does not replace**, other activities:

- **Code review:** inspects concrete code changes, logic bugs, and maintainability.
- **Security testing:** tests controls that have already been implemented.
- **Threat modeling:** structured analysis of actors, abuse actions, and attack paths; often a core component of a design review.
- **Compliance/privacy review:** checks applicable policies, obligations, and data processing conditions.
- **Operational readiness:** verifies monitoring, incident response, recovery, and post-deployment governability.

A good review session must produce **concrete, actionable, and verifiable decisions**, not merely a note saying "security reviewed this."

## 3. When Should a Review Be Initiated?

It should start while it is still possible to change architectural boundaries without rewriting a large portion of the system. High-priority triggers include:

- Exposing new APIs or access paths from the Internet or external partners.
- Adding new types of personal data, financial information, secrets, or sensitive data.
- Changing the authentication, authorization, session management, encryption key, or multi-tenancy model.
- Migrating from a monolith to microservices, or adding queues, workers, caches, CDNs, read replicas, or analytics systems.
- Using new libraries, SDKs, plugins, AI models, or third-party services at critical data boundaries.
- Changing IAM permissions, deployment pipelines, network configurations, or execution environments.
- Adding mechanisms for sharing, data export, self-service permission granting, administrative privileges, or emergency accounts.
- Changing data states with hard-to-reverse consequences: bulk deletion, money transfers, key issuance, or ownership transfer.
- Implementing fallback/bypass mechanisms or changing policies during incident situations.

A change with very few lines of code can still create a major impact when it sits at a **central control point**. For example, switching `authorizationRequired` from `true` to `false` is just one line, yet its review priority is far higher than typical UI changes.

### 3.1. Classifying Reviews by Risk

| Change level | Indicators | Suggested preparation level |
| --- | --- | --- |
| Low | UI changes that add no data/permissions and do not alter boundaries | Short checklist-based review and recorded rationale |
| Medium | Adding internal endpoints, schema changes, event flows, narrow service permissions | Flow diagram, abuse cases, policy, test plan |
| High | Sensitive data, new partners, authz, keys, data export, multi-tenancy | Threat model, alternatives, multi-role critique, evidence/guardrails |
| Emergency | Patching an actively exploited vulnerability or containing an incident | Focused review of critical invariants and post-incident follow-up per approved process |

This grouping is illustrative. Organizations need to define criteria based on **consequences and the degree of boundary change**, not solely on the implementing team's title or pull request size.

## 4. Define Scope and Objectives Before Drawing Diagrams

A review lacking clear scope boundaries often turns into an endless discussion. In the input documentation, state:

1. **What is changing:** which features, services, integrations, storage, or permission-granting mechanisms are being added or modified?
2. **What is not changing:** which neighboring systems serve only as context, and which assumptions must be verified rather than re-reviewing the entire platform?
3. **Who uses it:** which users, staff, workloads, tenants, and partners?
4. **Which assets are affected:** data, money, permissions, configuration, availability, logs, or reputation?
5. **Which decisions need to be made:** choosing architecture A vs. B, confirming boundaries, approving rollout conditions, or requiring changes?
6. **Success and failure criteria:** which security invariants must not be broken?

Example:

> Scope: add an asynchronous worker flow for generating customer reports for enterprise tenants. The review covers the job creation API, queue, data authorization, worker, object storage, download link, and deletion workflow. It excludes redesigning the IdP, but must confirm how the API and worker verify identity and permissions.

**Out of scope** does not mean ignoring relevant dependencies. If the IdP is outside the project yet supplies the `tenant_id` attribute, the documentation must clearly state its source, assurance level, outage behavior, and who verifies that assumption.

## 5. Prepare an Asset Inventory and Data Classification

Security assets are anything of value that requires confidentiality, integrity, or availability—not just database tables. An authorization bug can compromise **balance integrity**, a faulty logging system can destroy **investigative capability**, and a worker orchestration failure can eliminate **service availability**.

| Asset | Priority attributes | Consequence of failure | Owner to identify |
| --- | --- | --- | --- |
| Customer profiles | Confidentiality, privacy, strict tenant scope | Data leakage, processing outside intended purpose | Data owner / product |
| Order status | Integrity, availability | Orders tampered with, fraud | Transaction business owner |
| Sessions and signing keys | Confidentiality, integrity | Account takeover, session forgery | Identity/security |
| Permission policies | Integrity, freshness | Privilege escalation, stale allow | AuthZ owner |
| Release artifacts | Integrity, provenance | Substituted code deployed to production | Platform/release |
| Security audit | Integrity, sufficiency for investigation | Inability to trace unauthorized actions | Security/operations |

### 5.1. Data Must Be Described Across Its Lifecycle

For each relevant data type, document at least:

- Where is it collected, who provides it, and what is its intended purpose?
- Which APIs, queues, event buses, or third parties does it traverse?
- Where is it stored across databases, object storage, caches, indexes, logs, and backups?
- Which actors/workloads need to read, modify, export, or delete it?
- What are the retention periods, deletion requirements, recovery needs, or processing location restrictions?
- Is the data pseudonymized, aggregated, or encrypted with which keys; who has permission to decrypt it?

Never assume that data in a `trace`, file metadata, or a `dead-letter queue` is non-sensitive. The design must account for auxiliary data and copies created outside the primary flow.

## 6. Prepare Architecture Diagrams at Two Levels

### 6.1. Context Diagram

At the first level, represent human actors, external systems, and major components so everyone shares a common vocabulary on scope and responsibilities.

```mermaid
flowchart LR
    U[Tenant User] --> W[Web Application]
    W --> API[Business API]
    API --> ID[Identity Provider]
    API --> AZ[Authorization Service]
    API --> DB[(Business Data)]
    API --> Q[Job Queue]
    Q --> WK[Processing Worker]
    WK --> OBJ[(Object Storage)]
    API --> AUD[(Audit Store)]
    WK --> AUD
    EX[External Partner] <-->|Controlled API contract| API
```

A context diagram is **insufficient** if it does not indicate which components reside on public vs. internal networks, which data stores are tenant-scoped, which service accounts hold what permissions, and which paths traverse third parties.

### 6.2. Data-Flow Diagram with Trust Boundaries

The detailed version needs to show:

- **Entry points:** Internet, uploads, webhooks, message queues, admin tools, scheduled jobs.
- **Trust boundaries:** client → server, service → service, tenant A → tenant B, app → cloud provider, runtime → secret manager, production → analytics.
- **Data in transit:** data types, sensitivity, schema, identifier fields, storage locations.
- **Identity evidence:** tokens, workload identities, mTLS, webhook signing mechanisms, source of permission attributes.
- **Decision and enforcement points:** PEP/PDP, input validation, size limits, quotas, object-level authorization checks.
- **Secondary paths:** retries, dead-letter queues, fallbacks, caches, admin bypasses, backups, and restores.

The diagram is much more useful when **flows are numbered** and accompanied by a descriptive table. This lets reviewers pinpoint "flow F07 lacks a tenant check" instead of making vague remarks like "the worker is not secure yet."

### 6.3. Flow Legend Table

| ID | Source → destination | Data / purpose | Boundary controls | Failures to clarify |
| --- | --- | --- | --- | --- |
| F01 | Browser → API | Report generation request | Authentication, tenant/action authz | Expired token, client-modified tenant |
| F02 | API → Queue | Scoped job metadata | Publisher IAM, schema, TTL, idempotency | Forged message, duplicate delivery |
| F03 | Worker → DB | Records belonging to report | Workload identity, scoped queries, DB policy | Admin privileges, missing tenant filter |
| F04 | Worker → Storage | Output file | Narrow IAM, scoped object key, encryption | Wrong path, exposed link |
| F05 | API → User | Download URL or stream | Permission recheck, TTL, logging | Permission revoked after link issuance |
| F06 | API/Worker → Audit | Audit metadata | Minimal write permissions, integrity preservation | Collector outage, logs leaking sensitive data |

Do not expose real secrets in diagrams. Account names and keys can be replaced with role names, but there must be enough detail to evaluate **actual** permissions and how roles relate to assets.

## 7. List Actors, Permissions, and Responsibility Boundaries

A review needs to know who can perform actions and in what capacity. Distinguish among:

- **End user:** legitimate application user; may intentionally attempt to access resources outside their scope.
- **Tenant admin:** holds administrative permissions within one tenant; does not automatically hold platform-wide privileges.
- **Support operator:** accesses data for support reasons, bounded by time/incident and audited.
- **Service account/workload:** calls APIs or queries data automatically; must not borrow unbounded global privileges.
- **Platform operator:** operates infrastructure; could see configs, secrets, or backup data if duties are not separated.
- **Third party:** vendor providing APIs or SDKs, with its own responsibilities and data processing scope.
- **Attacker:** unauthenticated entity, compromised account, abusive insider, or malicious dependency.

### 7.1. Pre-Review Permission Matrix

| Principal | View tenant data | Export data | Modify production config | View audit | Notes |
| --- | --- | --- | --- | --- | --- |
| Standard user | Assigned objects only | Per permission and quota | No | No | Must be checked at API |
| Tenant admin | Within tenant scope | Per specific policy | No | Permitted data only | No access to other tenants |
| Support operator | Per assigned incident | Not by default | No | Necessary metadata | JIT when needed, audited |
| Export worker | Verified job scope only | Executes granted job | No | Write events only | Must not use admin credentials |
| Release operator | No customer data needed | No | Per release process | Deployment metadata | Environment-restricted permissions |

The matrix is a design proposal, not proof of implementation. Before the review session, the project owner must clearly mark permissions that **already exist**, permissions **planned to be added**, and gaps that remain unconfirmed.

### 7.2. When Permissions Span Multiple Services

Prepare a precise explanation of how identity/authorization context is propagated: what audience, scopes, and expiration the token carries; which service is trusted to establish the tenant; where permissions are re-checked; and what mechanism prevents callers from forging permission attributes. An `X-User-Role: admin` header that a client can set does not count as authentication evidence.

## 8. Define Security Invariants Before Reviewing Solutions

A **security invariant** is a statement that must always hold across every permitted execution path, even during rollouts, retries, fallbacks, or infrastructure failures. Reviewers need a short, concrete, and testable list.

Example:

```text
I1. No request reads another tenant's data without explicit authorization.
I2. Every data export operation checks actor + action + resource.
I3. The export worker has no permission to modify ACLs, keys, or production config.
I4. When required permissions cannot be evaluated, sensitive operations are not executed.
I5. Every exported file has a recipient scope, expiration time, and audit event.
I6. Personal data does not appear in logs/traces outside the approved contract.
I7. Retries do not cause duplicate file publication or unintended business actions.
```

In the review document, link each invariant to its **enforcement point**, **design evidence**, and **test cases**. A statement like "the system uses TLS" is incomplete unless it specifies TLS termination points, target verification, and flows that bypass that connection.

### 8.1. Sample Invariant Matrix

| ID | Invariant | Where is it enforced? | If a dependency is missing? | Evidence to inspect |
| --- | --- | --- | --- | --- |
| I1 | No cross-tenant reads | API, query, worker, storage | Deny if trusted tenant cannot be determined | Tests swapping tenant and IDs |
| I2 | Export permission must be valid | Job-creation API and worker before publish | Job waits or is denied | Test revoking permission while job runs |
| I3 | Worker has no admin privileges | IAM, DB role, network, secret | Does not escalate privileges on error | Live credential testing |
| I4 | Do not fail open on PDP error | PEP at sensitive actions | `UNKNOWN` never becomes `ALLOW` | Timeout/PDP outage chaos test |

## 9. Prepare Abuse Cases and Attack Paths

Effective threat modeling requires scenarios tied to the concrete architecture. **STRIDE** can serve as a prompt so no threat category is missed:

| STRIDE category | Typical question | Example in the design |
| --- | --- | --- |
| Spoofing | Can a user/workload or event source be impersonated? | Worker trusts unauthenticated messages |
| Tampering | Can requests, configs, events, or state be modified? | Client alters `tenant_id` |
| Repudiation | Is evidence lacking to determine who did what? | Audit only logs `service=worker` |
| Information disclosure | Can out-of-scope data be read directly or via copies? | Download file URL lacks permission check |
| Denial of service | Can an input or retry exhaust resources? | Unbounded export job or zip bomb |
| Elevation of privilege | Can low privileges be turned into high privileges? | Service holds DB admin credentials |

STRIDE is a **prompting framework**, not an exhaustive checklist. For personal data, you must also consider secondary use outside intended purpose, identifier linkage, and retention limits. For financial workflows, consider amount manipulation, recipient tampering, and replay. A good review starts from concrete consequences, then uses a taxonomy to check coverage.

### 9.1. Testable Abuse Case Template

```text
ID: ABUSE-03
Asset: Tenant B's customer report file
Actor: Legitimate user in Tenant A
Entry point: POST /reports and GET /reports/{id}/download
Assumption: Attacker knows or guesses Tenant B's reportId
Action: Swap tenantId/reportId or use a forwarded URL
Impact: Reading out-of-scope personal data
Invariants: I1, I2, I5
Proposed controls: Authz at API + worker + download gate; object scope
Test: Using Account A to access Tenant B's ID/link must be denied
```

Do not prepare only the happy path. High-value questions often lie in rarely tested flows: retries, job cancellation, migrations, caching, tenant transfer, recently revoked permissions, worker restarts, and backup restores.

## 10. Create a Boundary-Based Security Question List

A structured set of questions lets reviewers spend time examining decisions rather than guessing how the system works. Group questions by **actual boundaries in the diagram**, not solely by tool names.

### 10.1. Identity and Authorization

- Where are user and workload identities verified? Are audience, issuer, expiration, and context properly validated?
- Which endpoints enforce **object- and action-level** authorization, rather than merely checking "logged in"?
- Can a client tamper with role, tenant, ID, owner attributes, or `isAdmin` to bypass authorization?
- When permissions are revoked, do existing sessions, tokens, jobs, and signed URLs still work, and for how long?
- Do special accounts, API keys, elevated permissions, or break-glass flows exist outside standard policy?

### 10.2. Input, API, and Application Boundaries

- Which inputs originate from clients, partners, or less-trusted sources? Where are schema, size, and data types validated?
- Do any operations accept externally supplied URLs, file paths, templates, queries, or code?
- Can requests and retries trigger duplicate actions, quota bypasses, or race conditions?
- Do API responses leak the existence of out-of-scope resources or metadata?
- Are there load limits, abuse protections, clear client/server error separation, and timeout handling policies?

### 10.3. Data, Privacy, and Keys

- Where is personal data stored, transmitted, transformed, cached, logged, and deleted?
- Is production data used in development, analytics, or support outside authorized scope?
- Who can decrypt, export data, or access backups? Are these permissions independent of normal read permissions?
- Which workloads hold secrets, keys, and tokens; can an unrelated dependency read them?
- When a customer requests deletion or correction of data, how are copies, indexes, and exports handled?

### 10.4. Infrastructure, Dependencies, and Supply Chain

- Are each service's IAM, database, filesystem, and network egress permissions scoped strictly to its job?
- Do new packages, plugins, SDKs, or binaries execute code during install/build or runtime?
- Can artifact provenance, versions, and deployment permissions be verified?
- Why does a service require cloud admin, full-bucket read access, or unrestricted network egress?
- When trust in a dependency is revoked, can it be disabled, isolated, or replaced without breaking security invariants?

### 10.5. Distributed Systems and Error Handling

- When the PDP/IdP/KMS/queue/cache/registry is unavailable, can sensitive operations be wrongly permitted?
- Can duplicate, out-of-order, or delayed messages overwrite newer permission decisions?
- A request checks permissions before enqueueing—does the worker re-check at execution time?
- Are there cancellation mechanisms, expirations, idempotency, dead-letter queues, and state reconciliation?
- Does rolling back a feature genuinely revoke previously issued links, credentials, and jobs?

### 10.6. Monitoring and Incident Response

- Do `allow/deny` decisions and permission changes generate audits with sufficient context?
- Does telemetry expose tokens, customer payloads, personal data, or secrets?
- Who receives alerts for cross-tenant access, anomalous IAM changes, or large data exports?
- Can runbooks block dangerous behavior even if the feature flag control plane fails?
- Can code variants, policy versions, flags, and owners be reconstructed during an incident?

You do not have to answer every question in a massive document. Unanswered questions must be **explicitly recorded** with an assignee; silence is never treated as proof that a control exists.

## 11. Prepare Architectural Decisions and Alternatives

A quality review needs to examine **why an approach was chosen**, rather than viewing a single solution and rubber-stamping approval. For sensitive points, present at least two options and their failure consequences.

Example: architectural decision for a multi-tenant report export feature.

| Option | Protection | Availability / performance | Operational cost | Residual risk |
| --- | --- | --- | --- | --- |
| A. Export directly in API with broad DB privileges | Hard to enforce scope if DB role is overly powerful | Simple for small data, prone to timeouts | Fewer components, hard to scale | A single API bug can read multiple tenants |
| B. Dedicated worker, narrow-scope credentials, authz at API and worker | Clearer separation of privileges, workload limits possible | Asynchronous response, requires queue/job status | Additional components, monitoring, retries | Permissions may change after enqueue; storage link must be protected |
| C. Isolated reporting service per tenant or data region | Strong isolation by design where appropriate | Operational and routing overhead | Higher cost | Shared IAM/key store or backups can still break boundaries |

The chosen option must be tied to **testable assumptions**. For instance, choosing B because exported data can be very large and requires worker isolation, while mandating a permission re-check before publishing the file. Never write "B is secure" without specifying which credentials the worker uses and what object access policies apply.

### 11.1. Minimal Architecture Decision Record (ADR)

```markdown
# ADR-SEC-014: Least-Privilege Report Export Worker

## Context
Synchronous export causes timeouts, and the API currently holds overly broad DB permissions.

## Decision
Extract a worker with a dedicated identity; both API and worker validate
permission scope, quotas, and tenant; files are stored with expiration and download controls.

## Options Considered
- Keep export inside the API
- Worker sharing DB credentials
- Dedicated worker with restricted permissions (chosen)

## Invariants and Conditions
- No cross-tenant reads
- Do not allow worker to modify ACLs or cloud permissions
- Do not publish if export permission has been revoked

## Consequences / Trade-offs
Increases queue complexity, job state management, and retry handling.

## Required Evidence
API/worker permission tests, IAM diff, storage policy, queue failure runbook.

## Owner and Status
Technical owner, reviewer, decision date, open action items.
```

The snippet above is an **ADR content template**, not an actually approved decision. Every review should have a home for ADRs or equivalent decision records so the implementation team does not lose design rationale when people rotate or approaches evolve.

## 12. Prepare Evidence Instead of Generic Claims

Statements like "everything is encrypted," "the worker only has the permissions it needs," or "there is no data leakage" are **claims that require proof**. Before the review, map each claim to verifiable documentation or technical results.

| Claim | Evidence to provide | What to watch out for |
| --- | --- | --- |
| API permits only the right tenant | Policy, enforcement point in execution path, cross-tenant test | Hiding UI buttons is not authz |
| Worker has least privilege | Proposed role/IAM, credential scope, network and DB policies | Role name alone does not prove allowed actions |
| Data is encrypted | Key/KMS design, transit protection, decryption points, and key permissions | Encryption does not stop users with overly broad decrypt permissions |
| No sensitive data in logs | Event schema, filtering policy, sample test logs | Errors/traces can capture unexpected payloads |
| Permission revocation takes effect | Check design at API, worker, download gate; latency tests | Committing an ACL change does not automatically invalidate old links |
| Dependency errors do not open access | Fallback table, negative tests, planned chaos tests | Timeouts may accidentally follow an `allow` branch |
| Rollback is possible | Scenarios for DB schema/jobs/credentials/URLs and runbook | Turning off a flag does not undo side effects already emitted |

If the work is not yet implemented, evidence can take the form of **control designs, proposed policies, and concrete test plans**. Do not pretend to have pentest results or runtime logs when the system only exists on paper. The review can set a condition such as "test X must pass before production" rather than requiring all execution to finish at preparation time.

### 12.1. Traceability Matrix

A table linking requirements to design and testing prevents disconnect between review and implementation:

| Requirement | Design control | Implementation owner | Verification | Status |
| --- | --- | --- | --- | --- |
| SEC-01: No cross-tenant access | Authz API + worker + storage | Backend/platform | Tests swapping tenant, report ID, and link | Planned |
| SEC-02: No admin rights in worker | Dedicated IAM role and DB role | Platform | Policy diff + negative integration test | Planned |
| SEC-03: PDP failure does not fail open | `UNKNOWN` → defer/deny sensitive operations | Backend | Timeout/partition test | Planned |
| SEC-04: Data export audit | Pre/post-publish events with correlation ID | Security/observability | Event and log redaction tests | Planned |

Do not confuse **Planned** with **Verified**. Each item must have its status updated based on evidence, not simply marked "done" by the document author.

## 13. Prepare Non-Functional Aspects: Availability, Performance, and Safety Boundaries

A control can be logically sound yet unviable if it halts the system whenever the network slows down. Conversely, a performance optimization can break authorization checks by caching `ALLOW` for too long. The review needs baseline metrics or estimates sufficient to analyze trade-offs:

- Expected traffic, concurrent requests, data volume, size limits.
- Acceptable latency for normal and sensitive operations.
- Availability footprint of the IdP, PDP, KMS, queue, broker, and data regions.
- Permission update propagation delay and revocation expectations.
- Retry limits, timeouts, quotas, and lifetimes of signed URLs and jobs.
- How to keep the service running in degraded mode without dropping security invariants.

### 13.1. Sample Failure Scenario Classification

| Incident | Feature impact | Designed safe behavior | What needs clarification |
| --- | --- | --- | --- |
| IdP unreachable | Cannot create new sessions | Do not assume users are authenticated | Are existing sessions still valid? |
| PDP timeout | Cannot evaluate new permissions | Disallow sensitive actions without a trusted decision | Is caching acceptable for lower-sensitivity data? |
| KMS error | Cannot decrypt/sign | Do not store plaintext keys or skip encryption | Which read-only features can continue? |
| Queue outage | Jobs cannot be enqueued | Avoid half-completed transactions or lost requests | Idempotency and status display? |
| Audit pipeline error | Missing evidence | For actions requiring mandatory audit, apply appropriate defer/deny policy | Safe buffering and reconciliation? |
| Stale cache | Decision may be outdated | Do not use stale allow where freshness is required | What TTL and invalidation guarantees exist? |
| Schema rollback | Old code may not read new data | Maintain compatibility or halt risky paths | Is there an expand/contract plan and backup? |

During analysis, distinguish **availability failures** from **security failures**: never disable essential safeguards out of fear of disruption. Emergency procedures must be evaluated, authorized, and audited upfront.

## 14. Prepare Data, Privacy, and Lifecycle Plans

A security design review for a system handling personal data should examine the **entire data journey**, not only the primary endpoint. A minimal data table:

| Where data appears | Required data | Owner | Controls and lifecycle |
| --- | --- | --- | --- |
| Operational database | Order info, tenant relationships | Data owner | Authz, encryption, backup, retention |
| Queue/job payload | References, action, scope; avoid raw data unless needed | Backend | Publisher/consumer auth, TTL, DLQ |
| Object export | Files containing personal data | Storage owner | Tenant/actor scoping, TTL, audit, deletion |
| Analytics | Aggregated metrics or de-identified data | Data/analytics | Purpose, re-identification checks, query access |
| Logs/traces | Events and correlation IDs | SRE/security | Masking, access control, retention period |
| Backups | Copies for recovery | Platform | Encryption, IAM, retention, post-restore handling plan |

Every new data flow must answer: **why is it necessary to collect or transmit this field?** Minimizing data at the source reduces attack surface more effectively than granting broad access and adding a masking layer in the UI.

## 15. Prepare Specific Content for Distributed Systems

Systems using queues, caches, events, or read replicas must clarify **how data freshness affects permissions**. Prepare scenarios for:

1. Newly granted permissions have not reached the read model: legitimate users are denied.
2. Revoked permissions have not reached the cache: stale allow may cause data exposure.
3. A grant event arrives late after a revoke: the consumer may overwrite the newer permission with an older one.
4. An export job was queued while permissions were valid, then runs after permissions expire.
5. An idempotent task runs, yet previously issued download links remain valid after revocation.
6. A region loses connectivity to the PDP and only has stale ACL caches.

Documentation must state the source of truth, version/epoch, outbox/inbox if applicable, permission checks at the worker or commit time, and how actions requiring high freshness are classified. Do not force strong consistency onto every metric; **apply consistency proportional to the consequences of a stale allow**.

### 15.1. Mandatory Questions for Asynchronous Paths

A job specification can help reviewers spot gaps:

```yaml
# Illustrative example, not an approved job definition
job_type: customer_export
producer_identity: report-api
consumer_identity: export-worker
subject_source: verified_server_context
authorization_checkpoints:
  - request_creation
  - before_sensitive_export
  - before_publish
tenant_scope: required
expires_after: policy_defined
idempotency: required
retry_limit: bounded
dead_letter_policy: restricted_access
audit_required: true
```

Do not treat an `authorized: true` field in a payload as proof if messages can be tampered with, replayed, or permissions can change. Checkpoints after enqueueing must be clearly defined so reviewers can evaluate TOCTOU.

## 16. Identify Participants and Roles in the Review Session

A review with only the feature team may lack operational or privacy perspectives; a review with only the security team may miss business constraints. Depending on risk, suitable roles include:

| Role | Pre-review contribution | Responsibilities during review |
| --- | --- | --- |
| Design owner/Tech lead | Scope, diagrams, options, open questions | Present, answer questions, commit to design updates |
| Backend/API owner | Authz, input, transactions, jobs, data | Demonstrate authoritative execution paths |
| Security architect/reviewer | Threat model framework, security requirements, criteria | Challenge assumptions, abuse cases, and verifiability |
| Platform/SRE | IAM, network, KMS, deployment, telemetry | Validate operational feasibility and failure states |
| Identity/AuthZ owner | Identity/permission sources and service contracts | Confirm assurance level, revocation, policy semantics |
| Data/privacy owner | Personal data, purpose, retention | Check processing boundaries and lifecycle |
| Business/product owner | Business impact, user behavior | Confirm acceptable risk level, functional requirements |
| Authorized risk approver | Exception acceptance criteria | Make formal risk decisions per process |

Not every project requires all roles to attend synchronously. Low-risk changes can be reviewed asynchronously; for sensitive data and new boundaries, ensure those who can validate policies and relevant dependencies are invited early enough.

### 16.1. Separating Review from Risk Acceptance

A reviewer can determine "the design carries residual risk A; control B is recommended." That **does not automatically authorize** the reviewer to accept risk on behalf of the business owner or delegated leadership. Residual risks must have an owner, impact, mitigations, expiration, and a properly authorized decision.

## 17. Circulate Pre-Read Materials in an Actionable Format

An input package should include a **summary readable in a few minutes** and detailed sections for verification when needed:

1. **Objectives, scope, key changes,** and desired decisions.
2. **Context and data-flow diagrams** with trust boundaries.
3. **Assets/data/actors/permissions** with owners and impact levels.
4. **Security invariants** and critical abuse cases.
5. **Chosen option, rejected alternatives,** and rationale.
6. **Assumptions and dependencies** requiring verification.
7. **Planned controls, open risks, failure behavior,** and tests/telemetry.
8. **Specific questions for reviewers** and blocked decisions.

Clearly label document names, versions, and update dates; if diagrams change right before the review, reviewers need to know what changed. For asynchronous workflows, attach comments and responses to specific flow/ID numbers so decisions are not lost.

### 17.1. Do Not Include Real Secrets in Review Packages

Reviews may require understanding roles, key scopes, and auth flows, but must never distribute production tokens, private keys, real customer data, passwords, or active signed URLs in documents. Use permission diagrams and redacted dummy examples; sensitive configuration evidence should be inspected through appropriately access-controlled channels.

### 17.2. Prepare a "Decision List"

Instead of ending the document with "feedback welcome," state explicit questions needing decisions:

| ID | Decision to review | Proposed option | Authorized decision-maker | Status |
| --- | --- | --- | --- | --- |
| D01 | Can the worker query the DB directly? | No; use a scoped service/API or narrow role | Backend + data/security | Open |
| D02 | Required permission freshness at publish time? | Re-check against a sufficiently fresh source | AuthZ owner | Open |
| D03 | How to issue download links | Short-lived URL; authz at download gate if rapid revocation is needed | Storage/security | Open |
| D04 | Behavior when PDP is unavailable | Do not generate/export sensitive reports; support retry | Tech lead + SRE | Open |

Specific questions steer the meeting toward **consequential decisions**, avoiding deep dives into details that do not affect security boundaries.

## 18. Plan the Review Meeting and Record Conclusions

An illustrative agenda for a 60-minute review of a medium-scope change:

| Slot | Content | Expected output |
| --- | --- | --- |
| 0–5 min | Objectives, scope, decisions to reach | Everyone aligns on what is being reviewed |
| 5–15 min | Flow diagrams and trust boundaries | Confirm components, permissions, data paths |
| 15–30 min | Assets, invariants, critical abuse cases | Identify priority risks and attack paths |
| 30–45 min | Options, trade-offs, failure states | Decisions or questions needing clarification |
| 45–55 min | Controls, test plan, rollout, incidents | Pre-production conditions and evidence |
| 55–60 min | Summary of decisions, open actions, owners | No missed responsibilities or deadlines |

Timings are suggestive only. For high-impact systems, reviews may need multiple sessions: authentication/authorization, data/privacy, operations, and supply chain. Do not squeeze a complex architecture into a short meeting and treat "ran out of time to ask" as approval.

### 18.1. Record Findings by Severity and Evidence

A finding should describe:

```text
Finding ID: F-07
Status: Open
Description: Export worker uses a DB credential capable of reading all tenants.
Attack path: Compromise worker -> access other tenants' data tables.
Asset: Personal data in the orders store.
Impact: Large-scale data leak beyond the requester's scope.
Priority: High (rated per organizational criteria).
Recommendation: Dedicated workload identity; scoped queries; DB policy;
                worker permission checks; cross-tenant access tests.
Owner: Platform + Backend
Closure criteria: Role/IAM and negative tests reviewed with evidence.
```

Do not merely write "need to improve auth." A finding without clear closure criteria is easily misinterpreted in the next sprint. Priority must be grounded in likelihood and impact, exposure, exploitability, and existing controls; do not invent false-precision scores without data.

### 18.2. Categorizing Review Outcomes

An organization may use labels such as:

- **Ready from a design perspective:** key decisions have been reviewed with no design-level blockers remaining.
- **Conditional:** additional controls or test proof are required prior to rollout.
- **Needs redesign:** unresolved invariant violations or architectural boundary flaws exist.
- **Insufficient information:** critical data is missing, preventing evaluation.

These statuses differ from "already safe in production." Being **reviewed** does not replace accurate implementation, testing, code/change verification, and post-release observation.

## 19. Manage Residual Risks and Exceptions

Even after designing multiple protective layers, a system may still carry risk. A design review's duty is to **surface risks and propose decisions**, not hide them by writing "accepted" in a single line without an owner.

### 19.1. Sample Risk Register

| ID | Residual risk | Cause / assumption | Mitigations | Impact if realized | Owner / next step |
| --- | --- | --- | --- | --- | --- |
| R1 | Download link usable after permission revocation | Signed URL lives 5 minutes; storage does not introspect ACLs | Reduce TTL, bind recipient, evaluate download proxy | File leakage within validity window | Security + storage to evaluate |
| R2 | Permission update delay in cache | Event consumer has lag | Version/TTL, re-check sensitive operations | Stale allow if re-check is missed | AuthZ owner to verify |
| R3 | Worker needs access to a broad data store | Scoped query API does not exist yet | Design dedicated IAM/DB role or broker | A compromised worker reads many records | Backend/platform to decide |

### 19.2. When Must You Stop for a Redesign?

Risks should not be accepted through routine procedures when a design allows **bypassing core authorization**, passing secrets to unverified sources, or performing dangerous actions by default when permissions cannot be verified—unless a valid decision and compensating controls are evaluated under organizational process. Mandatory policy or compliance obligations cannot simply be "waived" for a deadline.

If a risk is accepted temporarily, document the boundaries, compensating controls, stop triggers, and review date. A review cannot legitimize an exception outside its authority.

## 20. End-to-End Example: Preparing a Review for a Customer Data Export System

### 20.1. Product Context

A multi-tenant SaaS platform has a feature to download transaction history reports. The old version returned results synchronously, causing timeouts on large datasets. The product team proposes a new version: the API accepts the request, writes a job to a queue, a worker reads the database and creates a CSV file in object storage, and then sends a link to the user.

The engineering team has designed the happy path, but **lacks evidence** that user permissions remain valid when the worker runs, that the file cannot be downloaded by another tenant, or that queue errors do not cause duplicate report writes/generation.

### 20.2. Minimal Review Package

**Change objective:** support large data exports without API timeouts. **Assets:** customer personal data and transaction history, tenant information, export permissions, and audits. **Actors:** authorized tenant staff, privileged support operators, and automated workers.

Detailed diagram:

```mermaid
flowchart TD
    U[Tenant A User] --> G[Gateway / API]
    G --> S[AuthN/AuthZ: tenant, action, resource]
    S -->|ALLOW| J[Create job with scope and TTL]
    S -->|DENY| X[Block and write audit]
    J --> Q[(Authorized Queue)]
    Q --> W[Dedicated worker identity]
    W --> R[Recheck authz / scope]
    R -->|ALLOW| DB[(Policy-enforced Data Store)]
    R -->|DENY or UNKNOWN| Z[Do not export and record state]
    DB --> V[Limit fields, row count, and size]
    V --> O[(Policy-enforced Object Storage)]
    O --> D[Download gate checks permissions]
    D --> U
    G --> A[(Independent Audit)]
    W --> A
    D --> A
```

**Critical boundaries:**

1. Client → API: all IDs, tenants, scopes, and request headers are treated as untrusted data.
2. API → Queue: only authorized producers can enqueue jobs; messages include schema, idempotency, and expiration.
3. Queue → Worker: the worker verifies the source and never blindly trusts `authorized=true`.
4. Worker → DB: the workload reads only required data and does not hold broad admin rights.
5. Worker → Storage: outputs are bound to tenant, data type, TTL, and download permissions.
6. Storage → User: links can be forwarded; recipient assurance mechanisms are needed per risk requirements.

### 20.3. Questions the Project Owner Must Answer Before the Meeting

| ID | Question | Evidence to prepare |
| --- | --- | --- |
| Q01 | If User A sends `tenant_id=B`, how do the API and worker respond? | Policy/flow and planned negative tests |
| Q02 | What happens if export permission is revoked while the job is queued? | Recheck location and handling of denied jobs |
| Q03 | Which IAM/DB credentials does the worker use? | Per-workload permission table, resource scope |
| Q04 | Where does data reside after export? | Object storage, backups, logs, links, and TTL |
| Q05 | What if PDP/queue/storage fails? | Fail-secure table, retries, and transaction states |
| Q06 | What if a signed URL is forwarded? | Download gate mechanism or URL constraints |
| Q07 | Who can toggle rollout and cancel jobs? | Permissions, runbook, audit, and kill switch |
| Q08 | How will the team detect unauthorized access? | Audit schema, metrics, alerts, and owner |

### 20.4. Proposed Option

The team selects a dedicated worker, authenticated queue, narrow-privilege service identity, authorization re-checks before reading and before publishing files, per-tenant quotas, expiring outputs, and a properly permission-checked download path. To allow critique during the review, the team also documents why using the API's database admin account in the worker was rejected, along with added costs of the new design: job latency, monitoring, queue error handling, schema versioning, and cancellation capability.

### 20.5. Test Matrix as Pre-Rollout Conditions

| Test ID | Simulated behavior | Expected result |
| --- | --- | --- |
| T01 | User A requests exporting Tenant B's data | API denies, no job created |
| T02 | User A guesses Tenant B's job ID | Cannot read status or download file |
| T03 | Permission is revoked before the worker starts | Worker does not read/export data |
| T04 | Permission is revoked before publish | Unauthorized file is not published |
| T05 | Queue delivers duplicate messages | Does not create two unintended side effects |
| T06 | Forged message is injected into the queue | Worker/broker rejects it |
| T07 | Worker cannot reach PDP | Job waits/is denied per policy, does not fail open |
| T08 | Worker attempts to read outside tenant/scope | DB/service policy denies |
| T09 | Signed URL is forwarded after revocation | Behavior matches committed revocation/TTL mechanism |
| T10 | Audit collector encounters an error | Action follows mandatory audit policy |
| T11 | CSV data contains dangerous formulas when opened in a spreadsheet | Output safety policy aligns with intended use |
| T12 | Large file or repeated retries | Quotas, timeouts, and idempotency bound impact |

**CSV note:** exporting user-supplied data into formats openable by spreadsheet tools creates *formula injection* risk. The review should verify formatting and formula-interpretation neutralization rules per product standards, while preserving data correctness.

### 20.6. Illustrative Review Outcome

- **Decision D01:** use a dedicated worker with a least-privilege role.
- **Finding F01:** must add permission checks when the worker executes; block rollout until T03/T04 pass.
- **Finding F02:** must decide a download-link policy matching revocation requirements, rather than picking TTL solely for convenience.
- **Finding F03:** complete audit and collector-failure handling.
- **Open assumption A01:** whether the PDP source meets permission freshness requirements across all regions; AuthZ owner to confirm.
- **Deployment conditions:** review IAM policies, negative tests, failure tests, and the job-cancellation runbook prior to production.

This illustrates how a review session can conclude **conditionally**, rather than "already looked at." Never mark all findings closed before evidence is generated.

## 21. Common Mistakes When Preparing a Security Design Review

| Mistake | Consequence | Better preparation |
| --- | --- | --- |
| Bringing only one high-level architecture slide | Data paths, permissions, and trust boundaries are invisible | Provide context + numbered data-flow diagrams |
| Waiting until code is nearly done to review | Hard to change IAM, databases, and boundaries | Review while architectural decisions are still open |
| Describing only the happy path | Misses fallbacks, retries, revocations, and attacks | Prepare abuse cases and fault scenarios |
| Saying "we already have auth" | Unclear where action/resource/tenant is checked | Specify PEP/PDP and authz semantics |
| All services share one credential | Single-point lateral blast radius | Workload identity and least-privilege matrix |
| Ignoring data copies and telemetry | Sensitive data leaks into logs, queues, backups | Build lifecycle and sink inventory |
| Treating encryption as the sole solution | Users with broad decrypt rights still over-read | Defense in depth, IAM, and data policy |
| No alternative options presented | Reviewers struggle to analyze trade-offs | ADR stating options and rationale |
| Omitting unverified assumptions | Decisions rest on false beliefs | Assumptions list with owners |
| Treating findings as "optional suggestions" | Nobody acts on them; no closure criteria | Action items with owners, due dates, evidence |
| Confusing review approval with risk acceptance | Unauthorized exceptions | Separate reviewers from risk approvers |
| Skipping re-checks after design edits | Reviewed design differs from deployed design | Track versions/ADRs and re-review material changes |

## 22. Practice Exercise

### Scenario

A team is deploying a document-sharing service for organizations. Users can send document links to colleagues; access permissions are cached in Redis for 15 minutes. Recipients can export PDFs using a worker with full-bucket object storage credentials. All services share a single internal token and only check whether the request includes an `X-Tenant-Id` header. Download links live for 24 hours. When Redis fails, the API allows requests by default to reduce disruption. The service sends audit events through a queue without verifying durable message delivery. The team wants to launch to production next week and has only prepared a single "Browser → API → DB" diagram.

**Tasks:**

1. Write a 5–8 sentence review scope identifying key decisions to finalize before production.
2. List at least five assets and the consequences of losing confidentiality, integrity, or availability.
3. Draw a data-flow diagram with trust boundaries from client through API, Redis, worker, storage, and audit.
4. Create an actor/action/resource matrix for owner, colleague, tenant admin, worker, and support operator.
5. Identify at least eight abuse cases or fault scenarios, including cross-tenant access, stale allow, forwarded links, Redis outage, and compromised worker.
6. Write at least six security invariants; indicate which component enforces each invariant.
7. Design two permission-handling options when Redis fails and analyze their consequences, without using auto-allow.
8. Write two short ADRs: one for the worker's workload permissions, and one for when permission revocation takes effect.
9. Propose ten negative test cases, three security metrics, and rollout conditions.
10. Classify findings into release blockers, pre-scale requirements, or planned improvements; specify owners and closure evidence.

### Reference Hints

Key issues include trusting an unverified `X-Tenant-Id`, a shared internal token that does not distinguish workloads, prolonged `ALLOW` caching and failing open on Redis errors, overly broad object storage permissions, download links lacking recipient binding, and an audit queue lacking data-loss detection. The design review must compel the team to clarify the source of truth for permissions, PEPs at the API and download gate, worker policy when permissions change, IAM restriction methods, link lifetimes, and behavior when permissions cannot be checked. The conclusion should not be "Redis and HTTPS are present so it is enough"; it must record deployment conditions and verification evidence for each invariant.

## 23. Checklist Before Sending Review Invitations

- [ ] Business objectives, change scope, decisions to review, and out-of-scope items are described.
- [ ] Criteria exist for selecting review depth based on sensitivity, impact, and new boundaries.
- [ ] Assets, data types, storage locations, transit paths, and relevant owners are inventoried.
- [ ] Context and data-flow diagrams have numbered paths and clear trust boundaries.
- [ ] Human actors, services, tenants, third parties, roles, and required permissions are listed.
- [ ] Authentication mechanisms, object-level authorization, PEP placement, and sources of truth are described.
- [ ] A list of testable security invariants mapped to enforcement paths is provided.
- [ ] Abuse cases and attack paths are prioritized by impact, not just the happy path.
- [ ] Secure defaults, fallbacks, timeouts, retries, rollbacks, and disconnection scenarios are examined.
- [ ] Queues, caches, jobs, tokens, URLs, and access-decision freshness requirements are described.
- [ ] IAM, secrets, keys, network egress, and dependency/workload permissions are documented.
- [ ] Personal data in analytics, logs, backups, indexes, and exports is reviewed across its lifecycle.
- [ ] Alternative architectural options, trade-offs, and ADRs exist for key decisions.
- [ ] Every unverified assumption has an owner and verification plan.
- [ ] A test plan, negative tests, telemetry, alerts, and runbook/rollout guardrails are present.
- [ ] A decision-question list, authorized decision-makers, and pre-read materials are prepared.
- [ ] A format exists to track findings, severity, owner, deadline, and evidence-based closure criteria.
- [ ] Documents are versioned and contain no real secrets or customer data outside appropriate channels.
- [ ] Review status is distinguished from risk approval and from production test evidence.
- [ ] A plan exists to update the review when design boundaries change after the meeting.

## 24. Key Takeaways

**Preparing a security design review means preparing the verifiability of a design before implementation**, not building a slide deck to satisfy process formalities. Identify assets and impacts, map data paths and trust boundaries, clarify actors and permissions, write security invariants, envision abuse cases and infrastructure failures, and put consequential architectural decisions on the table for critique. A review is valuable when every finding comes with a remediation, an owner, and target evidence; implementers know exactly what must hold true before release, and risk owners know what remains unresolved. The ultimate goal is to **reduce future remediation costs through secure decisions reviewed at the right time and backed by verifiable evidence**.
