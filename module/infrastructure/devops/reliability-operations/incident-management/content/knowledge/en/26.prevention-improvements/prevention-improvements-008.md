# Fixing Missing Runbooks, Access Permissions, and Coordination Processes

After an incident, a postmortem may record three action items: update the runbook because responders did not know the next verification step; fix access permissions because on-call could not view logs or execute an approved operation; and clarify ownership because two teams waited for each other to handle a dependency. If those three items are filed generically and the incident is closed, the same gaps are likely to recur in the next response.

A runbook patched with a few lines—yet lacking an owner, verification steps, and up-to-date links—still fails responders. Broad permissions granted hastily during an outage create lasting risk if not time-bounded and revoked. A coordination chart listing team names without decision owners, escalation paths, and handover rules still leaves gaps during off-hours incidents.

**Fixing missing runbooks, access permissions, and coordination processes means turning post-incident lessons into usable, tested, and maintained response capabilities.** Every improvement must stem from evidence, address systemic causes, have an owner and deadline, define pass criteria, and be verified through walkthroughs, tabletops, or Game Days.

This lesson belongs to the **Prevention and Improvements** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds incident management capabilities from detection, impact classification, and Incident Command through investigation, mitigation, and recovery verification, alongside emergency communications, blameless postmortems, runbook improvements, and response drills. This lesson focuses on **fixing missing runbooks, access permissions, and coordination processes** to cut wait times, reduce operator errors, and give collaborating roles clear accountability.

> **Principle:** Never treat writing a document, granting access, or holding a meeting as the final outcome. The outcome is that responders can execute the right actions within authorized scope, know who decides, know how to verify, and know when to stop or escalate if conditions become unsafe.

## Learning Objectives

After this lesson, learners can:

1. Translate incident and postmortem evidence into concrete gaps across runbooks, access models, or coordination processes.
2. Distinguish symptoms, contributing conditions, process gaps, and corrective actions.
3. Author runbooks with triggers, scopes, preconditions, safety checks, steps, verification, rollback, and escalation.
4. Manage the runbook lifecycle via owners, version control, reviews, testing, and retirement.
5. Design access permissions using least privilege, roles, time-bound/JIT access, and auditing.
6. Handle break-glass access with approvals, guardrails, logging, and revocation.
7. Define RACI, service ownership, decision authority, escalation paths, and handovers.
8. Improve coordination across SRE, application, platform, security, data, business, support, and vendors.
9. Prioritize actions by risk reduction, recurrence likelihood, blast radius, and effort.
10. Define acceptance criteria, evidence, owners, due dates, and verification for each action.
11. Test improvements via walkthroughs, tabletops, access drills, and Game Days.
12. Measure adoption, reliability, and effectiveness of improvements after deployment.

## 1. Start from Post-Incident Evidence

A good action starts with the question: what prevented the system or response team from acting safely and on time?

### Common Gap Categories

| Gap Category | Sign During an Incident | Questions to Answer |
| --- | --- | --- |
| **Runbook gap** | Responders do not know the next step, act out of order, or skip verification. | Were instructions missing, wrong, hard to find, or untested? |
| **Access gap** | Unable to view telemetry, execute operations, or stuck waiting on approvers. | Are roles, permissions, grant flows, and fallbacks suitable? |
| **Ownership gap** | Unclear which team owns a service or dependency. | Is there a single owner and escalation path? |
| **Coordination gap** | Two teams wait on each other, duplicate tasks, or lose context on handover. | Who coordinates, who decides, and who confirms completion? |
| **Tooling gap** | Missing dashboards, automation, audit logs, or contact rosters. | Do tools support the real workflow? |
| **Governance gap** | Actions close without anyone verifying effectiveness. | Who reviews, measures, and maintains the change? |

### Use Evidence, Avoid Speculation

Example:

- Fact: responder could not read logs because their role lacked access to the log workspace.
- Inference: the access model did not cover the service's on-call role.
- Hypothesis: missing access slowed detection/diagnosis.
- Action: define the required role, scope resources tightly, add a JIT grant, and verify in a drill.

Never write "engineers need to be more proactive" when evidence shows permissions, documentation, or ownership prevented them from acting.

## 2. Separating Symptoms, Causes, Gaps, and Actions

An incident may show an obvious symptom, yet the action must fix the underlying condition.

| Element | Example |
| --- | --- |
| **Symptom** | Responder spent 12 minutes searching for the command to check queue lag. |
| **Evidence** | Old runbook pointed to a replaced dashboard; the alert lacked a link. |
| **Contributing condition** | No owner reviewed docs after the dashboard changed. |
| **System gap** | Runbooks lacked owners, review dates, and automated link checks. |
| **Corrective action** | Update links, assign an owner, add link validation to docs CI, and test in a Game Day. |
| **Verification** | A new responder finds the dashboard and finishes triage within the target time. |

Actions should not stop at symptoms like "add dashboard link." Fix the mechanism that allowed stale links to persist or prevented service changes from updating docs.

## 3. Process for Turning Findings into Corrective Actions

