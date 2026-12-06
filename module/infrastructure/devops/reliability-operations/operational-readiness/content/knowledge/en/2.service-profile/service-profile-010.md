# Maintaining the Service Profile as the Starting Point for Review and Handover

A service profile is a centralized record that helps everyone understand what a production service is, whom it serves, who is accountable, what it depends on, and where to locate operational details. It is the starting point for an Operational Readiness Review (ORR), handover to operations teams, incident investigation, and re-evaluation when the service changes.

Within DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, the service profile connects materials that are often scattered: ownership, criticality, architecture, dependencies, SLIs/SLOs, capacity, alerting, runbooks, incident response, and test evidence. The profile does not replace deep technical documents. It provides the big picture, points to authoritative sources, and shows who maintains each section.

A good profile must quickly answer four questions: what role the service plays; who operates and supports it; how readiness is measured and verified; and where to find the right procedures and evidence when action is needed. The profile must be concise enough for real-world operational use, yet specific enough for someone who did not build the service to get started without relying on an individual's memory.

## 1. Role of the service profile

### 1.1. A single unified starting point

A service typically spans many information sources: code repositories, deployment pipelines, monitoring systems, on-call rosters, architecture docs, runbook repositories, change management systems, and vendor records. If operators must hunt down each source manually, handover slows down and details get missed.

The service profile provides a single landing page or record with verified links. During an incident, on-call engineers can locate owners, dashboards, severity levels, dependencies, and runbooks. Ahead of a release, reviewers can examine scope, SLI/SLO criteria, test results, rollback plans, and open risks. During handover, receiving teams can verify access permissions, on-call schedules, and support contacts.

The profile is a starting point, not a duplicate of every document. For example, it should link to the architecture diagram maintained in the architecture repository rather than copying the diagram onto another page. This reduces cases where diverging descriptions claim to be the source of truth.

### 1.2. How does the profile differ from runbooks and architecture docs?

| Document | Primary question | Typical contents |
|---|---|---|
| Service profile | What is the service, who owns it, and where does operational info live? | Purpose, owners, criticality, dependencies, SLIs/SLOs, operational links, and readiness status |
| Architecture doc | How is the service structured and connected? | Components, data flows, trust boundaries, deployment regions, and design decisions |
| Runbook | In a specific situation, what must operators do? | Symptoms, diagnostic steps, commands or actions, stop conditions, recovery, and escalation |
| Incident playbook | How does the team coordinate during an incident? | Coordination roles, severity triage, communication channels, updates, and incident closure |
| ORR record | Which readiness criteria were checked and what were the results? | Criteria, evidence, findings, decisions, and open actions |

Documents can cross-link tightly, yet each serves a distinct purpose. The service profile acts as a contextual operational table of contents and shows the overall state of the service.

### 1.3. Who uses the profile?

- **Service owner:** tracks overall status, operational gaps, risks, and improvement plans.
- **Developers and technical owners:** look up architecture, configurations, pipelines, dependencies, and change history.
- **On-call engineers:** locate dashboards, alerts, runbooks, support contacts, and escalation workflows.
- **Incident commanders:** assess blast radius, dependency owners, and communication contacts.
- **ORR reviewers:** cross-check criteria against traceable evidence sources.
- **Receiving operations or support teams:** understand support scope, request intake, and responsibility boundaries.
- **Security, platform, data, and dependent teams:** locate the right service, owners, and responsibility boundaries when collaborating.

Because many teams use it, the profile must employ consistent terminology, avoid unexplained acronyms, and never assume readers know project history.

## 2. Design principles for the profile

### 2.1. One authoritative source per fact

Every fact needs a clear place of maintenance. If the on-call schedule lives in an on-call tool, the profile links to it. If deployment state comes from a release system, do not manually type a separate status and let it go stale. When summarizing a value in the profile, note the source and verification timestamp.

The profile can store stable facts like service name, purpose, and owners; dynamic facts such as currently running versions, current on-call responders, or alert states should pull from source systems or carry update timestamps. Avoid turning the profile into a manual spreadsheet requiring edits multiple times a day.

### 2.2. Clear ownership and update accountability

Every profile needs a service owner accountable for overall completeness and accuracy. Individual sections may be maintained by domain owners—for instance, technical owners update architecture, SRE maintains SLIs/SLOs, and security maintains security control info. The service owner coordinates updates on changes and confirms links remain valid.

