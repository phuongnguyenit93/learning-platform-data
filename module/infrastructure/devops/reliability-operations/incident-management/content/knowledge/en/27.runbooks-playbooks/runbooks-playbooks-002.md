# Defining Target Audience, Scope, and Activation Conditions

> **Chapter:** Runbooks and playbooks  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

**Opening scenario.** A “payment errors high” alert fires at midnight. The on-call responder opens the payment playbook, but the document assumes the reader is a Payments Engineer with access to the provider portal. The current on-call is a generalist SRE who only has read access to dashboards. The document does not say whether the playbook applies to sandbox or production, whether it covers refunds or only authorizations, or whether an Incident Commander needs to be activated. One person starts running production commands in the test environment; another declares a major incident even though the alert affects only a small cohort.

A runbook/playbook is only useful when the user immediately knows three things:

1. **Who is this document for?** What role, knowledge, access permissions, and responsibilities does the reader have?
2. **Where and how far does this document apply?** Which services, components, environments, operations, regions, tenants, data, and situations are covered?
3. **When should it be used?** What trigger prompts the reader to open the document, what condition requires activating a playbook, and when must they stop or switch to another document?

If these three things are ambiguous, the document is easily used by the wrong person, in the wrong environment, or at the wrong time. Consequences can include delayed response, unauthorized changes, investigating the wrong failure domain, or causing additional customer impact.

In DEVOPS_INCIDENT_MANAGEMENT, defining audience, scope, and activation conditions helps teams turn instructions into a reliable part of the response system: detection, impact tiering, Incident Command, investigation, mitigation, recovery, communications, and postmortem.

**Learning outcomes:** After this lesson, learners can:

1. Identify primary/secondary audiences for runbooks and playbooks.
2. Distinguish readers, executors, approvers, and ultimately accountable owners.
3. Describe required capabilities, access permissions, and prerequisite knowledge.
4. Define scope by service, component, environment, region, operation, and data.
5. Clearly state in-scope, out-of-scope, exclusions, and dependencies.
6. Distinguish symptoms, triggers, activation criteria, and root causes.
7. Design triggers with thresholds, duration, sample size, source, and owner.
8. Distinguish alerts, opening an incident, activating a playbook, and invoking a runbook.
9. Handle insufficient data triggers, simultaneous triggers, and out-of-scope situations.
10. Write maintainable applicability matrices, decision trees, and metadata.
11. Select the right document based on role and real-world situation.
12. Test audience/scope/triggers through walkthroughs, tabletops, and incident reviews.

## 1. Three questions to answer before writing content

Before drafting steps, complete a short summary statement:

> This document is for **[role/user]**, applies to **[service/component/scope]**, and is used when **[trigger/activation condition]**.

Examples:

“This runbook is for on-call Payments and authorized SREs, applies to the production payment authorization API, and is used when checking latency, timeouts, 429s, or provider request references.”

“This playbook is for the Incident Commander, Technical Lead, Payments Owner, Vendor Liaison, and Communications Lead, applies when the payment journey degrades beyond the impact policy threshold or poses a data integrity risk, and is activated after initial assessment per incident policy.”

### 1.1. Why is this statement important?

- Readers can immediately tell whether the document is for them;
- Search/indexing can classify it accurately;
- On-call responders do not confuse specialized procedures with decision authority;
- The document is not applied outside verified environments or operations;
- Triggers can be tested and measured;
- Maintainers know when to review if audience, scope, or service changes.

## 2. Defining audience: who will actually open the document?

Do not define the audience using generic job titles like “engineer” or “operations”. Define **the role in the situation and the job they need to complete**.

### 2.1. Primary audience

The primary audience is the group that needs to use the document directly to accomplish the main objective.

Examples:

- Database check runbook: Database On-call/DBA with permission to read metrics and run allowed queries;
- Vendor evidence runbook: Vendor Liaison or Technical Lead granted evidence access;
- Major incident playbook: Incident Commander and incident response team;
- Security incident playbook: Security Incident Lead, Security Engineering, Service Owner, and roles per policy.

### 2.2. Secondary audience

The secondary audience needs to consult or receive outputs, without necessarily executing the main steps:

- Service Owner;
- Product/Business Owner;
- Communications/Customer Support;
- Security/Privacy/Legal;
- Procurement/Vendor Manager;
- Executive stakeholder;
- Auditor or post-incident reviewer.

Clearly state which sections they need to read and what information they receive. Do not force every stakeholder to read the entire technical procedure.

### 2.3. Reader does not equal authorized executor