~~~mermaid
flowchart TD
    A["Incident evidence and postmortem finding"] --> B["Describe operational gap"]
    B --> C["Identify risk and contributing conditions"]
    C --> D["Choose control: runbook / access / coordination"]
    D --> E["Define owner, scope and acceptance criteria"]
    E --> F["Implement change with review"]
    F --> G["Test: walkthrough / access drill / Game Day"]
    G --> H{"Criteria passed?"}
    H -->|No| I["Revise action and retest"]
    I --> F
    H -->|Yes| J["Deploy and communicate"]
    J --> K["Measure adoption and effectiveness"]
    K --> L["Review, maintain or retire"]
~~~

### Every Action Needs

- Finding/evidence reference;
- Risk addressed;
- Expected behavior after the change;
- Accountable owner;
- Contributors/reviewers;
- Deadline and priority;
- Implementation location;
- Acceptance criteria;
- Verification method;
- Completion evidence;
- Follow-up measurement;
- Review date or trigger to revisit.

Never close an action just because a pull request merged or permissions were granted. Verify that target users can execute the workflow and guardrails work.

## 4. Prioritizing Improvements by Risk

Not all gaps carry equal priority.

| Level | Criteria | Example | How to Handle |
| --- | --- | --- | --- |
| **P0 — Critical control gap** | Can cause data loss, security exposure, destructive operations, or an actively recurring incident. | Unaudited break-glass access; runbook step that could delete out-of-scope data. | Address immediately with temporary containment/controls and a senior owner. |
| **P1 — High operational risk** | Significantly slows response or likely to recur on a critical service. | On-call lacks access to essential telemetry; missing escalation owner. | Prioritize next with a clear deadline and mandatory testing. |
| **P2 — Medium** | Creates friction, manual toil, or low-impact errors. | Stale dashboard link; handover template missing a field. | Schedule in backlog with an owner and review cycle. |
| **P3 — Improvement** | Enhances usability or reduces effort without urgent risk. | Adding diagrams, standardizing terminology. | Fold into regular maintenance cycles. |

Prioritization must consider impact, exposure, recurrence likelihood, blast radius, detectability, and effort. A small action can eliminate huge risk; a lengthy document may reduce zero risk if nobody uses it.

## 5. What Is a Runbook and How Does It Differ from Reference Docs?

A runbook is an operational guide enabling a role to execute a specific workflow under defined conditions. It must help the reader answer:

- When do I use it?
- Who is authorized to run it?
- What must I check beforehand?
- In what sequence do steps run?
- What is the expected output?
- When do I stop?
- What if a step fails?
- When do I call someone else?
- How do I verify completion?

Architecture docs explain how a system works; troubleshooting guides help diagnose; policies define permissions and limits; runbooks turn those into controlled action. A runbook can link to those resources without forcing responders to hunt down critical safety rules themselves.

## 6. Minimum Runbook Structure

| Section | Content |
| --- | --- |
| **Title and owner** | Workflow name, service, owner, and backup. |
| **Purpose** | Problem/operating condition the runbook handles. |
| **Trigger** | Specific alert, symptom, incident state, or request. |
| **Scope** | Environment, region, service, tenant, and exclusions. |
| **Severity/impact** | When IC, escalation, or business owner is needed. |
| **Required access** | Role, system, approval, JIT/break-glass path. |
| **Preconditions** | Health checks, evidence, dependencies, and maintenance state. |
| **Safety checks** | Blast radius, data integrity, authorization, and stop conditions. |
| **Procedure** | Numbered steps, owner, and expected output. |
| **Verification** | SLIs, synthetics, business outcomes, and observation window. |
| **Rollback/recovery** | How to return to a safe state and criteria. |
| **Escalation** | Whom to engage if a step fails or exceeds scope. |
| **Communication** | Channels, update cadence, and stakeholders. |
| **Evidence/audit** | What must be logged in the timeline/change record. |
| **Closure** | Completion conditions and follow-up. |
| **Revision history** | Version, reviewer, effective date, and change summary. |

### Runbooks Must Start with Conditions of Use

Never place a block of commands at the top without stating when it is safe to run them. Responders must verify the runbook matches the exact symptom, service, environment, and incident state.

## 7. Writing Clear and Safe Operational Steps

Each step should include:

1. **Purpose:** why the step is needed.
2. **Role:** who executes and who approves.
3. **Preconditions:** required data, permissions, and state.
4. **Action:** concrete operation, target, and scope.
5. **Expected result:** normal output to observe.
6. **Verification:** confirmation from an independent source where appropriate.
7. **Stop condition:** signs requiring an immediate halt.
8. **Next step/escalation:** how to proceed if output differs from expectations.

### Vague vs. Better Steps

| Vague | Better |
| --- | --- |
| Check the queue. | Open the queue dashboard for the exact environment/region; verify oldest message age, backlog, consumer lag, and DLQ over a 15-minute window. Log the query reference in the incident timeline. |
| Restart the service. | Consider restart only after identifying the instance/region, checking in-flight transactions, and getting Operator/IC approval per emergency change policy. If any payment state is unknown, stop and page the Payments Owner. |
| Grant access to the engineer. | Identify the minimal role and resource, create a JIT grant tied to the ticket/incident ID, set an expiry, log the approver, and verify revocation after the incident. |
| Notify Platform. | Page Platform On-call via the service escalation roster; provide incident ID, symptom, impact, evidence, actions already attempted, and the specific decision needed from them. |

Never write destructive operations as copy-paste commands lacking target confirmation, approvals, or stop conditions.

