# Managing Coexistence Between Legacy Processes and Platform Workflows

An organization rolls out an Internal Developer Platform (IDP) to standardize service creation, resource provisioning, and deployment. Yet right after launch day, teams still work in many ways: some developers create services through the new portal; some keep using legacy Jenkins pipelines; some request databases via tickets; some manage their own Terraform repositories; operations teams continue processing production changes through existing approval workflows. Shutting down legacy processes too early disrupts delivery. Keeping both paths open without defining ownership allows the same service to be altered from two places, causes the catalog to drift from real resources, and leaves on-call teams unsure which system holds the truth.

Coexistence is a deliberate transitional phase where legacy processes and platform workflows serve distinct user cohorts or capabilities simultaneously. It is never an indefinite temporary state to leave unmanaged. It requires clear scope, owners, request routing, sources of truth, change boundaries, cohort transition rules, rollback plans, and exit criteria. Every capability needs crisp answers: who is authorized to change it, where changes enter, which system holds authoritative state, and how divergence between paths gets detected.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, an IDP is an internal product enabling developers to self-create services, provision resources, and deploy along golden paths. Adoption usually advances capability by capability—such as service catalog, templates, repositories, databases, Kubernetes, CI/CD, secrets, policies, and observability. An organization may migrate service creation first while keeping certain access grants or production changes on legacy systems for a controlled period. This lesson covers managing coexistence: mapping capabilities and processes, defining operating models, routing requests, choosing shadow/parallel/strangler/cutover strategies, protecting sources of truth, handling data and permissions, transitioning by wave, governing exceptions, supporting developers, measuring adoption, and safely retiring legacy workflows.

The waves, timelines, thresholds, and models presented here are illustrative examples. Adapt them to service criticality, compliance mandates, team maturity, integration capabilities, and change risk. No single cutover date fits every capability; what matters is that every coexistence period has an accountable owner and explicit exit conditions.

## 1. Coexistence Is a Governed Operational State

Coexistence occurs whenever two or more paths can fulfill the same job over a given timeframe. Examples:
- The IDP portal and a ticket queue both accept database creation requests.
- New templates and old starter repositories both scaffold services.
- IDP deployment workflows and legacy Jenkins pipelines both deploy the same application.
- A new catalog and an old spreadsheet both track owners and dependencies.
- A new policy engine and a legacy approval workflow both gate production changes.
- Cloud resources are provisioned via self-service APIs alongside team-run Terraform modules.

Without explicit boundaries, both paths can write to the same resource. Consequences surface later: drift, duplicates, owner conflicts, inconsistent permissions, audit gaps, and painful rollbacks.

### 1.1. Core Principles

1. **One owner per capability:** clarify who owns behavior, support, and migration.
2. **One authority per attribute:** avoid letting two systems act as source of truth for the same field.
3. **Explainable request routing:** users know which workflow handles their request.
4. **No arbitrary dual-writes:** if two systems sync, enforce one writer and a clear projection/event mechanism.
5. **Preserve in-flight workflows:** never switch paths mid-flight while side effects remain unverified.
6. **Time-bound exceptions:** legacy paths need owners, rationale, and review dates.
7. **Measure outcomes, not login counts:** tie adoption to verified task completion and quality.
8. **Maintain rollback and sunset criteria:** coexistence must march toward an explicit target state.

### 1.2. Questions Every Team Must Answer

- Which capabilities does the IDP support today?
- Which teams are eligible to migrate?
- Where do new requests go?
- Which system runs in-flight workflows?
- Is legacy data imported or merely referenced?
- Who can modify resources after cutover?
- When the IDP is unavailable, what fallback is safe?
- How do we detect out-of-band changes bypassing the platform?
- When does the legacy path go read-only?
- Who approves exceptions and when do they expire?

## 2. Mapping Capabilities and Current Processes

Never begin migration by swapping a UI or sending an announcement saying "use the portal from now on." First map how work actually happens today.

### 2.1. Capability Inventory

| Capability | Common legacy process | IDP target | Coexistence risk |
| --- | --- | --- | --- |
| Service registration | Spreadsheets/wikis | Service catalog | Divergent owners and IDs |
| Repository creation | Tickets/personal scripts | Template self-service | Repos missing metadata or policies |
| Database provisioning | Tickets + manual cloud console | Provisioning API | Duplicate databases and drift |
| Kubernetes namespaces | YAML/manual requests | Golden path/controllers | Two controllers fighting over state |
| CI/CD onboarding | Copy-pasted pipelines | Template pipelines | Old and new pipelines both deploying |
| Secrets | Tickets/email/manual Vault | Secret integration | Duplicate credentials or skewed rotation |
| Production approvals | Change boards/tickets | Policy + approval workflows | Bypassed approvals or double approvals |
| Observability | Manual dashboards | Auto-onboarding | Services missing owners/SLOs |
| Cleanup/retirement | Tickets and scripts | Lifecycle workflows | Accidental deletions or orphans |

### 2.2. Map by Journey, Not Just Tool

One journey often crosses multiple systems. Example for creating a service:
1. Developer submits a ticket to reserve a service name.
2. Platform team creates the repository.
3. Developer builds the pipeline manually.
4. DBA provisions a database.
5. Security issues secrets.
6. Operator registers the service in the catalog.
7. Developer deploys manually.

The IDP may replace some steps before others. Claiming "service creation is migrated" misleads developers into assuming the entire journey is automated when databases and secrets still demand manual tickets.

### 2.3. Classifying Capability States

Use unambiguous states:
- **LEGACY_ONLY:** only legacy processes are supported.
- **IDP_PILOT:** IDP serves a pilot group.
- **DUAL_AVAILABLE:** either path may be selected per policy.
- **IDP_PREFERRED:** IDP is default; legacy requires exceptions.
- **IDP_ONLY:** all new requests go through the IDP.
- **LEGACY_READ_ONLY:** legacy data remains readable, writes blocked.
- **RETIRED:** legacy path shut down with verified cleanup.