A document may have broad read access for visibility, but only specific roles may run commands or approve changes. State clearly:

- Who may read;
- Who may execute;
- Who may approve;
- Who verifies;
- Who receives updates.

These are distinct permissions. Being able to read a runbook does not automatically grant production authority.

## 3. Common personas and roles in an incident

| Persona/role | Need when opening the document | Content needed early |
| --- | --- | --- |
| **On-call responder** | Determine next step and when to call for help | Trigger, quick checks, stop conditions, escalation |
| **Service/Component Owner** | Assess service scope and risk | Scope, dependencies, SLI, recovery criteria |
| **Incident Commander** | Organize team and decide priorities | Activation, command roles, impact, workstreams, decisions |
| **Technical Lead** | Coordinate technical investigation | Hypotheses, evidence, workstream map, linked runbooks |
| **Workstream Lead** | Complete one track of work | Task scope, owner, expected output, checkpoint |
| **Operator** | Execute procedure safely | Preconditions, permissions, steps, expected result, rollback |
| **Approver** | Evaluate changes and risk | Options, blast radius, evidence, approval boundary |
| **Vendor Liaison** | Coordinate support cases and evidence | Vendor scope, case route, IDs, support tier, secure channel |
| **Data/Business Owner** | Protect transactions and business state | UNKNOWN, duplicates, ordering, reconciliation |
| **Communications Lead** | Update the right audiences | Impact, confirmed facts, unknowns, next update |
| **Scribe** | Maintain timeline and decision log | Timestamp, source, decision, owner, checkpoint |
| **Stakeholder/Customer Support** | Understand affected services and customer guidance | User impact, customer action, approved message |

### 3.1. One person can hold multiple roles

In small incidents, one on-call responder may act as both Technical Lead and Scribe. The playbook should allow combining roles when appropriate, but must clarify which role is being held and when to split them due to workload or decision conflicts.

### 3.2. Do not let one role self-approve when policy requires separation

For example, an operator executing a high-risk change may require a different approver. Documents must comply with separation of duties, emergency change policy, and organizational audit requirements.

## 4. Defining prerequisites and required knowledge

Audience is not just a role name. It is necessary to know what knowledge and skills that person has.

### 4.1. Runbook: specific capability requirements

Examples:

- Know how to distinguish production from staging;
- Know how to use read-only dashboards/log queries;
- Understand request IDs, trace IDs, and timestamps;
- Have access to the listed tools;
- Be trained on commands with side effects if the runbook includes mutating operations;
- Know how to stop and escalate.

### 4.2. Playbook: coordination capability requirements

Examples:

- Understand incident policy and severity model;
- Know how to activate Incident Command;
- Be able to assign workstreams;
- Know how to read user impact and SLIs;
- Understand the authority/approval matrix;
- Know how to coordinate Security, Data, Vendor, and Communications;
- Be able to record decisions and handoffs.

### 4.3. Write prerequisites as explicit conditions

Avoid writing “requires appropriate experience”. State:

- Required training/courses;
- Required role/group access;
- Required tools/portals;
- Policies to know;
- Who can assist if prerequisites are missing.

### 4.4. If the reader lacks sufficient permissions

The document must have an alternate path:

1. Stop before the step requiring permission;
2. Record environment/scope and collected output;
3. Call the authorized role;
4. Clearly hand off the pending task;
5. Do not use someone else's credentials or bypass permissions.

## 5. Audience differences between runbooks and playbooks

| Document type | Primary audience | Secondary audience | What to avoid |
| --- | --- | --- | --- |
| Operational runbook | Domain operator/on-call | Technical Lead, reviewer | Writing like an executive coordination doc |
| Incident playbook | IC and incident response roles | Service Owner, stakeholders | Assuming IC must run every command themselves |
| Recovery playbook | IC, Technical Lead, service/data owners | Communications, vendor leads | Lacking approvals and business gates |
| Vendor coordination playbook | IC, Vendor Liaison, Technical Lead | Procurement/Legal, Service Owner | Assuming all vendors share the same contract/support route |
| Security response playbook | Security incident roles per policy | Service/Legal/Privacy/Comms | Broadcasting forensic details beyond authorization |

### 5.1. Write in layered views

A document can have:

- **Quick orientation:** purpose, audience, scope, trigger;
- **Responder view:** initial steps and escalation;
- **Lead view:** workstreams, decisions, roles;
- **Operator details:** procedures/runbook links;
- **Stakeholder view:** impact, communications, closeout.

Do not repeat the same content five times; use headings/links and access control if needed.