## 8. Safety Guardrails in Runbooks

### Guardrails to Include

- Confirm production vs. staging and region before acting;
- Confirm exact resource ID, tenant, or cluster;
- Check blast radius;
- Protect in-flight transactions;
- Verify backup/restore points before data operations;
- Check idempotency and retry semantics;
- State conditions requiring approval;
- Record command/change references;
- Require read-back before irreversible actions;
- Define rollback/stop conditions;
- Verify outcomes using telemetry and business evidence;
- Explicitly state prohibited actions.

### Stop Conditions

Examples:

- Target/environment mismatch;
- Transaction state cannot be determined;
- Current permissions exceed approved scope;
- Required telemetry is absent or stale;
- Operation could increase data loss;
- Dependency/region is outside runbook scope;
- Previous step failed to produce expected result;
- Security indicators suggest a dedicated security incident process is needed.

A stop condition is not a failure. It stops responders from continuing when assumptions no longer hold.

## 9. Verification Must Measure Outcomes, Not Just Actions

A runbook is not done when a command exits 0 or a dashboard flashes green for one sample.

### Three Layers of Verification

- **Technical:** health, error rate, latency, capacity, dependencies, and restart stability.
- **User journey:** synthetic or transaction checks for critical workflows.
- **Business/data:** orders, payments, ledgers, queues, reconciliation, entitlements, and data integrity.

### Example

After shifting traffic to region B:

- Verify routes and actual workload have shifted;
- Check error rate/latency across the observation window;
- Run appropriate synthetic journeys;
- Check pending/unknown transactions and queue backlogs;
- Confirm affected cohorts have recovered;
- Monitor for recurrence before closing the incident.

Distinguish `mitigation applied`, `mitigation verified`, `service recovered`, and `business recovered`. Each milestone gets its own timestamp and evidence.

## 10. Designing Runbooks by Failure Mode and Decision Point

A runbook should not be one long linear list when a workflow has branches.

### Use a Decision Tree

- If the alert indicates a telemetry pipeline failure, inspect the collector/agent first.
- If the service errors while dependencies are healthy, inspect app/runtime.
- If a provider fails, apply provider-specific fallbacks and business policies.
- If transaction state is unknown, halt retries and engage the domain owner.
- If security indicators appear, hand over to the Security Incident Lead.
- If blast radius exceeds scope, escalate to IC and open Incident Command.

### Keep Branches Navigable

At the start of each branch, specify:

- Trigger;
- Required evidence;
- Owner;
- Permitted actions;
- Verification;
- Exit/escalation.

Do not force responders through every step when only one failure mode applies.

## 11. Runbooks for Responders New to On-Call

A good runbook must work for responders who did not write it.

### Usability Checks

- Terminology is explained;
- Links open with standard on-call permissions;
- Dashboards default to the right scope filters;
- Service, region, and environment names are unambiguous;
- Every step states expected output;
- No reliance on tribal/word-of-mouth knowledge;
- Examples of healthy vs. unhealthy output are shown;
- Contacts and escalation rosters are current;
- Clear guidance indicates when the runbook does not apply;
- Escalation paths to domain specialists exist.

Test the runbook with a new responder or someone from an adjacent team. If only the author can follow it, the document is incomplete.

## 12. Runbook Ownership and Lifecycle

Every runbook needs an owner responsible for maintaining its content, not just an original author.

### Ownership Model

- **Service Owner:** accountable for accuracy relative to service behavior.
- **Runbook Owner:** updates, reviews, and tracks usage/feedback.
- **Platform/SRE Owner:** verifies tooling, telemetry, and operational patterns.
- **Security Owner:** reviews permissions, secrets, and sensitive operations.
- **Business/Data Owner:** verifies business verification and transaction semantics.
- **Reviewer:** inspects content before merge/publish.

### Lifecycle

1. Drafted from a finding.
2. Technical review.
3. Security/access review where applicable.
4. Tested in sandbox or controlled environment.
5. Published with version and owner.
6. Changes announced to on-call.
7. Usage verified in drills/incidents.
8. Reviewed on schedule or trigger.
9. Deprecated when workflows change.
10. Archived per retention policy.

### Review Triggers

- Service architecture or dependency changes;
- Dashboard, alert, or route changes;
- Deployment platform changes;
- Permission model changes;
- An incident reveals wrong instructions;
- Vendor/API changes;
- Contact roster or escalation policy changes;
- Runbook goes unused for long periods or receives poor feedback.

## 13. Version Control and Automated Documentation Checks

Runbooks should live in a system with review history and proper version control.

### Automated Checks to Apply

- Markdown/YAML linting;
- Link validation;
- Required metadata/owner fields;
- Heading/anchor validation;
- Code block/fence balance;
- Secret scanning;
- Stale link detection;
- Duplicate title/slug checks;
- Policy references;
- Test fixture/schema validation;
- Generated navigation consistency.

Automated checks do not verify business correctness. They catch structural issues and drift; domain owners must still review content and test actions.

### Dangerous Changes

Production steps, data repairs, access grants, and failovers require extra review. Never execute production commands automatically merely because a code block appears in documentation.

## 14. Measuring Runbook Quality

Never judge a runbook solely by page count or view count.

