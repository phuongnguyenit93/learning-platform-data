# Insecure design

## Learning objectives

After this lesson, you can:

- Explain insecure design as a weakness originating from insufficient security requirements, models, architecture, or design decisions.
- Distinguish design flaws from implementation, configuration, and operational errors; identify when a finding has multiple causes.
- Identify assets, actors, trust boundaries, security assumptions, abuse cases, and security requirements.
- Build threat models for data flows, business functions, and access controls.
- Identify design flaws in workflows, authorization, tenant isolation, recovery, rate limiting, resource allocation, and fail-safe behavior.
- Map findings to appropriate CWEs, particularly CWE-657, CWE-840, CWE-841, and related specialized weaknesses.
- Design guardrails, safe defaults, defense in depth, and security invariants.
- Assess risk by abuse likelihood, business impact, blast radius, and detectability.
- Establish remediation, regression tests, and evidence to prevent design flaws from recurring.

## 1. What is insecure design?

**Insecure design** occurs when a system lacks or misapplies security decisions at the requirements, architecture, business model, or workflow level. A design can permit dangerous behavior even when code faithfully implements the current specification.

Examples:
- An API allows users to change an object's owner simply by sending a new owner ID.
- A refund workflow never checks payment status and can be invoked multiple times.
- A system relies solely on the UI to hide admin functions without backend permission checks.
- A workflow allows skipping an approval step by calling a downstream endpoint directly.
- A service lacks resource limits so one caller can exhaust workers or queues.
- An account recovery flow allows attackers to take over accounts using guessable details.
- A service shares credentials and permissions across multiple tenants, expanding compromise blast radius.

The common thread is that the system lacks sufficient requirements, invariants, or boundaries to prevent improper behavior. Patching a single line of code may address one symptom, yet you must assess whether the design and parallel flows still permit the same class of abuse.

### 1.1. Design flaws versus implementation bugs

- **Design flaw:** permission models, workflows, trust boundaries, or security requirements themselves are missing or flawed.
- **Implementation bug:** code fails to carry out an established secure design accurately.
- **Configuration weakness:** deployment settings weaken the design or controls.
- **Operational weakness:** processes for provisioning, monitoring, approvals, or response are not maintained.

A single incident can involve all four. For instance, the design allows unbounded bulk exports, code faithfully implements the endpoint, production omits quotas, and operations does not monitor exports. Document root cause and contributing factors separately.

## 2. Why does insecure design belong to the attack surface?

The attack surface is more than endpoints, ports, or inputs. It also encompasses decisions about who the system lets do what, in what sequence, under what limits, and under what conditions.

Insecure design can appear in:
- Business workflows, approvals, and transaction lifecycles.
- Authentication, authorization, and account recovery.
- Tenant isolation and resource ownership.
- API contracts, trust boundaries, and service-to-service communication.
- File uploads, exports, imports, and data sharing.
- Resource allocation, quotas, retries, and concurrency.
- Admin consoles, support tools, and break-glass workflows.
- Default configurations, feature flags, and fallback behaviors.
- Auditing, monitoring, retention, and incident response.
- Third-party integrations, webhooks, and delegated access.

### 2.1. Impact

- Users execute business actions outside allowed privileges or states.
- Attackers bypass checks by invoking alternative APIs.
- One tenant reads or alters another tenant's resources.
- One compromised account or service impacts many systems.
- Services exhaust CPU, memory, connections, queues, or budgets.
- Recovery workflows are abused to hijack accounts.
- Systems lack evidence to determine actions and impact scope.
- Security controls sit in the UI or gateway without enforcement at the resource owner.

### 2.2. Design reviews must think in terms of abuse

Beyond asking "does the feature work?", ask:
- Who could abuse this feature?
- Can it be invoked out of order or repeatedly?
- Can an actor or approval be bypassed?
- Can context, tenant, owner, or resource IDs be altered?
- What happens when dependencies are slow, fail, or return ambiguous results?
- If one service is compromised, what can an attacker do next?
- Does the system contain damage and detect abuse?

## 3. Distinguishing insecure design from other weakness groups

A finding should describe the direct cause and how the system can be abused.

| Category | Question | Example |
|---|---|---|
| Insecure design | Do requirements/architecture miss security invariants? | Workflow lacks an owner verification step |
| Implementation | Does code deviate from the design? | Endpoint forgets to call the authorization check |
| Configuration | Do runtime settings disable controls? | Debug mode or public access enabled unintentionally |
| Operational | Are controls operated properly? | Access reviews fail to occur |
| Vulnerability in dependency | Do external components carry known flaws? | Parser library has a CVE |
| Data handling | Is data protected across its lifecycle? | Logs capture sensitive payloads |

### 3.1. Can one bug map to multiple CWEs?

There may be a primary CWE and related CWEs when multiple independent weaknesses exist. For example, design omitting quotas is the cause; implementation failing to check request size is a manifestation. Do not attach multiple CWEs merely because one finding has multiple consequences.

### 3.2. Do not use CWE-657 for everything

CWE-657 covers violations of secure design principles. It fits when evidence shows design principles were violated and no more specific weakness applies. When concrete workflow, authorization, or resource-limit flaws exist, pick the appropriate specialized CWE and optionally list CWE-657 as a related mapping when policy requires.

## 4. Common Weakness Enumeration for insecure design

**Common Weakness Enumeration (CWE)** classifies weaknesses. CWE supports standardizing findings, trend analysis, and linking remediation.

Mappings commonly associated with insecure design:

