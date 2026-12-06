# Preventing Self-Service Operations from Bypassing Mandatory Policies

## Objectives and Context

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the Internal Developer Platform (IDP) is an **internal product** enabling developers to self-create services, provision resources, and deploy via standardized paths. Service catalogs, templates, self-service APIs, policy engines, and automation accelerate delivery, yet self-service also introduces a critical control boundary: how fast can users act, within what scope, and under which non-negotiable conditions?

A portal may offer buttons like “Deploy,” “Create database,” “Grant access,” or “Expose endpoint.” If the backend blindly trusts browser-submitted fields, users can call APIs directly, swap targets, tamper with parameters, skip approvals, or leverage an overly broad identity. Safe templates are insufficient if users can mutate manifests afterward; valid approvals are insufficient if users alter resources post-approval.

The topic **“Preventing Self-Service Operations from Bypassing Mandatory Policies”** belongs to the **Self-Service Operations** chapter. It demonstrates how to weave policies through the entire lifecycle: actor authentication, target resolution, context evaluation, approvals, execution, outcome verification, auditing, and exception handling.

After this lesson, you will be able to:

1. Identify bypass vectors across UIs, APIs, automation, identities, templates, providers, and approval workflows.
2. Distinguish authentication, authorization, policy decisions, approvals, and enforcement.
3. Design Policy Enforcement Points (PEPs) and Policy Decision Points (PDPs) at appropriate architectural layers.
4. Determine actor, effective principal, target, action, context, and policy version from trustworthy sources.
5. Build versioned, tested, reviewed, safely rolled-out, and rollback-capable policy-as-code.
6. Enforce separation of duties, approval quorums, JIT access, and scoped/expiring exceptions.
7. Defend against time-of-check/time-of-use (TOCTOU), parameter tampering, confused deputy, and privilege escalation.
8. Design risk-based fail-closed/fail-safe behaviors so policy engine outages never become bypasses.
9. Record audit evidence covering allow/deny/approval/exception/provider execution.
10. Measure bypass findings, policy drift, overdue exceptions, false denials, and developer experience.

**Running scenario:** A developer uses the IDP to expose a new service via a public endpoint, provision a production database, and request read access to sensitive data. Policies require owner approval, data classification, network exposure review, secret hygiene, and cost limits. The developer tries calling the API directly instead of the portal, swapping the target after approval, and using an overly broad CI service principal. The platform must block all three bypasses while providing a clear, usable, auditable valid path.

Service names, APIs, roles, policies, and values in this lesson are **design examples**, and must be adapted to real IAM systems, cloud providers, runtimes, and organizational policies.

## 1. Self-Service Does Not Mean Policy-Optional

### 1.1. Distinguishing Self-Service from Unrestricted Autonomy

Self-service lets developers run platform-standardized, bounded operations themselves. The platform team still defines:
- Who may perform which action.
- Which targets/resources lie within an actor's scope.
- Which environments are allowed.
- Technical, security, data, and cost preconditions.
- When approvals or independent reviews are required.
- What evidence must be persisted.
- How failures of the policy service or providers behave.

An operation may need zero human approval while still undergoing policy evaluation. Conversely, holding an approval never legitimizes a policy violation if the policy forbids exceptions.

### 1.2. Control Categories

| Control Type | Goal | Example |
|---|---|---|
| **Mandatory guardrail** | Prevent prohibited or unacceptable risks | Never make a sensitive-data DB public |
| **Preventive policy** | Block prior to execution | Block deploying unsigned images |
| **Approval control** | Require sign-off from an authoritative role | Data owner approves data export |
| **Detective control** | Catch divergence during or after execution | Alert when security group widens unexpectedly |
| **Compensating control** | Reduce risk when primary control is infeasible | Time-limited JIT access with session recording |
| **Advisory guidance** | Steer toward safe choices | Suggest autoscaling settings |

Never pretend advisory guidance is a mandatory policy merely by coloring a UI warning red—and never downgrade mandatory controls into dismissible warnings just to deploy faster.

### 1.3. Policies Require Clear Authority and Scope

Every policy needs:
- An owner and authoritative source.
- Applicable actions, resources, and environments.
- Target subjects/principals and groups.
- Enforcement mode: deny, require approval, constrain, or advise.
- Policy version and effective window.
- Exception authority and expiration rules.
- Enforcement points and audit evidence sources.
- Failure semantics when the policy cannot be evaluated.

If nobody knows who owns a policy or what resources it covers, consistent enforcement is impossible.

### 1.4. Example: Public Endpoint

A team can expose an HTTP service through a managed gateway, yet public endpoints require:
- Service owner confirming business purpose.
- TLS and certificate compliance.
- Authentication, rate-limiting, and WAF baselines.
- Data classification and threat reviews if serving sensitive data.
- Network exposure approvals when exceeding baseline.
- DNS ownership and observability.
- Cost and quota checks.

Self-service can automate endpoint creation whenever baseline criteria pass, routing above-baseline cases to policy approvals or exceptions. Never let users pass a `skipSecurityReview` flag to sidestep reviews.

## 2. Threat Model: Common Bypass Vectors

### 2.1. UI Bypasses

- Hiding buttons or disabling inputs in JavaScript while the API stays open.
- Editing request payloads in browser devtools.
- Calling internal endpoints directly via `curl` or scripts.
- Sending client-supplied `owner`, `environment`, or `approval` fields.
- Swapping target IDs after the portal rendered a preview.
- Resubmitting old requests or replaying approval tokens.

**Principle:** the UI delivers user experience; the backend decides authorization and policy.

### 2.2. API and Automation Bypasses

- Calling alternate endpoints missing the same middleware.
- Exploiting legacy APIs lacking policy checks.
- Calling providers directly with broad cloud credentials.
- Using CI runners or service accounts as confused deputies.
- Sending out-of-schema parameters or extra unallowed fields.
- Retrying timed-out requests to trigger duplicate side effects.
- Calling deprecated API versions missing newer policies.

Every entry point executing the same capability must share contracts and policy semantics. Never guard portal endpoints while leaving automation APIs talking to the same provider unguarded.

### 2.3. Identity and Delegation Bypasses

- Mapping human identities to overly broad service principals.
- Dropping initiating-actor attribution behind service principals.
- Letting users impersonate privileged identities.
- Nested groups or inherited roles granting unintended permissions.
- Workload tokens carrying overly broad audiences or scopes.
- Unowned shared accounts with untracked membership.
- Reusing one user's approval under another executor.

Always distinguish **requester**, **approver**, **executing principal**, and **resource owner**.

### 2.4. Template, Pipeline, and Runtime Bypasses

- Templates generate secure initial manifests, then users edit them later.
- CI pipelines allow skipping security scans via input parameters.
- Alternate GitOps paths apply manifests without policy checks.
- Admission policies check `CREATE` yet miss `UPDATE`/`PATCH`.
- Resources created via cloud consoles/APIs outside the IDP.
- Operators/controllers spawn unchecked child resources.
- Drift emerges after initial policy evaluation.

Enforce policies where resources are created and mutated, and continuously monitor drift afterward. Templates are one guardrail layer, never the sole enforcement.

### 2.5. Approval and Exception Bypasses

- Requesters self-approving their own requests.
- Approvers lacking mandate over the data or security domain.
- Approvals bound only to service names, not specific targets or parameters.
- Expired approvals still accepted.
- Requests mutating parameters post-approval.
- Exceptions lacking expiries or owners.
- Break-glass turning into daily deployment routine.
- One approval reused across multiple executions.

Bind approvals to **request digest, target, action, parameters, policy version, and expiration**. If contents change, invalidate prior approvals.