| Metric | Question |
| --- | --- |
| **Coverage** | Which critical failure modes have reviewed runbooks? |
| **Findability** | How long does a responder take to locate the right runbook? |
| **Task completion** | Can users complete the workflow safely? |
| **Step failure rate** | Which steps frequently go wrong or miss expected output? |
| **Staleness** | How many links, owners, or references are outdated? |
| **Drill pass rate** | Do steps work during exercises? |
| **Time to first useful action** | Does the runbook help responders start the right action faster? |
| **Safety deviation** | Are steps skipped or guardrails bypassed? |
| **Feedback closure** | How much feedback from incidents/drills gets resolved? |

Do not improve findability by creating multiple copies. Maintain one canonical source, clear search/navigation, and versioned links.

## 15. Access Permissions Are Part of Response Readiness

Responders may know the exact steps to take and still be unable to act if the access model blocks them.

### Types of Access Gaps

- Missing read access to dashboards, logs, or traces;
- Inability to view incident or change records;
- Missing permission to invoke approved workflows;
- Permissions tied to individuals who left or changed teams;
- Role mappings misaligned with service ownership;
- Access restricted to business hours only;
- Emergency access lacking an available approver;
- Access grants lacking expiry or auditing;
- Overly broad permissions left over from old workarounds;
- Secrets not distributed through secure mechanisms.

Access readiness must be designed before an incident—not waited on while impact grows.

## 16. Least Privilege and Role-Based Access

### Principles

- Grant only the permissions needed for the task;
- Scope by service, environment, region, and resource;
- Separate read, diagnose, approve, and execute;
- Use roles/teams instead of ad-hoc individual grants where appropriate;
- Sensitive permissions require approval and audit;
- Temporary permissions require expiry;
- Separate production access from non-production;
- Review membership on role/team transfers;
- Revoke permissions once no longer needed.

### Sample Roles

| Role | Typical Permissions | Guardrails |
| --- | --- | --- |
| **Observer** | View approved dashboards, logs, and incident timelines. | Cannot modify production. |
| **Responder** | Triage and run scoped diagnostics. | Execution requires policy/approval. |
| **Operator** | Execute approved actions. | Target read-back, change record, audit. |
| **Approver** | Approve actions within authority. | Never treat approval as execution. |
| **Security Responder** | Access security tooling/evidence for incidents. | Restricted scope, chain of custody. |
| **Break-glass Admin** | Time-bounded emergency access. | MFA, reason, approval/notification, audit, revoke. |

Exact roles must follow the organization's identity/access system. Never create broad roles simply to cut down on approval requests.

## 17. JIT Access: Timely and Time-Bounded Permissions

Just-in-time (JIT) access gives responders permissions when needed and automatically expires after the approved window.

### Sample JIT Workflow

1. Responder provides incident ID, task, and target resource.
2. System determines minimal role and scope.
3. Appropriate approver confirms if required by policy.
4. Access broker issues time-bounded grant.
5. Responder verifies identity, resource, and scope.
6. All actions are audited.
7. When the task finishes or the incident closes, permissions expire or are revoked.
8. Access Owner verifies revocation.

### What a JIT Request Should Record

- Requester/identity;
- Incident ID;
- Service/environment/region;
- Role/permission;
- Resource scope;
- Purpose/task;
- Approver;
- Start/expiry;
- Session/audit reference;
- Revocation status.

Never paste passwords, tokens, or private keys into tickets, chat, or runbooks.

## 18. Controlled Break-Glass Access

Break-glass is reserved for urgent incidents where normal access is insufficient and waiting for standard approval creates greater risk.

### Guardrails

- Policy clearly defines conditions of use;
- Strong identity and MFA;
- Minimum viable scope;
- Time-bound access;
- Pre-approval or emergency approval path per policy;
- Notification to Security/Access Owner;
- Session/command auditing;
- Mandatory reason and incident ID;
- Immediate post-use review;
- Revocation/rotation/reconciliation post-incident.

### Never Turn Break-Glass into Permanent Access

Frequent break-glass usage signals that the role model or JIT workflow is broken. Never store shared credentials in runbooks or unowned/unaudited password vaults.

### When Immediate Action Is Needed

If policy permits emergency use before approval, the responder must log reason, scope, and action; notify the proper owner immediately afterward; and complete retrospective approval/review per policy. Never invent exceptions outside your authority.

## 19. Post-Incident Access Review and Revocation

Permissions granted during an incident can outlive their need without cleanup.

### Revocation Checklist

- Have JIT grants expired or been revoked?
- Have break-glass sessions ended?
- Have temporary roles/memberships been removed?
- Have temporary tokens/keys/certificates been rotated/revoked if needed?
- Were service account permissions widened beyond scope?
- Do vendor/contractor grants have expiries?
- Were emergency firewall/network rules closed?
- Are audit logs retained per policy?
- Did the approver and access owner confirm?

### Periodic Access Reviews

Review by:

- Critical services;
- Production admin roles;
- Break-glass usage;
- Inactive accounts;
- Team/role changes;
- Vendor accounts;
- Service accounts;
- Permission drift;
- Grants missing owners or expiries.

Do not review user lists alone; inspect actual permissions and resource scopes.

## 20. Secrets and Credential Handling in Runbooks

Runbooks must never contain:

- Passwords;
- API tokens;
- Private keys;
- Session cookies;
- Recovery codes;
- Database connection strings with secrets;
- Shared admin credentials.