| CWE | Common weakness name | When to consider |
|---|---|---|
| CWE-657 | Violation of Secure Design Principles | Secure design principles are violated |
| CWE-840 | Business Logic Errors | Business logic errors at the rule level |
| CWE-841 | Improper Enforcement of Behavioral Workflow | Failing to enforce proper workflow order/state |
| CWE-799 | Improper Control of Interaction Frequency | Missing interaction frequency controls |
| CWE-770 | Allocation of Resources Without Limits or Throttling | Unbounded resource allocation |
| CWE-653 | Insufficient Compartmentalization | Insufficient separation of domains/resources |
| CWE-284 | Improper Access Control | Improper access control |
| CWE-862 | Missing Authorization | Missing authorization checks |
| CWE-863 | Incorrect Authorization | Authorization performed incorrectly |
| CWE-639 | Authorization Bypass Through User-Controlled Key | Using user-controlled keys to bypass object access |
| CWE-269 | Improper Privilege Management | Improper privilege management |
| CWE-250 | Execution with Unnecessary Privileges | Running with unnecessary privileges |
| CWE-306 | Missing Authentication for Critical Function | Critical functions missing authentication |
| CWE-693 | Protection Mechanism Failure | Protection mechanisms fail to function as required |
| CWE-1188 | Initialization of Resource with Insecure Default | Resources initialized with insecure defaults |
| CWE-352 | Cross-Site Request Forgery (CSRF) | State-changing requests lack proper anti-forgery protection |
| CWE-1021 | Improper Restriction of Rendered UI Layers or Frames | UI can be embedded/overlaid unintentionally |
| CWE-434 | Unrestricted Upload of File with Dangerous Type | Unrestricted upload of dangerous file types |
| CWE-345 | Insufficient Verification of Data Authenticity | Failing to verify data authenticity |
| CWE-602 | Client-Side Enforcement of Server-Side Security | Relying on clients to enforce server-side controls |
| CWE-346 | Origin Validation Error | Improper origin validation |

CWE names and relationships can vary across catalog versions. Before issuing formal reports, check the catalog/version used by your organization and pick the most specific evidence-backed weakness.

### 4.1. CWE categories and weaknesses

Some CWEs are broad categories or high-level descriptions and are not always the best choice for a specific finding. CWE-840 groups business logic errors; CWE-841 describes workflow enforcement more specifically. Prefer specialized mappings when available.

### 4.2. CWE is not severity

CWE is a weakness type, not a risk score. Severity must be evaluated by exploitability, impact, scope, exposure, and system context.

## 5. Process for mapping insecure design

### Step 1: Identify features and assets

Record affected applications, workflows, data, actors, resources, and business purposes.

### Step 2: Document expected behavior

Describe valid states, permitted actors, actions, conditions, and outcomes. Do not start from a single payload or line of code alone.

### Step 3: Identify assumptions

Record assumptions about identity, trust, tenants, ordering, approvals, rates, dependencies, and failure behavior.

### Step 4: Create abuse cases

Describe how actors could misuse the feature: skipping steps, replaying, swapping object IDs, exceeding quotas, spoofing senders, or hijacking recovery.

### Step 5: Determine root cause

Identify which requirements, architectural decisions, control placements, or invariants are missing or flawed. Separate from contributing implementation/configuration bugs.

### Step 6: Identify CWE

Select the specialized weakness matching the root cause. Use CWE-657 or CWE-840 when broader mapping fits; never assign it merely because a finding mentions "design".

### Step 7: Record impact and evidence

Document resources, principals, states, boundaries, data, observed behaviors, and testing boundaries.

### Step 8: Propose remediation

Define new security invariants, control points, owners, regression tests, rollouts, and monitoring.

### 5.1. Sample finding record

| Field | Content |
|---|---|
| Finding ID | Finding identifier |
| Asset/workflow | System or business flow |
| Business purpose | Legitimate objective |
| Actors | Involved principals and roles |
| Expected behavior | Valid states/transitions |
| Abuse case | Misused behavior |
| Trust boundary | Affected boundary |
| Root cause | Design deficiency |
| Primary CWE | Most specific weakness |
| Related CWE | Independent/contributing weakness |
| Impact | Confidentiality, integrity, availability |
| Evidence | DFDs, tests, code paths, audits |
| Remediation | New requirements and controls |
| Regression | Tests preventing recurrence |
| Owner/status | Assignee and status |

## 6. Security requirements and design invariants

Security requirements turn security goals into testable conditions.

Examples:
- Only authenticated principals authorized on a resource may read or modify it.
- Each tenant accesses only data belonging to that tenant, barring approved sharing.
- A transaction may be refunded at most once while in a valid state.
- An approval must originate from an independent actor per policy.
- Every sensitive export requires scope, quota, auditing, and permitted recipients.
- When identity or policy services cannot verify, sensitive operations must be denied.
- Every secret and credential must have an owner, scope, and lifecycle.
- A request must not allocate resources exceeding the principal's or tenant's quota.

### 6.1. Invariants

An invariant is a condition that must always remain true across all execution paths. Examples: total refunded amount never exceeds paid amount; objects always bind to valid tenants; at most one terminal state is recorded.

### 6.2. Requirements must be measurable

Avoid statements like "the system must be secure." Write verifiable requirements: "Every object-read request must verify tenant and permissions server-side before returning data."

### 6.3. Security acceptance criteria

Every requirement needs positive, negative, boundary, and failure tests. Define required evidence prior to deployment.

## 7. Threat modeling and design reviews

Threat modeling examines assets, actors, trust boundaries, attack paths, and controls before code is finalized.

### 7.1. Steps

1. Define scope, assets, and business purpose.
2. List legitimate actors, untrusted actors, and dependencies.
3. Diagram data flows and trust boundaries.
4. Identify entry points, privileged operations, and sensitive stores.
5. Write abuse cases and threat scenarios.
6. Define preventive, detective, and recovery controls.
7. Assign owners, risks, and acceptance criteria.
8. Update when architecture or dependencies change.

