# Control baseline: foundational control set for security requirements

## 1. Lesson objectives

In security requirements design, a **control baseline** is a foundational control set selected as a starting point for a defined system scope. The baseline describes the required protection level, applicability conditions, and how fulfillment is proven. The project team then tailors the baseline according to assets, threat model, impact level, and applicable obligations.

After completing this lesson, you can:

- Distinguish a baseline from a control catalog, policy, technical configuration, and a specific system's requirements.
- Select and tailor a baseline based on risk, rather than copying a checklist.
- Translate baseline controls into requirements with scope, behavior, measurable thresholds, and test criteria.
- Link risks, requirements, architectural decisions, evidence, and accountable owners.
- Manage gaps, exceptions, and baseline versions across the development life cycle.

Control IDs, baseline tiers, deadlines, and numeric thresholds in this lesson are **internal examples for learning how to specify requirements**. They are not identifiers from an external standard or mandatory compliance levels. When applying in practice, the organization must establish appropriate values and designated approvers.

## 2. What problem does a baseline solve?

Suppose three teams build APIs processing customer data. Team A requires authentication for all data reads; Team B checks tokens only at the gateway; Team C has a data-export endpoint called directly without passing through the gateway.

If each team interprets "APIs must be secure" on its own, protection depends on individual experience. A unified baseline can stipulate:

> Every non-public data access path must verify identity and check permissions by subject, action, and resource; direct call paths must also be governed.

From this rule, each system must identify which endpoints are in scope, which components enforce it, which test cases prove it, and who handles missed access paths.

Baselines deliver three main benefits:

1. **Establish a common protection floor:** projects do not rediscover foundational needs from scratch.
2. **Expose gaps clearly:** compare current state against the chosen control set.
3. **Create traceability grounds:** know why a requirement exists and what evidence proves it is met.

A baseline does not guarantee all risks are addressed. A new feature, new integration path, or specific abuse mode may still require extra controls from threat modeling.

### 2.1. Easily confused concepts

| Concept | Question answered | Example |
|---|---|---|
| Security policy | Which principles does the organization mandate? | Data access must match job responsibilities. |
| Control catalog | Which safeguards exist to choose from? | Strong authentication, authorization, key management, monitoring, backups. |
| Control baseline | Which foundational control set applies to this scope? | Services holding customer data must have chosen authentication, data isolation, audit, and recovery controls. |
| System security requirement | Which verifiable behavior must a concrete system have? | Export API allows only approved roles to access resources inside the caller's tenant. |
| Design and implementation | Which mechanism fulfills the requirement? | Service checks permission policy with tenant drawn from verified identity context. |
| Verification evidence | On what basis is fulfillment concluded? | Cross-tenant test results, deployed configs, permission grant records. |

A baseline can contain both technical controls and organizational activities, such as periodic permission reviews or recovery drills. However, this lesson focuses on translating them into requirements for design, development, and testing.

## 3. Scope and risk must precede baseline selection

Before selecting a control set, describe at least:

- **Assets and data:** public data, customer data, identity info, service secrets.
- **Actors and privileges:** unauthenticated guests, users, admins, machine accounts, providers.
- **Access surface:** web UI, APIs, background jobs, admin tools, support channels, direct paths.
- **Trust boundaries:** browser to API, tenant to tenant, app to data store, service to external systems.
- **Impact levels:** consequences of losing confidentiality, integrity, or availability.
- **Applicable constraints:** contractual commitments, internal mandates, and obligations identified by owners.

Do not let a single "medium risk" label dictate every control. An app with moderate overall impact can still have an admin account modification flow needing stricter protection.

### 3.1. One way to organize an internal baseline

A baseline can organize into a common foundation plus additive packs:

| Control pack | Illustrative trigger condition | Typical contents |
|---|---|---|
| Common foundation | All services in managed scope | Identity management, least privilege, secret protection, key event logging, incident procedures. |
| Customer-data add-on | System stores or processes non-public customer data | Data separation, export limits, retention control, sensitive-access audit. |
| High-privilege add-on | Remote administration or permission-editing operations | Strong auth, re-authentication for sensitive actions, privilege-change monitoring. |
| Rapid-recovery add-on | Outage or data loss exceeds accepted thresholds | Recovery targets, protected backups, and restore drills. |