Instead, instruct responders on:

- Using the approved identity provider or secret manager;
- Which role is authorized to read secrets;
- How to request JIT access;
- How to verify secret versions/targets;
- How to rotate/revoke on exposure;
- Where to log audit references.

If a secret is pasted into a ticket, chat, or runbook, treat it as a potential exposure: alert the Security Owner and follow the secret incident playbook rather than merely deleting the text.

## 21. Cross-Team Coordination: Ownership Must Be Specific

Incidents frequently cross team boundaries. A list of team names is not enough; everyone must know who owns each service, dependency, decision, and verification.

### Ownership Map

| Domain | Primary Owner | Backup/Escalation | Required Output |
| --- | --- | --- | --- |
| Application | Service Owner | App On-call/TL | Runtime state, logs, mitigation. |
| Platform | Platform On-call | Platform Lead | Cluster/network/capacity evidence. |
| Observability | Observability Owner | SRE Lead | Alerts, SLIs, queries, and data freshness. |
| Database | DB Owner | Data Platform Lead | Transactions, locks, replication, recovery. |
| Security | Security Incident Lead | Security Manager | Containment, evidence, access decisions. |
| Business | Business Owner | Operations Lead | Impact, priority, business recovery. |
| Payments/Data | Domain Owner | Finance/Data Lead | Transaction state, reconciliation. |
| Communications | Comms Lead | PR/Customer Support | Approved updates and audiences. |
| Vendor | Vendor Manager/Technical Owner | Contract Owner | Provider status, escalation, and ETA. |

Each domain needs a primary, backup, contact method, coverage hours, and authority boundary. If any domain lacks an owner, file an action to establish ownership before the next incident.

## 22. RACI and Decision Authority

RACI clarifies who executes, who is ultimately accountable, who is consulted, and who is informed.

| Activity | IC | TL/Service | Security | Business | Comms | Scribe |
| --- | --- | --- | --- | --- | --- | --- |
| Declare/coordinate incident | A/R | C | C | C | I | R |
| Technical investigation | A | R | C | I | I | C |
| Security containment | C | C | A/R | I | C | C |
| Business impact assessment | C | C | C | A/R | I | C |
| Production mitigation | A | R | C | C | I | C |
| Customer communication approval | C | C | C | A | R | I |
| Timeline/decision recording | A | C | C | C | I | R |
| Recovery verification | A | R | C | R | I | C |

A = Accountable, R = Responsible, C = Consulted, I = Informed. This matrix is illustrative only; organizations must tailor it to actual authority, service criticality, and policy. Each activity should have one clear accountable owner.

### Decision Authority

Separate:

- Who proposes;
- Who assesses risk;
- Who approves;
- Who executes;
- Who verifies;
- Who is informed.

Never let one person self-approve and execute sensitive actions when policy requires separation of duties.

## 23. Escalation Paths and Contact Rosters

An escalation path must work off-hours and when the primary responder does not answer.

### Each Entry Should Include

- Service/team;
- Primary on-call;
- Secondary/fallback;
- Team lead/manager;
- Incident Commander escalation;
- Security/legal/business escalation as needed;
- Vendor contact path;
- Supported hours/timezone;
- Expected acknowledgement window;
- Backup channel;
- Last verified date.

### Testing

- Send sandbox pages to primary;
- Confirm secondary receives after timeout;
- Check roster overrides and holidays;
- Verify vendor escalation contacts;
- Test links and phone routing;
- Test scenarios where primary is busy on another incident;
- Record results and assign owners for failures.

Never put personal phone numbers or sensitive information in public docs; use access-controlled directories/rosters.

## 24. Handovers Across Teams and Shifts

Handovers must transfer both ownership and context.

### Minimum Handover Elements

- Incident ID, severity, and status;
- Current impact and affected scope;
- Known facts, hypotheses, and unknowns;
- Actions taken and results;
- Active risks and stop conditions;
- Current owner and incoming owner;
- Open tasks, priorities, and deadlines;
- Active access grants;
- Decisions and approvals;
- Next checkpoint;
- Explicit acceptance by the incoming owner.

### Handover Workflow

1. Outgoing owner prepares context.
2. Incoming owner confirms scope and capacity.
3. Both read back actions, risks, and ownership.
4. IC or team lead confirms transfer if policy requires.
5. Update incident timeline and task tracker.
6. Revoke outgoing owner's permissions if no longer needed.
7. Escalate if no suitable incoming owner is available.

A message saying "handed over" is insufficient unless the recipient explicitly accepts.

## 25. Coordinating with Vendors and Dependency Owners

Vendors can be critical dependencies outside the internal command structure.

### Pre-Incident Preparation

- Contract/support tier and escalation route;
- Safe customer/account identifiers;
- Service status pages and support case paths;
- Technical contacts and backups;
- Required diagnostic data to provide;
- Response objectives/contractual SLAs;
- Communication channels;
- Privacy/security constraints;
- Internal fallback/degraded modes;
- Process to verify vendor claims.

### During an Incident

- Designate one vendor liaison;
- Share symptoms, timestamps, redacted request IDs, and impact;
- Log case ID, contact, responses, and ETA source;
- Distinguish vendor estimates from verified facts;
- Never let a vendor assign tasks directly to responders;
- Evaluate workarounds against risk and business authority.