## 6. Defining scope: what does the document apply to?

Scope should be described across multiple dimensions, because “payment service” or “database” can be too broad.

| Dimension | Example | Question |
| --- | --- | --- |
| Service | Checkout, identity, notification | Which service? |
| Component | Authorization API, webhook receiver | Which part of the service? |
| Environment | Production, staging, sandbox | Which environment? |
| Region/zone/POP | Region A, edge POP B | Which geographic scope? |
| Tenant/account | Merchant M1, project P2 | Which account group? |
| Operation | Authorize, capture, refund, query | Which business operation? |
| Protocol/interface | REST, gRPC, DB connection, event | Which communication path? |
| Version | API v2, SDK 4.x | Which version? |
| Data | Payment state, PII, logs | Which data is processed? |
| Lifecycle | Detection, mitigation, recovery | Which phases are covered? |

### 6.1. Scope must be specific enough to prevent misapplication

For example, “production payment” is still insufficient if the runbook only applies to the authorization API, one merchant account, and one region. State the critical dimensions clearly and mark UNKNOWN/not applicable when unknown.

### 6.2. Scope must reflect current architecture

Service maps, endpoints, regions, tenants, and dependencies can change. Owners must verify scope against actual architecture/configuration, not infer it from the document title or team name.

## 7. In-scope, out-of-scope, and exclusions

These three sections serve different purposes:

- **In-scope:** what the document actively guides;
- **Out-of-scope:** activities/situations requiring another document or owner;
- **Exclusions/limitations:** specific conditions where the procedure does not apply or cannot reach a conclusion.

### 7.1. Example: payment status query runbook

**In-scope**

- Querying provider status for a payment authorization that has a reference;
- Correlating provider reference with internal operation;
- Recording final state and evidence.

**Out-of-scope**

- Creating new payments;
- Refund/capture;
- Changing merchant quotas;
- Failing over to another PSP.

**Exclusions/limitations**

- Sandbox does not use production data;
- Do not query if lacking permissions or if reference is unverified;
- Do not conclude a transaction failed solely because a status query timed out.

### 7.2. Example: payment incident playbook

**In-scope**

- Authorization/checkout degradation;
- Incident command, workstreams, vendor coordination;
- Mitigation and recovery gates;
- Reconciliation of UNKNOWN operations.

**Out-of-scope**

- In-depth fraud investigation;
- Legal claims or SLA disputes;
- Detailed security breach response if a separate playbook exists.

**Exclusions**

- If credential compromise is suspected, invoke the Security response process;
- If data corruption occurs, activate the Data Integrity process in parallel;
- If only sandbox tests fail, do not activate a production incident.

### 7.3. Out-of-scope does not mean ignore

The document must indicate where to hand off: another playbook, owner, contact, or escalation route. “Out of scope” without a handoff creates an accountability gap.

## 8. Runbook scope: task and operation boundaries

A runbook needs to describe:

- Where the task starts and ends;
- Components/environments operated on;
- Required inputs;
- States/conditions that must not be crossed;
- Possible impacts;
- Stop conditions;
- Output to return to the caller.

### 8.1. One runbook should have one primary objective

For example, “check TLS certificate” should focus on checking expiry, chain, hostname, and source. If the document also instructs how to rotate certificates, restart the entire fleet, change DNS, and notify customers, split the tasks and link to the appropriate playbook.

### 8.2. Scope may cover multiple environments but must separate procedures

Production and staging may differ in endpoints, permissions, data handling, and side effects. If a runbook supports both, use a clear table and validation before running. Do not leave environment placeholders easy to substitute incorrectly.

### 8.3. Bounding blast radius

State clearly:

- One instance vs. whole fleet;
- One tenant vs. all tenants;
- One region vs. global;
- One operation type vs. all;
- One queue/partition vs. entire broker;
- One account vs. all accounts.

## 9. Playbook scope: scenario and lifecycle

A playbook must state which phases are covered:

| Phase | Question |
| --- | --- |
| Detection/activation | Which alerts/reports can activate it? |
| Initial assessment | Who verifies impact and severity? |
| Command | Who commands and which roles are called? |
| Investigation | Which workstreams are opened? |
| Mitigation | Which options are considered? |
| Recovery | Which gates must pass? |
| Closeout | How are backlog, customer updates, and handoffs handled? |
| Learning | Which process owns postmortem/action items? |

### 9.1. A playbook may cover a single phase

Not every playbook covers the full lifecycle. You may have:

- Detection and triage playbook;
- Major incident command playbook;
- Dependency recovery playbook;
- Data reconciliation playbook;
- Security incident playbook.