Additive packs can apply simultaneously. They do not need to collapse into a single scoring scale.

Applicability conditions must be verifiable. "Applies to critical systems" is insufficient; define criteria for critical, who categorizes, and where categorization records live.

## 4. Process for turning a baseline into requirements

### Step 1: Define the unit of application

State clearly whether the baseline applies to an application, service, platform, or business flow. List in-scope components and external dependencies.

For instance, the "customer record service" scope may cover the API, export worker, file store, admin UI, and deployment pipeline. Counting only the main API risks missing export paths.

### Step 2: Link protection objectives to risk scenarios

The objective "protect customer data" must be made concrete:

- A tenant A user attempts to access tenant B's records.
- An attacker compromises an admin account and grants extra privileges.
- An operator accidentally logs tokens.
- An account with data-write access deletes both primary data and backups.

Each scenario needs related consequences and assumptions. This grounds control selection, requirement strength, and treatment priority.

### Step 3: Select foundational set and conditional add-ons

Pick an organization-approved baseline; record version and effective date. Add control packs triggered by data types, privileges, or recovery goals.

If threat modeling reveals risks outside the baseline, add controls and record rationale. Do not wait for the global baseline to update before addressing system-specific risks.

### Step 4: Tailoring — justified adjustment

Tailoring adapts the baseline to context. Each change needs rationale and traceability:

| Adjustment type | Example | What must be clarified |
|---|---|---|
| Specify parameters | Set session expiration and permission revocation bounds | Value, measurement start, and measurement method. |
| Augment | Add re-authentication before granting admin rights | Which risk triggers it and which flows are affected. |
| Use shared controls | Use platform identity service | What platform guarantees, what app must still do, and reusable evidence. |
| Mark not applicable | No password login because app uses identity provider exclusively | Architecture proving condition, exclusion scope, and alternative identity controls in real flows. |
| Propose compensating control | Lacks automated mechanism so enforce scope limits and extra monitoring | Effectiveness, limits, deadline, and residual risk needing approval. |

Not applicable differs from unbuilt. "Team lacked implementation time" is a gap, not grounds to mark not applicable.

### Step 5: Write verifiable requirements

A useful phrasing pattern:

> For [scope/condition], [component/actor] must [protective behavior], meeting [threshold or observable outcome]. Under [error condition], the system must [defined behavior]. Verify via [method and evidence].

Not every requirement needs a number. "All cross-tenant access requests are denied" is verifiable via policy rules and an appropriate test suite. Yet a few passing tests do not prove every access path is covered; add inventory and design review.

### Step 6: Bind requirements to design and testing

For each requirement:

- Identify enforcement points in architecture.
- Name implementation owners and verifiers.
- Write tests for allowed, denied, alternate paths, and failure scenarios.
- Specify evidence to store, verified version, and access-controlled storage.

Do not stop at "used a security library." Prove the library is configured and invoked across all relevant paths.

### Step 7: Decide how to treat gaps

Unmet requirements must lead to clear actions: finish before release, narrow feature scope, delay deployment, or request a time-bound exception.

Priorities must weigh exploitability and business impact. Do not count completed items as a proxy for risk level.

## 5. Minimum record for a baseline control

To make a baseline usable in development, each control needs enough detail for builders and verifiers:

| Field | Meaning |
|---|---|
| ID and version | Stable identifier for tracking changes. |
| Protection objective | Asset or security property to safeguard. |
| Applicability conditions | When the control is mandatory and how that condition is determined. |
| Requirement content | Needed behavior, scope, and parameters to populate. |
| Risk rationale | Threat scenario or confirmed obligation. |
| Responsibilities | Control owner, implementing team, shared provider if any. |
| Verification method | Config inspection, testing, architecture review, drills, or combination. |
| Pass criteria | Observable outcomes proving fulfillment. |
| Evidence | Evidence type, version, and verification time. |
| Applicability status | Applicable, justified not-applicable, or approved exception. |
| Review cycle and triggers | When to re-assess beyond scheduled intervals. |

Distinguish **applicability status** from **implementation status**. An "applicable" control might be "unimplemented," "implemented but unverified," or "verified passing." Collapsing everything into one "Done" cell hides gaps.

The structured record below illustrates requirement content only, not runnable application config:

```yaml
control_id: BL-AUTHZ-01
baseline_version: "1.0"
title: Isolate data access across tenants
applicability: Every access path to tenant-private data
risk_refs:
  - RISK-03
requirement_ids:
  - SEC-REQ-017
owner: Record Service Team
enforcement: API, data export worker, and data query layer
verification:
  - Review permission enforcement points
  - Test cross-tenant API and background jobs
pass_criteria:
  - Never return data or generate export files for another tenant
  - Denied requests cause no data changes
applicability_status: APPLICABLE
implementation_status: PLANNED
```

Evidence fields are populated once actual results exist. Never mark `PASS` simply because a design document was approved.

## 6. Illustrative baseline for a multi-tenant service

Consider a customer record service with a web UI, API, export worker, and admin UI. Requirements below are numbered for traceability examples; they do not form a complete baseline for every system.

| Control ID | Objective | Illustrative system requirement | Primary verification |
|---|---|---|---|
| BL-AUTHN-01 | Prevent access via invalid identities | SEC-REQ-010: Private data APIs accept only valid credentials; bad signatures, expired tokens, or wrong audiences must be rejected. | Token tests and validation config review. |
| BL-PRIV-01 | Limit privilege takeover | SEC-REQ-011: Admin login flows must require MFA; fallback login paths must also be inventoried and protected. | Tests across all admin login paths. |
| BL-AUTHZ-01 | Tenant data isolation | SEC-REQ-017: Every operation on tenant resources must check permissions against verified identity's tenant and target resource. | Permission matrix, API and worker tests. |
| BL-DATA-01 | Protect data in transit and at rest | SEC-REQ-021: Customer data must be protected across transit hops and inventoried stores; key-usage rights separate from store-read rights per approved design. | Data-flow inspection, store config, key-management permissions. |
| BL-LOG-01 | Traceability of sensitive actions | SEC-REQ-030: Permission changes, exports, and admin actions must produce audit events with specified fields and no auth secrets. | Run sample actions, inspect events, test log access rights. |
| BL-REC-01 | Recovery after data loss | SEC-REQ-040: Service must meet 1-hour RPO and 4-hour RTO in defined recovery scenario with drill evidence. | Restore from backup and measure outcomes. |

Short summaries in tables must expand into full specs, especially applicability boundaries, exact configurations, and dependency-failure behavior. Next sections show how to expand them.

## 7. Specifying requirements by control group

### 7.1. Authentication and identity life cycle

"Require login" omits crucial design decisions. Clarify:

- Which actor types log in and with which auth methods.
- Who issues credentials and which claims the app validates.
- Session lifetimes and how sessions end when accounts lock.
- How access is revoked after staff changes or incidents.
- Account recovery and emergency access path governance.

Expanded example SEC-REQ-010:

> Record APIs must reject access tokens failing signature, issuer, audience, or expiration checks. Never trust tenant or role claims from an unverified token. When required authentication services are unavailable and no valid local verification basis exists per design, requests must be denied and logged without storing raw tokens.

Test cases must cover valid, tampered, expired, and valid-for-another-service tokens. If design permits local verification, specify key-refresh mechanisms and allowed info lifetimes.

If account locks must take effect within a set window, select suitable mechanisms like status checks, revocation lists, or short token lifetimes. A valid token signature alone does not prove an account remains permitted.

### 7.2. Authorization and tenant isolation

Expanded example SEC-REQ-017:

> Across API and export worker, every read, edit, delete, or export operation on resources must check actor, action, and owning tenant. Caller-sent tenant values are used only after matching against verified identity context and permissions. When permission-decision info is missing, deny the operation.

Required checks:

1. Permitted user accesses resources in the right tenant.
2. User tries swapping resource ID to another tenant.
3. User in same tenant lacks permission for that action.
4. Background job created while permitted runs after permissions changed.
5. Direct access paths bypassing UI or gateway.
6. Denied requests create no export files, download URLs, or unauthorized side effects.

Post-permission-change job behavior must follow business rules. If current permissions are needed at execution time, workers must re-check rather than trusting creation-time decisions.

UI checks improve user experience, yet enforcement points must sit where callers cannot bypass them.

### 7.3. Data and secrets protection

"Encrypt data" must split into verifiable scopes:

- Transit from users to secure connection termination and downstream hops.
- Databases, export files, backups, snapshots, and temporary files.
- Key storage location, key-usage rights, and management duties.
- Where app secrets are provisioned, used, rotated, and revoked.
- Retention and deletion rules per copy type.

A requirement might state that export files store only in configured data-protected buckets, with download permissions restricted by recipient and deleted on approved schedules. Test criteria must cover downloading via other identities, inspecting store config, and verifying deletion jobs.

Algorithms, protocols, and parameters must follow current technical policies confirmed by accountable owners. Never use "strong encryption" as pass criteria.

Storage encryption does not replace permission checks when the app reads and returns plaintext data to users.

### 7.4. Logging and traceability

Expanded example SEC-REQ-030:

> Every permission change, data export, and security config edit must generate an audit event with timestamp, actor ID, tenant, action type, affected resource or scope, outcome, and correlation ID. Do not put passwords, access tokens, secret keys, or full record contents into events.

Further specification must clarify:

- Which components emit events, including workers and admin tools.
- How events of one operation correlate across services.
- Who may read logs and who may alter collection configs.
- How event loss, tampering, or unauthorized log deletion is detected.
- Retention durations, deletion mechanisms, and selection rationale.
- Behavior when the log collector is unavailable.

Not every action defaults to halting on log failure. Admin privilege grants may need blocking if recording cannot be assured per policy; another flow might use durable queues with strict limits. Requirements must define strategy, buffer capacity, full-buffer behavior, and corresponding alerts.

Pass criteria include accurate events on success, denial, and errors; zero leaked secrets; unauthorized users unable to read or delete logs. Seeing one log line in dev does not prove the full requirement.

### 7.5. Backup and recovery

In example SEC-REQ-040:

- **RPO (Recovery Point Objective)** is the target acceptable data loss, expressed in time. A 1-hour RPO means within the examined scenario, recoverable data cannot be older than 1 hour before the incident.
- **RTO (Recovery Time Objective)** is the target duration to restore service to an agreed operational level. A 4-hour RTO needs start-measurement and completion definitions.

Spec can read:

> For a primary database loss scenario, the service must restore to agreed business state within 4 hours from documented service-outage time in drills. Recovered data point must be within 1 hour of incident time. Recovery must include data, configs, and dependencies needed to read protected data.

Verify additionally:

- Are backups outside deletion reach of a compromised application account?
- Can decryption keys or info recover under approved procedures?
- Is recovered data consistent across databases, attachments, and job states?
- Do manual steps have backup operators and up-to-date guides?
- Is the recovery point evaluated safe against unauthorized data-modification scenarios?

Backup jobs reporting success do not prove RPO or RTO. With hourly backups, runtime duration, failed runs, or unusable copies can push loss beyond 1 hour. Evidence requires restore drills and scenario-matched measurements.

## 8. Tracing from risks to evidence

Traceability chains answer: "If we drop or alter this control, which risk increases?"

```text
Protection goal + assets + threat scenarios
                    |
                    v
           Risks to be addressed
                    |
                    v
        Baseline controls + tailoring
                    |
                    v
        Concrete security requirements
                    |
                    v
      Architecture decisions / mechanisms
                    |
                    v
       Testing, reviews, and drills
                    |
                    v
      Evidence + gaps + residual risk
```

Minimal traceability table:

| Risk | Control | Requirement | Enforcement points | Verification and evidence |
|---|---|---|---|---|
| RISK-03: User reads another tenant's data | BL-AUTHZ-01 | SEC-REQ-017 | Permission checks at API and worker; queries bound to allowed resources | TC-017-A/B/C, access-path review report, results on specific release. |
| RISK-07: Admin account takeover | BL-PRIV-01 | SEC-REQ-011 | Identity provider and admin access policy | Login test results, fallback paths, account recovery process. |
| RISK-11: Post-incident data loss | BL-REC-01 | SEC-REQ-040 | Backup mechanism, copy protection rights, recovery procedure | Drill report, recovered data timestamp, time to operational state. |

Relationships are usually many-to-many: one risk needs multiple controls; one control supports multiple requirements. Do not force everything into one row if it loses detail.

Evidence should bind to deployed version, environment, timestamp, and test scope. Old version test results do not automatically prove a release that changed enforcement points.