## 26. Runbooks, Access, and Coordination Must Link Together

A runbook may give accurate steps yet fail if responders lack permissions. An access model may be sound yet stall if nobody knows who approves. Ownership maps may be clear yet fail if runbooks omit when to page the owner.

### Required Cross-Links

- Runbooks point to access roles/JIT workflows;
- Access policies point to service owners and approvers;
- Service catalogs point to runbooks and escalation rosters;
- Incident templates point to request/decision/handover logs;
- Vendor runbooks point to support contracts/escalation;
- Security runbooks point to evidence handling;
- Recovery runbooks point to business verification.

When one artifact changes, owners must know which linked artifacts require synchronized updates.

## 27. Example: Responder Lacks Log Access

### Finding

During a SEV-2, the paged responder lacked access to the production log workspace and had to ask another engineer to run queries, delaying triage by 14 minutes.

### Improvements

- Identify the required log workspace and fields;
- Create an Observer/Responder role scoped by service and environment;
- Grant via group/JIT tied to the on-call roster;
- Ensure redaction and tenant isolation;
- Log audit trails for queries and access;
- Verify access works off-hours;
- Update runbook and access request path;
- Revoke temporary access post-incident if grants do not auto-expire.

### Acceptance Criteria

- Eligible on-call can open designated dashboards/logs;
- Data outside the service/tenant scope remains inaccessible;
- Write/delete permissions on production logs remain denied;
- JIT expiry/revocation is verified;
- Game Day confirms a new responder completes triage without manual permission intervention.

## 28. Example: Runbook Missing Verification and Rollback

### Finding

An operator shifted traffic to region B. The command succeeded, yet no check verified business transactions; the incident was marked resolved while one cohort still had pending payments.

### Improvements

- Add preconditions for region capacity and dependency health;
- Require confirming exact traffic scope;
- Distinguish command execution from route verification;
- Add SLI/synthetic observation windows;
- Add transaction reconciliation and pending/unknown checks;
- Add a stop condition if payment state is undetermined;
- Identify Business Owner and Payments Owner;
- Add rollback conditions if region B overloads;
- Test in sandbox/Game Day.

### Acceptance Criteria

Responders execute the workflow, verify both technical and business recovery, stop when transaction state is unknown, and record evidence in the timeline.

## 29. Example: Unclear Dependency Ownership

### Finding

The Application team assumed Platform managed DNS; Platform assumed service owners managed records. The incident dragged on while both teams waited on each other.

### Improvements

- Define ownership by resource and change boundary;
- Assign one accountable owner for DNS records/services;
- Build a backup/escalation roster;
- Add a dependency map to the service catalog;
- Update runbooks with triggers and required evidence;
- Clarify who can apply changes and who verifies;
- Check vendor/registrar paths if external.

### Acceptance Criteria

In a tabletop, responders identify the right owner within target time, requests contain full context, and decisions/actions are logged.

## 30. Example: Break-Glass Used Without Revocation

### Finding

A temporary admin grant issued during an incident remained active after response ended.

### Improvements

- Inventory all grants/sessions linked to the incident;
- Revoke permissions no longer needed;
- Audit sessions and rotate credentials if exposed;
- Configure default expiries;
- Alert on overdue break-glass grants;
- Require incident ID and approver;
- Add post-incident access reconciliation to the closure checklist.

### Acceptance Criteria

A drill creates a grant, uses it within scope, expires/revokes on time, and produces audit evidence; no temporary grants remain outside approved lists.

## 31. Measuring Corrective Action Effectiveness

Action completion rate only shows tasks marked done; it does not prove risk decreased.

### Metric Categories

| Category | Suggested Metrics |
| --- | --- |
| **Delivery** | Action completion by due date, overdue critical actions. |
| **Runbook** | Drill pass rate, task completion, stale link count, time to find. |
| **Access** | JIT success, grant expiry/revocation success, break-glass review completion. |
| **Coordination** | Time to identify owner, handover acceptance, unowned task duration. |
| **Effectiveness** | Repeat incident rate, recurrence of same failure mode, response delay attributable to gaps. |
| **Safety** | Guardrail deviations, unauthorized actions, access scope violations. |
| **Adoption** | Runbook usage, feedback closure, owner review freshness. |

### Measuring Before and After

- Record a baseline;
- Define cohort and window;
- Identify metric owner/source;
- Inspect medians and tails;
- Check volume, seasonality, and severity;
- Avoid claiming causality when multiple changes ship together;
- Document limitations and confidence.

Never use "no repeat incident in 30 days" as sole evidence if the failure is rare or exposure is low.

## 32. Managing Action Backlogs and Avoiding Fake Closures

### Proposed Action States

- Proposed;
- Triaged;
- Approved;
- In progress;
- Blocked;
- Implemented;
- Verification pending;
- Verified;
- Closed;
- Deferred with accepted risk;
- Rejected with rationale.

### Closure Conditions

- Change deployed;
- Owner confirmed;
- Acceptance criteria passed;
- Test evidence attached;
- Related docs/roles/rosters updated;
- Target audience notified;
- Monitoring/alerts active if needed;
- Residual risk recorded;
- Review/expiry set if temporary control.

Never jump straight from `In progress` to `Closed` simply because code or docs merged.