## 3. Policy Enforcement Architecture: PDP and PEP

### 3.1. Components

- **Policy Administration Point (PAP):** manages policy authoring, ownership, reviews, and versions.
- **Policy Decision Point (PDP):** evaluates policies and emits decisions with reasons and obligations.
- **Policy Enforcement Point (PEP):** blocks or allows requests at the point of execution.
- **Policy Information Point (PIP):** supplies trustworthy attributes/context—team membership, classification, environment, risk signals.
- **Workflow orchestrator:** manages approvals, async steps, retries, and states.
- **Provider adapter:** executes actions via cloud/runtime/IAM APIs.
- **Audit pipeline:** records policy decisions and execution evidence.

The PDP decides from inputs; the PEP enforces the decision. A PDP without a PEP on side-effecting paths reduces policies to mere advice.

### 3.2. Request Flow

~~~mermaid
flowchart TD
    User["Developer / automation"] --> API["IDP API gateway"]
    API --> Auth["Authenticate actor"]
    Auth --> Resolve["Resolve target and effective principal"]
    Resolve --> PIP["Trusted context / attributes"]
    PIP --> PDP["Policy Decision Point"]
    PDP --> Decision{"Decision"}
    Decision -- "Deny" --> AuditD["Audit deny and reason"]
    Decision -- "Permit" --> PEP["Enforcement Point"]
    Decision -- "Approval required" --> WF["Approval workflow"]
    WF --> Recheck["Re-evaluate policy and request digest"]
    Recheck --> PEP
    PEP --> Adapter["Provider adapter"]
    Adapter --> Verify["Verify actual provider state"]
    Verify --> AuditA["Audit outcome and evidence"]
~~~

Approval workflows must never become detours around the PDP. Post-approval, re-evaluate policy because identity, resources, risk context, or policy versions may have shifted.

### 3.3. Multi-Layer Enforcement

| Layer | Enforcement | Example |
|---|---|---|
| API gateway | Authentication, coarse rate limits, route protection | Block anonymous requests |
| IDP backend | Actor/target/action authorization | Only owning team creates resources in project |
| Workflow | Approvals, quorum, separation of duties | Data owner sign-off |
| CI/CD | Artifact, branch, deployment policies | Block unsigned images |
| Admission/runtime | Resource constraints and workload policies | Deny privileged containers |
| Cloud/IAM | Provider-side least privilege | Role cannot create public buckets |
| Data plane | Runtime access controls | Database grants/row-level security |
| Detection | Drift/continuous compliance | Alert when public exposure appears |

No single layer replaces the others. API authz cannot substitute for admission controls; admission controls cannot know whether a business owner approved a data export.

### 3.4. Policy Enforcement Must Pair with Capability Contracts

Every self-service action should declare:
- Action ID and version.
- Target kinds and supported environments.
- Parameter schemas and allowed bounds.
- Required actor capabilities and ownership conditions.
- Mandatory policies and approvals.
- Provider operations.
- Verification methods.
- Idempotency/retry semantics.
- Audit events.
- Failure/compensation behavior.

If a new action is registered without policy mappings, default to **disabled** for production scopes.

## 4. Authenticating Actors, Targets, and Trusted Context

### 4.1. Never Trust Client-Supplied Attributes

Clients may pass service IDs, owner teams, environments, data classifications, or approval flags. Treat those purely as selectors/requests; the backend must resolve authoritative values from catalogs, IAM, resource inventories, or providers.

For example:
- Actor subject comes from verified identity tokens.
- Team membership comes from the identity provider.
- Service ownership comes from versioned catalog history.
- Resource UID resolves via provider resolvers.
- Environment resolves from authoritative resource metadata/mappings.
- Data classification comes from data catalogs/policy sources.
- Approver authority comes from IAM roles and approval policies.
- Risk context comes from trusted signal sources.

Never let clients submit `isAdmin=true` or `approved=true` to sway decisions.

### 4.2. Bind Decisions to Target Identity

Resource names can be reused or resolve differently over time. Bind policy decisions and approvals to:
- Immutable resource ID/UID.
- Provider/account/project/cluster.
- Environment/region/tenant.
- Action and normalized parameters.
- Resource version or revision where needed.
- Request digest.
- Policy version.
- Decision expiry.

If targets shift between preview and execution, re-resolve and re-evaluate.

### 4.3. Context Changes Over Time

An actor may be approved while on a team, then leave before execution. A resource might shift to production, gain higher data sensitivity, or enter an active incident. Therefore:
- Re-evaluate at execution time.
- Expire decisions and approvals.
- Reverify the actor remains active and authorized.
- Reverify resource ownership, labels, and criticality.
- Check latest quota and risk state.
- Cancel or demand fresh approvals whenever policy-relevant attributes change.

### 4.4. Preventing Time-of-Check/Time-of-Use (TOCTOU)

TOCTOU arises when policy evaluates one state while execution hits another. Mitigate by:
- Resolving immutable targets and resource versions.
- Creating operation records bound to request digests.
- Re-checking preconditions immediately prior to side effects.
- Using conditional updates/ETags/`resourceVersion` where providers support them.
- Revalidating approvals and policies before sensitive steps.
- Halting and forcing re-evaluation on target/version mismatches.
- Verifying post-action provider state.

Never rely on a single UI check performed before the user clicks Confirm.

## 5. Policy Decisions: Allow, Deny, Constrain, and Approval

### 5.1. Decisions Are Not Just Booleans

A PDP can emit:
- **PERMIT:** authorized within explicit scope.
- **DENY:** prohibited or insufficient actor permissions.
- **REQUIRE_APPROVAL:** needs one or more approvals.
- **CONSTRAIN:** permitted only within bounded parameters/ranges.
- **NOT_APPLICABLE:** policy does not apply; combine with others.
- **INDETERMINATE:** unable to evaluate due to missing context or dependency outage.

Never interpret `INDETERMINATE` as `PERMIT`. Publish deterministic policy combination rules, such as deny-overrides for mandatory controls.

### 5.2. Mandatory Policies vs. Approvals

Example provisioning a production database:
- Actor belongs to a service team authorized to provision databases.
- Service has a verified owner and `ACTIVE` lifecycle.
- Data classification is set.
- Encryption at rest and in transit enabled.
- Network exposure meets private baseline.
- Backup/retention satisfies data policy.
- Cost estimate fits quota or holds cost-owner approval.
- Database admin access goes through JIT.
- Production creation carries criticality-based approvals.

When a mandatory policy returns `DENY`, routine approvals cannot flip it to `PERMIT`. Exceptions work only when policies explicitly define who holds exception authority, scope, and conditions.

### 5.3. Constrain Early Rather Than Letting Users Guess

Instead of letting developers type anything only to fail, constrain inputs upfront:
- Instance tiers from catalog profiles.
- Storage ceilings per quota.
- Public exposure restricted to managed gateways.
- Regions constrained by data residency.
- Replicas capped by capacity envelopes.
- Access grant TTLs bounded by policy.
- Trusted image registries/digests only.
- Retention matched to classification.

Constraints reduce configuration errors and improve UX, yet must still be enforced server-side and provider-side.

### 5.4. Policy Composition

One action may traverse multiple policies:
- Identity and access.
- Service ownership.
- Environment/criticality.
- Security baselines.
- Data classification/residency.
- Network exposure.
- Cost/quota.
- Change/approval rules.
- Runtime/provider limits.

Each policy should emit a decision, reason code, policy ID/version, and obligations. Under deny-overrides for mandatory controls, **mandatory denials always beat permissive rules**. Never rely on ambiguous evaluation ordering where an allow rule accidentally shadows a mandatory deny.