A capability may hold different states across tenants, environments, or regions. Avoid assigning one blanket status across the board if readiness varies.

## 3. Defining the Target Operating Model

Before migrating, define how operations work once the IDP becomes the primary path.

### 3.1. Responsibility Matrix

| Activity | Application team | Platform team | Provider/central ops |
| --- | --- | --- | --- |
| Declare service owner | Accountable | Provides schema/guardrails | May verify groups |
| Choose template/profile | Responsible | Maintains templates | - |
| Provision resources via IDP | Requester/owner | Operates workflows/adapters | Provider executes |
| Manage application config | Responsible | Supplies patterns | - |
| Manage platform policies | Consulted | Accountable | Security reviews |
| Production approvals | Per policy | Enforces workflows | Change authority if required |
| Application incidents | Accountable | Supports platform dependencies | Supports providers |
| Resource retirement | Requester/owner | Orchestrates lifecycle | Provider executes |

Real RACIs must assign accountable, responsible, consulted, and informed roles per capability. Never let the "platform team" become the default owner of every resource simply because it was provisioned via the IDP.

### 3.2. Support Boundaries

Clarify:
- Application teams own code, runtime behavior, and service data.
- Platform team owns the portal, workflows, templates, provider adapters, and shared capabilities.
- Providers/central ops own underlying external services per contract.
- Security/IAM owns policies, identities, and governance exceptions.
- Incident commanders authorize freezes/cutovers during incidents.

Developers must know where tickets and incidents route. A shiny portal with fuzzy support paths stalls adoption.

### 3.3. Operating Contract

Every capability should document:
- Supported request types.
- Inputs/outputs and schemas.
- SLOs/availability.
- Ownership.
- Approval requirements.
- Failure/retry/cancel semantics.
- Data retention.
- Audits.
- Support hours/escalation.
- Legacy compatibility.
- Deprecation notices.

## 4. Choosing the Right Coexistence Strategy

Not every capability warrants parallel runs. Pick patterns by side effects, data authority, and rollback feasibility.

| Pattern | Description | Suitable when | Risks |
| --- | --- | --- | --- |
| Shadow/read-only | IDP observes or computes without side effects | Reconciling policies/inventories | Shadow outputs may differ due to input differences |
| Dual-run compare | Two implementations compute, only one writes | Comparing plans/configs | Never let both mutate state |
| Parallel isolated | Two paths run on isolated resources/test scopes | Piloting and benchmarking | Higher cost and ops overhead |
| Strangler by capability | Migrate capability by capability or request cohort | Long-term migrations | Needs crisp boundaries and routing |
| Cutover | Switch primary writer/path at a fixed point | Capability reaches readiness | Rollback needs data reconciliation |
| Legacy read-only | Keep history searchable while locking edits | After IDP takes over | Requires complete migration/exports |
| Adapter/facade | Single API routes to old or new backends | Clients cannot update together | Facades risk becoming new coupling |

### 4.1. Shadow Mode

The IDP reads the same inputs as the legacy process and outputs:
- Proposed resource plan.
- Policy decision.
- Quota calculation.
- Metadata mapping.
- Expected workflow steps.

It triggers zero side effects. Compare outputs against the legacy process, logging diffs, reasons, and false positives. Shadow mode catches missing fields, policy mismatches, and provider assumptions before granting write authority.

### 4.2. Dual-Run with a Single Writer

When comparing two implementations, designate one authoritative writer. Example:
- Legacy pipeline performs actual deployments.
- IDP runs dry-run and compares rendered manifests.
- Diffs are logged.
- IDP stays blocked from deploying until acceptance criteria pass.

Never issue two `create database` calls just to see if a provider returns identical responses.

### 4.3. Parallel Isolated

Pilots can run in dedicated sandboxes or tenants with quotas and cleanup. Avoid duplicating live production resources just for trial runs without a traffic/data plan. Parallel isolated testing measures performance without proving production parity, since policies, quotas, and dependencies often differ.

### 4.4. Strangler Pattern by Capability

Migrate capabilities independently:
- Service registration first.
- Repository creation next.
- CI/CD onboarding afterward.
- Resource provisioning per provider.
- Secrets/identity once security controls are ready.
- Production deployments last where risk is highest.

Each capability keeps its own routing, owner, and source of truth. A team may use the IDP for repositories while temporarily staying on legacy database queues.

## 5. Routing Requests Between Legacy Paths and the IDP

Developers should never guess whether to file a ticket or use the portal. Routing must follow explicit policies, eligibility, and migration state.

### 5.1. Routing Decision

~~~mermaid
flowchart TD
    A["Developer submits request"] --> B["Resolve tenant, capability, environment"]
    B --> C{"Eligible for IDP?"}
    C -->|Yes| D["Route to IDP workflow"]
    C -->|No| E{"Valid legacy exception?"}
    E -->|Yes| F["Route to legacy path and log exception"]
    E -->|No| G["Block request and create migration/support action"]
    D --> H["Record operation ID and source of truth"]
    F --> I["Record legacy request ID and owner"]
~~~

Eligibility conditions may include:
- Team has verified owner/catalog metadata.
- Template/profile fits.
- Provider/region supported.
- Adequate quotas and policy compliance.
- Valid identity mapping.
- Team completed required onboarding/training.
- Support/on-call knows the workflow.

### 5.2. One Execution Owner per Request

Every logical request needs:
- Request ID.
- Execution path: `IDP` or `LEGACY`.
- Capability.
- Tenant/team/environment.
- Owner.
- Idempotency/correlation key.
- Routing decision and policy version.
- Timestamp.
- State.
- Migration cohort.

If routed via a facade, the facade must record the backend target and preserve idempotency across the path. Never let a timed-out request be resubmitted by the client down the other path.

### 5.3. Existing Legacy Requests