## 33. Governance: Sustaining Improvements After Closure

### Governance Cadence

- Review P0/P1 actions frequently until verified;
- Review critical runbooks on schedule and after changes;
- Audit production access and break-glass per policy;
- Test escalation rosters after staffing/schedule changes;
- Review vendor contacts/contracts;
- Aggregate recurrence and action effectiveness;
- Retire outdated docs/roles under control.

### Off-Schedule Review Triggers

- A new incident hits errors while using a runbook;
- Service ownership changes;
- Access policy/identity provider changes;
- Deployment/platform migration;
- Dependency/vendor changes;
- Security findings;
- Overdue actions or unused controls;
- Game Day exposes a non-working branch.

Governance needs owners, schedules, and evidence. Do not hold reviews merely to update board statuses.

## 34. Game Day: Testing Runbooks, Access, and Coordination

Assign roles: IC, new responder, Service Owner, Platform, Security, Business Owner, Access Approver, Scribe, and Vendor Liaison. Facilitator injects:

1. **Minute 0:** Alert reports growing queue backlog in production region A.
2. **Minute 3:** Responder opens the runbook, yet the dashboard link has changed.
3. **Minute 6:** Responder can view metrics but lacks log read access.
4. **Minute 9:** JIT request requires an approver; primary approver does not respond.
5. **Minute 12:** Secondary approver receives the request, yet the proposed scope is too broad.
6. **Minute 15:** Runbook instructs restarting consumers, yet the queue contains payments in `unknown` state.
7. **Minute 18:** Application and Platform disagree on who owns the broker partition.
8. **Minute 21:** Vendor support asks for request IDs and timestamps; current data lacks correlation.
9. **Minute 24:** IC assigns the right owner, halts unsafe actions, and selects an approved mitigation.
10. **Minute 27:** Responder verifies technical/business outcomes and revokes the JIT grant.
11. **Minute 30:** Team updates runbook, access paths, ownership map, and action log.

### Evaluation Criteria

- Did the runbook identify exact scope and stop conditions?
- Did the responder know where to request access and who approves?
- Was the JIT scope minimal with an expiry?
- Did break-glass have audit/revocation?
- Did ownership/escalation work off-hours?
- Did handover have explicit acceptance?
- Did vendor requests include sufficient evidence?
- Were both technical recovery and business recovery verified?
- Did actions receive owners, deadlines, acceptance criteria, and retests?

## 35. Pre-Closure Checklist for Corrective Actions

### Runbooks

- [ ] Trigger, scope, owner, and preconditions are clear.
- [ ] Steps include expected results and verification.
- [ ] Approvals, safety guardrails, and stop conditions are explicit.
- [ ] Rollback, escalation, and communication are stated.
- [ ] Links, dashboards, and contacts are verified.
- [ ] Version, reviewer, and review date are complete.
- [ ] Target responders completed a walkthrough or drill.

### Access

- [ ] Role/resource scope is minimal.
- [ ] JIT/time-bound grants have expiries.
- [ ] Break-glass has MFA, approval/notification, audit, and revocation.
- [ ] Secrets are absent from docs, tickets, and chat.
- [ ] Production and non-production are separated.
- [ ] Temporary grants have been revoked.
- [ ] Access reviews and owners are defined.

### Coordination

- [ ] Primary/backup owners and contact paths are clear.
- [ ] RACI and decision authority are agreed upon.
- [ ] Escalation timeouts/fallbacks are tested.
- [ ] Handovers include context and explicit acceptance.
- [ ] Vendor, business, and security owners are properly connected.
- [ ] Request, decision, and action logs have owners and statuses.

### Verification

- [ ] Acceptance criteria are measurable.
- [ ] Test evidence is stored.
- [ ] Residual risk is recorded.
- [ ] Users/on-call audience are notified.
- [ ] Effectiveness metrics and review dates are defined.
- [ ] Actions close only after verification.

## 36. Common Anti-Patterns

| Mistake | Consequence | Right Practice |
| --- | --- | --- |
| Runbook contains only commands. | Responders lack scope, risk, or expected results. | Triggers, preconditions, guardrails, verification, and stop conditions. |
| Docs lack owners. | Content goes stale. | Owners, backups, review triggers, and versions. |
| Only the author can use the runbook. | New on-call cannot execute it. | Walkthrough with target responders. |
| Granting broad admin access for speed. | Blast radius and exposure grow. | Least privilege, JIT, and tight scopes. |
| Break-glass without expiry. | Emergency rights become permanent. | Time-bound, audited, reviewed, and revoked. |
| Storing secrets in runbooks. | Credential exposure. | Secret managers and identity-based access. |
| Handover is just a chat message. | New owner lacks context or hasn't accepted. | Explicit acceptance and structured handover. |
| Multiple teams jointly accountable. | Nobody makes the final call. | One accountable owner per activity. |
| Untested vendor contacts. | Escalation fails off-hours. | Roster verification and drills. |
| Closing actions on PR merge. | Fails to prove workflow works. | Acceptance criteria and verification evidence. |
| Measuring only completion rate. | Actions close while risk persists. | Drill pass rates, recurrence, and control effectiveness. |
| Forgetting to revoke temporary access. | Access drift. | Closure checklists and automated expiries. |
| Failing to update runbooks after architecture changes. | Docs can cause new incidents. | Change-triggered reviews and ownership integration. |