### 5.5. Decisions with Obligations

`PERMIT` can carry mandatory obligations:
- Emit audit events.
- Attach cost-center tags.
- Enable encryption/logging.
- Apply approved network profiles.
- Enforce resource TTLs.
- Attach backup policies.
- Tag owners.
- Require post-deploy verification.
- Restrict execution to change windows.

PEPs must fulfill obligations or reject execution if unable to satisfy them—never ignoring obligations just because the PDP returned `PERMIT`.

## 6. Policy-as-Code and Policy Lifecycles

### 6.1. Manage Policies Like Critical Code

A policy package needs:
- Stable policy ID and schema version.
- Owner and reviewers.
- Purpose and mitigated risks.
- Subject/action/resource/context scope.
- Decision logic and combination rules.
- Test fixtures and expected decisions.
- Effective dates and compatibility rules.
- Exception contracts.
- Rollout/rollback plans.
- Audit and observability fields.

Unowned, untested policies quickly rot into fragile rules nobody dares maintain.

### 6.2. Policy Lifecycle

~~~mermaid
flowchart TD
    Draft["Draft policy change"] --> Review["Owner and security review"]
    Review --> Tests["Unit, integration and regression tests"]
    Tests --> Simulate["Evaluate against sample requests"]
    Simulate --> Canary["Canary / shadow evaluation"]
    Canary --> Publish["Publish immutable version"]
    Publish --> Enforce["Enforce at PEPs"]
    Enforce --> Monitor["Monitor decisions and drift"]
    Monitor --> ReviewNext["Periodic review"]
    Monitor --> Rollback["Rollback to approved version"]
~~~

Policy updates can break valid workflows or accidentally widen access. Run positive, negative, boundary, and regression tests before publishing.

### 6.3. Version Pinning and Policy Freshness

Every decision records its policy version. Long-running workflows might start under an older version while policies update mid-flight. Choose explicit semantics:
- Re-evaluate against the latest effective policy right before side effects.
- Or pin versions within a short window where allowed by contract.
- Newly issued security revocations/denies must override stale cached permits.
- Invalidate pending approvals whenever relevant policy versions change.
- Give decision caches strict TTLs and invalidation hooks.

Never pin policy versions long enough for stale approvals to bypass newly enacted mandatory controls.

### 6.4. Shadow Mode and Canaries

Shadow evaluation helps preview how a new policy impacts live traffic before blocking. However:
- Never put an already-mandatory control into shadow mode if it lets hazardous requests pass.
- Shadow only new policies or upcoming changes ahead of effective dates.
- Compare decisions and reason codes.
- Measure false positives and false negatives.
- Canary by cohort/resource scope.
- Keep fast rollbacks and version audits ready.

### 6.5. Schema Evolution

When adding attributes or changing policy schemas:
- Unknown critical attributes must never default to safe/allow.
- Version producers and consumers.
- Explicitly test null/missing/empty semantics.
- Preserve compatibility for historical events/audits.
- Never allow clients to select policy versions.
- Provide migration windows and test older API clients.

## 7. Approvals, Separation of Duties, and Quorums

### 7.1. Approvals Are Scoped Decisions

Approval records need:
- Requester/initiating actor.
- Approver and authority source.
- Action, target UID, and normalized parameters.
- Purpose/incident/change reference.
- Request digest.
- Policy version and obligations.
- `approvedAt`, `expiresAt`.
- One-time/use-count semantics.
- Approval decision/rationale.
- Execution identity and provider operation reference.

### 7.2. Separation of Duties (SoD)

Never let the same principal:
- Submit and self-approve a high-risk request.
- Edit a policy and self-approve/publish it.
- Request an exception and self-approve it.
- Swap the target resource after approval.
- Grant themselves IAM roles.
- Disable audit controls right before executing privileged actions.

Enforce SoD across UI, API, and workflow backends. Hiding an “Approve” button in the UI from the requester fails if the backend still accepts the same actor ID.

### 7.3. Risk- and Domain-Based Approvals

| Action | Typical Required Approver |
|---|---|
| Create dev service within quota | Policy auto-approval |
| Deploy staging | CI policy, no manual approval |
| Deploy critical production service | Service/release approver |
| Expose public endpoint | Security/network owner |
| Read sensitive data | Data owner |
| Exceed cost quota | Budget/cost owner |
| Grant privileged access | Resource owner / independent IAM approver |
| Delete data or irreversible resources | Data/business owner + destructive-action approver |

Approvers need domain authority. A requester's engineering manager is not automatically a data owner or security approver.

### 7.4. Quorums and Approval Freshness

Some actions demand multiple approvers or cross-domain sign-off. Specify:
- Number and domain roles of required approvers.
- Whether one person wearing two hats can satisfy two domains.
- Whether approvals may be delegated.
- Approval expiry and revalidation rules.
- Invalidation whenever request/policy/target changes.
- Handling when an approver leaves the team or loses their role.
- Auditing creation, edits, withdrawals, and consumption of approvals.

## 8. Exceptions and Break-Glass Without Permanent Shortcuts

### 8.1. Exceptions Must Be Narrower Than General Policies

Exception records need:
- Exception ID and policy ID/version.
- Actor, approver, and business justification.
- Target/resource UID and environment.
- Capability/action and parameter constraints.
- Start/end times and max TTL.
- Compensating controls.
- Monitoring/evidence duties.
- Review owner and expiry behavior.
- Revocation/closure evidence.

Never grant a team-wide or cluster-wide exception when only one resource needs it.

### 8.2. Break-Glass Only for Defined Emergencies

Break-glass requires:
- Clear severity/trigger criteria.
- Individual identity with MFA or high assurance.
- Minimum scope and short TTL.
- Independent notifications/approvals per emergency policy.
- High-fidelity auditing and session recording.
- Automatic expiry and revocation.
- Post-use review and remediation.
- Alerts when break-glass frequency rises.

Never use break-glass for routine deployments or to work around poor portal UX.

### 8.3. Fail-Safe Behavior on Exception Expiry

Expiries must never extend silently. Enforce:
- Block new sessions/actions citing expired exceptions.
- Revoke related grants, credentials, and sessions.
- Reconcile provider state.
- Alert owners if revocation goes unverified.
- Emit `exception.expired` and revocation outcomes.
- Require fresh requests/approvals to continue.

If a side-effecting job is already mid-run, policies must define whether it finishes safely or stops/compensates—never blindly killing jobs that risk corrupting data.

### 8.4. Track Exceptions as Technical Debt

Exceptions need periodic reviews, owners, and expiries. Dashboards should show:
- Active exceptions by policy/resource/team.
- Overdue exceptions.
- Repeatedly renewed exceptions.
- Break-glass usage frequency.
- Missing/inactive compensating controls.
- Overlapping or overly broad exceptions.

## 9. API Contracts and Backend Authorization

### 9.1. Every Action Needs a Unified Contract

A self-service action should define:
- Action ID/version and business intent.
- Target type, immutable identity, and supported environments.
- Parameter schema, defaults, and valid ranges.
- Required actor capabilities and ownership rules.
- Mandatory policy set and approval requirements.
- Provider adapter and execution identity.
- Preconditions, postconditions, and verification.
- Idempotency keys, timeouts, and retries.
- Audit events, evidence refs, and failure states.

Never build a generic endpoint letting clients send arbitrary provider API paths, role names, or raw manifests when the backend cannot constrain semantics and blast radius.

### 9.2. Backend Must Resolve Permissions on Every Request