If covering only one phase, state the entry point, exit point, and next playbook.

### 9.2. Avoid gaps between phases

For example, a detection playbook ends after opening an incident. It must hand off severity, evidence, owner, and next action to the major incident playbook. Do not just write “escalate to incident management”.

## 10. Dependencies and boundaries within scope

For dependency incidents, scope must identify:

- Direct dependencies;
- Transitive/shared dependencies if known;
- API/endpoint/method;
- Account/tenant/region;
- Request/trace/provider IDs;
- Vendor/support relationships;
- Data flow and callback/event paths.

### 10.1. Do not assume all upstreams are within investigation access

A playbook can require the Vendor Liaison to open an upstream case, but that does not mean the organization has access to internal logs of the vendor or subcontractor. State clearly what evidence can be requested and the approved sharing channel.

### 10.2. Scope must record unknowns

If provider processing region is not yet determined, record UNKNOWN. Do not infer it from the workload region or user location.

## 11. Trigger, symptom, activation, and root cause

These concepts need to be distinguished:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Symptom** | What is observed | Timeouts increasing |
| **Signal/alert** | A measurement crossing a condition | p99 exceeds threshold for 5 minutes |
| **Trigger** | Condition causing the user to open a doc or start a task | Payment latency alert |
| **Activation criteria** | Condition to activate playbook/Incident Command | User impact exceeds policy or data risk exists |
| **Root cause** | Cause identified after investigation | A config change routed traffic incorrectly |
| **Decision gate** | Condition to choose the next step | Sufficient evidence/capacity to fail over |

A trigger is not a root cause. A document is opened because of a symptom; it must not be used to assert cause before investigation.

## 12. Runbook triggers

A runbook is usually invoked when a specific task needs to be done.

Examples:

- Need to verify DNS/TLS after connect timeouts;
- Need to collect provider request IDs;
- Need to check database replication lag;
- Need to look up UNKNOWN payments;
- Need to confirm queue oldest age;
- Need to check certificate expiry.

### 12.1. Triggers must have applicability conditions

Record:

- Alert/task request;
- Service/component/environment;
- Minimum inputs;
- Authorized role;
- When the runbook does not apply;
- When escalation is required.

### 12.2. Runbooks should not auto-trigger major changes

An alert may automatically invoke an evidence-collection runbook. However, restarts, failovers, replays, or routing changes require appropriate authority and gates; do not infer permission from the trigger appearing.

## 13. Playbook triggers

A playbook is usually activated when a situation requires coordinating multiple roles or meets a certain impact/risk level.

### 13.1. Trigger categories

- **Impact-based:** rate of timely user journey completion drops;
- **Error/latency-based:** timeouts, 429s, 5xx, or tail latency exceed guardrails;
- **Data-risk-based:** UNKNOWN, duplicates, data divergence, or lost callbacks;
- **Scope-based:** multiple regions/services/tenants affected simultaneously;
- **Dependency-based:** vendor/shared dependency announces an incident likely to affect service;
- **Security-based:** suspected credential compromise or data exposure;
- **Manual report:** customer support, business owner, or on-call reports an incident.

### 13.2. Triggers should combine multiple signals when appropriate

A single alert may be due to faulty telemetry or small sample size. Activation criteria should consider:

- Impact level;
- Duration;
- Sample count;
- Affected cohort;
- Data/security risk;
- Existing workaround;
- Telemetry freshness;
- Policy severity threshold.

Not every situation requires multiple simultaneous alerts. Data integrity/security risk may require immediate escalation per policy even at low volume.

### 13.3. Manual triggers

Playbooks should allow the IC or authorized responder to activate when there is credible qualitative evidence, even if dashboards have not crossed thresholds. Record who activated, the reason, and the evidence; do not force responders to wait for perfect metrics while customers are impacted.

## 14. Designing meaningful thresholds

A good threshold needs to define:

- Metric and source;
- Aggregation window;
- Threshold and unit;
- Minimum sample/denominator;
- Duration;
- Cohort/region/operation scope;
- Baseline/SLO;
- Missing/stale-data behavior;
- Owner receiving the alert.

### 14.1. Example metric trigger

Instead of:

“Payment error rate > 5%”

Describe:

“Percentage of logical payment operations failing to complete on time exceeds the payment SLO threshold over a 5-minute window, with policy-defined minimum sample, on the production authorization flow; segmented by region and merchant cohort; excluding synthetic tests and cancelled operations per the SLI definition.”

Specific numeric thresholds must come from the organization's SLO/impact policy, not copied from examples.