When transitioning a team:
- Do not blindly import and rerun every legacy ticket.
- Separate queued, approved, in-progress, completed, and cancelled tickets.
- Keep active requests under their current execution owner until reaching a terminal state, absent an explicit migration protocol.
- Route post-cutover requests through the IDP.
- Link legacy records to catalog/workflow IDs where possible.
- Reconcile resource side effects before closing tickets.

### 5.4. Routing Must Be Visible to Users

The portal should tell users clearly:
- "Your team has transitioned to the IDP for repository creation."
- "Production databases still require the existing approval path."
- "This request is being processed via the legacy workflow; track ID…"
- "Complete owner registration before using self-service."

Messages must state the next action and support owner.

## 6. Sources of Truth During Coexistence

This is the most critical piece of coexistence. Establish explicit authority per data class and per field.

| Data/attribute | Transitional authority | Other system |
| --- | --- | --- |
| Service ID | Primary catalog | Legacy registry holds reference |
| Owner/team | Chosen catalog or ownership registry | Legacy record references it |
| Resource existence/state | Provider/runtime | Catalog stores observed state |
| Desired configuration | Git/config repo or approved IDP spec | Legacy config read/reference only |
| Workflow status | System executing the request | Other system displays projection |
| Approval decision | Approved change/approval service | IDP enforces or links |
| IAM effective access | Identity/policy authority | Portal displays decision |
| Deployment revision | Runtime/controller evidence | CI/CD history references |
| Audit actor/action | Audit authority | Legacy/IDP hold correlation |

Avoid treating "the new system is always right" as a blanket rule. Providers own resource existence; catalogs own service owners; workflow engines own operation lifecycles; IAM owns effective access.

### 6.1. Field-Level Authority

One catalog record can combine fields from separate authorities:
- `serviceId`: catalog.
- `ownerTeam`: ownership registry.
- `providerResourceId`: provider adapter/ledger post-verification.
- `desiredProfile`: IDP request.
- `observedStatus`: provider/runtime.
- `workflowId`: orchestrator.
- `approvalRef`: approval service.

Record source, timestamp, and version for critical fields. Resolve conflicts via field-level authority rules rather than overwriting entire records.

### 6.2. Never Dual-Write Two Sources of Truth

If both systems can edit owners or resource configs:
- One system must serve as primary writer.
- The other consumes events/projections.
- Ownership transfers require an explicit transfer operation.
- Transfers enforce preconditions, versioning, audits, and reconciliation.
- Never apply last-write-wins when concurrent edits carry distinct intent.

### 6.3. Eventual Consistency and Reconciliation

During coexistence, projections may lag. Define:
- Event schemas/versions.
- Correlation IDs.
- Ordering/sequence guarantees.
- Retries/DLQs.
- Freshness budgets.
- Conflict handling.
- Reconciliation cadence.
- Owners when drift breaches thresholds.

UIs must flag stale/unknown states instead of presenting outdated snapshots as live.

## 7. Managing In-Flight Workflows During Cutover

Switching paths mid-workflow while side effects remain pending invites serious failure.

### 7.1. Cutover Boundary

A safe sequence:
1. Lock cutover time `T` and migrating cohort.
2. Stop accepting new legacy requests in scope.
3. Let legacy workers finish accepted requests.
4. Track to terminal states or move onto an explicit migration queue.
5. Reconcile external side effects.
6. Import required metadata/references.
7. Enable IDP routing for new requests.
8. Verify zero legacy writers remain active outside approved exceptions.
9. Flip the legacy path to read-only once exit criteria pass.

### 7.2. In-Flight Workflow Disposition

| Legacy state | Suggested handling |
| --- | --- |
| Draft/not submitted | Ask user to recreate via IDP once eligible |
| Submitted/queued | Keep legacy owner or cancel safely before resubmitting |
| Approved/not started | Honor approval only if payload/scope match and policy allows; else re-approve |
| Running | Let current path finish or follow dedicated migration protocol |
| Partial/unknown | Reconcile side effects before retrying |
| Succeeded | Import/reference metadata; never re-execute |
| Failed terminal | Classify root cause and decide retry path |
| Cancelled | Preserve history and open a new request if needed |

Never migrate a `RUNNING` workflow to the IDP merely by copying a status string. You must transfer operation identity, provider references, attempt counts, checkpoints, and idempotency contracts if the engine supports it.

### 7.3. Draining Legacy Queues

Define:
- Queue owner.
- Maximum drain deadline.
- Retry/dead-letter policies.
- Priority rules.
- Backpressure limits.
- Manual review for unknown states.
- What "queue empty" genuinely means.

An empty queue does not prove zero unrecorded side effects remain. Cross-check workflow stores against provider inventories.

## 8. Preserving API, Schema, and Client Compatibility

During migration, portals, CLIs, API clients, and legacy scripts release on separate schedules.

### 8.1. Compatibility Contract

Manage:
- API versions.
- Request/response schemas.
- Stable resource IDs.
- Enum/status semantics.
- Error codes.
- Idempotency behavior.
- Authentication/authorization.
- Pagination/filtering.
- Event schemas.
- Deprecation dates.
- Supported client versions.

### 8.2. Adapters and Facades

A facade can keep contracts stable while routing to legacy or IDP backends. Facades need:
- Explicit routing policies.
- One execution owner.
- Stable correlation/idempotency.
- Audited targets.
- Error normalization.
- Timeout/unknown semantics.
- Capability-level migration state.
- A sunset plan.

Never let a facade accumulate unbounded business logic and special cases; otherwise it becomes a second platform to operate.

### 8.3. Backward-Compatible Evolution

A clean sequence:
1. Add optional fields or a new endpoint version.
2. Legacy consumers keep running cleanly.
3. New consumers adopt new fields.
4. Emit metrics tracking client versions.
5. Switch writer/authority.
6. Deprecate old fields/endpoints.
7. Remove only after usage and exceptions hit zero per policy.