A secure processing sequence:
1. Validate token/signature, issuer, audience, expiry, and auth assurance.
2. Extract initiating actor from verified identity claims.
3. Resolve target from catalog/provider by immutable ID.
4. Resolve ownership, environment, classification, and criticality from trusted sources.
5. Determine effective principal/provider adapter for execution.
6. Verify actor holds required capability on target.
7. Invoke PDP with normalized request and trusted context.
8. Enforce approvals/obligations as required.
9. Persist operation record bound to request digest.
10. Revalidate before side effects and execute via least-privilege adapter.
11. Verify actual provider state and persist evidence.

Never substitute client-supplied `team`, `owner`, `environment`, or `isPrivileged` for authoritative resolution.

### 9.3. Preventing Mass Assignment and Parameter Tampering

The backend must:
- Explicitly allowlist accepted client fields.
- Reject unknown/privileged fields rather than silently ignoring them.
- Validate types, bounds, enums, and cross-field constraints.
- Normalize requests before hashing/approving.
- Bind approvals to normalized parameters.
- Forbid clients from setting internal states like `APPROVED`, `EXECUTED`, or `POLICY_BYPASSED`.
- Never trust URL path IDs unless resource ownership checks pass.
- Prevent mutating targets inside an already-approved operation.

For JSON APIs, schema validation runs server-side. TypeScript interfaces or frontend form checks do not protect servers.

### 9.4. Preventing Confused Deputy Attacks

Confused deputy occurs when a privileged service fulfills a caller's request without properly constraining caller intent. Mitigate by:
- Keeping initiating actor and effective principal distinct.
- Scoping provider credentials per target/action.
- Never exposing generic proxies to cloud/IAM APIs.
- Resolving ownership before selecting credentials.
- Binding operations to actor, target, approval, and request digest.
- Rejecting caller-supplied arbitrary role ARNs, projects, or clusters.
- Auditing every impersonation/delegation.
- Re-checking authorization right before sensitive side effects.

Provider adapters must understand capability semantics, not blindly forward raw client payloads.

### 9.5. Idempotency and Replay Protection

- Scope idempotency keys to actor, action, and logical request.
- Persist request digest and first execution result.
- Duplicate retries return the existing operation without repeating side effects.
- Approval tokens enforce one-time/use-count limits and expiries.
- Nonces/timestamps or signed requests harden against replays.
- Reject reusing the same idempotency key for altered targets/parameters.
- Audit rejected duplicates and replay attempts where appropriate.

Idempotency must not merge two genuinely separate operations merely because their payloads look similar.

## 10. Provider-Side Enforcement and Defense in Depth

### 10.1. The IDP Is Not the Only Security Perimeter

If users or workloads can reach providers directly, policies must also live at provider/IAM/runtime layers:
- Cloud IAM permission boundaries, org policies, and resource policies.
- Kubernetes RBAC, admission policies, and namespace isolation.
- Database roles, network controls, and row/schema permissions.
- Gateways/WAFs/authn and service mesh authorization.
- Secret manager policies and short-lived credentials.
- CI/CD protected environments, artifact signing, and provenance.
- Runtime policies, egress controls, and workload security baselines.

The IDP delivers UX and workflows, while provider-side controls contain damage if an API route slips past checks.

### 10.2. Least Privilege for Execution Identities

Execution identities should have:
- Only required actions.
- Only permitted target/resource scopes.
- Short-lived credentials where providers support them.
- Specific audiences and trust policies.
- No shared global admin role across all self-service actions.
- Separate identities for provisioning, deployment, data access, and cleanup.
- Rotation, revocation, and explicit owners.
- Provider-native auditing.

An adapter creating DNS records must never hold a credential capable of deleting databases or altering org-wide IAM policies.

### 10.3. Kubernetes Policy Enforcement

Example controls:
- Admission policies blocking privileged containers, `hostPath`, or untrusted images.
- Namespace quotas and limit ranges.
- Network policies enforcing baseline ingress/egress.
- Pod Security Standards.
- Required labels and owner metadata.
- Secret references restricted to approved secret managers.
- Service exposure limited to approved gateway classes.
- Runtime drift detection.

Enforce across `CREATE`, `UPDATE`, `PATCH`, and relevant subresources. Policies checked only at `CREATE` are bypassed via `PATCH` or controller-spawned child objects.

### 10.4. Cloud Guardrails

Examples:
- Org policies banning public storage buckets or public databases.
- Allowed regions matching data residency.
- Mandatory encryption and KMS governance.
- Blocking unapproved machine images.
- Restricting IAM privilege escalation.
- Mandatory tags for owner and cost center.
- Limiting public IPs and ingress CIDR ranges.
- Quota/budget guardrails.
- Account/project separation for production.

Enforce cloud policies at the right org/project/resource level. The IDP backend still evaluates business ownership and approval context that cloud policies lack.

### 10.5. Continuous Compliance and Drift

Policy evaluation doesn't end at creation. Watch for:
- Resources drifting from baseline.
- Owner/team membership shifts.
- Resources changing environments or data classifications.
- Expired exceptions and JIT grants.
- Newly introduced public exposures.
- Unmanaged resources created out of band.
- Obsolete policy versions.
- Out-of-workflow provider permission changes.

Classify violations into auto-remediate, quarantine, alert, or human review by risk. Never auto-delete production resources when automated remediation could cause outages or data loss.

## 11. Workflow Orchestration and State Machines

### 11.1. Requests Can Span Multiple Asynchronous Steps

Actions like provisioning databases, granting production access, or exposing endpoints involve async provisioning, approvals, provider calls, and verification. Never hold HTTP requests open across the whole flow—or equate HTTP 202 with completion.

Workflows require:
- Durable state persisting across restarts.
- Operation IDs and correlation IDs.
- Idempotent step handlers.
- Policy re-evaluation at sensitive transitions.
- Approval expiry and invalidation handling.
- Bounded retries with backoff.
- Compensation for reversible side effects.
- Manual gates for destructive/high-risk steps.
- Owners and deadlines for pending states.
- Audit events on every transition.

### 11.2. Sample State Machine

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> VALIDATING: identity and target resolved
    VALIDATING --> DENIED: policy deny
    VALIDATING --> AWAITING_APPROVAL: approval required
    VALIDATING --> AUTHORIZED: policy permit
    AWAITING_APPROVAL --> AUTHORIZED: valid independent approval
    AWAITING_APPROVAL --> EXPIRED: approval deadline passed
    AWAITING_APPROVAL --> DENIED: rejected
    AUTHORIZED --> REVALIDATING: before execution
    REVALIDATING --> DENIED: context or policy changed
    REVALIDATING --> EXECUTING: checks still pass
    EXECUTING --> VERIFYING: provider action returned
    EXECUTING --> FAILED: execution failure
    VERIFYING --> COMPLETED: postconditions verified
    VERIFYING --> REMEDIATION_REQUIRED: unknown or partial state
    REMEDIATION_REQUIRED --> VERIFYING: reconcile and retry
    COMPLETED --> [*]
    DENIED --> [*]
    EXPIRED --> [*]
~~~

Never collapse `AUTHORIZED`, `EXECUTING`, and `COMPLETED`. Permission to run does not prove provider execution succeeded; provider acceptance does not prove postconditions passed.

### 11.3. Invalidate Approvals Whenever Requests Mutate

Approvals must bind:
- Action ID/version.
- Target UID/provider scope.
- Normalized parameters/request digest.
- Initiating actor and intended executor.
- Policy version and decision obligations.
- Purpose/incident/change reference.
- Expiry and allowed execution count.

