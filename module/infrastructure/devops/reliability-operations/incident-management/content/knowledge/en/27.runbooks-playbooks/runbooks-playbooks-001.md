# Distinguishing Operational Runbooks from Incident Response Playbooks

> **Chapter:** Runbooks and playbooks  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

**Opening scenario.** The payment system begins timing out. The on-call engineer opens a document titled “Payment Incident Runbook” and sees instructions to check dashboards, view provider status, open a support ticket, reduce retries, shift traffic, and update customers. An engineer follows it line by line but does not know who has authority to approve a failover, when to page the Incident Commander, or what conditions permit restoring traffic. The document is mixing technical operations, response decisions, and communications into one long list.

In service operations, both **runbooks** and **playbooks** help teams act consistently during an incident. However, they solve two different needs:

- An **operational runbook** guides the execution of a specific technical task or procedure, with inputs, steps, expected results, and verification methods.
- An **incident response playbook** guides the team in organizing a response to a situation or incident type: who commands, which objectives take priority, which roles to mobilize, which decisions to weigh, and when to invoke related runbooks.

A short way to remember this: **a playbook helps coordinate “what we need to do and who decides”; a runbook helps execute “how to do this task and how to verify it”.** This is a pragmatic distinction, not a mandatory naming standard. Some organizations use the two terms interchangeably or combine content; what matters is that the reader recognizes the guidance type, scope, and authority as soon as they open the document.

In DEVOPS_INCIDENT_MANAGEMENT, incident management capability includes detection, impact tiering, Incident Command organization, investigation, mitigation, recovery verification, communication, and postmortem. The playbook holds the overall response picture; runbooks provide specialized procedures in each workstream. Both document types need to be linked, maintained, and drilled together.

**Learning outcomes:** After this lesson, learners can:

1. Explain the purpose and scope of an operational runbook and an incident response playbook.
2. Distinguish deterministic procedural guidance from situational coordination requiring judgment.
3. Choose the appropriate document type for a task or incident scenario.
4. Design structure, metadata, triggers, owners, and completion criteria for each type.
5. Link a playbook to runbooks by workstream.
6. Distinguish the roles of Incident Commander, operator, technical lead, approver, scribe, and communications.
7. Explicitly state stop conditions, rollback, escalation, and approval authority.
8. Integrate automation with appropriate guardrails, audit, and human approval.
9. Use evidence, timeline, decision log, and communication cadence in a playbook.
10. Test documentation through walkthroughs, tabletops, game days, and post-incident reviews.
11. Manage version, ownership, freshness, and document links.
12. Improve runbooks/playbooks from postmortems without turning them into long, hard-to-use documents.

## 1. Why do we need two types of guidance?

An incident is not just a sequence of technical commands. The on-call responder may have to:

- Determine impact severity and open an incident;
- Assemble the right roles and assign workstreams;
- Check telemetry, logs, traces, and dependency status;
- Shed load, enable safe mode, or apply a workaround;
- Coordinate with vendors and internal teams;
- Protect data, transactions, and access permissions;
- Update stakeholders/customers;
- Verify recovery and manage backlog work;
- Organize a postmortem and track action items.

A single document containing all steps for every situation easily becomes an unwieldy list. Conversely, having only fragmented technical guides leaves the response team without a command structure and unsure when to call whom.

### 1.1. Runbooks address execution consistency

A runbook is useful when a task can be described as a relatively clear procedure:

- Checking the status of a dependency;
- Verifying DNS/TLS;
- Collecting an evidence pack;
- Reconciling UNKNOWN transactions;
- Draining a queue within bounds;
- Restarting a worker under defined conditions;
- Checking replication lag;
- Rolling back an approved deployment.

The executor needs to know the preconditions, commands or operations, expected output, common errors, and how to stop safely.

### 1.2. Playbooks address coordination needs

A playbook is useful when a situation requires multiple roles, multiple options, or impact-based decisions:

- Payment provider degradation;
- Multiple regions timing out simultaneously;
- Credential leak or suspected security incident;
- Database failover;
- Loss of access to response tooling;
- Multiple vendors involved simultaneously;
- Restoring service after a widespread outage.

The coordinator needs to know the objectives, roles, workstreams, decision points, escalation, communication, and state transition conditions.

## 2. Comparing runbooks and playbooks

| Dimension | Operational runbook | Incident response playbook |
| --- | --- | --- |
| Primary question | How do we execute a specific task? | How do we organize the response to this situation? |
| Focus | Procedure, commands, checks, results | Objectives, roles, priorities, decisions, coordination |
| Trigger | A task or technical condition | An incident type or impact threshold |
| Primary audience | Operator, on-call, domain engineer | IC, incident team, service owner, stakeholder leads |
| Structure | Preconditions → steps → verification → rollback | Trigger → command → assess → workstreams → decisions → recovery |
| Repeatability | Generally higher | May vary by scope and severity |
| Judgment | Limited within the procedure scope | Higher; requires evaluating evidence and trade-offs |
| Authority | States who may execute/make changes | States who commands, who approves, who executes |
| Output | A completed and verified task | Incident coordinated across states |
| Automation | Deterministic steps can be automated | Can invoke automation but requires orchestration/approval |
| Testing | Procedure test, command validation, rollback test | Tabletop, scenario exercise, cross-team drill |
| Updates | When command, config, tool, or dependency changes | When policy, roles, escalation, scenario, or lessons change |