Never mutate enum or status meanings in place if legacy clients misinterpret them. Use explicit versioning or mappings.

## 9. Data Migration and Identity Mapping

Legacy data is often messy and lacks stable identifiers.

### 9.1. Data Mapping

Examples:
- Legacy application name → `serviceId`.
- Cost center → owner/team.
- Repository URL → repository reference.
- Cloud account/resource name → provider resource ID.
- Ticket ID → request/workflow correlation.
- Environment label → canonical environment.
- Approval record → approval reference.
- Legacy status → normalized lifecycle state.

### 9.2. Migration Quality Gates

- Unique service IDs.
- Owner resolution coverage.
- Tenant/account/region mappings.
- Exact resource identities.
- Dependency references.
- Lifecycle/tombstone handling.
- Timestamp/timezone normalization.
- Duplicate detection.
- Invalid/unknown field reports.
- Privacy/security reviews.

Never auto-map owners based on fuzzy name similarity. Ambiguous mappings require explicit owner confirmation.

### 9.3. Import Does Not Equal Ownership Transfer

A resource can be imported into the catalog while remaining managed by a team's Terraform repository. Specify:
- Catalog visibility.
- Desired-state owner.
- Execution owner.
- Drift/remediation authority.
- Retirement owner.

Transfer ownership only after a formal handoff confirms the legacy controller stopped managing the resource or narrowed its scope cleanly.

## 10. Preventing Two Controllers from Managing One Resource

Coexistence breeds conflicts when Terraform, Kubernetes operators, IDP controllers, and scripts reconcile the same fields.

### 10.1. Ownership Boundaries by Resource/Field

Examples:
- IDP manages namespace labels, quotas, and baseline policies.
- Application teams manage deployment specs inside the namespace.
- Cloud IaC manages network foundations.
- IDP adapters provision database instances while teams manage schemas/migrations.
- Secrets manager owns secret versions; workloads consume references only.

Document resource-level or field-level ownership explicitly. A resource may have multiple contributors, yet each mutable field needs one authority.

### 10.2. Drift Detection

Detect:
- Terraform state drift.
- Controller reconciliation loops.
- Manual cloud console edits.
- Legacy pipeline overwrites.
- Unapplied config repo changes.
- Divergence between IDP desired state and actual provider state.

Never auto-reconcile while two controllers battle over state. Identify the true owner first and put the other into observe/read-only mode.

### 10.3. Handoff Protocol

A clean handoff covers:
1. Inventory current resources.
2. Identify managing controllers/identities.
3. Snapshot desired/actual configurations.
4. Import resources into target state.
5. Verify target controller manages only assigned fields.
6. Disable legacy writer or narrow its scope.
7. Reconcile and monitor.
8. Record owner, generation, and rollback plan.

## 11. Policy, Approvals, and Security During Coexistence

Two paths must never enforce weaker protections for the same action.

### 11.1. Policy Parity

Compare across both paths:
- Identity authentication.
- Tenant/team scopes.
- Roles and permissions.
- Approval requirements.
- Quota/cost guardrails.
- Network/security baselines.
- Encryption/secret handling.
- Audit fields.
- Data retention.
- Break-glass behavior.

The legacy path must not act as a backdoor bypassing new policies. If the IDP enforces a control absent from ticket/manual paths, maintain approval gates or add parity controls prior to cutover.

### 11.2. Approval Mapping

Old approvals often bind to specific tickets or payloads. Never reuse them automatically when:
- Resource type or region changes.
- Configuration diffs shift.
- Owner/tenant changes.
- Newer policy versions require re-review.
- Approvals expire or get revoked.

Store approval references, payload hashes, scopes, actors, and policy versions.

### 11.3. Least Privilege

- Maintain separate identities for legacy and IDP paths.
- Scope provider permissions per capability.
- Revoke legacy credentials post-cutover.
- Never share tokens across execution systems.
- Audit every adapter/facade action.
- Test cross-tenant isolation.
- Keep break-glass access time-bound with post-use review.

## 12. Fallbacks and Behavior When the IDP Is Unavailable

During coexistence, the legacy path may serve as a fallback, yet doing so is not always safe.

### 12.1. Fallback Decision

Before routing to legacy, verify:
- Was the request not yet accepted by the IDP, or does an operation ID already exist?
- Could side effects already have happened?
- Does the legacy path enforce equivalent policies/approvals?
- Do idempotency keys or correlation mappings carry across?
- Is resource ownership unambiguous?
- Is there any risk of duplicates?
- Does the current migration state permit fallback?

If the IDP returns `UNKNOWN` after a provider timeout, never resubmit the same intent through legacy under a fresh request ID. Reconcile first.

### 12.2. Fallback Matrix

| IDP condition | Legacy fallback | Behavior |
| --- | --- | --- |
| Portal UI down, API healthy | Use approved API/CLI | Preserve same contract |
| IDP API down before accept | Only if policy allows | Route once, log audit |
| Request accepted, status query fails | Never spawn new legacy request | Query/reconcile operation |
| Provider side effects UNKNOWN | No | Hold UNKNOWN, investigate |
| Policy engine down | Never bypass | Fail safe per action |
| Catalog read-only | View cached snapshots | Never alter owners via legacy |
| One IDP capability degraded | Independent/exempt capabilities only | Surface route and owner |
| Security incident | Incident commander decides | Freeze mutations or emergency path |

### 12.3. Fallbacks Must Be Rehearsed

Test switching to legacy and returning to the IDP. Verify:
- Zero dual writers exist.
- Request IDs/idempotency hold.
- Approvals/policies cannot be bypassed.
- Resource state reconciles cleanly.
- Developers know where their requests stand.

## 13. Migration Waves and Eligibility

Migrating by wave bounds blast radius and lets early cohorts inform subsequent moves.

### 13.1. Wave Selection