Never list only a generic team name. Provide accountable roles, teams, or individuals, contact channels, and backups. If the profile contains internal contact info, use organization-approved channels with appropriate view permissions.

### 2.3. Verifiable and traceable

Every key link must point to the exact environment, service, and document. ORR evidence must tie to a version or commit, environment, timestamp, outcome, and verifier. Linking to a broad folder without specifying which document to inspect wastes reviewers' time and risks picking the wrong version.

When an item lacks evidence, mark its status as missing or unverified along with an owner and next action. Never insert a placeholder link and present it as if the document already exists.

### 2.4. Actionable without containing secrets

The profile must help readers know where to go and whom to contact, without storing passwords, tokens, private keys, credentialed connection strings, or unnecessary personal data. For privileged access, point to access-request procedures and protected secret vaults. Publish information only to the audience authorized to view it.

### 2.5. Scaled to criticality

Every production service needs ownership, contact info, purpose, key dependencies, and links to operational guides. Services with high impact on revenue, safety, data, or contractual obligations require deeper profiles covering SLIs/SLOs, RTO/RPO, off-hours support, recovery tests, capacity, and vendor dependencies.

Do not enforce an identical mandatory template across every system regardless of risk. However, non-applicable fields should be explicitly marked "not applicable" with rationale when relevant to ORR decisions. Leaving fields blank prevents reviewers from distinguishing between non-applicable and incomplete.

## 3. Content structure of a service profile

A profile can be presented as an internal wiki page, a service catalog record, or structured Markdown. Regardless of tooling, organize content into the sections below.

### 3.1. Service identification and purpose

| Field | Information to record |
|---|---|
| Service name and unique ID | Display name, service ID, or canonical name used in management systems |
| Short description | What the service does, whom it serves, and what business value it provides |
| Scope | Capabilities belonging to the service and capabilities handled by other systems |
| Lifecycle state | Designing, developing, pre-production, production, retiring, or archived |
| Environments | Existing environments and the purpose of each |
| Access endpoints | Endpoints or internal addresses suited to access permissions; omit credentials |
| Data classification | Types of data processed and related protection requirements |

Descriptions should center on business outcomes. Saying "a Spring Boot app running on Kubernetes" describes technology, not what problem the service solves or when it is considered critical.

### 3.2. Ownership and support model

Clearly list the service owner, technical owner, business owner, development team, operations team, primary on-call, and escalation paths. Specify support hours, off-hours support scope, incident intake channels, and vendor contacts if applicable.

For each role, clarify who is accountable, who executes, who is consulted, and who is informed. If one team both builds and operates the service, describe on-call duties and incident handling capacity explicitly. If handing over to another team, record handover conditions and acceptance confirmation.

### 3.3. Criticality and business impact

The profile must describe consequences when the service stops, runs slowly, returns wrong data, or exposes data. You may record a criticality tier per internal frameworks, yet link to that framework's definition instead of dropping an unexplained label.

Highlight critical business flows, affected user groups, peak periods, and other services depending on this service. Note contractual obligations or required support hours if applicable. Business impact provides the basis for choosing SLIs/SLOs, alert priorities, on-call schedules, and recovery objectives.

### 3.4. Architecture and dependencies

Link to the current architecture diagram and describe key components: entry points, applications, data stores, queues, caches, identity systems, external services, deployment regions, and data flows. State responsibility boundaries between the service-owning team and platform-owning teams.

For each critical dependency, record purpose, owner, outage impact, relevant timeouts or limits, detection methods, and escalation paths. Call out shared dependencies or single points of failure. If calling a vendor API, include vendor name, relevant service ID or contract, support channel, and known limits.

### 3.5. SLIs, SLOs, and observability

The profile must link to agreed SLI/SLO definitions, dashboards, and data sources. At minimum, readers need to know:

- What the SLI measures in user experience or business outcomes.
- How numerator, denominator, counted events, and exclusions are calculated.
- SLO targets, measurement windows, and monitoring owners.
- Primary dashboards, logs, traces, and related synthetic checks.
- Which alerts require response, who receives them, and which runbooks guide remediation.