### 2.1. The boundary is not absolute

A runbook may contain a small decision tree, such as choosing a region based on a health check. A playbook may contain some detailed operations. That does not make the document wrong if the reader can still tell:

- Which part is a repeatable procedure;
- Which part is a decision requiring an authorized person;
- Which conditions require stopping and escalating;
- Which specialized runbook needs to be opened next.

If a document has too many objectives, multiple roles, and many situational branches, separate the coordination part and the procedure into distinct documents and link them.

### 2.2. Filenames do not determine nature

A document named “database-playbook” that only contains 8 steps to restart a database may actually be a runbook. A document named “incident-runbook” that organizes the IC, severity, communications, and workstreams may actually be a playbook. Name documents according to their content and usage; if an old name is already familiar, add the document type in the metadata/heading.

## 3. Relationship between playbooks and runbooks

A playbook coordinates workstreams; each workstream may invoke one or more runbooks.

~~~mermaid
flowchart TD
    ALERT["Alert / customer report"] --> PB["Incident response playbook"]
    PB --> IC["Incident Commander and roles"]
    PB --> IMPACT["Assess severity and impact"]
    PB --> WS1["Observability workstream"]
    PB --> WS2["Platform / network workstream"]
    PB --> WS3["Service / data workstream"]
    PB --> WS4["Vendor / communications workstream"]
    WS1 --> RB1["Runbook: collect logs, metrics, traces"]
    WS2 --> RB2["Runbook: verify DNS / TLS / egress"]
    WS3 --> RB3["Runbook: inspect pending operations"]
    WS3 --> RB4["Runbook: bounded queue drain"]
    WS4 --> RB5["Runbook: open vendor support case"]
    PB --> DEC["Decision log / recovery gates"]
    DEC --> CLOSE["Verify recovery and closeout"]
~~~

### 3.1. The playbook is a coordination map

A playbook does not need to repeat every query, CLI command, or tool-specific operation guide. It defines:

- When to invoke a runbook;
- Who is responsible for running it;
- What evidence needs to be returned;
- Which results affect a decision point;
- When escalation or stopping is required.

### 3.2. Runbooks do not decide incident strategy

A runbook can guide how to execute an approved failover, but it should not declare that every incident must fail over. The playbook/IC and approval policy decide whether to use that option in the current situation.

### 3.3. One runbook can be invoked from multiple playbooks

For example, the “verify database replication” runbook can be used in:

- Database failover playbook;
- Payment incident playbook;
- Data integrity incident playbook;
- Regional outage playbook.

Maintaining a single canonical source for a procedure prevents copies from drifting apart over time.

## 4. When should you create a runbook?

Create or update a runbook when:

- An operation is repeated during on-call;
- There are multiple steps that are easy to forget or execute incorrectly;
- Output evidence needs a consistent format;
- There are clear preconditions and postconditions;
- There are commands or changes requiring control;
- A task requires handoff across multiple people;
- An operation can be safely automated.

### 4.1. Signs of a suitable task

A task is usually suitable for a runbook if it has:

1. A clear trigger or objective;
2. Verifiable preconditions;
3. Ordered execution steps;
4. Expected output;
5. Verification;
6. Error handling/rollback;
7. An owner and execution authority.

### 4.2. Task examples

- Checking certificate expiry;
- Collecting 10 representative provider request IDs;
- Checking queue oldest age and DLQ;
- Restarting a deployment using an approved rolling strategy;
- Running a status query for UNKNOWN payments;
- Checking backup/replication status;
- Re-enabling a consumer after recovery gates pass.

### 4.3. Do not create a runbook for an action without safe conditions

If an operation can delete data, cause side effects, impact all traffic, or change permissions, the runbook must state authority, scope, approval, and rollback. If safe conditions cannot be determined, the document must require escalation rather than giving a “just run it” command.

## 5. When should you create a playbook?

Create a playbook when a type of situation requires coordinating multiple roles or making impact-dependent decisions:

- Multiple services/regions are affected;
- There is customer/business impact requiring tiering;
- Multiple dependencies/vendors are involved;
- Incident Command and workstreams are needed;
- Different mitigation options exist;
- Internal/customer communications are needed;
- Recovery/closeout decisions are required.

### 5.1. Signs of a suitable scenario

- An alert can represent multiple causes;
- One technical team cannot resolve the whole issue alone;
- Priority order depends on severity and blast radius;
- Multiple options exist with trade-offs;
- Approval is needed from service/data/security/business owners;
- External coordination or multiple shifts are required.

### 5.2. Playbook examples

- Major service outage;
- Payment dependency degradation;
- Database failover;
- Regional network incident;
- Security-related service incident;
- Multi-vendor incident;
- Recovery after prolonged outage.

### 5.3. Do not create overly generic playbooks

“All incidents” is usually too broad to provide useful guidance. You can have a general incident command framework, followed by scenario playbooks such as payment, database, region, security, or vendor outage. A scenario playbook needs to state its own triggers and decision points.