~~~mermaid
flowchart TD
    A[Business requirement] --> B[Asset and actor inventory]
    B --> C[Architecture and trust boundaries]
    C --> D[Abuse cases and threat scenarios]
    D --> E[Security requirements and invariants]
    E --> F[Design controls]
    F --> G[Verification and evidence]
    G --> H[Release decision]
    H --> I[Monitoring and feedback]
    I --> D
~~~

### 7.2. STRIDE

| Threat | Design review question |
|---|---|
| Spoofing | Can identity/sender be spoofed? |
| Tampering | Can state, requests, or data be modified? |
| Repudiation | Is auditing sufficient for traceability? |
| Information disclosure | Can data reach the wrong actor/tenant? |
| Denial of service | Do resources have quotas and backpressure? |
| Elevation of privilege | Can roles, workflows, or trust boundaries be bypassed? |

STRIDE structures threat identification; it does not replace business abuse cases or privacy reviews.

### 7.3. Abuse cases

Describe attacker goals rather than simply listing vulnerabilities. For instance, "a buyer obtains multiple refunds by resending requests" is more concrete than "API lacks security."

## 8. Business logic errors — CWE-840

Business logic errors arise when business rules permit invalid states or behaviors. Code may follow written rules accurately while those rules lack safe conditions.

Examples:
- Discounts applied multiple times outside policy.
- Users self-approving transactions they created.
- Refunds exceeding paid amounts.
- Users changing prices after a quote is confirmed.
- Loyalty points credited repeatedly via retries.
- Accounts transitioning states without verifying preconditions.

### 8.1. Defining business invariants

For each operation, define:
- Actors and roles.
- Preconditions.
- Before and after states.
- Minimum/maximum values.
- Time constraints.
- Idempotency.
- Approvals and separation of duties.
- Side effects and rollbacks.

### 8.2. Server-side enforcement

Business rules must be enforced by the backend or state-owning service. Never rely on frontends, mobile apps, or client-side validation.

### 8.3. Atomicity and concurrency

Two concurrent requests can both pass balance or state checks. Use transactions, optimistic/pessimistic locking, unique constraints, or idempotency by design.

### 8.4. Mapping

CWE-840 fits when the root cause is a business logic error. If the exact flaw is skipped workflow steps, see CWE-841; if missing authorization, see CWE-862 or CWE-863.

## 9. Workflow enforcement — CWE-841

A workflow is an ordered sequence of states and actions. Insecure design occurs when systems allow skipping, repeating, or reversing steps without state checks.

Examples:
- Checkout allows capturing payment before order confirmation.
- Password reset allows changing passwords without a valid recovery token.
- Approval workflows accept direct submission of an `approved` state.
- KYC allows skipping verification steps.
- Shipments transition to `delivered` before `dispatch`.
- Account closure fails to revoke sessions or tokens.

### 9.1. State machines

Model states and transitions explicitly. Each transition must specify actor, guard conditions, side effects, and auditing.

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted: submit by requester
    Submitted --> Approved: approve by independent reviewer
    Submitted --> Rejected: reject by reviewer
    Approved --> Executed: execute once
    Rejected --> [*]
    Executed --> [*]
~~~

This is a conceptual example. Every transition must be validated server-side and handle concurrency safely.

### 9.2. Never trust client-supplied state

Clients only submit action requests. The server loads current state from a trusted source, verifies the transition, and updates atomically. Never accept `status=approved` or `role=admin` as proof.

### 9.3. Replay and idempotency

Actions may be resent due to retries or attacker replays. Apply idempotency keys, unique operation IDs, nonces, or one-time state transitions as appropriate.

### 9.4. Separation of duties

For sensitive operations, requesters must not self-approve when policy requires independence. Verify approver identity rather than trusting a role name from the request.

### 9.5. Mapping

CWE-841 fits when a system fails to enforce behavioral workflows properly. When root cause is missing endpoint authorization, record CWE-862/863 per evidence.

## 10. Authorization and resource ownership in design

Authorization must be designed around subject, action, resource, and context. Having login does not imply complete access control.

### 10.1. Object-level authorization

Every read, update, delete, share, and export must check permissions on the specific object. Never verify only whether the user can call the endpoint.

### 10.2. User-controlled keys

If callers can swap object IDs to access others' resources, evaluate CWE-639. This is an authorization bypass through user-controlled keys.

### 10.3. Missing and incorrect authorization

- CWE-862: authorization check is missing.
- CWE-863: authorization check exists yet decides wrongly.
- CWE-284: improper access control category.
- CWE-269: improper privilege management.
- CWE-250: processes running with unnecessary privileges.

### 10.4. Policy design

Define resource owners, roles, relationships, tenants, actions, contexts, deny behaviors, and policy precedence. Avoid vague rules like "internal users can access all."

### 10.5. Deny by default

When no explicit allow policy applies, deny sensitive operations. When policy services fail or time out, never fall back to allow.

## 11. Authentication, recovery, and trust assumptions

Authentication design must cover login, sessions, recovery, enrollment, federation, and service identities.

### 11.1. Critical functions

Sensitive actions such as changing credentials, adding factors, altering payout destinations, or managing admins require authentication matched to risk.

CWE-306 can apply if critical functions lack authentication. If authentication mechanisms are weak or credentials poorly protected, pick specialized weaknesses instead.

### 11.2. Account recovery

Recovery is an alternative path to primary authentication. Designs must:
- Verify identity using appropriate factors.
- Use short-lived, one-time, purpose-bound tokens.
- Avoid disclosing account existence outside policy.
- Enforce rate limits and auditing.
- Notify via registered channels.
- Revoke sessions or tokens per policy after recovery.