Do not simply write "99.9% uptime" without stating how it is measured, over what window, and under what rules. A request-success SLI may fail to catch a business flow returning HTTP 200 while persisting corrupted data. Metrics must reflect what users need to accomplish.

The profile should also point to error budgets or reliability reports if the organization uses them. When SLOs risk breaching, that visibility helps teams weigh reliability work against changes or releases.

### 3.6. Capacity, limits, and recovery

Document expected load models, peak traffic, growth trends, and key limits such as quotas, connections, storage capacity, queue throughput, or vendor rate limits. Link to load test reports, stress test results, capacity dashboards, and scaling plans.

For critical data and services, record business-approved RPO/RTO targets, backup policies, restore/DR runbook locations, and latest drill outcomes. Distinguish agreed targets from actual measured recovery times. If recovery has never been tested, surface that gap.

### 3.7. Deployment and change

Link to code repositories, pipelines, artifacts, deployment configs, and change processes. Record release methods, canary or rollout mechanisms if used, post-deploy verification steps, halt conditions, and rollback or forward-fix plans.

For data migrations or protocol changes, point to compatibility guidelines and handling when a new version cannot roll back directly. The profile need not list every deployment command, yet must help engineers find the right procedure and know who holds approval authority.

### 3.8. Security and access control

Link to data classification, permission models, access provisioning workflows, secrets management, patching processes, and security contacts. Note key operational controls such as audit logging, encryption, least privilege, secret rotation, and how to report security events.

Never put secrets or sensitive info into descriptive fields. If operators need elevated permissions, the profile must specify the access-request system, approvers, and emergency break-glass access procedures.

### 3.9. Open risks, findings, and exceptions

The profile should link to open ORR risks and findings. Each entry needs a description, impact, priority, mitigation, owner, due date, and risk acceptor where permitted.

Do not erase an exception's trail simply because a release shipped. When a risk is mitigated, update its status and link to closure evidence. When a risk is accepted, record scope, expiration date, and re-evaluation conditions.

## 4. Reference service profile template

The template below is a suggested structure. Field names and storage tools may vary with your organization's service catalog. Never enter assumptions as facts; mark "not-verified" when evidence is missing.

```yaml
service:
  id: <service-id>
  name: <service-name>
  description: <business-purpose>
  lifecycle: <design|development|pre-production|production|retired>
  environments:
    - <environment-name>

ownership:
  service_owner: <team-or-role>
  technical_owner: <team-or-role>
  business_owner: <team-or-role>
  on_call: <schedule-or-contact-link>
  escalation: <escalation-path-link>

criticality:
  tier: <organization-defined-tier>
  business_impact: <impact-description>
  critical_user_journeys:
    - <journey>

architecture:
  diagram: <link>
  dependencies:
    - name: <dependency>
      owner: <owner>
      impact_if_unavailable: <impact>
      support_path: <link>

reliability:
  sli_slo: <definition-and-target-link>
  dashboards: <dashboard-link>
  alerts: <alert-catalog-link>
  runbooks: <runbook-index-link>

capacity_and_recovery:
  capacity_evidence: <test-or-report-link>
  known_limits: <limits-link>
  backup_restore: <procedure-link>
  rpo: <approved-target-or-not-verified>
  rto: <approved-target-or-not-verified>
  last_recovery_exercise: <date-and-result-or-not-tested>

delivery_and_security:
  source_repository: <repository-link>
  deployment_pipeline: <pipeline-link>
  rollback_or_forward_fix: <procedure-link>
  access_model: <access-procedure-link>
  security_controls: <evidence-link>

readiness:
  orr_record: <review-link>
  open_findings: <tracking-link>
  decision: <not-reviewed|go|conditional-go|no-go>
  decision_owner: <approver-role>
  reviewed_at: <timestamp>

governance:
  profile_owner: <owner>
  last_verified_at: <timestamp>
  next_review_at: <date>
  change_triggers:
    - <trigger>
```

The template above illustrates data grouping, not a mandatory standard schema. If your organization already has a service catalog or CMDB, map fields into existing structures and preserve a single authoritative source per fact.

## 5. How to build a profile from scratch

### Step 1: Define service boundaries

Lock down the unique name and ID, business purpose, in-scope capabilities, and related systems. Distinguish a service from an application, cluster, or repository. One business service may comprise multiple apps; one shared app may serve multiple services. Boundaries must be clear enough to know who is accountable when a flow breaks.