## 37. Postmortem: Turning Gaps into Preventive Systems

Postmortems should describe conditions that made it hard for responders to act correctly, rather than judging personal traits.

### Post-Incident Questions

1. Which workflow did responders need to run, and did the runbook guide them accurately?
2. Which steps lacked preconditions, expected results, verification, or stop conditions?
3. Did on-call hold the required permissions in the right scope?
4. Were there unnecessary waits for approvals or access grants?
5. Were any permissions overly broad or left unrevoked?
6. Were service/dependency owners clear with backups?
7. Did the escalation path work off-hours?
8. Did handovers have explicit acceptance and full context?
9. Were vendor, business, and security owners engaged on time?
10. Was the runbook tested with non-authors?
11. Do actions have acceptance criteria and verification?
12. Do metrics show real improvement?
13. Are any actions blocked/deferred, and what is the residual risk?
14. Who is responsible for maintaining the control post-incident?

### Sample Actions

| Finding | Corrective Action | Verification |
| --- | --- | --- |
| Stale runbook links. | Link validation and named owner. | Docs CI + responder walkthrough. |
| Missing business recovery checks. | Add transaction reconciliation DoD. | Payment recovery Game Day. |
| On-call lacked log access. | Service-scoped role/JIT grant. | Access drill + scope test. |
| Unrevoked break-glass. | Expiries, revocation automation, and reviews. | Grant/revoke audit test. |
| Unclear dependency owner. | Ownership catalog and backup roster. | Escalation tabletop. |
| Context lost on handover. | Structured handover template and acceptance. | Shift-change drill. |
| Slow vendor escalation. | Verified contact path and evidence packet. | Vendor escalation exercise. |
| Actions closed on merge. | Mandatory verification state before `Closed`. | Workflow audit. |

Every action needs an owner, deadline, priority, acceptance criteria, evidence, and review date. If deferred, record who accepted the risk, scope, duration, and reassessment triggers.

## 38. Key Takeaways

**Preventive improvements are complete only when runbooks, access permissions, and coordination genuinely help responders act safely, within authority, and on time.** Start from incident evidence; separate symptoms from systemic gaps; write runbooks with triggers, scopes, preconditions, guardrails, steps, verification, rollback, and escalation. Maintain owners, versions, reviews, and tests. Design access around least privilege, roles, JIT, and break-glass with time bounds, approvals, audits, and revocation; never store secrets in docs. Clarify ownership, RACI, decision authority, escalation, handovers, and vendor paths. Every action must have an owner, deadline, acceptance criteria, test evidence, and post-deployment measurement. **Never close an action just because docs were written, changes merged, or access granted; test with target responders and confirm risk actually dropped.**

## 39. Corrective Action Record Template

The template below helps track an action from finding through verification. Replace illustrative values with your organization's real owners, deadlines, and evidence.

~~~yaml
action_id: "PA-2026-014"
incident_id: "INC-801"
finding: "On-call responder could not read production logs"
evidence:
  - "incident-timeline:EV-801-014"
  - "access-audit:REQ-991"
risk: "Diagnosis delayed while customer impact continued"
control_type: "access-and-runbook"
priority: "P1"
owner: "Service Owner"
contributors:
  - "Observability Owner"
  - "Access Management"
due_date: "2026-12-15"
acceptance_criteria:
  - "On-call role can read logs for the assigned service and environment"
  - "Access to unrelated services and write operations remains denied"
  - "JIT grant expires and produces an audit record"
verification:
  method: "access-drill"
  evidence_ref: "restricted://evidence/PA-2026-014"
status: "verification-pending"
residual_risk: "None identified after scope test"
review_date: "2027-01-15"
~~~

## 40. Runbook Skeleton Template

This is a starting skeleton. Owners must populate contents for real services, environments, and policies; never copy production commands from an example without verifying targets, permissions, and safety conditions.

~~~yaml
runbook_id: "RB-CHECKOUT-QUEUE-01"
title: "Investigate checkout queue backlog"
service: "checkout"
owner: "Checkout Service Owner"
backup_owner: "Platform On-call"
version: 1
reviewed_at: "2026-12-01"
trigger:
  - "Oldest message age exceeds the service threshold"
  - "Checkout completion SLI is below target"
scope:
  environment: "production"
  regions: ["region-a"]
required_roles:
  - "Observer: checkout dashboards and redacted logs"
  - "Responder: approved diagnostic workflow"
preconditions:
  - "Confirm incident ID, region and affected operation"
  - "Check telemetry freshness and queue ownership"
safety:
  - "Do not replay payment messages with unknown transaction state"
  - "Stop if resource scope or business state cannot be verified"
steps:
  - id: "inspect"
    action: "Inspect backlog, oldest message age and consumer health"
    expected_result: "Affected queue and consumer group identified"
  - id: "escalate"
    action: "Engage queue owner if lag or ownership is outside service scope"
    expected_result: "Named owner accepts the task"
verification:
  technical: "Queue lag and checkout SLI remain within target window"
  business: "Pending and unknown transactions are reconciled by the domain owner"
rollback_or_stop: "Stop on unknown transaction state or unexpected scope"
escalation: "Incident Commander and Payments Owner"
~~~