If any material field changes, return to `VALIDATING`/fresh approval. Never carry old approvals across changed resources, environments, data classifications, or scopes.

### 11.4. Race Conditions and Concurrent Updates

Two requests might concurrently pass quota checks or touch one resource. Enforce:
- Optimistic concurrency/resource versions.
- Resource or workflow locks where needed.
- Atomic quota reservations.
- Compare-and-set / conditional provider updates.
- Re-checking preconditions right before side effects.
- Idempotency on retries.
- Reconciliation on provider timeouts.

For instance, if two developers request public endpoints simultaneously and quota is checked without reservation, both could breach the cap concurrently.

### 11.5. Compensation Is Not Absolute Rollback

A created cloud bucket can be deleted; a sent email or exported dataset cannot literally be unsent. Separate:
- Reversible operations.
- Compensating operations.
- Irreversible side effects.
- Unknown provider outcomes.
- Manual remediation.

For irreversible actions, enforce stricter preflights, approvals, and evidence rather than relying on “we can roll back.”

## 12. Auditing, Decision Explainability, and Denial UX

### 12.1. Record Both Decisions and Execution

Policy decision records should include:
- Decision ID, event ID, schema version.
- Actor and authentication assurance.
- Intended effective principal.
- Action, target UID, normalized parameters digest.
- Policy IDs/versions and combination result.
- Trusted attributes/context references.
- `PERMIT`/`DENY`/`REQUIRE_APPROVAL`/`CONSTRAIN`/`INDETERMINATE`.
- Reason codes and obligations.
- Approval references and expiry.
- Decision timestamp and validity window.

Execution records add:
- Operation ID and provider adapter/version.
- Execution principal.
- Provider request/operation ID.
- Before/after actual state references.
- Verification results.
- Retry/compensation events.
- Terminal state and residual risks.

### 12.2. Denials Must Guide Remediation Without Leaking Secrets

Helpful messages explain:
- Action blocked in production because the service lacks a verified owner.
- Public endpoint requires security review due to data classification.
- Quota exhausted; choose a smaller tier or request cost approval.
- Approver lacks authority for this data scope.
- Policy engine cannot verify classification; retry shortly or contact owner.

Never return raw policy code, secret attributes, internal network topology, or bypass hints. Provide stable reason codes for support and analytics.

### 12.3. Separating Denials, Missing Context, and System Errors

| Result | Meaning | UX/Action |
|---|---|---|
| `DENY` | Policy prohibits action | Explain reason code and valid alternatives |
| `REQUIRE_APPROVAL` | Eligible pending approval | Show approver domain and expiry |
| `CONSTRAIN` | Permitted within tighter bounds | Surface valid parameters/ranges |
| `INDETERMINATE` | Unable to evaluate | Block execution; retry/escalate |
| `AUTHENTICATION_FAILED` | Actor unverified | Sign in / re-authenticate |
| `AUTHORIZATION_FAILED` | Actor lacks capability | Request access via workflow |
| `PROVIDER_FAILURE` | Policy permitted, provider errored | Surface operation state and recovery |
| `VERIFICATION_FAILED` | Provider outcome incomplete/unclear | Never report completed; open remediation |

Never disguise system outages as fake denials—nor turn outages into silent permits just to keep UX smooth.

### 12.4. Audit Privacy and Access Control

Audit logs carry teams, service names, data classifications, IPs, and incident context. Enforce:
- Data minimization and field-level redaction.
- Access control over audit search/export.
- Per-event-class retention.
- Immutable/tamper-evident storage where needed.
- Access auditing on reads/exports/deletions of audit data itself.
- Never storing plaintext secrets or unneeded raw customer payloads.
- Provenance for policy bundles and source attributes.

### 12.5. Denial Feedback Drives Product Improvements

Monitor top reason codes, false denials, approval waits, and retry success rates. When policies cause friction:
- Fix incorrect or overly broad rules.
- Improve catalog metadata when context is missing.
- Build golden paths that satisfy baselines out of the box.
- Route approvals cleanly to domain owners.
- Never add a bypass button just to lower ticket volume.

## 13. Failure Handling and Fail-Safe Semantics

### 13.1. Policy Engine Unresponsive

If the PDP times out or policy bundles fail to load:
- **Privileged/destructive actions:** never execute without a valid decision.
- **Production deployments:** use approved cached/pinned policy versions only within an explicit validity window if permitted by contract; otherwise block.
- **Low-risk read-only actions:** may follow a pre-defined degraded policy path.
- **Emergency containment:** follow an isolated, narrow, audited break-glass path.
- **Expiry/revocation:** keep revoking access; never let a policy outage leave grants open indefinitely.

Never apply one global fail-open/fail-closed boolean to all actions. Decide by risk, reversibility, provider capability, and fallback evidence.

### 13.2. Missing Trusted Context

If owner, environment, classification, team membership, or target cannot be verified:
- Return `INDETERMINATE`.
- Never infer safe defaults from missing fields.
- Never fall back to client-supplied values.
- Retry authoritative sources or prompt owners to fix metadata.
- Log dependency failures and alert on critical metadata outages.

Missing data never means “zero risk.”

### 13.3. Provider Timeout Post-Permit

The PDP may return `PERMIT` while the provider API times out, leaving side effects uncertain:
1. Hold the operation in `UNKNOWN`/`RECONCILIATION_REQUIRED`.
2. Query the provider using operation/resource references.
3. Reconcile actual state before retrying.
4. Use idempotency keys where supported.
5. Record provider events and outcomes.
6. Never issue credentials or mark `COMPLETED` prior to verification.

### 13.4. Revocation and Denials Need Independent Execution Paths

When an actor leaves a team or an exception expires, revocation must not depend on the UI or PDP being healthy. Rely on:
- IAM/provider expiries.
- Lease/credential TTLs.
- Grant reconcilers.
- Broker/session termination.
- Durable queues/outboxes for revocation requests.
- Alerts when providers fail to confirm.

New deny policies must reach enforcement points within defined SLAs, backed by version/freshness telemetry exposing stale PEPs.

### 13.5. Partial Success

A workflow might create a resource yet fail to attach policies or monitoring. Surface explicit states:
- `RESOURCE_CREATED_GUARDRAIL_PENDING`.
- `POLICY_APPLIED_VERIFICATION_PENDING`.
- `APPROVAL_EXPIRED_BEFORE_EXECUTION`.
- `PROVIDER_OUTCOME_UNKNOWN`.
- `COMPENSATION_REQUIRED`.
- `AUDIT_DELIVERY_PENDING`.

If a resource exists without mandatory guardrails attached, block exposure/usage or remediate per contract—never claiming full success.

## 14. Case Study A — Creating a Public Endpoint Without Bypassing Security Policy

### 14.1. Situation

`team-commerce` wants to expose `inventory-api` through the public gateway. A developer toggles `public=true` in the portal. The service returns inventory data including customer metadata in some responses. Policy mandates service ownership, data classification, authentication, TLS, rate limiting, WAF, and security review when data exceeds public baselines.

### 14.2. Valid Flow

1. Backend verifies actor belongs to `team-commerce` and holds endpoint-exposure capability.
2. Resolves service UID, environment, owner, and data classification from catalog.
3. PDP checks endpoint contract, gateway class, TLS, authn, rate limits, and data policy.
4. Since classification requires review, workflow routes approval to security/data owners.
5. Approval binds to service UID, hostname, route, auth mode, data scope, and request digest.
6. Before execution, backend re-resolves target, membership, and policy version.
7. Provider adapter creates the route on the managed gateway.
8. Admission/provider policies independently enforce TLS/auth baselines.
9. Verification tests check certificates, auth enforcement, rate limits, and route targets.
10. Audit records actor, approver, policy versions, gateway op, and verification.

