# Implement

## 1. From control decisions to implemented state

In the **Risk management and compliance** chapter, Implement is the activity of turning security requirements and risk treatment decisions into controls that actually exist in systems, procedures, and operations. Outputs must show where controls live, what scope they protect, who owns them, and what evidence describes the implemented state.

This lesson belongs to module `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS`, focusing on translating information security objectives and threat models into concrete, measurable, verifiable requirements; connecting authentication, authorization, data protection, logging, and recovery with risk, architecture, and testing across the development life cycle.

In the NIST Risk Management Framework, the Implement step has two primary outcomes: implementing the controls in the security and privacy plans, and updating the plans to reflect how controls are actually implemented. This is a useful reference framework for the lesson, not a statement that every project is obligated to adopt NIST RMF. [NIST RMF — Implement Step](https://csrc.nist.gov/Projects/risk-management/about-rmf/implement-step).

After this lesson, learners can:

- Decompose a security requirement into tasks with owners, dependencies, and completion criteria.
- Allocate controls across applications, platforms, providers, and human processes.
- Maintain traceability from risks or obligations to requirements, configurations, tests, and evidence.
- Deploy changes with observability, configuration drift detection, and failure handling.
- Record gaps, exceptions, and residual risks without conflating them with passing states.

**Convention:** risk IDs, obligations, roles, and thresholds in examples are illustrative assumptions. Values like 60 seconds, 15 minutes, or 4 hours must be chosen and confirmed by the project before acceptance; they are not default legal deadlines.

## 2. Clarifying the boundary of Implement

Selecting a control, implementing a control, and concluding a control is effective are three separate tasks. Adding a library dependency or closing a ticket does not prove every access path is protected.

| Activity | Primary question | Typical output |
| --- | --- | --- |
| Control selection and tailoring | What needs protection, against which risks, to what level? | Requirements, scope, selected controls, and rationale |
| Implement | Where and how is the control concretely executed? | Code, config, procedures, owners, and actual-state description |
| Assess | Does the control match requirements and yield expected results? | Test results, findings, and evidence limitations |
| Operational or release decision | Is current risk acceptable within authority? | Decision with conditions, duties, and timeframe |
| Monitor | Does status remain suitable as the system changes? | Operational signals, re-verification, and remediation |

In RMF, the Assess step examines whether controls are implemented correctly, operating as intended, and meeting requirements. Testing during construction supports that goal, yet an "implemented" record does not substitute for an assessment conclusion. [NIST RMF — Assess Step](https://csrc.nist.gov/projects/risk-management/about-rmf/assess-step).

## 3. Identifying inputs before splitting work

Implement work can start once the team understands at least five elements: the requirement, scope, source risk, decision-maker, and how outcomes are recognized.

| Input | Information needed | If missing |
| --- | --- | --- |
| Asset and data-flow inventory | Data, APIs, background jobs, stores, environments, and recipients | May implement properly in one spot while missing another path |
| Risks and treatment decisions | Threat scenarios, impacts, assumptions, and chosen response | No basis to prioritize or evaluate risk reduction |
| Security requirements | Behavior, actors, conditions, thresholds, and error paths | Tickets easily turn into tech names instead of outcomes |
| Applicable obligations | Source, version, scope, and who confirmed interpretation | Easy to label compliance on non-applicable or changed clauses |
| Architecture and existing controls | Enforcement points, shared services, inheritance limits | May duplicate work or trust controls lacking system coverage |
| Verification and operations plan | Test methods, handoff recipients, alerts, and recovery | Controls work only on the author's environment |

If a requirement remains vague, clarify it and record assumptions before implementing dependent parts. For example, "sufficient logging" must specify event types, mandatory fields, prohibited data, access permissions, and behavior when the log destination disconnects.

## 4. Running scenario: multi-tenant document management service

Suppose an internal service stores documents for multiple organizations. Users in tenant A may only act on tenant A's documents within granted permissions. Components include a read API, export worker, object store, identity service, logging system, and backups.

Identified risks:

- `R-01`: swapping document IDs to read another tenant's data.
- `R-02`: admin account compromise performing privileged changes.
- `R-03`: downloads or exports go unrecorded, or logs leak tokens.
- `R-04`: backups exist yet fail to restore data, keys, or access policies.
- `R-05`: expired-purpose data persists in exports or restored backups.

Requirement sources can include internal policies and contractual commitments confirmed applicable by accountable roles. Here, `OBL-01` is a tenant-isolation commitment and `OBL-02` is an internal requirement on privileged-activity investigability. These are illustrative IDs, not clause numbers of any standard.

```mermaid
flowchart TD
    A[Risks and applicable obligations] --> B[Requirements with measurable criteria]
    B --> C[Allocate controls and duties]
    C --> D[Code, config, and procedures]
    D --> E[Implementation checks and evidence collection]
    E --> F[Update implemented status]
    F --> G[Hand off to assessment and operations]
    E --> H[Gaps or deviations]
    H --> I[Remediate or make authorized risk decision]
    I --> C
```

## 5. Turning requirements into implementation packages

### 5.1. Distinguishing requirements, controls, and tasks

For `R-01`, break down as follows:

| Level | Example |
| --- | --- |
| Objective | Tenant data must be isolated per business permissions |
| Requirement `SR-01` | Every document read or export must be server-authorized by subject, tenant, object, and action; denied cases return no content and create no export file |
| Control `CTRL-01` | Server-side policy decision point and tenant predicates in data queries |
| Application tasks | Enforce permission checks across read API, file download, and export worker |
| Data tasks | Add query constraints and backfill tenant metadata on legacy documents |
| Platform tasks | Block direct public access to the object store |
| Verification tasks | Test cross-tenant access, direct paths, background jobs, and permission revocation |
| Operations tasks | Monitor permission decision errors, config drift, and denied exports |

### 5.2. Implementation package template

Each package should include:

1. Requirement ID and version; assets, environments, and access paths in scope.
2. Source risks or obligations, plus assumptions that must stay valid.
3. Outcome owner and executing teams.
4. Control design, enforcement points, and dependent services.
5. Code, configuration, data migration, and operational documentation tasks.
6. Verification criteria, required evidence, and assessment recipient.
7. Rollout plan, failure behavior, stop conditions, and safe recovery options.
8. Deviations from initial design, open gaps, and links to treatment decisions.

Example criteria for `SR-01`: all cataloged read APIs and export paths must deny unauthorized subjects; return no content, download links, or data-bearing side effects. Here, revoked permissions must take effect on new accesses within 60 seconds maximum; timing starts when the permission change is durably recorded.

Define precisely what "new access" means. Data already legitimately downloaded cannot be revoked simply by updating server permissions. Long-running downloads, permission caches, and running workers need explicit policies included in verification criteria.

## 6. Allocating duties and inherited controls

### 6.1. Assign outcome owners, not just ticket assignees

| Role | Responsibility in Implement |
| --- | --- |
| System owner | Coordinates scope, dependencies, resources, and implementation status |
| Risk owner | Tracks business impact, treatment options, and decisions within authority |
| Control owner | Accountable that the control works, has evidence, and is maintained |
| Development team | Implements application behavior and related checks |
| Platform/SRE team | Configures infrastructure, workload identities, monitoring, and recoverability |
| Data owner | Defines data purpose, usage rights, and life cycle |
| Security, privacy, and compliance teams | Clarify requirements, review designs, obligations, and deviations |
| Assessor | Examines evidence and concludes within agreed scope and methods |

One person may wear several hats on small projects, yet must still note which decision role they are exercising. Closing an implementation ticket does not grant authority to accept all residual risks or certify external obligation fulfillment.

### 6.2. System-specific, common, and hybrid controls

NIST RMF distinguishes system-level implementation from common controls; controls can be implemented jointly across parties. When common controls leave needs unmet, the system must address the concrete gap. [NIST RMF Implement Step — FAQs](https://csrc.nist.gov/CSRC/media/Projects/risk-management/documents/04-Implement%20Step/NIST%20RMF%20Implement%20Step-FAQs.pdf).

| Allocation type | Example | What must be verified at the system |
| --- | --- | --- |
| System-specific | Rules on who can download a document | Do API and worker enforce properly on actual objects? |
| Common/inherited | Enterprise identity service provides MFA | Does the app enforce appropriate config, and do any accounts or paths bypass it? |
| Hybrid | Platform provides store encryption; app manages read access | Do store, key-usage, and business permissions protect data together? |

To inherit controls, records must name provider, service, version or commitment scope, covered environments, consumer duties, and still-valid evidence. A provider report does not prove customer tenant configs are right.

For instance, if the platform supports MFA while the app retains a password-only local admin account, the admin MFA requirement still has a gap. The team must remove that path or adopt an approved alternative matching the requirement.

## 7. Sequencing implementation by risk and dependencies

Do not prioritize solely by ticket ease or how many controls can be checked off. Consider impact, exploitability, current exposure, time-bound obligations, effort, and dependencies.

In the document service scenario, a sensible order might be:

1. Establish trusted identity and tenant sources; clean up documents missing tenant metadata.
2. Block public access and direct paths bypassing application controls.
3. Implement authorization on read API, download, and export worker; verify failure paths.
4. Add audit events and rules barring secrets from logs.
5. Complete permission revocation, data deletion, backup, and recovery flows.
6. Confirm evidence across scope and fix gaps before broadening usage.

Each item must state dependencies and why it is waiting. "Blocked by platform" is vague; specify missing config or API, owner, target date, and interim measures. When delays increase exposure, inform risk owners to decide within authority.

Compensating measures need clear goals and bounds. Restricting admin IPs may cut some paths while MFA is unfinished, yet fails to offer equivalent protection against leaked passwords used from an allowed address.

## 8. Realizing controls in applications and platforms

### 8.1. Authentication and authorization

Reading `tenantId` from a request does not verify permission on that tenant. Separate caller-supplied inputs from authenticated attributes and active memberships.

Pseudocode below shows processing order; function names do not represent any specific library API:

```text
actor = authenticate(request.credentials)
target = load_minimal_document_metadata(request.document_id)
decision = authorize(actor, action="read", target=target)

if decision is not permitted:
    record_safe_denial(actor.reference, request.document_id)
    return controlled_denial_without_document_content

document = load_document_with_authorized_scope(
    id=target.id,
    allowed_scope=decision.scope,
    expected_policy_revision=decision.policy_revision
)

if document is unavailable_or_no_longer_permitted:
    return controlled_denial_without_document_content

return project_allowed_fields(document, decision.field_permissions)
```

In real implementations, handle permission or document attribute changes occurring between check and use. Use query predicates, policy revisions, transactions, or re-checks matching your consistency model; never assume stale check results remain valid.

Workers must not trust a message containing `tenantId` and `userId` as proof of permission. They must verify task provenance, link to a valid request, and current permissions per agreed policy. The system must also block paths reaching object storage while bypassing protected APIs.

### 8.2. Turning each requirement group into concrete behavior

| Group | Example implementation tasks | Failure cases needing decisions |
| --- | --- | --- |
| Authentication | Integrate IdP, enforce admin MFA per scope, disable legacy logins | IdP unreachable, expired token, emergency accounts |
| Authorization | Tenant/object/action policies, field filtering, query predicates | Revoked permissions, stale cache, delayed jobs |
| Data protection | Encrypt stores and fields by risk, separate key duties, handle temp files | No decryption rights, key error, legacy data versions |
| Logging | Event schema, correlation ID, secret scrubbing, read rights, retention | Log destination down, buffer full, exception leaking payload |
| Recovery | Backups, key recovery steps, verify permissions and deleted data | Corrupt snapshot, missing key, restoring stale permissions |
| Configuration | Per-environment baselines, change management, drift checks | Direct edits, missing config, unavailable secrets |

Requirements must state when to deny operations, when to degrade gracefully, and which data remains allowed. For example, losing the key service can cause sensitive-field reads to fail safely; never fall back to storing plaintext to keep the system "up."

For audit logs, decide whether privileged operations block when the log destination fails or use a durably protected buffer. If buffering, specify capacity, permissions, duration, retries, monitoring, and full-buffer behavior.

### 8.3. Emergency privilege procedures

For emergency accounts, define eligible users, activation triggers, scope, validity duration, activity logging, revocation steps, and post-use review. Never turn break-glass accounts into routine operations bypassing committed controls.

## 9. Managing code, configuration, and change rollout

Application code, permission policies, infrastructure configs, and operational procedures are all parts of controls. Version them and link them to requirements so you know which release enforces which design.

NIST SSDF provides secure software development practices integrable into existing SDLCs. Here, embedding requirements into reviews, checks, and release records is one practical application approach, not a mandatory NIST pipeline template. [NIST SP 800-218 — SSDF v1.1](https://csrc.nist.gov/pubs/sp/800/218/final).

### 9.1. Establishing baselines and detecting drift

Baselines must describe desired state per environment: service identities, data store permissions, key policies, TLS endpoints, log destinations, retention limits, and mandatory security settings.

Never put secret values into evidence records or source repositories. Store reference names, secret versions, and permission policies to verify configuration without exposing contents.

Compare desired configuration against actual deployed state. Any emergency direct change must record who made it, why, scope, and how state returns to managed pipelines. Config sitting in a repository but unapplied is not implemented.

### 9.2. Rolling out with clear stop conditions

For authorization changes, plans might include equivalent test environments, synthetic data, integration tests, pilot users, monitoring anomalous denials, and gated expansion. Data-protection boundaries must remain intact across all stages.

Observe-only mode helps compare new policy decisions against current behavior, yet it does not enforce controls. If the current system already has a tenant-isolation flaw, logging "would have denied" does not remove that risk.

Stop conditions could be detecting a cross-tenant access case, losing mandatory audit events, or error rates exceeding operational thresholds. Plans must specify who monitors, who can halt rollout, and safe post-halt states.

Rollbacks must also preserve security requirements. If the prior version lacked tenant checks, rolling back restores the vulnerability. Safe options may include disabling exports, blocking affected paths, or rolling forward fixes instead of blind rollback.

## 10. Connecting implementation to checks and evidence

### 10.1. Traceability matrix

| Source | Requirement | Control and enforcement points | Verification method | Primary evidence |
| --- | --- | --- | --- | --- |
| R-01, OBL-01 | SR-01: tenant isolation | CTRL-01 at API, worker, queries, and file store | Swap object IDs; direct calls; revoke before worker runs | Path inventory, denial results, proof no file created |
| R-02, OBL-02 | SR-02: admin protection | Scoped MFA, privileged rights, emergency process | Test legacy logins, wrong privileges, break-glass activation | IdP config, test results, permission review records |
| R-03, OBL-02 | SR-03: secret-free tracing | Event schema at API, worker, and collectors | Trigger errors with synthetic canary; inspect logs and traces | Schema, destination list, canary search, event completeness |
| R-04 | SR-04: complete protected recovery | Backups, keys, runbooks, service-open gates | Isolated restore; read tests and permission tests | Recovery point, timeline, integrity and permission checks |
| R-05 | SR-05: data life-cycle enforcement | Deletion jobs, export policies, deletion logs for restores | Delete concurrently with export; restore pre-deletion snapshot | Copy inventory, deletion status, post-recovery results |

Testing must check both allowed and denied behavior. An error response is insufficient if background jobs still wrote sensitive files. For encryption, config screenshots do not suffice if principals who should not read data still hold decrypt rights.

### 10.2. Implemented-state record template

The example below illustrates record structure, not evidence that a real system passed inspection:

```yaml
requirement_id: SR-01
requirement_revision: 2
risk_ids: [R-01]
obligation_ids: [OBL-01]
control_id: CTRL-01
scope:
  environment: production
  entry_points: [read_api, download_api, export_worker]
implementation:
  owner_role: document_service_team
  policy_revision: "fill actual policy version"
  build_revision: "fill deployed commit"
  data_migration_revision: "fill data migration version"
  inherited_controls: [organization_identity_service]
  known_gaps: []
verification:
  result: NOT_RUN
  evidence_references: []
operations:
  runbook_reference: "fill actual runbook ID"
  drift_check_reference: "fill actual config check ID"
  responder_role: document_service_oncall
```

`known_gaps: []` in the template is merely a placeholder field; it does not assert the system lacks gaps. Real records must state undone work, unverified inherited parts, and unevidenced criteria.

Evidence must tie to deployed version, environment, timestamp, synthetic data scope, executor, and method. If test environments differ from production on permission policies or key configs, document the impact of differences before generalizing results.

### 10.3. Measuring completion with clear denominators

Track separately how many requirements have implementations, how many have appropriate evidence, how many criteria fail, and how many active exceptions exist. Never lump everything under a single "compliant" label.

For example, tenant isolation covers three paths: read API, file download, and export worker. If two are done, report 2/3 paths implemented; do not report 100% simply because the API ticket closed.

Separate implementation status from assessment status. A control can be implemented yet untested; tested and failing; or applied to only part of scope. Accepted exceptions must stay visible alongside their corresponding gaps.

## 11. Updating compliance records and handling deviations

### 11.1. Documenting how the system actually works

Actual-state descriptions must answer: which components run the control, which configs enable it, what data is protected, who operates it, what is inherited, and what limits remain.

For instance, initial design had a central policy decision service, whereas actual implementation embedded a policy library in each service. Update records on version distribution, drift detection, and stale-policy revocation; do not keep the old diagram and treat it as evidence.

In RMF, updating implementation information emphasizes actual state over planned descriptions. This forms the basis for later assessment and monitoring. [NIST RMF Implement Step — FAQs](https://csrc.nist.gov/CSRC/media/Projects/risk-management/documents/04-Implement%20Step/NIST%20RMF%20Implement%20Step-FAQs.pdf).

### 11.2. Scoped obligation mapping

Obligation registries should store source and version, applicability scope, confirmed interpretation, related requirements, evidence, and owners. One control can support many obligations without single-handedly satisfying any of them.

For example, admin MFA supports privileged access protection. It does not replace provisioning workflows, permission reviews, account revocation, activity investigation, or other requirements of an access governance commitment.

### 11.3. Managing gaps and exceptions

Each gap needs affected requirements, scope, root cause, impact, remediation actions, owner, target date, and closure criteria. When temporary measures apply, describe protection level and limits.

Exception records add the risk-accepting authority, duration, usage conditions, monitoring method, and review triggers. Internal risk acceptance does not automatically waive legal obligations or external commitments.

If expiration arrives without remediation, trigger the agreed process: escalate, restrict features, or obtain a fresh decision from proper authority. Never auto-extend by editing dates in a ticket.

Residual risk must rest on controls that actually exist and current evidence, not planned features. If using qualitative or ordinal scales, respect the method's rules; never turn multiplied scores into seemingly exact risk-reduction percentages.

## 12. Handing off to operations and assessment

Controls need recipients, operational permissions, runbooks, monitoring signals, and re-verification capability. Changes to providers, configs, access paths, or data can render old evidence insufficient.

For `SR-04`, suppose the project sets RPO <= 15 minutes and RTO <= 4 hours. Records must specify target recovery data points, measurement start, completion conditions, and drill scale. Restoring a DB without keys or resurrecting deleted data does not count as complete recovery.

Operations must know when to re-verify: adding tenants or data types, changing permission policies, opening new APIs, switching storage, replacing IdP, rotating keys, scaling recovery scope, or new security findings. Periodic schedules help yet never replace checks triggered by major changes.

Minimum handoff package includes:

- Source requirements and risks, with protected scope.
- Inventory of enforcement points, code versions, configs, and inherited controls.
- Actual-state description, design deviations, and open gaps.
- Tests, evidence, limits, and unverified criteria.
- Runbooks, alerts, responders, halt or safe recovery options.
- Remediation plans, time-bound exceptions, and corresponding decision-makers.

## 13. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Tickets list product names only | Unclear which risk is addressed or whether coverage suffices | Tie requirements, scope, and behavior criteria into implementation packages |
| Gateway exists so skip worker checks | Async or direct paths bypass controls | Inventory every entry point and allocate controls accordingly |
| Trusting client-sent tenant attributes | Can access data outside scope | Verify subject–tenant and object relationships server-side |
| Shared means zero remaining duties | Application config or exceptions missed | Specify inherited parts, usage conditions, and remaining duties |
| Testing happy paths only | Misses dependency failures and leak paths | Include denial, retry, revocation, and dependency failure tests |
| Logging full payloads for evidence | Creates uncontrolled stores of secrets or sensitive data | Use minimal schemas and inspect exception/telemetry paths |
| Rolling back to unprotected versions | Restores known risks | Define safe stop states and check requirements on rollbacks |
| Closing work on code merge | Unproven real config and operations | Verify deployed version, evidence, and receiving operations owner |
| Reporting exceptions as passing controls | Hides residual risk | Separate status, scope, limits, and risk-acceptance decisions |
| Keeping initial-design docs unchanged | Assessors test a system that no longer exists | Update records to reflect actual state and manage versions |

## 14. Exit criteria for Implement work

Implement work for a requirement can move to assessment once the control is built across the agreed scope, actual state is clearly documented, and others can re-verify implementation claims.

Before handoff, confirm:

- Every requirement has an owner, enforcement points, and tasks covering full scope.
- Related code, config, data migrations, and procedures have defined versions.
- Authorization denial and dependency failure behaviors are designed and tested.
- Inherited controls have documented scope and duties.
- Evidence traces to environment, deployment, criteria, and test method.
- Records reflect actual implemented state, including gaps and deviations.
- Operations receives monitoring, error handling, recovery, and drift checks.
- Exceptions and residual risks route to authorized officials rather than hiding under a complete label.

Implement's value lies in building operable, verifiable protections. The chain linking risks to requirements, controls, real configs, and evidence lets developers know what to build, assessors know what to check, and managers know what risks remain.