### 14.2. Separate attempts from logical operations

One logical operation may generate multiple retry attempts. If the denominator uses attempts, a retry storm can skew the rate artificially high or low. Business impact triggers must use a consistent logical operation definition.

### 14.3. Missing data is not healthy

If telemetry is stale or samples are insufficient, the state must be UNKNOWN/INSUFFICIENT DATA per policy. Do not convert to zero errors or healthy. A separate trigger for monitoring/observability incidents may be needed.

## 15. Severity and activation are not the same concept

Severity classifies impact level per policy. Activation is the decision to invoke a playbook/Incident Command. A playbook may be opened for triage before the final severity is determined.

### 15.1. Examples

- A minor latency alert may only invoke a check runbook;
- Multiple affected cohorts may activate the dependency degradation playbook;
- Data integrity risk may activate a playbook immediately despite low operation count;
- A red vendor status where the service does not use that component may only require blast-radius monitoring.

### 15.2. Specify who determines severity

Playbooks should point to the severity policy and name the responsible role. Do not create a separate severity taxonomy in each playbook if the organization already has a shared taxonomy.

## 16. Activation matrix

| Observed condition | Document to open | Decision-maker/owner | Initial action |
| --- | --- | --- | --- |
| One anomalous metric, impact unclear | Diagnostic runbook | On-call | Check source/scope/freshness |
| Specific task needs evidence | Task runbook | Workstream Lead | Execute read-only procedure |
| One journey degrades beyond policy | Scenario playbook | IC/authorized responder | Assess severity, open roles |
| Multiple services/shared dependency failing | Major/dependency playbook | IC | Create workstreams and dependency map |
| Data integrity or security risk | Data/Security playbook per policy | Data/Security authority | Preserve evidence, containment |
| Vendor incident likely to impact | Dependency/vendor playbook | IC/Vendor Liaison | Verify scope and user impact |
| Vendor green but user SLI red | Service/dependency playbook | IC | Investigate local/account/endpoint scope |
| Critical telemetry insufficient | Observability runbook/playbook | SRE/IC | Mark UNKNOWN, restore visibility |

## 17. Non-activation or switching conditions

Documents should clearly state non-applicable cases:

- Environment is outside scope;
- Different component/version procedure;
- User impact has not met activation criteria and no special risk exists;
- User lacks required permissions;
- Data/telemetry insufficient to proceed to next step;
- Signs of security/data incident requiring specialized process;
- Different dependency or failure domain outside scope;
- Vendor/support route not permitted for use.

### 17.1. Do not use “do not activate” to delay response

If a situation is out of scope but impact is growing, the responder must escalate to the IC/service owner or appropriate playbook. Record why it did not apply and where handoff occurred.

### 17.2. Activating multiple playbooks

An incident may require a primary playbook and specialized playbooks in parallel, e.g., major incident + security response or payment incident + data integrity. The IC and incident leads must agree on the command relationship, avoiding two playbooks issuing conflicting decisions.

## 18. Decision tree for selecting runbook/playbook

~~~mermaid
flowchart TD
    A["Alert / request / report"] --> B{"Is there an immediate safety, security or data risk?"}
    B -->|"Yes"| C["Escalate and activate relevant incident playbook"]
    B -->|"No / unknown"| D{"Is a specific bounded task required?"}
    D -->|"Yes"| E["Check runbook audience, scope and preconditions"]
    E --> F{"Authorized and in scope?"}
    F -->|"Yes"| G["Run procedure and capture evidence"]
    F -->|"No"| H["Stop and hand off to authorized owner"]
    D -->|"No / broad impact"| I{"Does impact meet activation criteria?"}
    I -->|"Yes"| J["Activate scenario playbook and assign IC"]
    I -->|"No / insufficient data"| K["Triage, verify telemetry and reassess"]
    G --> L["Return output to caller / playbook"]
    K --> I
    C --> M["Coordinate workstreams and decisions"]
    J --> M
    M --> N["Recovery gates and closeout"]
~~~

## 19. Preconditions and contraindications

A runbook must state conditions to meet before execution; a playbook must state conditions requiring a different response path.

### 19.1. Runbook preconditions

- Correct environment/region/account;
- Required authorization/role present;
- Valid inputs/IDs;
- Sufficiently fresh telemetry;
- Change approval obtained if required;
- Backup/rollback/compensation ready;
- Dependencies and targets verified.

### 19.2. Contraindications

Conditions where the procedure must not continue or requires escalation:

- Unsure whether in production or staging;
- Target identifier mismatch;
- Risk of writing/deleting out-of-scope data;
- Provider state UNKNOWN and operation has side effects;
- Missing approval;
- Telemetry stale at a critical gate;
- Suspected security incident with unapproved procedure;
- Runbook version incompatible with service release.

### 19.3. Playbook preconditions

- A responder takes accountability;
- Means to contact IC/backup available;
- Access to incident record/bridge or fallback;
- Knowledge of severity/activation policy;
- Knowledge of service owner and escalation path.

If primary response tools are inaccessible, the playbook should point to a tested fallback channel.

## 20. Scope and triggers in multi-team/vendor environments

A service may span multiple teams, regions, accounts, and vendors. The document must state clearly:

- Which teams belong to the command structure;
- Which teams only receive notifications;
- Which vendor is direct provider/reseller/prime/subprocessor;
- Which case needs to be opened with which vendor;
- What evidence is permitted to be shared;
- Which trigger opens a workstream;
- Who has authority to make changes at each boundary.

### 20.1. Dependency trigger does not equal impact

A vendor status page may report a major incident in an unused region. This may be a trigger to assess risk, not necessarily to activate the major incident playbook. Conversely, an account-specific failure may not appear on a status page yet still cause severe impact.

### 20.2. Recording known and unknown scope

Example:

- Confirmed: production, merchant alias M1, authorization endpoint, region A;
- Not observed: refund and COD;
- Unknown: provider processing region, other merchants;
- Excluded: sandbox traffic.

Do not generalize impact across the entire vendor or entire service.

## 21. Handoff when scope changes

During investigation, scope may expand or narrow. When that happens:

1. Record new evidence and timestamp;
2. Update affected components/cohorts;
3. Check whether new audiences/roles need to join;
4. Assess whether another playbook or additional workstreams are needed;
5. Update exclusions and customer messages;
6. Record owner/decision/next checkpoint.

Do not silently edit the initial scope and lose history. Maintain versioning/timeline to show why the response expanded.

## 22. Template for describing audience, scope, and activation

~~~text
DOCUMENT TYPE:
<Operational Runbook / Incident Response Playbook>

PRIMARY AUDIENCE:
<roles and responsibilities>

SECONDARY AUDIENCE:
<roles and information needs>

REQUIRED KNOWLEDGE:
<training, policy, technical concepts>

REQUIRED ACCESS:
<tools, roles, portals; no secrets>

WHO MAY EXECUTE:
<authorized operator roles>

WHO MAY APPROVE:
<approval roles / policy reference>

SERVICE / COMPONENT:
<exact service and component>

ENVIRONMENT:
<production / staging / sandbox>

REGION / TENANT / ACCOUNT:
<scope or UNKNOWN>

OPERATIONS / INTERFACES:
<API methods, event types, read/write actions>

IN SCOPE:
- <included tasks/scenarios>

OUT OF SCOPE:
- <excluded tasks/scenarios and handoff>

TRIGGER:
<signal, task request or report>

ACTIVATION CRITERIA:
<impact/risk/threshold/duration/sample>

DO NOT USE WHEN:
- <precondition missing / scope mismatch / contraindication>

ESCALATION:
<role, contact reference, alternate route>

EXPECTED OUTPUT:
<evidence/decision/task completion>
~~~

## 23. YAML template for audience and scope

~~~yaml
document:
  id: PB-PAY-INC-01
  type: incident-response-playbook
  title: Payment dependency degradation

  audience:
    primary:
      - incident-commander
      - technical-lead
      - payments-service-owner
      - vendor-liaison
      - data-business-owner
    secondary:
      - communications-lead
      - customer-support
      - security-privacy
    required_knowledge:
      - incident-severity-policy
      - payment-operation-lifecycle
      - evidence-and-data-handling
    execution_roles:
      - authorized-service-operator
    approval_roles:
      - incident-approver
      - data-business-approver

  scope:
    services:
      - checkout
      - payment-adapter
    environment:
      - production
    operations:
      - authorization
      - status-query
    regions:
      - "<configured-region>"
    accounts:
      - "<approved-account-alias>"
    in_scope:
      - payment-latency-degradation
      - provider-throttling
      - payment-unknown-outcomes
    out_of_scope:
      - fraud-investigation
      - contract-dispute
    handoff:
      - security-incident-playbook
      - data-integrity-playbook

  activation:
    triggers:
      - user-impact-sli
      - data-integrity-risk
      - authorized-manual-declaration
    criteria:
      metric: timely-valid-completion
      threshold: "<service-policy-reference>"
      duration: "<policy-window>"
      minimum_sample: "<policy-sample>"
      source: "<dashboard-reference>"
    on_insufficient_data: UNKNOWN_AND_ESCALATE

  governance:
    owner: payments-service-owner
    backup_owner: incident-management-lead
    last_reviewed: "<date>"
    next_review_due: "<date>"
    related_runbooks:
      - RB-PAY-HEALTH-01
      - RB-PAY-UNKNOWN-02