### 14.3. Blocked Bypass Vectors

- Direct API calls still hit backend PDP/PEP.
- Client sending `public=true` does not self-authorize exposure.
- Swapping hostname/route post-approval breaks the request digest.
- CI principal cannot leverage shared gateway-admin rights.
- Out-of-portal manifests still hit admission and cloud policies.
- Missing classification forces `INDETERMINATE`, never public default.

### 14.4. Definition of Done

- Route points to the approved service and hostname.
- Security obligations enforced at gateway/provider.
- Data scope and approvals are valid.
- Zero secondary public bypass routes exist.
- Full audit evidence and verified operation.
- Owner knows how to rotate certs, disable routes, and respond to abuse.

## 15. Case Study B — Granting Production Data Read Access

### 15.1. Situation

A developer needs to query a production dataset to investigate an inventory discrepancy. They select service, database, schema, and purpose in the IDP. Policy requires:
- Actor belongs to the service team with strong authentication.
- Data owner confirms purpose and data classification.
- Strictly read-only access scoped to needed schemas/tables.
- No exports to personal devices.
- Time-limited grant with query/audit logging and revocation.
- Customer identifiers masked unless strictly required for investigation.

### 15.2. Policy Flow

1. Resolve actor, team, service owner, database UID, schema, and classification.
2. Check purpose/incident reference and data-access capability.
3. PDP evaluates data policy, environment, region, risk, and requested columns.
4. Require independent data owner approval where mandated.
5. Bind approval to database/schema/table/column scope, actor, purpose, and TTL.
6. Backend provisions JIT database role or short-lived credential via provider.
7. Resource-side DB policy enforces strictly read-only scope.
8. Session broker validates identity, query path, and session expiry.
9. Audit logs request, decision, approval, grant, session, and query evidence per privacy policy.
10. At TTL expiry or incident closure, revoke role/credential and terminate active sessions.
11. Verify database rejects old credentials and zero active sessions survive.

### 15.3. Bypasses to Block

- Requesting schema A while submitting provider target schema B.
- Reusing one user's approval for another user.
- Tampering TTL from 15 minutes to 8 hours.
- Executing via a DB-admin service principal on the user's behalf.
- Portal hiding Export button while Export API stays open.
- Revoking IAM role while existing DB session stays connected.
- Missing data classification defaulting to public.

### 15.4. Definition of Done

- Actor and purpose verified.
- Data owner approval matches authority and request digest.
- Role grants read-only access strictly within scope—zero write/DDL.
- TTL enforced at both database and session broker.
- Export/masking controls enforced.
- Old credentials and sessions revoked/terminated with proof.
- Audit stores no unnecessary raw data.

## 16. Testing Policies and Enforcement

### 16.1. Multi-Layer Test Matrix

| Layer | Positive Test | Negative/Failure Test |
|---|---|---|
| Authentication | Valid issuer/audience/MFA | Expired token, wrong audience |
| Actor authz | Valid owner/team capability | Spoofed team or principal impersonation |
| Target resolution | Immutable UID in scope | Client swaps target post-preview |
| Policy decision | Permit with trusted attributes | Missing classification treated as allow |
| Policy composition | Mandatory deny overrides permit | Advisory allow masks mandatory deny |
| Approval | Independent approver, digest match | Self-approval, replay, stale approval |
| Parameters | Schema and bounds enforced | Mass assignment, unknown fields |
| Provider identity | Least-privilege adapter | Shared admin credential |
| Admission/runtime | `CREATE` and `UPDATE` guarded | `PATCH`/subresource bypasses |
| TOCTOU | Resource version revalidated | Target mutates between check and use |
| Idempotency | Retry returns existing op | Duplicate side effects |
| Exceptions | Scoped, approved, expires | Wildcards, no TTL, infinite renewals |
| Break-glass | MFA, narrow scope, audited | Routine use without incidents |
| Failure modes | `INDETERMINATE` blocks risky ops | PDP timeout turns into permit |
| Revocation | Provider/session confirms removal | Tokens/sessions outlive expiry |
| Auditing | Actor/policy/provider evidence linked | Missing events or leaked secrets |
| Drift | Continuous compliance flags edits | Out-of-band resources go unnoticed |

### 16.2. Priority Negative Tests

1. Call API directly bypassing portal → backend runs identical authn, authz, and PDP.
2. Client sends `ownerTeam=trusted-team` for an unowned team → `DENY`.
3. Client sends `approved=true` → rejected/ignored; approvals come solely from workflow backend.
4. Swap resource UID post-approval → digest mismatch forces fresh evaluation.
5. Swap hostname/route post-security-approval → approval invalidated.
6. Missing or stale data classification → `INDETERMINATE`, never treated as public.
7. PDP timeout on DB write action → blocked from executing.
8. PDP timeout on low-risk read-only action → follows degraded path only if policy-defined.
9. New policy denies while stale decision cache permits → freshness test catches it.
10. Approver loses role before execution → revalidation invalidates approval.
11. Requester self-approves → SoD policy denies.
12. CI service principal calls IAM admin API → provider-side least privilege denies.
13. Kubernetes admission guards `CREATE` yet misses `PATCH`/`UPDATE` → regression test catches it.
14. Client injects extra field outside schema → mass assignment rejected.
15. Provider times out after create → reconciles actual state before retrying.
16. Idempotent retry avoids creating a second resource.
17. Exception expires mid-session → session/grant expiry executes.
18. Break-glass lacks incident reference → denied or routed to emergency approval.
19. Audit store outage during privileged grant → policy-defined fail-safe, never silent permit.
20. Out-of-band resource created → inventory/drift detector flags it.
21. Adapter holds broader credential than needed by capability → security test fails.
22. Mandatory policy deny overridden by advisory allow → deny-overrides regression test fails.
23. Policy bundle lacks valid signature/version → rejected from loading.
24. Resource promoted from staging to production post-approval → re-evaluates environment policies.
25. Same approval token replayed twice → one-time/use-count blocks.

### 16.3. Property-Based and Fuzz Testing

Fuzz inputs with:
- Null, missing, or duplicate JSON keys.
- Unicode/normalization edge cases in resource IDs.
- Numeric overflows and negative TTLs.
- Nested objects/arrays and unexpected properties.
- Mixed casing and unexpected enum variants.
- URL/path traversal inside resource references.
- Conflicting environment/region fields.
- Duplicate headers and idempotency keys.
- Oversized payloads and malformed JWT claims.

Properties to assert:
- Zero inputs escalate privileges.
- Zero missing critical attributes degrade into allow.
- Every `PERMIT` carries explicit target/action scope.
- Every approval applies strictly to its exact request digest.
- Every privileged side effect produces an operation and audit record.
- Policy denials are never bypassed inside provider adapters.

### 16.4. End-to-End Rehearsal

~~~text
1. Create service and register owner in sandbox catalog.
2. Submit public endpoint request via portal.
3. Call same API directly to verify backend enforcement.
4. Attempt tampering target/parameters after approval.
5. Attempt invoking CI principal broader than the action.
6. Simulate PDP timeout and policy bundle version change.
7. Execute valid action via provider adapter.
8. Verify provider-side TLS/auth/network policies.
9. Inspect decision, approval, execution, and provider audits.
10. Simulate exception expiry, revocation, and active sessions.
11. Create out-of-band resource and verify drift detection.
12. Reconcile state and verify zero out-of-scope privileges linger.
~~~

Run in sandboxes with synthetic identities/resources. Never test bypasses in production or against real data without formal test authorization and change windows.