## 6. Standard structure of an operational runbook

A runbook needs to help the operator execute a single task accurately without guessing the author's intent.

### 6.1. Metadata

- Title and ID;
- Document type: operational runbook;
- Service/component/environment;
- Owner and backup;
- Version, last reviewed, next review;
- Trigger/use case;
- Required access/tools;
- Risk/impact classification;
- Related playbooks and runbooks.

### 6.2. Content

1. **Purpose:** what task does this solve?
2. **When to use:** trigger and scope;
3. **When not to use:** conditions requiring escalation;
4. **Preconditions:** permissions, health, backup, change approval;
5. **Inputs:** environment, account, region, IDs;
6. **Procedure:** clear, numbered steps;
7. **Expected result:** expected output;
8. **Verification:** how to prove the task succeeded;
9. **Failure handling:** common errors and next action;
10. **Stop conditions:** when to stop;
11. **Rollback/cleanup:** how to restore state;
12. **Evidence:** data to record in the incident record;
13. **Escalation:** owner/contact when the procedure is unsuitable.

### 6.3. Each step must say enough

A good step includes:

- **Action:** what to do;
- **Target:** in which environment/component;
- **Expected output:** normal result;
- **Failure signal:** abnormal sign;
- **Next action:** continue, stop, or escalate.

Do not write “check the system” without specifying the dashboard, metric, scope, and criteria.

## 7. Standard structure of an incident response playbook

A playbook needs to help the IC and incident team organize actions in a scenario that may evolve with evidence.

### 7.1. Metadata

- Title and ID;
- Document type: incident response playbook;
- Scenario and affected services;
- Trigger/activation criteria;
- Incident owner/maintainer;
- Version, last reviewed, next review;
- Related policies, service maps, runbooks;
- Escalation/support contacts.

### 7.2. Content

1. **Purpose and scope:** which scenario is covered?
2. **Activation criteria:** when to activate?
3. **Initial objectives:** protect users/data, reduce impact;
4. **Command structure:** IC, technical, data, communications, scribe;
5. **Initial assessment:** impact, severity, blast radius;
6. **Workstreams:** parallel investigation tracks;
7. **Decision points:** options, conditions, and authority;
8. **Mitigation options:** safe mode, load shed, failover, workaround;
9. **Communications:** audience, cadence, approved message owner;
10. **Recovery gates:** recovery criteria;
11. **Closeout:** backlog, handoff, postmortem;
12. **Linked runbooks:** specific procedures for each task.

### 7.3. A playbook is not a rigid script

Not every incident can be predicted. A playbook provides objectives, roles, options, and guardrails; the IC adjusts based on evidence, policy, and authority. If a branch is unsuitable, record the reason and choose another safe branch.

## 8. Triggers and activation conditions

A runbook usually starts from a task; a playbook starts from a scenario or impact condition.

### 8.1. Runbook triggers

Examples:

- TLS certificate alert falls below threshold;
- On-call needs to look up a provider request reference;
- Queue oldest age exceeds threshold;
- Database replication lag needs to be checked.

The trigger must specify the environment, scope, preconditions, and when it does not apply.

### 8.2. Playbook triggers

Examples:

- Timely completion of payments drops below SLO in a window with sufficient sample size;
- Multiple services lose connectivity to a shared dependency simultaneously;
- Suspected loss of data integrity;
- Incident exceeds a severity level requiring Incident Command;
- Vendor outage impacts a critical journey.

Activation criteria should be based on impact/risk and policy, not just a single alert.

### 8.3. A trigger is not proof of root cause

An alert “PSP timeouts increasing” may activate the payment dependency playbook. It does not prove the PSP is the cause. The playbook must open workstreams to identify the failure domain.

## 9. Decision authority: procedures do not grant permissions

One of the most dangerous mistakes is assuming that because a runbook contains a command, the reader is automatically permitted to run it.

### 9.1. Recording permissions by action

| Action | Executor | Approval that may be required |
| --- | --- | --- |
| Read dashboards/logs | Authorized on-call | Per access policy |
| Collect redacted evidence | Assigned incident role | Security/Privacy if needed |
| Restart an instance | Authorized operator | Per change/incident policy |
| Scale deployment | Platform operator | IC/change approver based on blast radius |
| Shift traffic/region | Authorized network/service owner | Incident/change authority |
| Disable WAF/security control | Security authority | Security approver |
| Replay payment/booking | Authorized business/data operator | Data/Business Owner |
| Delete queue/DLQ | Queue owner | Business/data approval; usually requires escalation |
| Failover database writer | DB operator | DB authority/IC per policy |

### 9.2. Distinguishing operator and approver

The person running the command is not necessarily the person approving it. The runbook must clearly state who executes, who approves, and who verifies. The playbook must state who has authority to decide between response options.

### 9.3. Emergency authority

If the organization has an emergency change policy, the playbook/runbook must point to that policy and record audit requirements, scope, expiry, and post-action review. Do not invent new emergency authority with a single sentence in a document.

## 10. Distinguishing command, coordination, and execution

In Incident Command:

- **Incident Commander:** coordinates objectives, priorities, decisions, and checkpoints;
- **Technical Lead:** organizes technical investigation and proposes mitigation;
- **Workstream Lead:** owns one track of work;
- **Operator:** executes procedures within their authority scope;
- **Approver:** approves changes/risks per policy;
- **Scribe:** records timeline, decisions, and actions;
- **Communications Lead:** prepares and issues approved communications.

The playbook defines the command structure and task delegation. The runbook provides procedures for operators. One person may hold multiple roles in a small incident, but it must be clear who holds which role.

## 11. Decision points in playbooks vs. steps in runbooks

These are two types of instructions that are easily confused.

### 11.1. Decision point

A playbook might ask:

- Is there enough evidence to determine the blast radius?
- Does the impact reach the severity threshold to open an incident?
- Should degraded mode or load shedding be enabled?
- Is there sufficient readiness to fail over?
- Can traffic be reopened or must safe mode be maintained?
- Do Security/Legal/Business Owners need to join?

Each decision requires options, evidence, trade-offs, an approver, and a stop condition.

### 11.2. Procedure step

A runbook might instruct:

- Open a specific dashboard;
- Filter by service/region/account;
- Run a tested query/command;
- Record output and timestamp;
- Verify metrics after the change;
- Stop and escalate if output does not match.

### 11.3. Combined example

The playbook says: “If user impact spreads across multiple regions and local mitigation is ineffective, the IC and Platform Owner evaluate failover; execute only when data/replication gates pass.”

The linked runbook says: “Check replication lag, verify writer ownership, prepare target, execute failover through the approved procedure, check read/write, and verify rollback criteria.”

## 12. Document linking and avoiding duplication

A good documentation system can be organized as follows:

~~~mermaid
flowchart TD
    INDEX["Service documentation index"] --> POLICY["Incident policy / command framework"]
    INDEX --> PB1["Payment incident playbook"]
    INDEX --> PB2["Database failover playbook"]
    INDEX --> PB3["Regional outage playbook"]
    PB1 --> RB1["Runbook: payment status query"]
    PB1 --> RB2["Runbook: vendor evidence pack"]
    PB1 --> RB3["Runbook: bounded retry control"]
    PB2 --> RB4["Runbook: replication verification"]
    PB2 --> RB5["Runbook: database failover procedure"]
    PB3 --> RB6["Runbook: DNS / traffic verification"]
    PB3 --> RB7["Runbook: regional traffic shift"]
~~~

### 12.1. Single source of truth

A procedure used across multiple playbooks should have one canonical version. Playbooks point to the runbook by link/ID and note version or compatibility if needed. Do not copy/paste the same command into five documents.

### 12.2. Bidirectional linking

- Playbooks link to invoked runbooks;
- Runbooks state which scenarios/playbooks commonly invoke them;
- Both link to relevant policies, service maps, and escalation routes.

### 12.3. Links must be durable

Use stable URLs/IDs or managed repository paths. Check links when renaming/moving files. A playbook with a broken link to a failover runbook can cause delays during an incident.

## 13. Evidence and output between playbooks and runbooks

A playbook assigns a task to a workstream; the runbook returns results usable for decision-making.

### 13.1. Runbook output

A good result should include:

- Task/runbook ID and version;
- Executor and timestamp;
- Environment, component, region/account;
- Inputs and command/query used (if allowed to be stored);
- Key output and source;
- Expected vs. actual;
- PASS/FAIL/INCONCLUSIVE result;
- Whether stop conditions were met;
- Evidence reference;
- Next action or escalation.

### 13.2. Do not just return “checked”

Example of a useful result:

“Runbook RB-DNS-02 v1.4 executed at 03:12 UTC in resolver region A. 20/20 lookups returned correct records; median 8 ms, max 14 ms; resolver B not yet checked. Result PASS within resolver A scope; does not rule out stale connections or other resolvers.”

### 13.3. Playbooks use output to update the situation

The IC/Technical Lead synthesizes results from runbooks, updates hypotheses/confidence, impact, decision log, and next workstreams. Do not treat a single runbook PASS as proof that the entire incident is resolved.

## 14. Automation in runbooks and playbooks

Automation can reduce manual work and typing errors, but we must distinguish **automation that executes procedures** from **automation that coordinates or makes decisions**.

### 14.1. Automation suitable for runbooks

- Collecting metrics/logs/traces by scope;
- Checking certificates/DNS/replication;
- Creating a redacted evidence bundle;
- Checking queue depth/oldest age;
- Running health/read-only probes;
- Performing an approved rolling restart;
- Creating a support case draft or incident timeline entry.

### 14.2. Automation in playbooks

A playbook can invoke workflows to:

- Create an incident channel/bridge;
- Assign roles and open checklists;
- Create workstream tasks;
- Gather status from multiple sources;
- Remind of checkpoints;
- Summarize impact and action status.

Actions that modify production or affect customers still require appropriate policy/authority.

### 14.3. Automation guardrails

Each automation must state:

- Trigger and scope;
- Identity/service account;
- Least privilege;
- Preconditions;
- Dry-run/preview where appropriate;
- Rate/concurrency limits;
- Timeout/retry/cancellation;
- Human approval when risk requires;
- Audit trail;
- Stop conditions;
- Rollback/compensation;
- Verification and owner.

### 14.4. Do not automate ambiguous decisions

Do not auto-failover just because a status page is green; do not auto-delete DLQs to reduce queue depth; do not auto-replay UNKNOWN payments; do not auto-disable security controls just because requests are blocked. If automation cannot verify safe conditions, it must stop and require evaluation by an authorized person.

## 15. Example structure: dependency check runbook

~~~markdown
# Runbook: Check payment dependency health

**ID:** RB-PAY-HEALTH-01
**Type:** Operational runbook
**Owner:** Payments On-call
**Version:** 1.2
**Use when:** Payment dependency alert or invoked from Payment Incident Playbook

## Purpose
Collect evidence on endpoints, latency, errors, and request references.

## Preconditions
- Production account alias and region confirmed.
- Read-only access to dashboards/logs/traces available.
- Do not send PII, secrets, or full payment payloads.

## Procedure
1. Record internal incident ID and UTC time window.
2. Check endpoint/method and client version.
3. Retrieve request count, p95/p99, timeouts, 429, and 5xx.
4. Select representative request references by pattern.
5. Correlate client phase timing with provider reference.
6. Record sample count, source freshness, and cohort.

## Expected result
Evidence index, scope, and list of facts/unknowns available.

## Stop conditions
- Unable to determine account/scope.
- Dashboard stale or insufficient sample.
- Evidence contains unredacted secrets/PII.

## Escalation
Hand off to Vendor Liaison/Technical Lead to open a support case or select another check.
~~~

This is an illustrative template, not a production operating command. Real runbooks need tested dashboard names, metrics, queries, and access permissions.

## 16. Example structure: payment incident playbook

~~~markdown
# Playbook: Payment dependency degradation

**ID:** PB-PAY-INC-01
**Type:** Incident response playbook
**Owner:** Payments Service Owner

## Activation
- Timely payment completion drops per impact policy.
- Timeouts/429/5xx increase or payment state is UNKNOWN.

## Objectives
1. Protect customers and transaction state.
2. Reduce impact and prevent retry amplification.
3. Identify failure domain using evidence.
4. Recover safely and reconcile backlog work.

## Command
- IC: severity, priorities, decisions, cadence.
- Technical Lead: workstreams and technical hypotheses.
- Vendor Liaison: vendor cases and escalation.
- Data Owner: UNKNOWN, duplicates, reconciliation.
- Communications: approved customer/stakeholder updates.
- Scribe: timeline and decision log.

## Workstreams
- Client/gateway and network path.
- Payment adapter and retry behavior.
- Provider/account/region status.
- Ledger, callback and reconciliation.

## Decision points
- Is the impact within activation criteria?
- Should admission/retry be limited?
- Is failover safe for stateful operations?
- Have recovery gates passed?
- Can backlog draining begin?

## Linked runbooks
- RB-PAY-HEALTH-01: inspect payment dependency.
- RB-PAY-UNKNOWN-02: reconcile unknown transactions.
- RB-QUEUE-DRAIN-03: bounded queue drain.

## Recovery and closeout
- Verify timely valid completion and data integrity.
- Reconcile UNKNOWN and callbacks.
- Communicate verified status.
- Record follow-up actions and schedule postmortem.
~~~

This playbook illustrates the coordination layer. Actual triggers, severity thresholds, permissions, and runbook links must follow the organization's policy.

## 17. How to write clear runbook steps

### 17.1. Use specific verbs

Prefer:

- Open dashboard X;
- Select production environment;
- Filter by region A and endpoint B;
- Record UTC timestamp;
- Compare p95/p99 against baseline;
- Stop if freshness exceeds limit;
- Call owner Y if condition Z occurs.

Avoid:

- Check if there is an issue;
- Ensure the system is normal;
- Run the appropriate command;
- If errors occur, handle as usual.

### 17.2. Separate read commands and mutating commands

If a runbook contains CLI/API commands, clearly label:

- Read-only inspection;
- Dry-run/preview;
- Mutating action;
- Destructive action;
- Rollback/compensation.

Do not place delete/overwrite commands next to read commands without warnings, approval, and target confirmation.

### 17.3. State expected output

The on-call responder needs to know which output is normal and which requires stopping. If output depends on version or environment, note the version and reference source.

### 17.4. Commands need clear scope

Do not use command examples with broad wildcards or vague placeholders that a reader could run by mistake. Mark placeholders with recognizable syntax and substitution instructions; if safe inputs are missing, require escalation.

## 18. How to write decision points in a playbook

### 18.1. Question first, options second

Example: “Is there sufficient evidence to fail over?”

Required evidence:

- Primary path is genuinely degraded;
- Secondary path has been verified;
- Capacity/quota is sufficient;
- Data replication and writer ownership are clear;
- Stateful operations have idempotency/reconciliation;
- Approver has authority.

Options may include:

- Continue safe mode;
- Limited canary;
- Failover per approved runbook;
- Escalate due to insufficient evidence.

### 18.2. Document trade-offs