### 11.3. Recovery codes and support workflows

Support agents must not bypass controls using public information alone. Overrides require approval, evidence, limits, and auditing.

### 11.4. Service identities

Every workload needs its own identity and scope. Avoid shared credentials accessing all tenants or environments.

### 11.5. Mapping

Use CWE-306, CWE-522, CWE-798, or other authentication weaknesses only when concrete root causes align. Never use CWE-657 as a substitute for clearly identified authentication weaknesses.

## 12. Rate limiting and interaction frequency — CWE-799

CWE-799 covers improper control of interaction frequency. Missing rate limits allow brute force, enumeration, API abuse, or runaway costs.

### 12.1. Points needing limits

- Login, MFA challenges, and recovery.
- OTP/SMS/email dispatch.
- Searches and expensive queries.
- Exports/downloads.
- Invitations and account creation.
- Password resets and verification.
- Payments, coupons, and promotions.
- Webhooks, callbacks, and public APIs.
- AI inference or external API calls incurring costs.

### 12.2. Contextual limit design

Limit more than IP alone. Consider user, account, tenant, token, endpoint, device, resource, and global capacity. Combine rates, bursts, concurrency, quotas, and cost caps.

### 12.3. Behavior when limits are exceeded

Return consistent responses, `Retry-After` headers where appropriate, avoid account enumeration, and record metrics. Avoid creating lockouts easily abused to deny service to others.

### 12.4. Distributed systems

Rate limits must operate across multiple instances and regions as required. Local in-memory counters can be bypassed by distributing requests across nodes.

## 13. Resource allocation and throttling — CWE-770

CWE-770 describes resource allocation without limits or throttling. Designs must define budgets for CPU, memory, storage, threads, connections, queues, file sizes, and external calls.

### 13.1. Resource budgets

Each endpoint/job requires:
- Maximum request size and record count.
- Timeouts and deadlines.
- Concurrency limits.
- Queue capacities and backpressure.
- Retry budgets.
- Memory/CPU limits.
- Storage quotas and retention.
- External API budgets.

### 13.2. Retry storms

Unbounded or synchronous retries can amplify dependency outages. Use exponential backoff, jitter, max attempts, circuit breakers, and dead-letter policies.

### 13.3. Expensive operations

Reports, searches, image processing, and AI inference need quotas or async jobs. Never let single requests tie up workers unboundedly.

### 13.4. Cost abuse

Cap usage by tenant/user and alert on abnormal cost or volume spikes. Treat cost as a resource needing protection.

## 14. Compartmentalization and blast radius — CWE-653

Compartmentalization divides systems into domains with distinct privileges, data, and failure boundaries. Lack of separation lets a compromise spread.

### 14.1. Isolation dimensions

- Tenants and customers.
- Dev/test/staging/production environments.
- Workloads and service identities.
- Data classifications.
- Network zones and cloud accounts.
- Build, deploy, and runtime.
- Admin plane and data plane.
- Backups and production.

### 14.2. Shared credentials

One credential shared across services widens blast radius. Separate identities, keys, secrets, roles, and network paths per workload.

### 14.3. Shared databases

If tenants or services share databases, enforce tenant scoping at query/data layers, separate roles, and restrict schemas/tables. Network segmentation alone does not ensure data isolation.

### 14.4. Mapping

CWE-653 fits when missing compartmentalization is the direct weakness. If the bug is a query missing a tenant filter, also evaluate specific authorization CWEs per root cause.

## 15. Privilege design and separation of duties

Privilege design defines who can perform actions and who can approve them.

### 15.1. Role explosion

Too many roles are hard to review and prone to overlapping permissions. Design roles around job functions, resource scopes, and lifecycles.

### 15.2. Separation of duties

Separate creation, approval, execution, and review for high-risk transactions. Never let one principal both create and approve the same change when independence is required.

### 15.3. Just-in-time privileges

Temporary admin privileges require requests, approvals, MFA, expirations, scopes, and audits. Revoke automatically upon expiration.

### 15.4. Break-glass

Emergency privileges require clear activation triggers, protected credentials, immediate alerts, and independent post-use review. Never use break-glass to bypass routine access processes.

### 15.5. Mapping

CWE-269 fits improper privilege management; CWE-250 fits processes running with unnecessary privileges. Pick per exact root cause.

## 16. Secure defaults and fail-safe behavior — CWE-1188/CWE-693

Defaults exist before operators finish configuring systems. If defaults expand privileges or disable controls, fresh deployments start insecure.

### 16.1. Safe defaults

- Authentication enabled for sensitive functions.
- Deny-by-default authorization.
- Debug and verbose errors disabled in production.
- Public access disabled for data stores.
- TLS verification enabled.
- Explicit CORS and egress allowlists.
- No shared default secrets.
- Admin endpoints not public by default.
- Resource quotas and retention defined.

### 16.2. Fail closed

When identities, policies, keys, or critical dependencies cannot be verified, deny sensitive operations. Never fall back to anonymous, allow-all, or plaintext.

### 16.3. Fail-safe does not always mean halting everything

Design graceful degradation for non-sensitive functions without weakening invariants. For instance, health checks can stay up while exports are denied if the authorization service is unavailable.

### 16.4. Initialization

Inspect initial states of resources, accounts, roles, and security settings. CWE-1188 applies when resources initialize with insecure defaults; CWE-693 applies when protection mechanisms fail to fulfill their intent.

## 17. CSRF, UI trust, and client-side enforcement

Web designs must assume browsers automatically attach credentials and clients can be manipulated.

### 17.1. CSRF — CWE-352