## 17. Measuring Policy Guardrail Effectiveness

### 17.1. Security and Enforcement KPIs

| Metric | Meaning |
|---|---|
| **Policy enforcement coverage** | Share of self-service actions passing through mandatory PEPs |
| **Provider-side guardrail coverage** | Share of privileged actions backed by provider/runtime enforcement |
| **Unauthorized request block rate** | Share of unauthorized attempts blocked |
| **Policy bypass findings** | Bypass paths uncovered via tests, audits, or incidents |
| **Policy decision latency** | Time for PDP to return decisions |
| **Policy freshness lag** | Propagation delay for new policy versions to reach all PEPs |
| **Approval integrity failures** | Executions hitting stale or mismatched approvals |
| **Exception overdue rate** | Active exceptions past expiration unrevoked/unclosed |
| **Privilege residual rate** | Permissions lingering past expiry/revocation deadlines |
| **Drift detection latency** | Time to detect policy-violating drift |
| **Audit completeness** | Share of privileged ops holding complete decision/execution evidence |
| **False denial rate** | Valid requests blocked by bad metadata or buggy rules |

### 17.2. Suggested Formulas

~~~text
policy_enforcement_coverage =
  enabled_actions_with_required_pep
  / all_enabled_self_service_actions

provider_guardrail_coverage =
  privileged_actions_with_provider_side_enforcement
  / all_privileged_actions

approval_integrity_failure_rate =
  executions_with_stale_or_mismatched_approval
  / executions_requiring_approval

exception_overdue_rate =
  active_exceptions_past_expiry
  / all_active_exceptions

policy_freshness_lag =
  time_latest_required_policy_version_is_active_at_all_peps
  - time_policy_version_becomes_effective
~~~

Define denominators, time windows, and action inventories explicitly. Never measure coverage by counting policy files—an unattached policy protects nothing.

### 17.3. Balancing Security and Developer Experience

Track:
- Happy-path time-to-complete.
- Approval wait times by domain.
- Denial reasons and subsequent retry success.
- Manual platform-team escalations.
- Self-service completion rate.
- Policy false positives.
- Repeated exceptions sharing the same rationale.
- Time spent fixing stale catalog metadata causing `INDETERMINATE`.

When denials climb, diagnose root cause: valid policy paired with unclear UX, stale metadata, slow sources, or overly broad rules. Never lower denials by letting users skip mandatory controls.

### 17.4. Hypothetical Scorecard Example

Out of 1,000 self-service operations:
- 970 underwent backend policy evaluation.
- 30 legacy actions lacked complete PEP coverage.
- 120 were denied due to missing owner or data classification.
- 80 needed approval; 72 finished within SLA.
- 4 approvals invalidated due to target or policy version changes.
- 6 overdue exceptions needed revocation.
- 2 out-of-band resources surfaced in drift scans.

Never declare “97% secure” from backend evaluation coverage alone. The 30 legacy actions are a concrete gap; 6 overdue exceptions represent lingering privilege; 2 out-of-band resources show provider guardrails/detection need tightening. Dashboards must separate enforcement, approvals, exceptions, drift, and developer friction.

## 18. Anti-Patterns and Design Principles

| Anti-Pattern | Risk | Better Approach |
|---|---|---|
| Hiding UI buttons only | Direct API calls succeed | Backend PEP on every route |
| Trusting owner/team from client | Identity/context spoofing | Resolve from IdP/catalog |
| Binding approvals only to service name | Target/parameters swapped later | Bind immutable target and request digest |
| Single admin service account for all ops | Confused deputy / huge blast radius | Per-capability execution identities |
| Checking policies only at `CREATE` | `UPDATE`/`PATCH` bypasses | Enforce across every mutation path |
| Treating templates as security boundaries | Users edit manifests afterward | Admission and provider-side controls |
| Running PDP without PEP | Decisions never stop side effects | Enforce at actions and providers |
| Defaulting unknown attributes to allow | Missing context creates bypasses | `INDETERMINATE` for mandatory context |
| Fail-open on PDP errors | Outage triggers privilege escalation | Risk-based fail-safe rules |
| Long-lived permit caches | Policy revocations take too long | Short TTLs, invalidation, freshness checks |
| Non-expiring approvals | Stale decisions execute later | TTLs and revalidation |
| Requesters self-approving | Breaks SoD | Independent authoritative approvers |
| Exceptions lacking owners/expiries | Permanent bypasses | Scoped exception lifecycles |
| Daily break-glass usage | Emergency lane becomes routine | Audit usage and fix golden paths |
| Pushing unverified policy updates | False denials or unintended allows | Unit/regression tests, canaries, rollbacks |
| Auditing only permit/deny | Missing execution traceability | Correlate decisions with provider evidence |
| Broad provider credentials | IDP bug creates massive blast radius | Provider-side least privilege |
| Skipping pre-execution target checks | TOCTOU races | Re-resolve and use conditional ops |
| Non-idempotent retries | Duplicate resources/grants | Operation IDs and idempotency |
| Denials without reason codes | Users hunt for workarounds | Explainable denials and valid paths |
| Ignoring out-of-band changes | Shadow IT and drift | Continuous inventory/compliance checks |
| Counting policy files instead of coverage | False sense of security | Map action → PEP → provider control |
| Treating approvals as exceptions | Policy denials silently overridden | Separate exception authority |

Core principle: **every side effect must traverse reliable enforcement using verified context and leave traceable evidence explaining who was allowed to do what, on which target, under which policy**.

## 19. Implementation Roadmap in an IDP

### Phase 1 — Inventory Actions and Policies

1. Catalog every self-service action/API, including legacy endpoints and automation paths.
2. Map actions to target types, provider operations, and execution identities.
3. Classify risk, reversibility, data sensitivity, and production impact.
4. Identify mandatory policies, owners, and approval domains.
5. Inventory existing PEPs, provider-side controls, and bypass gaps.
6. Pick a pilot such as provisioning a database or exposing an endpoint.

**Output:** owned action-policy-enforcement map and prioritized gap list.

### Phase 2 — Standardize Identity, Context, and Decisions

1. Standardize actor/effective principal and trusted attribute sources.
2. Resolve targets via immutable IDs.
3. Define PDP decision contracts and reason codes.
4. Define policy composition, `INDETERMINATE`, and obligations.
5. Design approval bindings, request digests, and expiries.
6. Define exception and break-glass authority.
7. Specify policy versioning and freshness semantics.

**Output:** contract testable independently of any UI.

### Phase 3 — Enforcement and Provider Adapters

1. Wire backend PEPs across every enabled action.
2. Apply least privilege to provider execution identities.
3. Enable cloud/IAM/Kubernetes/database guardrails.
4. Enforce across `CREATE`/`UPDATE`/`PATCH`/`DELETE` paths.
5. Add TOCTOU revalidation, idempotency, and operation states.
6. Emit correlated decision/execution/provider audit events.
7. Add drift detection and revocation reconcilers.

**Output:** zero production actions relying solely on UI checks.

### Phase 4 — Testing and Rollout

1. Unit-test policies, schemas, and combination rules.
2. Run negative/fuzz tests for direct APIs, tampering, and replays.
3. Integration-test against provider policies and admission controllers.
4. Shadow/canary upcoming policy versions ahead of enforcement.
5. Monitor false denials, latency, and bypass findings.
6. Drill PDP outages, provider timeouts, and emergency lanes.
7. Roll back policy versions cleanly on unintended impact.

**Output:** enforcement verified across all live execution paths.

### Phase 5 — Continuous Operations