Each option states:

- Expected benefit;
- Blast radius;
- Data/security risk;
- Dependencies;
- Rollback method;
- Observation window;
- Approver and verifier.

### 18.3. Decision log

The playbook should require recording:

- Decision ID;
- Timestamp/timezone;
- Evidence and scope;
- Options considered;
- Decision and rationale;
- Approver/operator;
- Stop conditions;
- Review/expiry time.

Do not just write “IC agreed” without scope and basis.

## 19. Managing owner, version, and freshness

A wrong runbook can cause an operator to corrupt data; an outdated playbook can cause the whole team to call the wrong people or pick the wrong strategy. Both must have an owner and review cycle.

### 19.1. Ownership

Each document needs:

- An accountable owner responsible for content;
- A technical reviewer for the procedure or scenario;
- A Security/Data/Business reviewer when related risks exist;
- A backup/maintainer;
- A feedback channel and a way to report inaccurate documentation.

Do not use “SRE team” as the sole owner if no one is responsible for updates.

### 19.2. Version and change history

Record version, effective date, reviewer, and change summary. For runbooks with commands/automation, link to tested commits or releases. For playbooks, note related policy/role/escalation changes.

### 19.3. Event-triggered reviews

Review when:

- Service architecture/dependencies change;
- Endpoints, dashboards, CLI, APIs, or tools change;
- Incident policy/severity/roles change;
- Vendor contracts/support tiers/contacts change;
- A runbook is used and steps are no longer accurate;
- A postmortem reveals a gap;
- Automation or permissions change.

Do not rely only on annual reviews if the service changes frequently.

### 19.4. Freshness signals

Display:

- Last reviewed;
- Next review due;
- Owner;
- Last successfully tested;
- Unverified dependencies/links;
- Known limitations.

If a runbook with high-risk operations is overdue for testing, the playbook should require owner verification before use or escalation.

## 20. Testing runbooks

Runbooks must be tested in an appropriate environment before being used as response procedures.

### 20.1. Testing levels

| Level | How to test | Objective |
| --- | --- | --- |
| Static review | Review wording, links, placeholders, permissions | Detect ambiguity/wrong scope |
| Read-through | Another person follows along on paper | Check comprehensibility |
| Sandbox test | Run procedure in a test environment | Verify command/API/output |
| Dry-run | Run preview/read-only if available | Verify target and expected changes |
| Controlled test | Execute within approved scope | Check end-to-end and rollback |
| Production verification | Confirm safe observation steps | Check real dashboards/metrics |

### 20.2. Test failure paths as well

Do not test only the success path. Verify:

- Permission denied;
- Missing dependency/credential;
- Timeout;
- Empty/partial output;
- Stale dashboard;
- Wrong environment/region;
- Rollback failure;
- Operator stopping mid-procedure.

The runbook must state how to stop and whom to call when encountering these cases.

### 20.3. Do not test destructive actions arbitrarily on production

Restarts, failovers, deletes, replays, credential revocations, or traffic shifts require appropriate environments/scope/approvals. Testing a procedure does not grant permission to modify production.

## 21. Testing playbooks

Playbook testing checks coordination and decision-making capability, not just reading through a checklist.

### 21.1. Formats

- **Walkthrough:** read the playbook and review logic/roles/links;
- **Tabletop:** discuss a scenario with injects;
- **Functional exercise:** part of the team executes real procedures in a test environment;
- **Game day:** induce controlled failures to test response;
- **Live incident review:** evaluate the playbook after a real incident.

### 21.2. What to evaluate

- Did activation occur on the right trigger?
- Were the IC and roles identified quickly?
- Were severity/impact assessed from evidence?
- Did workstreams have owners and checkpoints?
- Did decision points have sufficient information and authority?
- Were runbook links accurate and usable?
- Did communications match audience/cadence?
- Did recovery gates protect data?
- Were handoff/closeout complete?

### 21.3. Tabletops do not prove commands actually work

A tabletop tests understanding and coordination. It does not prove access permissions, tools, paging, bridges, automation, or vendor support routes actually work. Appropriate functional tests or game days are needed to verify those elements.

## 22. Measuring runbook and playbook quality

Measure quality based on effectiveness in use, not page count or checklist count.

### 22.1. Runbook metrics

- Task completion rate;
- Procedure error/step retry rate;
- Time from start to verified result;
- Number of escalations due to missing information;
- Percentage of commands/APIs still valid;
- Link/permission failure rate;
- Rollback success;
- Last tested age.

### 22.2. Playbook metrics

- Time to declare/activate;
- Time to assign IC/workstreams;
- Time to first useful assessment;
- Decision latency;
- Time to mitigation;
- Handoff completeness;
- Stakeholder update timeliness;
- Recovery gate compliance;
- Tabletop/game-day findings closed.

### 22.3. Avoid vanity metrics

“Having 100 runbooks” does not prove the team responds well. “100% of checkboxes ticked” also does not prove decisions were right. Evaluate outcomes, safety, clarity, time-to-action, and repeatability.