When browsers send cookies/sessions automatically, state-changing requests can be triggered from other sites. Designs need CSRF tokens or suitable protections, `SameSite` cookies, origin checks, and never using `GET` for state-changing actions.

### 17.2. Clickjacking/UI redress — CWE-1021

Pages may be framed to trick users into clicking controls. Use `frame-ancestors` or `X-Frame-Options` per compatibility, and require explicit confirmation for sensitive actions.

### 17.3. Client-side enforcement — CWE-602

Hiding buttons or checking roles in JavaScript does not protect APIs. Backends must enforce authorization on every action.

### 17.4. Origin validation — CWE-346

Improperly validating trusted origins or sources can cause cross-origin or trust confusion. Define allowed origins and proxy/header semantics clearly.

### 17.5. Careful mapping

CSRF, clickjacking, and client-side enforcement have dedicated weaknesses. Assign them only when the specific behavior is proven; do not lump every UI flaw into insecure design.

## 18. Uploads, imports, and content handling

File upload/import is a workflow spanning validation, storage, parsing, scanning, access, and deletion.

### 18.1. Design requirements

- File-type and size allowlists.
- Storage separated from web roots.
- Server-generated or safely normalized filenames.
- Malware scanning where appropriate.
- Parsing inside restricted sandboxes/workers.
- Never executing uploaded files.
- Bounding archive depths and decompression ratios.
- Authorization by owner/tenant.
- TTLs and cleanup for temporary files.

### 18.2. CWE-434

CWE-434 applies when uploads allow dangerous file types without restriction. If the flaw involves path traversal, parser bugs, or malware handling, map corresponding weaknesses instead of relying solely on CWE-434.

### 18.3. Import workflows

Never import directly into production state before validating schemas, owners, authorization, and business rules. Provide staging, previews, approvals, and rollbacks for high-impact operations.

## 19. Trust boundaries and third-party design

Third-party integrations introduce new trust domains. Designs must specify data scope, identity, purpose, failure behavior, and partner privileges.

### 19.1. Webhooks

Verify signatures, timestamps, replay protection, and sender identities. Never trust payloads merely because requests arrive from familiar IPs.

### 19.2. API credentials

Each integration needs dedicated credentials, narrow scopes, rotation, and an owner. Never share keys across multiple partners or environments.

### 19.3. Data sharing

Send only necessary fields. Define recipients, regions, retention, onward transfers, deletion, and auditing.

### 19.4. Dependency failures

Design timeouts, retries, circuit breakers, idempotency, and fallbacks. Never let fallbacks bypass authentication or route data to unapproved endpoints.

### 19.5. Mapping

If root cause is failing to verify authenticity, consider CWE-345. If trusted origins are mischecked, consider CWE-346. If flows introduce SSRF or injection, map those specialized weaknesses.

## 20. Privacy and data protection by design

Privacy must be built into requirements and architecture from the start.

### 20.1. Data minimization

Collect and share only necessary fields. Never store data "just in case" without a defined purpose and retention period.

### 20.2. Purpose limitation

Each consumer requires a valid purpose and matching permissions. Never repurpose data merely because it is already stored.

### 20.3. Retention and deletion

Design deletion propagation across primary stores, caches, queues, search indexes, analytics, backups, and processors. Specify legal holds and exceptions.

### 20.4. Privacy threats

Assess inference, linkage, re-identification, excessive collection, and unexpected sharing. Even aggregated data can remain sensitive when cohorts are tiny.

### 20.5. Mapping

Insecure privacy design may relate to CWE-657 or concrete weaknesses for access, exposure, retention, or authentication. Choose by root cause; never invent CWE mappings absent from the catalog.

## 21. Resilience and graceful degradation

Secure design must specify behavior when dependencies fail, slow down, disconnect, or return untrusted data.

### 21.1. Dependency timeouts

Enforce timeouts and deadlines. Never let requests wait indefinitely or hold connections/workers unboundedly.

### 21.2. Circuit breakers and backpressure

Prevent one failing dependency from taking down the whole system. Cap queues, concurrency, and retries.

### 21.3. Fallback policies

Fallbacks must preserve security invariants. Never rely on expired cached authorization or stale data to approve sensitive operations.

### 21.4. Recovery

Define backups, restores, failovers, key recovery, and owners. Test recovery in controlled environments.

### 21.5. Mapping

Resource exhaustion may relate to CWE-770 or CWE-799. Distinguish missing resource limits from missing interaction-frequency controls.

## 22. Observability, auditing, and accountability

Designs must be able to explain who did what, on which resource, under what privileges, and with what outcome.

### 22.1. Audit events

Log principal, action, resource, tenant, decision, reason, correlation ID, and timestamp for sensitive operations.

### 22.2. Never log secrets

Audit metadata must not contain passwords, tokens, private keys, or unnecessary raw payloads.

### 22.3. Tamper resistance

Audits should ship to storage with permissions and retention independent of the monitored workload.

### 22.4. Detection requirements

Define alerts for:
- Privilege escalation or role changes.
- Bulk exports and unusual access.
- Abnormal workflow transitions.
- Threshold breaches on rates/quotas.
- Ownership/tenant changes.
- Break-glass activations.
- Disabled security controls.
- Abnormal recovery or credential resets.

### 22.5. Accountability

Every control needs an owner, runbook, response SLA, and escalation path. An alert without an owner or action is an incomplete control.

## 23. Common design anti-patterns