Choose cohorts by:
- Service criticality.
- Architectural complexity.
- Team readiness.
- Template/provider coverage.
- Ownership/data quality.
- Compliance mandates.
- Change frequency.
- Legacy dependency counts.
- Support/on-call maturity.
- Business calendars/change freezes.

The initial pilot should be representative enough to catch defects while keeping rollback paths and engaged owners ready.

### 13.2. Wave Readiness Scorecard

| Dimension | Evidence |
| --- | --- |
| Ownership | Team/service owners verified |
| Metadata | Catalog records and dependencies complete |
| Templates | Golden paths fit workloads |
| Providers | Resource types/regions supported |
| IAM | Roles, groups, and identity mappings valid |
| Policy | Policy/approval parity verified |
| Workflows | In-flight requests have dispositions |
| Data | Legacy records mapped/reconciled |
| Support | Runbooks, escalation, and on-call ready |
| Observability | SLIs, dashboards, and alerts active |
| Rollback | Cutback/fallback paths tested |
| Training | Developers/owners trained on new path |

Never let a high total score mask a critical blocker. Broken IAM mapping is an instant no-go even if every other dimension shines.

### 13.3. Wave Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> DISCOVERY
    DISCOVERY --> SHADOW
    SHADOW --> PILOT
    PILOT --> DUAL_AVAILABLE
    DUAL_AVAILABLE --> IDP_PREFERRED
    IDP_PREFERRED --> IDP_ONLY
    IDP_ONLY --> LEGACY_READ_ONLY
    LEGACY_READ_ONLY --> RETIRED
    SHADOW --> BLOCKED
    PILOT --> ROLLBACK
    DUAL_AVAILABLE --> ROLLBACK
    ROLLBACK --> DISCOVERY
    BLOCKED --> DISCOVERY
~~~

A wave can pause in `BLOCKED` if capabilities or policies fall short. Rollbacks return the wave to a defined safe state rather than automatically reverting the entire organization to legacy.

## 14. Building Migration Plans by Capability

Break migration plans down by capability, team cohort, and environment.

| Phase | Work to perform | Exit criteria |
| --- | --- | --- |
| Discovery | Inventory, owners, paths, dependencies | Scope and sources of truth clear |
| Shadow | Compare policies/plans/outputs | Diffs explained and accepted |
| Pilot | Migrate a small cohort | Task success and safety pass |
| Dual available | Allow eligible path choice | Routing and audits work |
| Preferred | IDP default, legacy exceptions | Adoption/quality stable |
| IDP only | Block new legacy requests | Zero legacy writers outside exceptions |
| Read-only | Preserve history and lookup | Data/reference exports verified |
| Retired | Remove integrations/credentials/jobs | Cleanup and audits complete |

### 14.1. Do Not Migrate All Capabilities Together

A team may move catalog and repository creation first while retaining production approvals on legacy systems. That works cleanly provided:
- Boundaries are explicit.
- Requests link across both systems.
- Ownership never drops.
- Zero dual-write conflicts arise.
- Target exit dates/conditions exist.

### 14.2. Dependency-Aware Sequencing

Example order:
1. Identity/team mappings.
2. Catalog and ownership.
3. Templates/repositories.
4. CI pipelines.
5. Non-production resources.
6. Secrets and observability.
7. Deployments.
8. Production promotion.
9. Retirement/cleanup.

Order follows architecture; you cannot deploy templated services cleanly before owner, identity, and policy foundations exist.

## 15. Cutover and Rollback

Cutover transfers execution authority—it is far more than changing a link in the portal.

### 15.1. Cutover Checklist

- Cohort and capability defined.
- Eligibility/owners verified.
- In-flight requests given dispositions.
- Legacy queue/worker boundaries clear.
- Sources of truth locked.
- Baseline resource inventory captured.
- Policy/approval parity confirmed.
- API/client compatibility tested.
- Routing rules and feature flags ready.
- Monitoring, support, and rollback owners staffed.
- Communications sent.
- Cutover window and abort criteria approved.

### 15.2. Rollback Triggers

Trigger rollback when:
- Critical task success drops below thresholds.
- Duplicate/unsafe side effects emerge.
- Cross-tenant authorization fails.
- Policy/approval bypasses happen.
- `UNKNOWN` workflows exceed budgets.
- Provider adapters trigger outages.
- Data mapping errors or catalog integrity fails.
- Support/on-call cannot resolve incidents within RTO.

Roll back by capability/cohort. Never automatically reopen legacy writers globally once state has mutated via the IDP.

### 15.3. Rollback Sequence

1. Freeze new requests in the cohort.
2. Snapshot operation/resource states and current versions.
3. Identify executed side effects.
4. Reconcile providers and catalog.
5. Decide which requests stay on the IDP versus revert to legacy.
6. Flip routing via feature flags/policies.
7. Guarantee a single writer per resource.
8. Verify policies/approvals and ownership.
9. Notify developers.
10. Monitor and record incident/recovery evidence.

Rollback does not mean wiping every resource created through the IDP. Retain valid resources and transfer ownership carefully.

## 16. Exceptions and Time-Bound Legacy Paths

Some capabilities cannot migrate right away due to:
- Unsupported providers.
- Regulatory/compliance mandates.
- Incompatible legacy applications.
- Unproven data migrations.
- Teams missing owners or metadata.
- Restricted production change windows.
- Business dependencies requiring legacy workflows.

Exceptions are legitimate when tightly governed.

### 16.1. Exception Record

~~~yaml
migrationException:
  id: exc-legacy-db-prod-042
  capability: database-provisioning
  team: team-payments
  environment: production
  reason: provider-feature-not-supported-by-idp
  owner: platform-and-dba
  approvedBy: change-authority
  legacyPath: database-request-queue
  controls:
    - existing-approval-policy
    - audit-correlation
    - resource-owner-tag
  createdAt: "2026-12-01T00:00:00Z"
  reviewAt: "2027-01-15T00:00:00Z"
  expiresAt: "2027-02-01T00:00:00Z"
  exitCriteria:
    - provider-adapter-supports-required-feature
    - end-to-end-test-passes