## 23. Common anti-patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| One long document for all incidents | Hard to find the needed section | Shared framework + scenario playbooks + task runbooks |
| Playbook is just a list of commands | Lacks command/decisions | Add roles, impact, workstreams, and gates |
| Runbook just says “check” | Operator must guess | State dashboard, metric, scope, expected output |
| Runbook lacks stop conditions | Continuing when data/permissions are wrong | Add hard stops and escalation |
| Playbook decides changes without authority | Production risk | Specify approver per policy |
| Copying procedures into multiple playbooks | Copies diverge | One canonical runbook, linked from multiple playbooks |
| No owner/last reviewed | Outdated documentation | Owner, review date, and tested version |
| Links to personal dashboards | On-call cannot access | Stable links, role-based access |
| Commands with vague placeholders | Running in the wrong environment | Validate target, explicit inputs, dry-run |
| Automating every decision | Wrong action when context changes | Guardrails, bounded scope, human approval |
| Checklist without evidence | Checked off without proof | Record output/source/timestamp |
| No post-incident updates | Same mistakes repeat | Action owner, deadline, and retest |

## 24. One playbook can coordinate multiple runbooks

Example payment dependency incident:

| Workstream | Runbook | Output returned to playbook |
| --- | --- | --- |
| Observability | RB-OBS-01: collect SLI/traces | Impact, time window, sample, cohort |
| Network | RB-NET-02: verify DNS/TLS/egress | Result per phase, resolver/region |
| Payment | RB-PAY-03: look up request reference | Provider receipt/status |
| Data | RB-DATA-04: reconcile UNKNOWN | Final state or reconciliation owner |
| Queue | RB-QUEUE-05: bounded drain | Backlog, oldest age, throughput |
| Vendor | RB-VENDOR-06: open support case | Case ID, priority, owner, checkpoint |
| Recovery | RB-REC-07: staged traffic ramp | Gate result, stage, stop conditions |

The playbook does not need to contain the details of each query. It defines when to call each runbook and which results affect decisions.

## 25. End-to-end scenario: payment timeout

### 25.1. Detection

Alerts show timely payment completion dropping, gateway timeouts increasing, and some operations UNKNOWN. This triggers the IC to evaluate activating the Payment Incident Playbook.

### 25.2. Playbook coordination

The IC:

1. Confirms impact and severity per policy;
2. Pages Technical Lead, Vendor Liaison, Data Owner, Communications, and Scribe;
3. Opens network, payment adapter, provider, and ledger workstreams;
4. Sets objectives to protect transactions and reduce retry amplification;
5. Decides to maintain safe mode while collecting evidence;
6. Sets checkpoints and stakeholder updates.

### 25.3. Invoked runbooks

- Observability runbook collects SLI/traces and evidence;
- Network runbook checks DNS/TLS/egress;
- Payment runbook looks up provider references;
- Data runbook checks UNKNOWN transactions;
- Vendor runbook opens a case via the secure support route.

Each runbook returns output with scope, timestamp, source, and PASS/FAIL/INCONCLUSIVE result.

### 25.4. Decisions

If provider 429s increase by merchant account, the IC and Payments Owner evaluate reducing admission/retries. If the ledger still has UNKNOWNs, the Data Owner requires reconciliation before replay. If the network path fails, the Platform Owner evaluates separate mitigation.

The playbook coordinates options; runbooks guide execution of approved operations.

### 25.5. Recovery

The playbook requires recovery gates: provider scope/quota, network, latency/errors, data integrity, queue, and telemetry. When gates pass, invoke the staged ramp and bounded queue drain runbooks. The IC keeps the incident in Monitoring until business outcomes are confirmed.

## 26. Scenario: database failover

### 26.1. Playbook

A database failover playbook needs:

- Activation criteria and blast radius;
- IC/DB lead/application owners;
- Read/write impact and data risk;
- Decision point on failover;
- Replication/writer gates;
- Communications and dependent service coordination;
- Recovery/consistency/closeout.

### 26.2. Related runbooks

- Check replication lag;
- Verify leader/writer ownership;
- Prepare failover target;
- Execute promotion per procedure;
- Update connection endpoints;
- Verify read/write/replication;
- Reconcile transaction state.

Do not put a database promote command in the playbook as if every outage requires running it. Decision and approval must precede the procedure.

## 27. Scenario: suspected security incident

A security-related incident playbook coordinates the Security Incident Commander/Incident Commander per policy, Security, Legal/Privacy, Service Owner, Communications, and workstreams. It decides containment priorities, evidence preservation, access control, notification assessment, and recovery gates.

Runbooks can guide:

- Collecting audit logs;
- Rotating/revoking credentials per procedure;
- Disabling an integration account;
- Preserving forensic evidence;
- Verifying key/certificate rotation;
- Restoring service access after approval.

Do not let a runbook delete logs, delete accounts, or issue breach notifications without proper authority and procedures.

## 28. Scenario: multiple vendors and shared dependencies

A multi-vendor incident playbook defines the IC, Vendor Liaison, workstreams, evidence sharing, escalation, bridge, communications, and decision log.

Runbooks may include:

- Verifying DNS resolvers;
- Collecting edge request IDs;
- Checking cloud egress/NAT;
- Correlating integration partner IDs with provider references;
- Checking UNKNOWN payments;
- Verifying status/freshness of vendor feeds.