- **Security by obscurity:** relying on hard-to-guess URLs or hidden buttons instead of authorization.
- **Trust by network location:** treating all internal traffic as trustworthy.
- **Client-side security:** enforcing permissions only in browsers/mobile apps.
- **Shared administrator:** sharing one admin account across multiple people and services.
- **Unlimited operations:** omitting quotas on exports, searches, uploads, or expensive jobs.
- **Implicit workflows:** relying on UI order rather than server-side state transitions.
- **Fail open:** permitting actions when policy/identity services error.
- **Over-broad integrations:** one token carrying permissions across many tenants or services.
- **Mutable ownership:** letting clients alter owners/tenants via ordinary updates.
- **Unbounded retries:** infinite retries creating amplification.
- **Hidden approvals:** lacking audits or independent approvers.
- **Unowned controls:** lacking owners or review schedules for security requirements.

### 23.1. Why anti-patterns are hard to catch

Happy paths still work. Functional tests usually confirm valid users succeed, while omitting checks for other actors, invalid states, replays, concurrency, failures, and abuse cases.

## 24. Security architecture patterns and guardrails

Patterns help reuse safe decisions, provided they fit context.

### 24.1. Reference architectures

Provide vetted patterns for authentication, authorization, secret management, logging, APIs, data stores, networks, and deployment.

### 24.2. Secure defaults

Templates, modules, and service scaffolds should enable safe controls by default. Give developers clear paths to adopt approved patterns.

### 24.3. Guardrails

Policy-as-code, admission controls, schema validation, and deployment gates can prevent configurations from drifting off baseline.

### 24.4. Golden paths

Provide ergonomic implementation paths with built-in security controls, documentation, and owners. If the secure path is too difficult, teams may invent unmonitored workarounds.

### 24.5. Exceptions

Exceptions require rationale, scope, owner, approver, expiration, compensating controls, and review. Never let exceptions become the new default.

## 25. Mapping matrix for insecure design

This table is a starting point. Official CWEs must match the catalog version and root-cause evidence.

| Design weakness | Suggested CWE | Evidence to look for | Remediation direction |
|---|---|---|---|
| Secure design principles violated | CWE-657 | Missing design decisions and invariants | Security requirements, threat models |
| Flawed business rules | CWE-840 | Business rules permitting abuse | Invariants and server-side rules |
| Workflow steps skipped/repeated | CWE-841 | Transitions missing state checks | State machines, atomic transitions |
| No frequency limits | CWE-799 | Endpoints/actors lacking interaction controls | Rate limits, quotas, abuse detection |
| Unbounded resource allocation | CWE-770 | Allocations/queues/jobs lacking budgets | Resource budgets, backpressure |
| Insufficient compartmentalization | CWE-653 | Overly broad shared trust/identities/resources | Isolation, separate identities |
| Improper access control | CWE-284 | Flawed policies/scopes | Authorization models |
| Missing authorization | CWE-862 | Sensitive actions lack permission checks | Server-side authorization |
| Incorrect authorization | CWE-863 | Decisions use wrong context/relationships | Policy tests, deny-by-default |
| Object key bypass | CWE-639 | User-controlled keys access other objects | Object-level authorization |
| Improper privilege management | CWE-269 | Flawed role/permission lifecycles | JIT, role reviews, SoD |
| Excessive runtime privileges | CWE-250 | Process identities hold unneeded rights | Least privilege |
| Critical functions lack authentication | CWE-306 | Sensitive functions lack authentication | Strong authentication |
| Insecure defaults | CWE-1188 | Weak default resources/configs | Secure initialization |
| Protection mechanism failure | CWE-693 | Controls fail to achieve objectives | Defense in depth, validation |
| CSRF | CWE-352 | Browser credentials exploited | CSRF protection, origin policies |
| UI framing/clickjacking | CWE-1021 | UI can be framed/overlaid | Frame policies, confirmation |
| Dangerous file upload | CWE-434 | Unrestricted file types | Allowlists, quarantine, sandboxes |
| Authenticity unverified | CWE-345 | Sender/data origins unverified | Signatures, authenticated channels |
| Client-side enforcement | CWE-602 | Server relies on client checks | Server-side enforcement |
| Origin validation | CWE-346 | Flawed origin trust checks | Strict origin validation |

### 25.1. Mapping examples

**Finding A:** Users can submit refund requests repeatedly even though the UI displays the button once. If business rules and workflows fail to guarantee one-time transitions, evaluate CWE-840/CWE-841; if endpoints also lack independent authorization, record the matching CWE.

**Finding B:** An export endpoint lacks tenant quotas and can spawn unlimited jobs. Evaluate CWE-799 or CWE-770 based on root cause.

**Finding C:** Multiple microservices share one identity with read access across all tenants. Evaluate CWE-653 and matching privilege weaknesses; document shared identity and blast radius clearly.

**Finding D:** The backend trusts `owner_id` from requests to decide object access. Evaluate CWE-639 or CWE-863 based on proven behavior.

**Finding E:** A system initializes public admin endpoints with default credentials. Mappings may include CWE-1188 and specific authentication/credential weaknesses if evidence confirms.

## 26. Risk prioritization for design findings

Prioritize risk by:
- Assets and data classification.
- Attacker capabilities and access prerequisites.
- Exposure via Internet, partners, internal, or privileged paths.
- Privilege levels of processes/identities.
- Number of potentially impacted tenants, users, and services.
- Potential for repeated or automated abuse.
- Detectability and containment time.
- Dependencies and blast radius.
- Financial, safety, and business impact.
- Existing compensating controls.

### 26.1. Risk is not just technical severity

A workflow flaw in payouts or account recovery can carry huge business impact without code execution. Conversely, a design concern lacking a clear attack path or impact should be noted with uncertainty rather than inflated.

### 26.2. Residual risk

Post-remediation, record remaining risk, accepting owner, expiration, and monitoring. Never treat adding a single control as proof that all risk has disappeared.

## 27. Verification and test strategy

Design weaknesses must be verified across requirements, architecture, and runtime.

### 27.1. Requirement review