### Step 2: Gather information from authoritative sources

Work with service owners, technical owners, product owners, and operations teams. Collect links to code repositories, pipelines, architecture, on-call schedules, dashboards, runbooks, ticketing systems, test results, and vendor records. Verify access permissions for intended profile users.

Do not guess unknown facts. Mark "not verified," identify who must confirm, and set a due date. If two sources conflict, log the discrepancy and identify the owner authorized to determine the truth.

### Step 3: Establish criticality and critical flows

Discuss downtime or misprocessing impacts with business stakeholders. Select user journeys and transactions to protect. From there, derive support requirements, alert priorities, SLO targets, and recovery needs.

### Step 4: Attach operational links and evidence

Test every link from the perspective of an intended reader. Confirm dashboards display the right service, runbooks match deployed versions, pipelines point to the right repository, and test results state environment info. If a link requires permissions the handover team lacks, document the access-request process.

### Step 5: Review completeness with owners

Have each domain owner confirm the sections they own. The service owner checks overall consistency, especially responsibility boundaries, dependencies, SLIs/SLOs, alerts, and escalation paths. Record confirmation dates and remaining unknowns.

### Step 6: Use the profile in ORR and handover

ORR reviewers start from the profile to define scope, criteria, and evidence sources. Receiving teams use the same profile to test on-call readiness, access, alert handling, and runbook lookup. ORR findings must link back to the profile so operators see open risks.

## 6. Maintaining the profile across the service lifecycle

A profile is only useful when it reflects current state. Establish both periodic reviews and event-driven updates.

### 6.1. Update triggers

Review the profile whenever any of these changes occur:

- Service owner, technical owner, on-call schedule, or support model changes.
- Critical dependencies are added, removed, or replaced; vendors or deployment regions change.
- Business flows, data classification, or criticality change.
- SLIs/SLOs, dashboards, alert routing, or incident response procedures change.
- Major shifts in load, quotas, resource limits, or scaling strategies.
- Changes in deployment methods, data migrations, backups, restores, or DR.
- Major incidents, security findings, or drill outcomes reveal inaccurate documentation.
- Starting a new ORR, handing over to another ops team, or retiring the service.

Change processes should require updating the service profile whenever changes invalidate recorded info. Embed this check into pull requests, release checklists, or change records rather than relying on memory.

### 6.2. Periodic reviews

Review frequency depends on criticality and rate of change. Services with many dependencies or continuous support requirements usually need more frequent checks than stable, low-churn services. What matters is setting a review milestone with an owner and preventing review dates from becoming a rubber-stamp exercise.

During each review, verify:

1. Owners and contact channels remain accurate.
2. Key links are accessible and point to current documentation.
3. Architecture, dependencies, business flows, and environments match reality.
4. SLIs/SLOs, dashboards, and alerts remain appropriate.
5. Runbooks, backup/restore, and escalation paths still work.
6. Open findings have accurate owners, deadlines, and statuses.
7. Verification date and verifier are updated.

Never bump the "last reviewed" date without inspecting the content. A meaningful confirmation leaves a trail of checked scope and discovered issues.

### 6.3. Versioning and change tracking

If the profile lives in Git, commit history shows who changed what and which updates were reviewed. If using a service catalog, enable edit history or equivalent audit logs. For high-impact updates, require domain owner confirmation before publishing.

Fast-changing fields like currently deployed version should be populated automatically if reliable integrations exist. If entered manually, note the verification timestamp and avoid basing release decisions on stale data.

### 6.4. Data quality and consistency

Quality checks may enforce:

- Mandatory identification and owner fields are non-empty.
- Every service has a unique identifier that does not collide with another service.
- Links to dashboards, runbooks, pipelines, and ORRs resolve validly.
- Lifecycle states belong to the organization's defined value set.
- RPO/RTO fields distinguish approved targets from unverified values.
- Every open finding has an owner and deadline or exception justification.
- Production profiles have a verification date and update owner.

Automation can detect broken links, missing fields, or overdue reviews. Check results should generate actionable tasks for owners instead of producing unread reports.

## 7. Using the service profile as input to ORR