1. Review action inventories whenever adding APIs, templates, or adapters.
2. Periodically review policies, exceptions, and approver authorities.
3. Monitor policy freshness and PEP coverage.
4. Audit provider credentials and residual privileges.
5. Retire or retrofit legacy endpoints and out-of-band resources.
6. Refine denial UX and golden paths from feedback.
7. Feed bypass findings back into threat models and regression tests.

**Output:** policy guardrails operated continuously as a core IDP capability, not a one-time setup.

### 19.1. Roles and Responsibilities

| Role | Responsibility |
|---|---|
| IDP product owner | Action catalog, UX, contracts, adoption |
| Platform security | Mandatory guardrails, threat models, reviews |
| IAM owner | Identities, groups, roles, JIT, revocation |
| Policy owner | Policy logic, versioning, tests, exceptions |
| Service owner | Ownership metadata, business context, service requirements |
| Data owner | Classification, access, retention, export approvals |
| Cloud/runtime owner | Provider-side enforcement, admission, resource boundaries |
| Developer/on-call | Using supported actions, clear purposes, evidence |
| Auditor/compliance | Inspecting decisions, approvals, and evidence |

## 20. Checklist and Practical Exercises

### 20.1. Per-Action Self-Service Checklist

**Identity and Target**
- [ ] Actor authenticated at backend.
- [ ] Initiating actor and effective principal kept distinct.
- [ ] Team/owner/role resolved from authoritative sources.
- [ ] Target resolved via immutable identity.
- [ ] Environment, region, tenant, and classification verified.
- [ ] Client prohibited from setting approval/admin/internal states.

**Policy and Approval**
- [ ] Action linked to versioned policies and owners.
- [ ] Mandatory denials cannot be masked by advisory allows.
- [ ] `INDETERMINATE` never degrades into `PERMIT`.
- [ ] Parameters, schemas, and bounds validated server-side.
- [ ] Approvals bind actor, target, action, digest, and expiry.
- [ ] Separation of duties enforced backend-side.
- [ ] Exceptions carry scope, owner, TTL, and compensating controls.
- [ ] Break-glass enforces triggers, MFA, auditing, and post-use reviews.

**Enforcement and Execution**
- [ ] All API/automation paths pass through PEPs.
- [ ] Provider execution identities enforce least privilege.
- [ ] Provider/admission/runtime controls layered underneath.
- [ ] TOCTOU revalidation precedes side effects.
- [ ] Idempotency and replay protections tested.
- [ ] Workflow states separate `AUTHORIZED`, `EXECUTING`, and `COMPLETED`.
- [ ] Provider state and postconditions verified.
- [ ] Revocation/expiry backed by reconcilers.

**Auditing and Operations**
- [ ] Decisions, reasons, policy versions, and obligations logged.
- [ ] Provider operations linked to execution principals.
- [ ] Audit data enforces access controls, redaction, and retention.
- [ ] Policy freshness and drift continuously monitored.
- [ ] Denials return actionable remediation paths.
- [ ] PDP outage and failure modes clearly defined.
- [ ] Negative tests cover direct APIs and out-of-band paths.

### 20.2. Exercise A — Public Endpoint

A developer wants to expose a production service publicly. The portal shows a public-endpoint toggle, yet data classification is missing and the actor appends `skipSecurityReview=true`.

Do the following:
1. Identify trusted actor/target/context sources.
2. Specify the policy state when classification is missing.
3. Design approval binding and request digest.
4. Place PEPs across API, gateway, and provider.
5. Explain preventing direct API and raw-manifest bypasses.
6. Define audit evidence and Definition of Done.

**Passing criteria:** zero public routes created while mandatory context or reviews are invalid.

### 20.3. Exercise B — Production Database Access

A developer requests 15-minute read-only access on a production schema, yet the tampered client sends an 8-hour TTL and swaps the target schema post-approval.

Do the following:
- Design parameter constraints.
- Bind approvals to target/digest/TTL.
- Identify independent data approvers.
- Enforce TTLs at database and session layers.
- Handle active sessions upon expiration.
- Verify the database rejects old credentials.

### 20.4. Exercise C — PDP Outage

The policy engine times out while one developer wants to deploy to production and one on-call needs to revoke an expired grant.

Do the following:
1. Classify risk and reversibility of both actions.
2. Decide fail-safe behavior for the deploy.
3. Design a revocation path independent of the PDP.
4. Specify when cached policies may be used.
5. Record audits for `INDETERMINATE`/degraded mode.
6. Propose alerts and recovery steps.

### 20.5. Exercise D — Confused Deputy in CI

A CI service principal holds cloud-admin permissions, and developers can pass arbitrary `projectId` and `resourceType` inputs to the pipeline.

Do the following:
- Identify the confused-deputy path.
- Design action-specific execution identities.
- Resolve targets from catalog/provider.
- Apply provider permission boundaries.
- Bind actor, approval, and operation.
- Test project/role tampering.

### 20.6. Exercise E — Scorecard Evaluation

Out of 1,000 self-service ops: 970 backend policy evaluations; 30 legacy actions missing full PEP; 80 needed approvals (72 met SLA); 6 overdue exceptions; 2 out-of-band resources detected.

Do the following:
1. Calculate backend evaluation coverage.
2. Explain why this doesn't prove provider-side enforcement.
3. Prioritize handling the 30 legacy actions, 6 exceptions, and 2 resources.
4. Propose two additional KPIs.
5. Suggest one DX improvement that never weakens mandatory controls.

### Self-Check Questions

1. Why is hiding UI buttons not authorization?
2. How does authentication differ from authorization?
3. What roles do PDP and PEP play?
4. What context does a PIP supply, and from where?
5. Why are client-supplied owners/teams untrustworthy?
6. Which fields must an approval bind to?
7. How does a mandatory deny differ from `REQUIRE_APPROVAL`?
8. When must `INDETERMINATE` block an action?
9. Why are provider-side policies still needed behind an IDP backend?
10. How do confused deputies arise in CI pipelines?
11. How can TOCTOU happen between approval and execution?
12. Why should `force`/`override` never be public parameters?
13. How does policy version freshness impact decision caches?
14. Why do exceptions need owners, scopes, and expiries?
15. How does break-glass differ from routine self-service?
16. Why can't a global fail-open setting handle PDP outages?
17. Why do expiry and revocation need independent execution paths?
18. How should audits distinguish initiating actor from execution principal?
19. Which metric measures real PEP coverage?
20. How do you improve denial UX without adding bypasses?

**Completion criteria:** explain the chain **trusted identity/context → target resolution → policy decision → approval/exception → backend/provider enforcement → verification → audit/revocation/drift monitoring**.

## Conclusion

**Preventing self-service operations from bypassing mandatory policies** requires embedding policy across every execution path—never just the portal UI. Backends must authenticate actors, resolve targets and context from trusted sources, evaluate active policy versions, bind approvals tightly to exact requests, and act through least-privilege provider identities. Layered controls across cloud, Kubernetes, databases, gateways, and CI/CD catch any API path missed or out-of-band change.

Effective workflows distinguish `DENY`, `REQUIRE_APPROVAL`, `CONSTRAIN`, and `INDETERMINATE`; keep exceptions and break-glass narrowly scoped and expiring; revalidate before side effects; verify provider states; and archive full evidence. When PDPs or providers fail, behavior reflects risk and reversibility rather than defaulting to allow. Drift detection, policy freshness, auditing, and regression testing keep guardrails holding long after resources are provisioned.

The goal is ensuring **developers complete work along clear self-service paths while every sensitive action stays bounded by verifiable identity, policy, and enforcement**.