Verify security invariants are explicit, measurable, and owned. Hunt for conflicting requirements or unverified assumptions.

### 27.2. Architecture review

Review DFDs, trust boundaries, identities, data stores, dependencies, failure paths, and administrative paths.

### 27.3. Abuse-case testing

Write tests for:
- Wrong actors or wrong tenants.
- Out-of-order requests.
- Replays and duplicates.
- Concurrent actions.
- Missing/expired approvals.
- Dependency timeouts/failures.
- Quotas and resource boundaries.
- Recovery and break-glass flows.
- Transfers/decommissioning.
- Rollbacks and partial failures.

### 27.4. Property-based testing

Check invariants across wide inputs/states, such as total refunds never exceeding total payments or tenant A never reading tenant B's objects.

### 27.5. Chaos/failure testing

In approved environments, simulate slow or unavailable dependencies to verify fail-safe behavior, retry budgets, and graceful degradation.

### 27.6. Regression

Every finding requires tests demonstrating flawed behavior pre-fix and safe behavior post-fix using redacted fixtures and evidence.

## 28. Remediation workflow

### Step 1: Describe the abuse case

State actor, asset, preconditions, action, and impact. Avoid vague wording like "lacks security."

### Step 2: Determine root cause

Separate requirements, design decisions, implementation, configuration, and operations.

### Step 3: Select CWE

Pick the most specific weakness. Record CWE-657 or CWE-840 as broader mappings only when appropriate and never in place of specialized weaknesses.

### Step 4: Define new invariants

Write conditions that must always hold, which actors may do what, in which states, and under what limits.

### Step 5: Choose control placement

Enforce at resource owners/service boundaries, not merely in the UI or gateway. Add identities, policies, quotas, isolation, or state machines based on root cause.

### Step 6: Design failure behavior

Specify timeouts, retries, rollbacks, partial failures, auditing, and safe fallbacks.

### Step 7: Add tests

Positive, negative, boundary, concurrency, replay, and failure tests.

### Step 8: Deploy and monitor

Roll out in a controlled manner. Watch metrics, audits, alerts, and user impact.

### Step 9: Update documentation

Update architectures, threat models, CWE mappings, runbooks, owners, and review dates.

## 29. Real-world example: refund approval

An e-commerce platform lets support staff request refunds. The initial design merely hides the refund button after completion and disables it in the frontend upon submission.

Abuse cases:
- Staff send multiple parallel requests.
- Clients send direct requests after the UI hides the button.
- Requests are replayed after timeouts.
- Refund creators self-approve.
- Refunds execute on orders already charged back.
- A tenant operates on another tenant's orders.

Redesign:
1. Server authenticates principal and tenant context.
2. Server loads order and payment state from trusted sources.
3. Policy checks role, ownership, amount, and business purpose.
4. State machine permits transitions strictly from eligible states.
5. Refund requests carry unique idempotency keys.
6. Approvals require an independent principal above thresholds.
7. Database transactions/constraints prevent duplicate refunds.
8. Payment services use dedicated credentials and scopes.
9. Audits capture requester, approver, order, amount, and outcome.
10. Rates/quotas limit per user, tenant, and payment account.
11. Failure paths run reconciliation jobs without infinite retries.
12. Alerts trigger when refund volume or patterns exceed baselines.

Mapping:
- CWE-840 if business rules permit invalid refund behavior.
- CWE-841 if workflows fail to enforce transitions/approvals.
- CWE-799 if frequency controls are missing.
- CWE-639/CWE-862/CWE-863 if object-level authorization is wrong or missing.
- Record only CWEs supported by independent evidence.

## 30. Real-world example: tenant isolation for SaaS

A SaaS platform stores documents for multiple tenants in the same database. An API accepts a document ID and the backend queries records by ID. The design never mandated tenant checks across all consumers.

Abuse cases:
- Tenant A user swaps a document ID for Tenant B's ID.
- Background export workers read documents by ID without tenant context.
- Cache keys use only document ID.
- Admin support holds read access to all tenants without just-in-time approval.

Redesign:
1. Derive tenant context from authenticated identities.
2. Queries always combine document ID and verified tenant ID.
3. Cache keys include tenant scope and resource ID.
4. Queue messages carry signed/verified tenant context and workers re-authorize.
5. Export jobs use dedicated workload identities scoped per tenant.
6. Support access requires just-in-time privileges, approvals, and auditing.
7. Add negative tests between Tenant A and Tenant B.
8. Monitor cross-tenant access denials and bulk exports.

Mapping:
- CWE-653 if missing compartmentalization is the design weakness.
- CWE-639 if user-controlled keys bypass authorization.
- CWE-862 or CWE-863 if authorization is missing or incorrect.
- CWE-284 broadly when access control policies are improper.

## 31. Monitoring and detection for design weaknesses

Some design weaknesses cannot be caught by signatures alone. Monitoring must observe business invariants and behavior.

### 31.1. Signals to monitor

- Abnormal or invalid workflow transitions.
- Duplicate transactions/refunds/payouts.
- Approvals created and approved by the same actor.
- Requests exceeding rates, quotas, or concurrency.
- Bulk exports and cross-tenant denials.
- Privilege grants, ownership transfers, or break-glass use.
- Unusual recovery attempts and factor resets.
- Spikes in resource allocation, queue depth, and retries.
- Disabled security controls or activated fallbacks.
- Unowned resources or expired exceptions.

### 31.2. Business metrics and security metrics

Track both business and security metrics. For example, reconcile successful refunds against eligible orders; compare account recoveries against baselines and risk signals.

### 31.3. Owned alerts

Every alert needs severity, threshold, destination, owner, runbook, response SLA, and escalation. Unowned alerts create no response capability.

### 31.4. Never log sensitive data