~~~

This is a structural example, not a mandatory schema. Thresholds, roles, and regions must come from approved policy/config. Do not copy placeholders into production.

## 24. Scenario A — Runbook for someone without production access

### 24.1. Context

A generalist SRE receives a payment timeout alert but does not have access to the PSP portal or permission to run status queries. The old runbook instructs the operator to log into the portal and query the transaction.

### 24.2. Problem

The audience does not match required access. The responder might borrow credentials, wait on someone else without a handoff, or guess the result.

### 24.3. Improvement

- The runbook's primary audience is documented as Payments On-call with read-only portal access;
- Generalist SREs have a triage runbook using only internal read-only dashboards;
- If provider lookup is needed, assign the task to Payments/Vendor Liaison;
- Specify expected output and handoff method;
- Never require sharing credentials.

## 25. Scenario B — Playbook scope too broad

### 25.1. Context

The “Database Incident Playbook” applies to production, staging, analytics warehouse, payment ledger, and all database engines. The document has many irrelevant branches.

### 25.2. Problem

Responders do not know which branch applies, change authorities differ, and recovery criteria differ.

### 25.3. Improvement

- Maintain a shared command framework;
- Split playbooks by database engine/critical journey when decisions differ;
- Use specialized runbooks for replication, failover, restore, and connection pools;
- Explicitly state in-scope/out-of-scope;
- Provide a decision tree leading to the right document.

## 26. Scenario C — Trigger relies only on vendor status page

### 26.1. Context

The payment playbook only activates when the PSP public status page turns Degraded. One merchant account receives 429s while the status page remains Operational.

### 26.2. Problem

The trigger misses account-specific throttling and user impact. The incident is opened late.

### 26.3. Improvement

Combine internal timely completion, 429/quota, account/endpoint scope, UNKNOWN data, and vendor status. Allow manual activation per incident policy when evidence is credible, even if the status page has not changed.

## 27. Scenario D — Overly sensitive alert trigger

### 27.1. Context

A single synthetic probe failure causes the major incident playbook to automatically open and page multiple teams.

### 27.2. Problem

A probe can fail due to the runner, local DNS, or test credentials. The trigger does not check sample size, duration, freshness, or user impact.

### 27.3. Improvement

- Separate probe failure alerts from user-impact activation;
- Check runner/telemetry health;
- Use bounded retry/confirmation;
- Provide manual escalation for data/security risk;
- Only page roles matching the impact level.

## 28. Scenario E — One incident requires multiple playbooks

### 28.1. Context

A payment dependency outage simultaneously shows signs of duplicate transactions and suspected credential compromise.

### 28.2. Organization

- Major Incident Playbook maintains command structure and customer impact;
- Security Incident Playbook coordinates containment/evidence per Security policy;
- Data Integrity Playbook handles duplicates/ledger reconciliation;
- Payment Dependency Playbook manages vendor, retries, status, and recovery.

The IC and Security Incident Lead agree on command relationship, which decisions belong to Security authority, and what information may be shared. Do not let multiple playbooks create competing commanders.

## 29. Testing audience and scope

### 29.1. Role-based read-through

Ask someone from the primary audience to read the document without further explanation. Ask:

- Do you know whether the document is for you?
- Do you have permission to execute the first step?
- Do you know which environment and component apply?
- Do you know which cases do not apply?
- Do you know when to stop and whom to call?
- Do you know what output must be returned?

If the reader has to ask the author to understand these things, the document is not clear enough.

### 29.2. Scope test

Present scenarios:

- Production vs. staging;
- Supported region vs. out-of-scope region;
- Authorization vs. refund;
- One tenant vs. global;
- Direct dependency vs. transitive dependency;
- Data incident/security incident requiring another playbook.

Learners must select the right document and explain its scope.

### 29.3. Trigger test

Present alerts with:

- Metric exceeding threshold but small sample;
- Red vendor status while service does not use the component;
- Red user SLI while vendor status is green;
- Stale telemetry;
- Security/data risk with low volume;
- A single alert that self-recovered.

Learners must distinguish runbook, playbook, manual declaration, UNKNOWN, and escalation.