~~~

This is a pseudo-schema. Never leave an exception without an owner, review date, or exit criteria.

### 16.2. Exception Lifecycle

- Requested.
- Risk reviewed.
- Approved/denied.
- Active.
- Review due.
- Renewed with rationale.
- Expired.
- Closed post-migration.

Expired exceptions must shift to a review or blocked state—never silently perpetuate legacy paths.

### 16.3. Exception Debt

Track:
- Exceptions by capability/team.
- Exception age.
- Common reasons.
- Owners and overdue reviews.
- Risk exposure.
- Support effort required.
- Underlying IDP gaps.

When many exceptions share one cause, that signals a platform product gap rather than team reluctance.

## 17. Developer Experience, Training, and Communication

Coexistence raises one constant question: "Which path should I use?" Answer it directly inside the portal and docs.

### 17.1. Communication Plan

Announce:
- Which capabilities migrated.
- Which teams/tenants belong to the wave.
- Effective dates.
- Which requests stay on legacy.
- Links to the new path.
- Handling of in-flight requests.
- Support/owners.
- Exception procedures.
- Cutover/rollback status.
- Dates legacy paths go read-only/retired.

### 17.2. Task-Based Training

Go beyond portal tours. Train users on:
- Finding templates.
- Creating services and picking profiles.
- Selecting owners/environments.
- Reading policy/quota feedback.
- Tracking workflows and interpreting `UNKNOWN`/`DEGRADED`.
- Locating logs/dashboards.
- Requesting exceptions.
- Retiring resources.
- Reaching support and runbooks.

### 17.3. In-Product Guidance

The portal should:
- Display migration state per capability.
- Show primary paths and exception paths.
- Link in-flight legacy records.
- Warn when requests hit the wrong path.
- Remove legacy forms once capabilities hit `IDP_ONLY`.
- Show exception deadlines and owners.
- Surface migration status without leaking internal-only details.

### 17.4. Support Readiness

Prepare:
- FAQs and known limitations.
- Support routing.
- On-call playbooks.
- Troubleshooting guides.
- Escalation matrices.
- Feedback channels.
- Office hours/clinics.
- Migration dashboards for the platform team.

## 18. Managing Data and State During Coexistence

Data migration is more than copying records—it must protect semantics and provenance.

### 18.1. Preserve Provenance

For every imported record, store:
- Legacy system/source ID.
- Import batch/run ID.
- `importedAt`.
- Mapping version.
- Original status.
- Normalized status.
- Validation result.
- Owner confirmation.
- Reconciliation outcome.

Never overwrite origin history; provenance enables debugging and rollback.

### 18.2. Tombstones and Deletion

When a record vanishes from legacy, do not blindly delete the catalog record. Distinguish:
- Retired intentionally per business decision.
- Deleted by operator mistake.
- Missing due to export gaps.
- Archived.
- Unknown.

Use tombstones and versions so stale imports never resurrect retired records.

### 18.3. Sync Contracts

Where sync is necessary, define:
- Clear direction: one-way or controlled bidirectional.
- Field ownership.
- Conflict rules.
- Event ordering.
- Retries/DLQs.
- Idempotency.
- Freshness budgets.
- Reconciliation.
- Audits.
- Decommission dates.

Bidirectional sync adds heavy complexity; adopt it only when strictly demanded by business needs with unambiguous conflict semantics.

## 19. Migration Metrics and Adoption Signals

Measure transition progress per capability and cohort.

### 19.1. Adoption Funnel

- Eligible teams.
- Onboarded teams.
- First successful task.
- Repeat usage.
- Critical workflow adoption.
- Legacy exception rate.
- Legacy new-request volume.
- Legacy in-flight backlog.
- Legacy writer count.
- Retired path count.

Never use logins as adoption. A team counts as active only once it finishes tasks with verified outcomes.

### 19.2. Metrics

| Metric | Calculation/meaning |
| --- | --- |
| Eligible adoption | Teams using IDP / eligible teams |
| Task completion | IDP tasks meeting postconditions / tasks started |
| First-value time | Time from onboarding to first successful task |
| Repeat usage | Teams returning to use IDP within period |
| Legacy request share | New legacy requests / total eligible requests |
| Exception rate | Active exceptions / eligible teams or capabilities |
| Migration lead time | Time from discovery to `IDP_ONLY` |
| In-flight drain time | Time to finish accepted legacy requests |
| Drift rate | Mismatched resources / reconciled resources |
| Duplicate side effects | Logical operations creating duplicate resources |
| Support burden | Tickets/office-hour contacts per task volume |
| Developer satisfaction | SEQ/SUS or journey surveys |

### 19.3. Segmentation and Guardrails

Segment by:
- Capability.
- Team cohort.
- Environment/criticality.
- Provider/region.
- Persona/experience.
- Template/profile.

Guardrails:
- Zero increase in policy bypasses.
- Zero increase in duplicates/orphans.
- No drop in deployment reliability.
- No rise in incident rates.
- Zero loss of audits/ownership.
- No sharp drop in task success for specific user groups.

### 19.4. Defining Migration Completion

A team is not migrated merely by logging into the portal. Completion requires:
- Critical journeys running on the IDP.
- New requests entering via the IDP.
- In-flight legacy requests resolved.
- Resource ownership verified.
- Legacy writers disabled/read-only.
- Remaining exceptions holding owners/expiry.
- Support/on-call ready.
- Metrics stable across the observation window.

## 20. Governance and the Migration Register

Maintain a searchable migration register indexed by capability and team.

Suggested fields:
- Capability.
- Team/cohort.
- Current state.
- Target state.
- Eligibility.
- Legacy path.
- IDP path.
- Source of truth.
- In-flight request count.
- Exception count/expiry.
- Owner.
- Cutover date.
- Rollback trigger.
- Readiness evidence.
- Last review.
- Sunset criteria.