Record event ID, actor, resource, state transition, decision, and timestamp. Avoid storing raw payloads, passwords, or tokens in monitoring systems.

## 32. Incident response when insecure design is abused

When abuse of business workflows or architecture is discovered:

### Step 1: Determine scope

Record systems, workflows, actors, resources, tenants, states, time windows, versions, and dependencies.

### Step 2: Preserve evidence

Collect audits, transaction logs, request IDs, state histories, approval records, deployment changes, and identity events. Maintain integrity and access controls for evidence.

### Step 3: Containment

Per incident commander:
- Pause abused actions or workflows.
- Narrow involved roles, tokens, or service identities.
- Cap rates, quotas, or egress.
- Isolate affected integrations or endpoints.
- Preserve data needed for investigation.
- Never apply workarounds that break other invariants.

### Step 4: Assess impact

Identify affected resources, data, transactions, tenants, and users. Distinguish attempted actions, successful actions, and actual impact.

### Step 5: Remediate design

Add requirements, state transitions, authorization, quotas, isolation, or recovery controls. Update code/configs needed to enforce the design.

### Step 6: Recover

Verify data integrity, reconcile transactions, revoke credentials, run regressions, and monitor post-rollout behavior.

### Step 7: Lessons learned

Update threat models, CWE mappings, architecture patterns, test suites, monitoring, and remediation owners.

## 33. Insecure design review checklist

- [ ] Assets, actors, business purposes, and trust boundaries are identified.
- [ ] Security requirements are testable and owned.
- [ ] Abuse cases are documented for sensitive functions.
- [ ] Business invariants are defined server-side.
- [ ] Workflows have state machines and transition guards.
- [ ] Replays, duplicates, and concurrency are handled.
- [ ] Requester/approver separation is enforced when required.
- [ ] Object-level authorization is checked per resource.
- [ ] Tenant context derives from verified identities.
- [ ] User-controlled keys cannot bypass object permissions.
- [ ] Privileges and service identities follow least privilege.
- [ ] Shared resources/credentials have appropriate compartmentalization.
- [ ] Rate limits, quotas, timeouts, and resource budgets are designed.
- [ ] Retries, queues, and backpressure are bounded.
- [ ] Secure defaults and fail-closed behavior apply to sensitive operations.
- [ ] Authentication and account recovery have dedicated threat models.
- [ ] Admin, support, and break-glass paths have approvals, expirations, and audits.
- [ ] File uploads/imports enforce allowlists, quarantine, and sandboxes.
- [ ] Third parties/webhooks verify senders, signatures, and replays.
- [ ] Data minimization, retention, and deletion are designed.
- [ ] Failures/fallbacks never bypass security invariants.
- [ ] Audits suffice to trace actions, actors, states, and resources.
- [ ] Monitoring covers business abuse and security invariants.
- [ ] CWE mappings rest on root causes and evidence.
- [ ] Related CWEs are added only for independent weaknesses.
- [ ] Tests cover positive, negative, boundary, replay, and concurrency cases.
- [ ] Regression tests prove remediation.
- [ ] Exceptions have owners, scopes, expirations, and compensating controls.
- [ ] Threat models and architectures are updated when systems change.
- [ ] Incident response includes runbooks and escalation owners.

## 34. Conclusion

Insecure design emerges when requirements, business models, architectures, or trust boundaries fail to block abusive behavior. Consequently, reviews must trace from assets, actors, and abuse cases through invariants, workflows, authorization, resource caps, isolation, recovery, and failure behavior.

CWE-657 helps capture violations of secure design principles; CWE-840 and CWE-841 fit business logic and workflows. Specialized weaknesses like CWE-799, CWE-770, CWE-653, CWE-862, CWE-863, and CWE-639 pinpoint specific flaws. Mappings must rest on root causes and evidence rather than finding names or speculative consequences.

Secure design demands measurable requirements, controls enforced at servers/resource owners, safe defaults, least privilege, quotas, auditing, and regression tests. Threat modeling and abuse-case reviews must be refreshed whenever services, integrations, tenants, data flows, or business rules change. Every control requires an owner and verification method to remain effective across the system lifecycle.

## Key terms to remember

- **Insecure design:** deficiencies in requirements, architecture, or models allowing unsafe system behavior.
- **Security requirement:** a verifiable security obligation.
- **Design invariant:** a security condition that must always hold.
- **Abuse case:** description of how an actor misuses a feature.
- **Threat modeling:** structured approach to identifying threats, boundaries, and controls.
- **CWE:** Common Weakness Enumeration, a weakness classification system.
- **CWE-657:** Violation of Secure Design Principles.
- **CWE-840:** Business Logic Errors.
- **CWE-841:** Improper Enforcement of Behavioral Workflow.
- **CWE-799:** Improper Control of Interaction Frequency.
- **CWE-770:** Allocation of Resources Without Limits or Throttling.
- **CWE-653:** Insufficient Compartmentalization.
- **CWE-862:** Missing Authorization.
- **CWE-863:** Incorrect Authorization.
- **CWE-639:** Authorization Bypass Through User-Controlled Key.
- **CWE-269:** Improper Privilege Management.
- **CWE-250:** Execution with Unnecessary Privileges.
- **CWE-1188:** Initialization of Resource with Insecure Default.
- **Fail closed:** denying operations when security conditions cannot be verified.
- **Separation of duties:** dividing responsibilities so one actor cannot perform every sensitive step alone.
- **Blast radius:** scope of damage if a component or identity is compromised.
- **Compartmentalization:** separating resources, identities, or trust domains to contain spread.
- **Idempotency:** ensuring repeated operations produce no unintended extra side effects.
- **Least privilege:** granting strictly minimum required permissions.