Runbook results are brought into a shared timeline; the playbook helps the IC separate facts, hypotheses, and unknowns.

## 29. Metadata template for a runbook

~~~yaml
document:
  id: RB-PAY-HEALTH-01
  title: "Check payment dependency health"
  type: operational-runbook
  service: DEVOPS_INCIDENT_MANAGEMENT
  owner: payments-oncall
  backup_owner: payments-service-owner
  version: "1.2"
  status: active
  last_reviewed: "<date>"
  next_review_due: "<date>"
  last_tested: "<date-and-environment>"
  trigger:
    - payment-dependency-alert
    - invoked-by-payment-incident-playbook
  required_access:
    - read-only-observability
  risk_level: low
  related_playbooks:
    - PB-PAY-INC-01
  related_runbooks:
    - RB-PAY-UNKNOWN-02
~~~

## 30. Metadata template for a playbook

~~~yaml
document:
  id: PB-PAY-INC-01
  title: "Payment dependency degradation"
  type: incident-response-playbook
  service: DEVOPS_INCIDENT_MANAGEMENT
  owner: payments-service-owner
  backup_owner: incident-management-lead
  version: "2.0"
  status: active
  last_reviewed: "<date>"
  next_review_due: "<date>"
  activation_criteria:
    - user-impact-threshold-met
    - payment-unknown-state-risk
  required_roles:
    - incident-commander
    - technical-lead
    - vendor-liaison
    - data-business-owner
    - communications-lead
    - scribe
  linked_runbooks:
    - RB-PAY-HEALTH-01
    - RB-PAY-UNKNOWN-02
    - RB-QUEUE-DRAIN-03
  recovery_gates:
    - provider-and-network-ready
    - user-sli-stable
    - data-integrity-verified
    - backlog-owned-or-resolved
~~~

These metadata fields are design examples, not a mandatory schema. Use the taxonomy and status lifecycle approved by the organization.

## 31. Post-incident document review process

After an incident or exercise, review two layers separately:

### 31.1. Runbook review

- Which step was hard to understand or missing inputs?
- Are commands/APIs still on the right version?
- Did expected output match reality?
- Were stop conditions/rollback missing?
- Did permissions/secrets/access paths work?
- Was evidence output sufficient for playbook decisions?
- Should any operation be safely automated?

### 31.2. Playbook review

- Did triggers activate at the right time?
- Were roles/backups/escalations accurate?
- Did workstreams overlap or miss anything?
- Did decision points lack evidence/authority?
- Was communication cadence appropriate?
- Were runbook links accurate and accessible?
- Did recovery gates verify business outcomes?
- Were handoff/closeout clear?

### 31.3. Turning findings into actions

Each finding needs:

- Observed issue;
- Impact;
- Related document/section;
- Owner;
- Deadline;
- Acceptance criteria;
- Retest date.

Do not edit documents directly during an incident while bypassing review/version control, unless allowed by an emergency correction process with audit.

## 32. Acceptance checklist for distinguishing runbooks and playbooks

- [ ] Document clearly states type: operational runbook or incident response playbook.
- [ ] Runbook answers how a specific task is executed.
- [ ] Playbook answers how a scenario is coordinated, who commands, and what decisions are made.
- [ ] Triggers, scope, and non-applicable conditions are clearly stated.
- [ ] Runbook includes preconditions, inputs, steps, expected outputs, verification, stop, rollback, and escalation.
- [ ] Playbook includes activation criteria, objectives, command roles, impact assessment, and workstreams.
- [ ] Playbook includes decision points, options, trade-offs, approvers, and recovery gates.
- [ ] Operator, approver, verifier, and Incident Commander are distinguished.
- [ ] Runbook does not self-grant production authority or force failover/replay without sufficient conditions.
- [ ] Playbook links the right runbooks for each workstream.
- [ ] Runbook lists playbooks/scenarios that commonly invoke it.
- [ ] Shared procedures have a single source of truth, without copy/pasted duplicates.
- [ ] Links/IDs are durable and verified.
- [ ] Automation has scope, least privilege, limits, audit, approval, stop, and rollback.
- [ ] Evidence output includes timestamp, source, scope, expected/actual, and outcome.
- [ ] Runbook has undergone appropriate read-through/sandbox/dry-run.
- [ ] Playbook has undergone appropriate walkthrough/tabletop or exercise.
- [ ] Owner, backup, version, last reviewed, next review, and last tested are present.
- [ ] Findings from incidents/exercises have an owner, deadline, evidence, and retest.
- [ ] Document is concise enough for quick lookup during an incident, with links to deep details.

**Takeaway:** Runbooks and playbooks complement each other. **A playbook coordinates the incident, defining roles, priorities, decision points, and recovery gates; a runbook guides operators in executing each task with preconditions, steps, expected output, verification, and stop/rollback.** The playbook invokes the right runbook and receives evidence so the IC can decide the next step. Separate command, approval, and execution; link documents to one canonical source; test and review both after incidents. The goal is not to have lots of documents, but to help responders find the right guidance, act within the right authority, and verify the result.