### 20.1. Governance Reviews

On a regular cadence, review:
- Readiness of upcoming waves.
- Expiring exceptions.
- Remaining legacy request volumes.
- Drift/duplicate findings.
- Platform capability gaps.
- Support burden and developer feedback.
- Cutover, read-only, and retirement approvals.

### 20.2. Keep Governance from Becoming Ticket Approval for Everything

Governance sets policies and checks evidence. Routine requests must remain self-service under guardrails. Escalate only exceptions, high-risk production mutations, or ownership conflicts.

## 21. Safely Decommissioning Legacy Paths

Retire legacy paths only when zero workloads rely on them or migration/retention plans are complete.

### 21.1. Sunset Criteria

- IDP capability meets functional/security acceptance.
- Eligible teams onboarded.
- New legacy request volume equals zero over the observation window.
- In-flight queues drained or given dispositions.
- Resource ownership and metadata reconciled.
- Legacy integrations/writers disabled.
- Audits/history exported and retained.
- Credentials/service accounts revoked.
- Scheduled jobs/webhooks no longer call legacy paths.
- Support documentation updated.
- Rollback window closed.
- Business/technical owners signed off.

### 21.2. Read-Only Before Deletion

Switch legacy UIs/APIs to read-only for an appropriate grace window:
- Allow historical lookups.
- Link to IDP records/workflows.
- Export evidence.
- Block mutations.
- Display shutdown dates.
- Monitor remaining access traffic.

Only after confirming zero active consumers remain, remove:
- Credentials.
- Webhooks.
- Scheduled jobs.
- Queue subscriptions.
- Firewall rules.
- Databases/compute.
- DNS/routes.
- Monitoring alerts.
- Licenses/subscriptions.

### 21.3. Archiving and Retention

Retain request histories, approvals, audits, and mappings per retention policy. Decommissioning a service never means deleting legal or audit records. Archives need access controls, integrity checks, and retrieval testing.

## 22. Runbook: Transitioning a Capability from Legacy to IDP

1. Identify capability, team cohort, and current legacy path.
2. Inventory inputs, outputs, data, permissions, and dependencies.
3. Designate sources of truth per field/resource.
4. Verify IDP support, policy parity, and provider coverage.
5. Run shadow mode and compare outputs.
6. Fix gaps; file migration exceptions where needed.
7. Pick pilot teams and environments.
8. Capture baseline resource/workflow inventories.
9. Resolve in-flight legacy requests.
10. Lock cutover times, routing rules, and rollback triggers.
11. Route new requests to the IDP.
12. Keep legacy workers draining accepted requests.
13. Reconcile provider/resource/catalog state.
14. Verify task completion and support readiness.
15. Move legacy path to read-only once exit criteria pass.
16. Revoke legacy writer credentials and clean up integrations.
17. Archive evidence and update the migration register.
18. Monitor metrics across the observation window.

## 23. Runbook: Resolving Conflicts Between Legacy and IDP

1. Freeze mutations on the conflicting resource/capability.
2. Record resource ID, tenant, owner, generation, and both operation IDs.
3. Determine which writer holds policy authority.
4. Gather desired, recorded, and actual states.
5. Inspect provider audits and workflow histories.
6. Identify side effects already applied.
7. Never resolve via last-write-wins.
8. Draft a reconciliation plan and impact assessment.
9. Assign an owner/approver.
10. Apply one authoritative writer.
11. Verify provider, catalog, workflow, and audit alignment.
12. Fix routing/guardrails to prevent recurrence.
13. Update exception/migration registers.

## 24. Testing Coexistence Ahead of Cutover

| Test | Scenario | Expected result |
| --- | --- | --- |
| Routing eligibility | Onboarded team | Request routes to IDP |
| Legacy exception | Team holds valid exception | Request routes to legacy and audits exception |
| Expired exception | Exception past expiry | Legacy request blocked or queued for review |
| Single writer | Both paths receive same logical request | Only one execution owner runs |
| Duplicate submit | Client retries via alternate path | Idempotency/reconciliation prevents duplicates |
| In-flight legacy | Workflow `RUNNING` during cutover | Retains current owner or follows migration protocol |
| Legacy queue drain | Queue holds old jobs | Zero skipped or duplicated jobs |
| Source of truth | Owner updated on one path | Projection updates; no dual-write |
| Field conflict | Both paths edit same field | Conflict flagged; never last-write-wins |
| Resource ownership | Terraform and IDP controller coexist | Field/resource boundaries respected |
| Policy parity | Same action via both paths | Equivalent security/approval controls |
| Approval mapping | Legacy approval payload altered | Old approval rejected for reuse |
| Fallback before accept | IDP down before durable accept | Policy-governed fallback, single request |
| Unknown after accept | IDP times out after provider call | Never spawns a fresh legacy request |
| Rollback | Pilot triggers unsafe side effects | Freeze, reconcile, cut back by cohort |
| Read-only legacy | Path cut over | History readable; writes rejected |
| Client compatibility | Older CLI calls older API version | Preserves contract/version behavior |
| Data import | Legacy records lack owners | Stays unresolved; never auto-assigned |
| Tombstones | Retired record appears in old import | Never resurrected |
| Multi-tenant routing | Team A targets Team B resource | Authorization denied |
| Metrics | Task finishes via IDP | Funnel/events accurate; no double counting |
| Sunset | Zero legacy consumers left | Credentials/jobs/integrations safely removable |
| Archive retrieval | Legacy app retired | Audits/history retrievable |

### 24.1. Cutover Acceptance Tests

Before transitioning a production cohort:
- New requests route accurately.
- In-flight requests have dispositions.
- One writer per resource enforced.
- Owner/tenant/policies accurate.
- Workflow status correlates cleanly.
- Provider side effects verified.
- Fallbacks create zero duplicates.
- Support/on-call can trace operations.
- Rollback paths rehearsed.
- Developers finish critical tasks cleanly.