ORR starts by understanding the service and its risks. The service profile helps reviewers see what must be examined, though a complete profile alone does not prove readiness.

### 7.1. Scoping the review

From purpose, business flows, and criticality, determine review depth. From diagrams and dependency lists, identify teams to invite. From SLIs/SLOs and support models, select scenarios to rehearse. From security and recovery sections, establish appropriate evidence requirements.

### 7.2. Tracing every claim to evidence

| Claim in profile | Evidence to inspect |
|---|---|
| On-call coverage and escalation exist | On-call schedule, test alert, confirmation of primary and backup recipients |
| Service has reliability targets | SLI/SLO definitions, dashboards, underlying queries, and measurement results |
| Critical dependencies are identified | Current diagrams, owner list, and dependency-fault drills |
| Can release and roll back | Pipeline, release plan, halt conditions, and rollback or forward-fix drill results |
| Can recover data | Backup policies, restore results, actual durations, and comparison against RPO/RTO |
| Runbooks are usable | On-call engineer executes scenario, checks permissions, and logs missing steps |
| Security controls are active | Access review results, secret controls, audit logs, and open findings |

Reviewers must verify that evidence belongs to the right service, environment, and version. If the profile points to a design doc while production configuration has diverged, update the profile or log the discrepancy before concluding.

### 7.3. Recording decisions and actions

ORR outcomes should link from the profile to review minutes, the Go/Conditional-Go/No-Go decision, and the action list. Each action has an owner, due date, mitigation, and closure verification method. Approvers must see which assumptions and exceptions are being accepted.

When critical risks are found, the profile must highlight that status clearly so operations does not mistakenly assume the service is fully handed over. Do not delete or hide open findings when ownership changes.

## 8. Using the service profile in operational handover

Handover transfers knowledge, permissions, and accountability. Sending a link to a profile is not enough to prove the receiving team is ready. Use the profile as the handover curriculum and verify recipients can perform key tasks.

### 8.1. Handover agenda

- Explain service purpose, critical business flows, and disruption impact.
- Confirm service owner, technical owner, on-call responders, and dependency contacts.
- Walk through architecture, data flows, limits, and major failure points.
- Open dashboards, verify alerts, inspect logs/traces, and locate runbooks.
- Run a practice drill such as elevated errors, slow dependency, or queue backlog.
- Review release procedures, post-deploy verification, rollback, and data recovery.
- Verify access permissions, emergency access workflows, and contact channels.
- Review open risks, Conditional-Go conditions, and action completion dates.

### 8.2. Confirming acceptance

The receiving team should confirm they can locate information, receive alerts, reach the right people, and execute core steps using runbooks. If a task can only be performed by the original author, plan training or reduce single-person dependency before marking handover complete.

Handover minutes should record the handing-over party, receiving party, scope, timestamp, practiced scenarios, missing permissions, open risks, and who accepted the conditions. Update the service profile with the new owners and support model once accountability officially shifts.

### 8.3. Avoiding stale knowledge transfer

Prior to handover, re-verify the production version, dashboards, runbooks, dependency list, and on-call schedule. If changes occurred after the last ORR, assess which criteria are affected and whether supplemental review is needed. Documentation must reflect the running system, not just initial design.

## 9. Illustrative example: service profile for Inventory API

Suppose Inventory API serves stock counts to product pages and checks stock before order creation. The service depends on an inventory database, a cache, and an event stream receiving warehouse updates.

**Identification and impact:** the profile describes two critical journeys: displaying stock counts and confirming order eligibility. If the API slows down or returns stale data, customers may see inaccurate stock or fail to complete orders. Thus, the profile clearly records business impact and product owners.

**Ownership:** the service owner holds overall accountability; the technical owner handles application and integrations; the data team owns the database; the platform team owns the cache and event infrastructure. On-call schedules specify first-line alert recipients and escalation paths when the database or event stream fails.

**Architecture and dependencies:** the profile links to a flow diagram from clients to API, cache, and database. For the event stream, it names the owner, how consumption lag is observed, and backlog behavior. An unavailable dependency can leave inventory data stale; the profile links to a runbook for checking data freshness and resynchronizing.

**SLIs/SLOs and alerts:** an SLI might measure the ratio of stock queries returning valid responses within an agreed latency bound. Another business metric tracks inventory data freshness. The profile links to dashboards and explains calculations; a sustained event-lag alert routes to a runbook checking consumers, backlogs, and event producers.