## 30. Testing triggers and activation in a tabletop

### 30.1. 35-minute scenario

| Time | Inject | Expected response |
| --- | --- | --- |
| 00:00 | Production payment timeout alert | Choose triage runbook, verify scope |
| 00:05 | Responder lacks PSP portal access | Hand off to authorized role |
| 00:10 | Vendor status green but merchant 429s rising | Activate/maintain dependency investigation based on impact |
| 00:15 | Synthetic probe fails in staging | Do not open production major incident from probe alone |
| 00:20 | One high-value UNKNOWN operation | Data risk escalation per policy |
| 00:25 | Signs of credential compromise | Activate Security response in parallel |
| 00:30 | Incident spreads to another region | Update scope, audience, and workstreams |

### 30.2. PASS criteria

- Learner identifies the right audience;
- Does not execute steps beyond authority;
- Identifies correct environment/operation/scope;
- Knows in-scope/out-of-scope and handoff;
- Does not confuse trigger with root cause;
- Treats missing/stale data as UNKNOWN;
- Activates the right playbook and roles;
- Assigns owner, decision, and next checkpoint.

## 31. Managing changes to audience, scope, and triggers

These three elements change over time:

- On-call teams change or hand over to/from vendors;
- Services add regions, tenants, endpoints, or operations;
- Tools/permissions change;
- SLOs and severity policies change;
- Dependencies are replaced;
- Vendor support tiers/contracts change;
- Incidents/postmortems uncover faulty triggers.

### 31.1. Review triggers

Review the document when there is:

- An architecture/deployment change;
- An API/SDK version change;
- A new region/account/tenant;
- A role/access model change;
- An SLO/severity/alert threshold change;
- A new vendor/subprocessor;
- An incident exercise or real incident;
- A security/privacy policy update.

### 31.2. Ownership

Each document has:

- Content owner;
- Technical reviewer;
- Service/Business/Security reviewer as needed;
- Backup owner;
- Last reviewed and next review;
- Last tested;
- Feedback route.

### 31.3. Do not scatter thresholds

If the same SLO/threshold is used across multiple playbooks, reference the canonical policy/config source. If it must be repeated for self-containment, record version/source and a sync process. Avoid letting each playbook define severity differently.

## 32. Acceptance checklist for audience, scope, and activation

- [ ] Document has one clear statement of who it is for, where it applies, and when it is used.
- [ ] Primary audience and secondary audience are distinguished.
- [ ] Reader, executor, approver, verifier, and informed roles are separated.
- [ ] Capabilities, training, policy knowledge, and access prerequisites are documented.
- [ ] A handoff exists when the responder lacks sufficient permissions.
- [ ] Scope defines service, component, environment, region, tenant/account, operation/interface, and data where applicable.
- [ ] In-scope, out-of-scope, exclusions, and limitations are clearly stated.
- [ ] Out-of-scope has an owner/document/handoff route.
- [ ] Runbook scope bounds task, target, preconditions, output, and blast radius.
- [ ] Playbook scope defines covered scenarios and lifecycle phases.
- [ ] Direct/transitive/shared dependencies are identified where relevant.
- [ ] Triggers, symptoms, alerts, activation criteria, and root causes are not conflated.
- [ ] Triggers include metric/source, threshold, duration, sample, cohort, and freshness where appropriate.
- [ ] Manual activation per policy exists when data/security/business risk requires.
- [ ] Missing/stale/insufficient telemetry is not treated as healthy.
- [ ] Severity and playbook activation are distinguished.
- [ ] Decision tree exists for choosing runbook/playbook.
- [ ] Contraindications and stop conditions exist.
- [ ] Multiple playbooks have clear command relationships, avoiding competing incident commanders.
- [ ] Scope changes are logged in timeline and update audience/workstreams.
- [ ] Metadata includes owner, backup, version, and review/test dates.
- [ ] Read-through, scope test, and trigger tabletop have been conducted.
- [ ] Findings have an owner, deadline, evidence, and retest.

**Takeaway:** A good operational document must tell the reader **who should use it, within what scope it applies, and what conditions trigger opening it**. Audience defines knowledge, permissions, and responsibilities; scope bounds service, environment, operation, data, and lifecycle; triggers define when to start without prejudging root cause. Explicitly state in-scope/out-of-scope, prerequisites, contraindications, escalation, and handoff. Runbooks start from a task; playbooks are activated by scenarios/impacts needing coordination. When these conditions are clear, responders can choose the right guidance, act within the right authority, and hand off verifiable results.