## 25. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Keeping both paths indefinitely | Legacy persists forever | Migration register and sunset dates |
| Letting two systems write | Drift and lost updates | Single writer, field-level authority |
| Migrating all teams at once | Huge blast radius | Waves and eligibility |
| Killing legacy before handling in-flight | Lost workflows or orphan side effects | Drain and assign dispositions |
| Migrating workflows by copying status | Loses attempts/provider IDs/idempotency | Migration protocol or let old path finish |
| Falling back after `UNKNOWN` | Duplicate resources | Reconcile before rerouting |
| Legacy path bypassing policy | Uneven security controls | Policy parity and audits |
| Reusing old approvals on new payloads | Unapproved changes ship | Hash/scope/version approvals |
| Importing records without owners | Wrong catalog ownership | Unresolved status + owner sign-off |
| Treating catalog import as ownership transfer | Controllers fight over state | Explicit handoff protocol |
| Ignoring legacy request volume | Blind to migration progress | Funnels and request share metrics |
| Measuring logins alone as adoption | Usage without task success | Verified task completion |
| Exceptions lacking expiry | Permanent backdoors | Owners, reviews, and exit criteria |
| Bloated facade full of special cases | Creates new platform coupling | Keep routing thin, retire adapters |
| Skipping rollback tests | Cannot cut back safely | Rehearse per cohort/capability |
| Deleting legacy right after cutover | Loses audits and references | Read-only and archive phase |
| Revoking credentials too late | Legacy path keeps mutating | Follow sunset checklist |
| Revoking credentials too early | In-flight jobs fail | Drain and verify first |

## 26. Coexistence Management Checklist

Before each migration wave, verify:

1. **Capability scope:** do we know exactly which workflows migrate and which stay legacy?
2. **Current-state map:** are tools, owners, data, approvals, and dependencies inventoried?
3. **Target operating model:** are responsibility and support boundaries clear?
4. **Authority:** are field/resource sources of truth locked?
5. **Routing:** are eligibility, exceptions, and single execution ownership enforced?
6. **In-flight:** do queued/running/partial/unknown requests have dispositions?
7. **Compatibility:** are API/schema/status/client versions compatible?
8. **Data:** are stable IDs, mappings, provenance, tombstones, and reconciliation ready?
9. **Resource control:** have legacy controllers/writers handed off or narrowed scope?
10. **Security:** do IAM, policies, approvals, audits, and secrets match across paths?
11. **Shadow mode:** have output differences been explained?
12. **Pilot:** are cohorts, canaries, support, and rollback owners ready?
13. **Developer experience:** does the portal clarify paths, states, next actions, and help?
14. **Metrics:** are task completion, legacy share, exceptions, drift, and support burden tracked?
15. **Fallback:** does routing occur only before durable accept or via migration contracts?
16. **Cutover:** are timing, freezes, queue draining, and exit criteria clear?
17. **Rollback:** are triggers, state reconciliation, and single-writer restoration ready?
18. **Exceptions:** do owners, reasons, approvals, review dates, expiry, and exit criteria exist?
19. **Sunset:** are read-only windows, archiving, credential revocation, and job/webhook cleanup planned?
20. **Evidence:** are decision logs, test results, sign-offs, and migration registers recorded?

### Practical Exercise: Migrating Service Creation from Tickets and Scripts to the IDP in Waves

An organization has 40 development teams:
- 15 teams create repositories using custom scripts.
- 12 teams request databases via tickets.
- 8 teams deploy via self-managed Jenkins pipelines.
- 5 teams already use the pilot IDP portal.
- The new service catalog holds metadata for only half of all services.
- Individual teams own their Terraform state.
- Production changes require change-authority approval.
- Several providers/regions lack IDP support yet.

Design:

**A — Capability map:** describe current journeys, legacy tools, owners, dependencies, and target IDP capabilities for repositories, databases, deployments, catalog, and approvals.

**B — Operating model:** specify responsibilities, support boundaries, sources of truth, and writers per field/resource.

**C — Coexistence patterns:** choose shadow, dual-run compare, parallel isolated, strangler, or cutover per capability; explain risks.

**D — Routing:** design eligibility, team cohorts, capability states, and exception paths; ensure one execution owner per logical request.

**E — In-flight handling:** classify draft/queued/running/partial/unknown/succeeded/failed legacy requests; define drain, resume, reconcile, and resubmission rules.

**F — Data/resource handoff:** map service IDs, owners, provider resource IDs, Terraform state, workflow IDs, approval references, and tombstones; define when imports do not transfer ownership.

**G — Policy/security parity:** compare IAM, approvals, quotas, secrets, audits, and production controls across both paths.

**H — Cutover/rollback:** build readiness scorecards, cutover checklists, rollback triggers, state reconciliation, and read-only/sunset criteria.

**I — Adoption metrics:** measure eligible adoption, verified task completion, legacy request share, exception age, drift, duplicate side effects, support burden, and migration lead times.

**J — Validation:** design at least 20 tests covering routing, exception expiry, single writer, in-flight workflows, unknown outcomes, fallbacks, approval mapping, policy parity, field conflicts, Terraform handoffs, tombstones, rollbacks, read-only legacy, and sunset.

Deliverables must include a capability inventory, target operating model, source-of-truth matrix, routing decision flow, wave plan, exception register, in-flight disposition rules, cutover/rollback runbooks, migration dashboard, test matrix, and sunset plan. Success is achieved when every team knows **which process is active, where new requests go, who owns each resource, how in-flight work completes, and what closes the legacy path permanently** without creating duplicates or weakening policies.

**Coexistence is a time-bound transition with clear authority.** When the IDP and legacy processes are separated by capability, every request holds one execution owner, data retains clear sources of truth, in-flight work finishes deliberately, and each wave carries cutover and sunset criteria, organizations transition smoothly while safeguarding stability, audit trails, and a consistent developer experience.