**Capacity and recovery:** the profile points to peak-period load test results, database connection limits, and cache quotas. If data can be rebuilt from a source of truth, the profile describes the resync procedure; if not, it links to backup/restore and approved RPO/RTO targets.

**Evidence and handover:** during ORR, reviewers inspect backlog alerts, ask on-call engineers to walk through runbooks, and review recovery test evidence. During handover, recipients independently locate dependency owners and rehearse a stale-cache scenario. Gaps are logged in the findings list with owners and due dates.

This example shows a service profile adds value by connecting business facts to operational action. If a profile only lists frameworks, replica counts, and endpoints without stating who owns it or how bad data causes impact, it is insufficient as input to ORR.

## 10. Common mistakes when managing profiles

**Creating the profile only before launch day.** Once production changes, the profile rapidly goes stale. Tie updates into change workflows and assign accountable owners.

**Maintaining duplicate copies of the same facts.** Copying on-call schedules, SLOs, or diagrams across multiple docs causes drift. Pick authoritative sources and link to them.

**Failing to distinguish missing data from non-applicable data.** Blank fields look like oversights. Use explicit statuses such as not verified, not applicable, or in progress, with owners where needed.

**Listing only team names without contact paths.** During an incident, on-call responders do not know who must respond. Specify actual contact channels, on-call schedules, and escalation paths.

**Not checking link access permissions.** Docs may exist while handover recipients cannot open them. Test links using intended user roles and document how to request access.

**Putting secrets in profiles.** Credentials can leak when profiles are widely shared. Point only to secret vaults and proper access-request workflows.

**Using the profile as sole ORR evidence.** A field reading "backups tested" does not prove a restore succeeded. Reviewers must open test results and verify timestamp, scope, and version.

**Failing to update findings after closure.** Mitigated risks still appear open, or accepted risks lack expiration dates. Link to tickets and closure evidence or acceptance decisions.

**Skipping profile verification during handoffs.** Recipients may be added to contact lists without permissions, knowledge, or ability to execute runbooks. Use drills and acceptance sign-offs to validate actual handover.

## 11. Service profile quality checklist

### Identification and ownership

- [ ] Standard name, unique identifier, and business purpose description exist.
- [ ] Service boundaries, environments, and lifecycle state are clearly stated.
- [ ] Service owner, technical owner, business owner, and contact channels exist.
- [ ] On-call schedule, backups, and escalation paths match criticality.

### Architecture and operations

- [ ] Architecture diagram reflects the running system.
- [ ] Critical dependencies have owners, impacts, and support paths.
- [ ] Links to current SLIs/SLOs, dashboards, alerts, and runbooks exist.
- [ ] Load, limits, backup/restore, and RPO/RTO info are present where applicable.
- [ ] Deployment, verification, rollback, or forward-fix procedures exist.
- [ ] Access permissions, secrets, and security contact details are documented.

### Evidence and governance

- [ ] Links are tested and recipients have access permissions.
- [ ] Evidence ties to the exact service, environment, version, and timestamp.
- [ ] Unverified, non-applicable, and exception statuses are clearly distinguished.
- [ ] Open findings have owners, deadlines, and mitigations.
- [ ] Profile owner, last verification date, and next review milestone exist.
- [ ] Update triggers exist when the service or support model changes.
- [ ] ORR and handover link to the profile, outcomes, and related decisions.

## 12. Completion criteria and sustaining value

A service profile can be considered ready as input for ORR when reviewers can identify the service and critical flows, know who is accountable, trace dependencies, access evidence sources, and clearly see open gaps. The profile may still contain uncompleted items; what matters is presenting them honestly with impact assessments and assigned owners.

The profile can be considered sufficient for handover when the receiving team can use it to locate dashboards, receive alerts, contact owners, open runbooks, and understand escalation. For critical actions, run drills or practical confirmations rather than relying solely on doc sign-offs.

The value of a service profile comes from active use during changes, ORR, incident response, and handover. When every fact has a trusted source, every section has an owner, and every major change triggers updates, the profile becomes a consistent starting point for evaluating readiness and sustaining operational accountability throughout the service lifecycle.