Avoid putting real tokens, personal data, or secrets into records merely as evidence. Use test data and minimized info whenever possible; govern evidence access by sensitivity.

## 9. Shared controls and inherited responsibilities

A platform may supply identity services, log stores, or backups. Application teams can reuse evidence for platform-executed parts, provided boundaries are clearly drawn.

Example with a centralized identity provider:

| Platform responsibility | Application responsibility |
|---|---|
| Operate login and agreed MFA policies. | Accept only valid credentials issued specifically for this app. |
| Provide key info and refresh mechanisms. | Verify issuer, audience, and expiration; handle errors properly. |
| Manage groups or identity attributes in service scope. | Map identities to business permissions and check resource access. |
| Supply evidence for committed control parts. | Verify integration, config, and alternate access paths. |

"Uses SSO" does not mean tenant authorization is assured. "Data store supports encryption" does not prove every copy turned it on.

Inheritance records should document control provider, assured scope, usage conditions, valid evidence, and parts the app must verify itself. When providers alter config or scope, assess impact on dependent requirements.

## 10. Managing gaps and exceptions

Baselines help only when unmet items are visible and owned. Never rewrite requirement text just to make an unfulfilled implementation look "met."

### 10.1. Distinguishing four situations

| Situation | Handling |
|---|---|
| Applicable and verified met | Record evidence alongside scope and assessment time. |
| Applicable but unmet | Open remediation action, prioritize by risk, set target milestone. |
| Not applicable because real conditions don't exist | Record rationale, confirming owner, and re-assessment triggers. |
| Applicable yet needs temporary gap acceptance | Request time-bound exception, extra measures, and residual risk acceptor. |

Exceptions do not mean the control passed. Compensating controls do not automatically equal the original control; evaluate effectiveness against the same threat scenario.

### 10.2. Illustrative exception record

Suppose a legacy admin tool lacks MFA support. The team proposes allowing use for 14 days to finish migration.

Record must capture:

- Affected control and requirement: BL-PRIV-01, SEC-REQ-011.
- Scope: exact tool, accounts, and actions.
- Root cause of gap, impact, and residual risk.
- Interim measures: individual accounts, access via MFA-enforced jump host, network and time limits, activity monitoring.
- Measure limits: any path bypassing the jump host, session lifetime, who inspects logs.
- Remediation owner, replacement plan, expiration date, and risk-accepting authority.
- Action at expiration: revoke path or enact a fresh decision approved beforehand.

If the tool can still be called directly bypassing the jump host, compensating effectiveness is unproven. Verify actual paths, not diagrams alone.

Never auto-renew exceptions. Renewals must re-examine risk, usage levels, monitoring effectiveness, and remediation progress.

## 11. Baselines in the development life cycle and compliance

### 11.1. At product milestones

| Milestone | Required activity | Output |
|---|---|---|
| Initiation or scope change | Classify data, assets, impact, and choose baseline | Baseline version with applicability scope. |
| Requirements analysis and threat modeling | Tailor controls, add system-specific risks | Requirements, applicability rationale, acceptance criteria. |
| Design | Identify enforcement points, dependencies, duties | Architectural decisions and verification plan. |
| Implementation and testing | Test relevant behaviors and configs | Evidence, gaps, and remediation actions. |
| Release decision | Review unmet requirements and active exceptions | Decision by authorized role per risk level. |
| Operation and change | Monitor changes, incidents, and control effectiveness | Re-assess, update requirements or baseline as needed. |

Do not review solely on a calendar. Re-assess when adding public APIs, new data types, changing tenant models, switching identity providers, modifying permission logic, or seeing incidents break design assumptions.

### 11.2. Version control

Every system should know which baseline version it applies and how it tailored it. When a baseline moves from 1.0 to 1.1:

1. Identify added, removed, edited items or changed parameters.
2. Find affected requirements and systems via traceability links.
3. Evaluate gaps and implementation impact.
4. Set transition deadlines and exception handling.
5. Re-verify changed parts and update evidence.

Never update the version number on paper while leaving old requirements unreconciled.

### 11.3. Relation to compliance

Baselines help organize requirements derived from identified obligations. However, meeting an internal baseline does not automatically prove compliance with an entire external contract, regulation, or assessment program.

Separate clearly:

- Obligation source and genuinely applicable scope.
- How the organization interprets the obligation into control objectives.
- Controls and requirements chosen to meet it.
- Assessment methods and evidence accepted by authoritative reviewers.
- Obligation parts uncovered by the baseline.

One control can support multiple obligations, yet never use name-mapping alone to claim full equivalence. Actual content, scope, and verification determine fulfillment.

## 12. Assessing coverage without creating false security

A dashboard may read "90% complete" when 9 of 10 controls are checked off. If the missing item is tenant isolation, risk may remain unacceptable.

Track simultaneously:

- Applicable requirements verified passing over total applicable requirements, with version and scope.
- High-risk unmet requirements and gap age.
- Controls implemented lacking suitable evidence.
- Exceptions expiring soon or already expired.
- Control-affecting changes awaiting re-assessment.
- Shared controls lacking confirmed scope and duties.

When reporting rates, disclose the denominator and handling of N/A items. Never count exceptions as "met"; never sum mechanical percentages to claim "the system is X% secure."

Measurement aims to guide risk decisions, not optimize checked boxes.

## 13. Common mistakes

| Mistake | Why ineffective | Fix |
|---|---|---|
| Copying whole control catalogs into a baseline | Ignores scope, adds ceremonial items hard to implement | Choose by applicability, impact, and risk; save rationale. |
| Writing "must be secure," "strong encryption," "full logs" | Builders and testers lack shared understanding | State behavior, data, enforcement points, parameters, pass criteria. |
| Protecting main UI only | Direct APIs, workers, admin tools bypass | Inventory access paths and test alternate paths. |
| Treating available features as met | Features may be off or miss right scope | Inspect effective config and runtime behavior on deployed builds. |
| Using shared controls to drop app duties | Leaves gaps between platform and app | Document inherited parts and app-implemented/verified duties. |
| Marking N/A because unbuilt | Conceals active gaps | Keep applicable status, open action or exception. |
| Treating design docs as passing implementation evidence | Unproven actual behavior | Pair design review with tests, configs, and drills. |
| Approving indefinite exceptions | Temporary risk becomes default | Set deadline, owner, fix plan, and exit conditions. |

## 14. Practice exercise

You are responsible for adding a customer-record export feature. Users submit jobs via API; workers write files to storage; users download via links. The system uses a central identity provider.

Perform these steps:

1. Identify assets, actors, trust boundaries, and baseline applicability across all three stages.
2. Write at least three risk scenarios, including cross-tenant access, permission changes while queued, and download-link leaks.
3. Select baseline controls, stating what is inherited from the platform and what the application owns.
4. Write three requirements with pass criteria: one authorization, one audit, and one file life-cycle requirement.
5. Build a traceability table to enforcement points, test cases, and evidence.
6. Suppose the worker does not yet re-check permissions at execution: log the gap and propose pre-release treatment.

### Self-evaluation hints

- Job-initiating identity, tenant, and resource must bind inside job data; workers must never trust arbitrary unverified tenants.
- If policy requires current permissions at execution and download, verify both points or specify equivalent mechanisms clearly.
- Treat download links as part of the access model. If bearer links, assess forwarding risk, lifetime, and revocation; never assume link holders equal job creators.
- Audit events must correlate job creation, completion/failure, and file download when in scope; omit raw secret links from logs.
- Deletion rules must cover export files and in-scope copies. Stores with distinct life cycles must be named in requirements rather than ignored.
- Release decisions with open gaps must rest on risk evaluation and designated authority, not percentage of completed checkboxes.

## 15. Self-check questions

1. When should an item be marked "not applicable" versus "applicable but unmet"?
2. Under what conditions can an API checking tokens only at the gateway satisfy a baseline? Which additional paths need checking?
3. Why does centralized MFA not replace application resource access control?
4. How should an implemented control lacking suitable evidence be reported?
5. Why do hourly backups fail to prove a 1-hour RPO?
6. What info must an exception contain so others can re-evaluate it?
7. When a baseline increments versions, what steps confirm the system still complies?
8. Why does meeting an internal baseline fail to prove compliance with all external obligations?

A baseline is valuable when every applicable control leads to concrete requirements, has an owner, has a verification method, and has clear decisions for unmet items. That connects security objectives and threat models with design, testing, and risk management across the system life cycle.
