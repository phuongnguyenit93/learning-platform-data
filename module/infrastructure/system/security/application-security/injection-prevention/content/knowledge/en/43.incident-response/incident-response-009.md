# Notify stakeholder: notifying relevant parties during injection incident handling

> **Chapter:** Incident response  
> **Lesson:** Notify stakeholder  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — preventing and handling vulnerabilities where untrusted data is interpreted as commands, queries, or execution syntax; covering SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection, parameterization, output encoding, testing, and context-aware defense.

## Learning Objectives

After this lesson, readers will be able to:

1. Identify **who needs to be notified, why, when, and at what level of detail** across the lifecycle of an injection incident.
2. Distinguish **alert**, **unsafe code path**, **blocked attempt**, **incident under investigation**, **confirmed impact**, and **confirmed data breach** before writing a message.
3. Build a stakeholder matrix covering incident commander, security, engineering, SRE, customer support, leadership, legal, privacy, customers, partners, and regulatory authorities where applicable.
4. Establish decision owners, approvers, notification channels, update cadence, backup contacts, and send/receipt evidence.
5. Write concise updates following the structure **what is known – what is unknown – impact – actions – coordination requests – next update milestone**.
6. Protect investigation confidentiality, personal data, tokens, malicious payloads, and details whose disclosure could increase risk.
7. Tailor notifications to the nature of SQL/NoSQL injection, OS command injection, stored XSS, SSTI, SSRF/XXE, and prompt injection.
8. Distinguish **internal technical notification**, **incident notice to affected parties**, **public disclosure**, and **notification under legal/contractual obligations**.
9. Handle events that change after the initial notice: new evidence, scope expansion, factual corrections, recovery, and incident closure.
10. Evaluate notification process quality through tabletop exercises, traceability, postmortems, and metrics that do not incentivize hiding risk.

## 1. What is notify stakeholder?

In incident response, **notify stakeholder** is the activity of delivering trustworthy information to people or organizations that have **decision-making authority, action responsibility, or interests that may be affected**.

Unlike sending a generic "there is an incident" message, proper notification requires:

- Defining a specific purpose: requesting a decision, coordinating action, providing protective guidance, giving a progress update, or fulfilling an obligation.
- Selecting recipients appropriate to the sensitivity level.
- Separating **verified facts** from hypotheses.
- Clearly stating known impact and evidence gaps.
- Assigning an owner and the next update time.
- Recording who sent/approved/received the notice without exposing additional sensitive data.

For example, a WAF blocking a request containing an SQL-like string does not by itself establish that "the database has been compromised"; however, it may still require alerting security on-call if the route is especially sensitive or if signal volume spikes abnormally.

## 2. Notification is part of incident control

A practical workflow:

```text
Detection
   → triage and classification
   → protect affected assets
   → notify decision-makers and action owners
   → investigate and contain
   → update stakeholders as facts change
   → remediate and validate recovery
   → notify closure/follow-up when appropriate
```

This work is not always linear. When ongoing data exfiltration is suspected, operations may revoke a dangerous permission while simultaneously alerting the incident commander and preserving evidence. You do not need to wait to verify every single byte of data before escalating serious risk to authorized decision-makers.

**Goal:** drive proportionate coordinated action without causing panic, concealing uncertainty, or leaking additional data.

## 3. What is specific about injection incidents?

Injection can affect many kinds of interpreters and privileges:

| Injection family | Common signals | What must be clarified before notifying impact |
|---|---|---|
| SQL | Concatenated query source, DB errors, abnormal audit | Actual query executed, which data/tenants were read or modified |
| NoSQL | Raw JSON filter, out-of-schema operator tree | Query object, result IDs, collection permissions |
| OS command | Shell string, unexpected child process | Executable/argv, process privileges, file/network effects |
| LDAP/XPath | Dynamic filter/expression | Bind identity, search scope, out-of-scope results |
| SSTI | Untrusted template compiled | Engine capabilities, data/source boundary, actual execution |
| XSS | Raw HTML sink, stored/reflected content, CSP event | Browser context, viewers, active DOM, and actions |
| CRLF/header/CSV | Raw metadata entering headers or spreadsheets | Downstream parser and impact |
| XXE/SSRF | Resolver/client calling off-policy URLs | Actual destination, bytes exchanged, and network privileges |
| Prompt injection | Document steering a tool call | Tool proposal, policy decision, actual side effect |

Do not use a single blanket statement such as "injection was exploited" across every family. Describe the **exact asset, parser, and action** involved.

## 4. Distinguish states before sending a notification

| State | What you can say | What you should not say |
|---|---|---|
| **Suspicious input** | Detected a request/document with signs warranting inspection | The attacker executed code |
| **Blocked attempt** | A protection layer rejected the inspected event | All paths are now safe |
| **Potential vulnerable path** | There is code/configuration requiring verification | Customer data has been leaked |
| **Confirmed unsafe construction** | Data enters an unintended grammar | Exfiltration occurred without supporting evidence |
| **Confirmed unauthorized action** | Unauthorized action/resource access observed | All accounts were affected |
| **Impact scope established** | Scope confirmed via specific sources | No further impact exists if telemetry is incomplete |
| **Remediated and verified** | Fix deployed/tested within verified scope | The entire system is guaranteed free of injection |

Perform **independent classification per event/path**. A single campaign may include multiple blocked attempts alongside one event that succeeded.

## 5. Structure of a responsible notification

A minimal message includes:

1. **Status:** investigating / confirmed / contained / recovering.
2. **Scope:** service, operation, environment, time window, and affected group according to information cleared for disclosure.
3. **What is known:** evidence with provenance.
4. **What is unknown:** logging limitations and sources currently being correlated.
5. **Impact:** whether confirmed or still under assessment.
6. **Protective actions:** what has been done and what comes next.
7. **Request to recipients:** decision needed, action required, preparation, or no action required.
8. **Contacts and updates:** owner, official channel, and next update milestone.

Not every message needs eight sections as eight long paragraphs; an urgent message can be three sentences, as long as it does not turn hypotheses into facts.

## 6. Recipient decision diagram

```mermaid
flowchart TD
  A[Injection alert received] --> B[Triaged confidence and potential impact]
  B --> C[Security and service on-call]
  C --> D{Active or high-risk incident?}
  D -- Yes --> E[Incident commander and responder leads]
  D -- No --> F[Document alert and engineering follow-up]
  E --> G{Sensitive data / contractual or legal concern?}
  G -- Yes --> H[Privacy, legal and compliance decision owners]
  G -- No --> I[Technical containment and stakeholder cadence]
  H --> J{External notice criteria met?}
  J -- Need assessment --> K[Assess jurisdiction, contract, recipients]
  J -- Yes per approved assessment --> L[Approved customer/partner/regulator notice]
  K --> M[Reassess on new evidence]
  I --> M
  F --> M
```

This diagram is a **coordination framework**, not an automated legal-obligation decision engine. Internal notification may be needed very early even before a data breach is confirmed.

## 7. Who are "stakeholders"?

Stakeholders may include:

- Security/SOC/incident response on-call personnel.
- Teams owning the API, frontend, worker, or tool executor.
- SRE/platform/cloud, database, IAM, and network teams.
- Incident commander.
- Product/operations leadership when business continuity decisions are needed.
- Support/customer success and enterprise account owners.
- Data protection/privacy, legal, and compliance.
- Communications/public relations.
- Data-processing partners, vendors, or operators of interconnected systems.
- Affected users/customers.
- Regulatory authorities or law enforcement **when required or appropriate under advised procedures**.

Do not trigger a reflexive "broadcast to everyone." The **need-to-know** principle reduces confusion and limits the spread of sensitive evidence.

## 8. RACI / decision rights in notification

| Activity | Responsible (executes) | Accountable (decides) | Consulted | Informed |
|---|---|---|---|---|
| Verify technical alert | Security + service owner | Incident commander or triage lead | DB/SRE | Relevant on-call |
| Estimate data impact | Data/security | Incident commander | Privacy, data owner | Appropriate leadership |
| Contain service | SRE/service owner | Incident commander | Security/business owner | Stakeholders with functional changes |
| Approve customer notice | Communication/customer owner | Authorized lead per process | Legal/privacy/security | Support and service owner |
| Assess reporting obligations | Legal/privacy | Authorized owner per policy | Security, data owner, contracts | Incident commander |
| Notify infrastructure partner | Vendor management/on-call | Incident commander or contract owner | Legal, engineering | Service team |
| Conclude and notify closure | Incident lead | Incident commander | Security/privacy/engineering | Previously updated parties |

This table is only an example and does not prescribe a specific org chart. Actual RACI must align with legal authority, internal processes, and the specific situation.

## 9. Who sends and who approves?

Distinguish the following roles:

- **Author:** drafts the content, possibly the incident scribe.
- **Fact owner:** verifies the technical statements.
- **Decision owner:** decides whether to notify based on impact level.
- **Approver:** approves the final message; for customers/regulators, legal/privacy approval may be required.
- **Sender:** official account/channel.
- **Recipient owner:** validates the canonical recipient list.
- **Recorder:** logs the published version, timestamp, approvals, and delivery evidence.

If one person wears multiple hats, responsibilities must still be recorded explicitly. Never send sensitive details externally just because an alert appeared in internal chat.

## 10. Escalation is not public disclosure

**Internal escalation:** raising an alert to decision-makers, often needed very early when risk is serious.

**External notification:** notifying customers/partners/regulators based on requirements, evidence, and proper approval.

Examples warranting immediate escalation:

- Credible potential cross-tenant data exposure.
- Unusual runtime processes alongside high-privilege credentials.
- Signs that an AI tool executed an unauthorized action.
- Database audit showing abnormal privileged operations.
- Injection causing severe outages.

However, **do not announce "data was stolen"** without proof. Messages to decision-makers may mention hypotheses to direct investigation; public communications must follow a separate verification process.

## 11. Recipient matrix by state

| State | Groups typically needing to know | Objective |
|---|---|---|
| Heuristic WAF blocked, no impact yet | SOC/on-call, rule owner if needed | Triage, tuning |
| SAST code path not deployed | Service owner/AppSec | Fix before release |
| Vulnerable path in production, exploit unclear | Incident lead, service owner, security, SRE | Contain, investigate |
| Confirmed wrong-tenant read | Incident commander, data/privacy/legal, affected product owners | Scope, protect, notification assessment |
| Confirmed RCE/process abuse | Security/SRE/IAM/cloud, IC | Isolate, preserve evidence, rotate if needed |
| Stored XSS in admin UI | Frontend/security, admin product owner, privacy based on impact | Remove active render, assess viewers/actions |
| Unauthorized tool executor action | AI/tool owner, security, IC, data owner | Revoke capability, review effects |
| Recovery verified | Previously notified parties, as needed | Update status and next steps |

Do not equate every `SAST WARNING` with an incident requiring an email to all customers.

## 12. Notification triggers must have verifiable conditions

Good triggers rely on **impact, privilege, and need for action**:

- Credible evidence of unauthorized access to sensitive data.
- Ongoing activity requiring containment decided by the IC.
- Users need to rotate credentials or take protective steps.
- A critical feature is temporarily suspended to stop exploitation.
- A partner system must coordinate to block an ingestion stream.
- A contractual/legal obligation may arise and requires immediate assessment.
- A change in risk/scope makes a prior notice inaccurate.

A poor trigger: "whenever a string contains `SELECT`, send a breach email to all users." Rule confidence and downstream evidence must be evaluated.

## 13. Assessing legal and contractual obligations

Incident notification requirements may vary by:

- Country/legal jurisdiction.
- Data type and data subjects.
- Controller/processor role or equivalent legal status.
- Organization/industry sector and affected systems.
- Contract/SLA/DPA structure.
- Risk/harm threshold under applicable law.
- When the organization is deemed to have become aware of the event under the applicable definition.
- Required content, delivery method, and notification deadline.

**Do not treat a single hour or day count as a universal rule for all incidents.** Legal/privacy must verify applicable laws and contracts at the time of the incident and determine triggers, deadline clocks, and approvers.

A technical alert that has not yet established a breach can still trigger **an assessment duty and internal escalation**. Do not delay informing legal/privacy simply because forensics are incomplete.

## 14. "Breach" cannot be inferred from an injection label

Separate the following terms:

- **Security incident:** an event that affects or threatens security.
- **Vulnerability:** an insecure code or configuration path.
- **Attempt:** an effort to use data to cross a trust boundary.
- **Successful exploit:** unintended behavior was actually executed.
- **Data exposure:** data was accessed or potentially accessed without authorization according to evidence.
- **Reportable breach:** classification under specific legal/contractual criteria.

An SQL injection vulnerability does not always result in a data breach; a BOLA flaw can expose data even when SQL is parameterized. Notifications must reflect the **verified event/impact**, not merely the "SQLi" label.

## 15. Build a single source of truth for notifications

An incident should have a controlled **incident record**:

```text
Incident ID
  ├── verified facts and supporting evidence pointers
  ├── hypotheses and unknowns
  ├── time window and affected systems
  ├── decisions and approvers
  ├── actions and outcomes
  ├── stakeholder notifications and versions
  ├── next updates, owners and deadlines
  └── post-incident follow-up
```

Do not generate conflicting bulletins across email, chat, and status pages without a source of truth. The central record needs access control: the **internal restricted fact ledger** is distinct from sanitized versions cleared for external sharing.

## 16. Fact ledger: knowns, hypotheses, and unknowns

A useful table:

| Statement | Status | Evidence | Owner |
|---|---|---|---|
| WAF blocked event `edge-123` | Verified | Edge log/action | SOC |
| Service uses raw SQL fragment | Verified in code | Commit/build path | App owner |
| Raw fragment reachable in production | Under investigation | Release/route trace | SRE/AppSec |
| Tenant B data was read | Unknown | DB audit incomplete | DB/security |
| Export job was created | Verified | Broker/outbox ID | Worker owner |
| Anyone downloaded the export | Unknown | Storage access audit pending | Data owner |

Do not change "unknown" to "no" merely because an event did not appear in one log source. When communicating, state the exact claim and the scope of evidence.

## 17. Timing: event, detection, and notification differ

Distinct milestones include:

- Event occurrence.
- First observed suspicious activity.
- Alert generated.
- Alert received by on-call.
- Triage started.
- Incident declared.
- Impact confirmed.
- Containment applied.
- Legal assessment started.
- First approved notice.
- Follow-up notices.
- Recovery verified.

Do not substitute detection timestamps for occurrence time without evidence. In asynchronous systems, a request may enqueue a job whose worker produces side effects much later.

Standardize on timezone/UTC in technical records and convert to recipient local time **with explicit timezone labels**.

## 18. Update cadence rules

Update cadence depends on severity, active impact, and process:

- Ongoing high-severity situation: internal updates on the cadence set by the IC.
- Contained incident under continued investigation: update on material changes and at scheduled milestones.
- External parties: follow expectations/SLAs/contracts/obligations verified by legal/privacy.
- If no new information is available at the scheduled time, **explicitly state there is no change** rather than going silent.
- When developments change abruptly, send an update ahead of schedule.

Specific intervals must be **set within the incident**, not guessed as a generic SLA from an example. Affected parties should know when to expect the next update.

## 19. Time desynchronization can break notifications

When writing "from 10:00 to 10:30," verify:

1. Are all timestamps normalized to UTC or explicit offsets?
2. Do logs record event time or ingestion time?
3. Do servers have clock drift?
4. Do queues introduce delay or redelivery?
5. Is client/browser time trustworthy?
6. Does the window cover cached or stored content?
7. Does data scope shift with batch/worker schedules?
8. Is the time window "verified" or "under investigation"?

A premature statement claiming "only 5 minutes were affected" can easily be wrong if stored XSS or second-order injection continues causing impact after ingress is blocked.

## 20. Short technical update structure

A useful internal update can be packaged as:

```text
Incident: INC-EXAMPLE / injection investigation
Status: investigating; impact not yet confirmed
Scope: reports-api, export endpoint, production
Verified: WAF signal + deployed raw-query code path
Unknown: actual DB rows/tenant exposure, worker jobs
Action: export route temporarily disabled with approval
Owners: app owner (fix), DB owner (audit), IC (decisions)
Need: verify query and object-storage events
Next update: timestamp set by IC, including timezone
Evidence: restricted incident record pointers
```

This is a **hypothetical template**, not a real incident. Do not paste raw SQL payloads or DB results into chat as illustrations.

## 21. Avoid jumping to conclusions from HTTP status codes

Incorrect inferences:

- HTTP 403 → "certainly no side effects occurred."
- HTTP 500 → "certainly SQL injection succeeded."
- WAF block → "all data is safe."
- HTTP 202 → "export completed."
- Tool timeout → "tool performed no action."

In reality, you must inspect queues/outboxes, DB transactions, object storage, remote provider acknowledgments, and worker retries. An update may state:

> "We are reconciling asynchronous processing outcomes; no out-of-scope action has been confirmed so far."

That statement is more accurate than an absolute denial when telemetry coverage is incomplete.

## 22. Phrases to avoid in initial notifications

Do not use without supporting evidence:

- "No data was affected."
- "All customer information was leaked."
- "The system was taken over by hackers."
- "We have completely resolved everything."
- "All tokens are safe."
- "No injection vulnerabilities remain."
- "Only one customer was impacted," before checking cross-tenant scope.
- "The WAF prevented all attack vectors."
- "The AI model actively exfiltrated data," when only a tool proposal occurred.

Use bounded phrasing instead:

- "Within the logs and time window reviewed so far, we have not observed..."
- "We have confirmed..."
- "We are investigating..."
- "A temporary mitigation is currently in effect on route..."
- "Scope may change as correlation completes..."

## 23. Quantifying impact: who, what, and how much?

To issue a specific notification, determine:

- Number of accounts/tenants potentially involved.
- Number of records/objects or data categories potentially accessed.
- User actions disrupted.
- Privileges the attacker may have leveraged.
- Exposure start/end times and duration.
- Data reads, writes, deletions, or email/tool/network side effects.
- Third-party data processors involved.
- Affected regions and product versions.
- Certainty level of each figure: exact, lower bound, upper bound, estimate, or unknown.

**Do not multiply suspicious request counts by records-per-query to announce the number of affected people.** Calculations must be anchored to evidence with stated assumptions.

## 24. Distinguish at-risk users from confirmed-affected users

Cohorts may be:

- **Potentially exposed:** within the vulnerable code path, but unknown which requests touched data.
- **Confirmed accessed:** evidence shows data access occurred.
- **Confirmed modified:** audit/reconciliation confirms modification.
- **Service-impacted only:** feature temporarily disabled, no evidence of data exposure.
- **Action-required:** must reset credentials or take protective steps based on assessment.

The notification list must reflect these cohorts. Do not conflate "all users of the service" with "users whose data is proven accessed"; however, notification obligations may still require notifying **at-risk** cohorts depending on law and assessment, even before every record is identified.

## 25. Content matrix by recipient group

| Recipient | Needs to know | Should not receive by default |
|---|---|---|
| SOC/Security on-call | Alert, route/sink, evidence pointers, checked IOCs | Unrelated personal data |
| Service owner/Engineering | Code path, affected release, action/mitigation | Customer identities outside handling scope |
| SRE/Platform | Runtime, deployment, network, rollback, SLO | Detailed user profile contents |
| DB/Data owner | DB role, query template, transactions, scope | Raw payloads containing secrets unless required |
| Incident commander | Risk, timeline, decisions, owners, deadlines | Noisy low-level technical minutiae |
| Legal/Privacy | Data category, actor, scope, legal triggers, uncertainty | Unrelated exploit reproduction details |
| Executive/Business owner | Customer/business impact, options, requested decision | Raw query text or forensic files |
| Customer support | Approved customer-facing statement, FAQ, escalation path | Unpublished internal attack hypotheses |
| Affected customers | Known impact, protective steps, contact point, updates | Internal topology, other users, raw payloads |
| Partners/vendors | Impacted interface/contract, coordination tasks | Unnecessary data of other tenants |
| Regulatory authorities | Content required by law and applicable scope | Data outside legal obligations or permitted scope |

**For the same incident, each group receives a tailored view**, while factual assertions must remain consistent across all views.

## 26. Notification channel matrix

Select channels based on urgency, sensitivity, and auditability:

- **Incident bridge/war room:** real-time coordination decisions; record key decisions.
- **Access-controlled internal chat:** concise technical updates; never drop secrets or raw payloads into threads.
- **Restricted incident tracker:** source of truth and evidence links.
- **Pager/on-call escalation:** activate responders when action is required.
- **Internal email:** approved notices requiring an audit trail.
- **Status page:** availability/feature status, not a substitute for breach notices.
- **Customer email/portal:** approved personalized messaging without exposing recipient lists.
- **Vendor incident portal:** infrastructure coordination requests and contractual evidence.
- **Regulatory channel:** channels and formats verified by legal/privacy.

A channel is not automatically secure simply because its name contains "private." Verify access permissions, guests, retention, forwarding, encryption, and revocation capability.

## 27. "One source of truth, multiple views"

Model:

```text
Restricted incident record
  ├── Technical evidence view -> Security / engineers
  ├── Decision & risk view    -> Incident commander / executives
  ├── Privacy & legal view    -> Authorized legal / privacy
  ├── Support brief           -> Customer-facing support
  └── Approved external note  -> Affected stakeholder
```

Distinguish:

- **Evidence:** original artifacts with provenance and integrity controls.
- **Facts:** verified claims linked to evidence IDs.
- **Assessments:** risk classifications approved by an owner.
- **Messages:** text tailored to each audience.
- **Delivery log:** which version was sent to whom and when.

Never put a direct link in a public note pointing to a technical dashboard containing multi-tenant information.

## 28. Selecting recipients by tenant and resource

In multi-tenant applications, sending to the wrong recipient can create a **separate information-disclosure incident**.

Verify:

1. The recipient list is built from **canonical customer/tenant IDs**, not raw client-supplied IDs.
2. Each notice describes only resources belonging to that recipient, unless explicitly authorized otherwise.
3. Cross-check account owners, contact roles, and contracts.
4. Deactivated or transferred accounts may require separate routing.
5. Aliases, billing contacts, and security contacts may differ.
6. Never place customer lists in public `To`/`Cc` fields.
7. Personalized templates must not embed another party's name or ID.
8. Check for staging/synthetic recipients before sending.
9. Record the recipient-list version mapping and inclusion/exclusion rationale.
10. Where scope remains uncertain, legal/privacy determines whether to send a precautionary notice.

**Recipient selection is also an authorization problem.**

## 29. Data classification in notifications

Data can be classified into tiers:

- Public: public feature information or general status.
- Internal: coordination details, on-call staff, versions, route IDs.
- Confidential: exploitation hypotheses, unpublished root-cause details.
- Restricted: raw forensic evidence, customer data, credentials, secret references.
- Legally sensitive/privileged: content governed by dedicated legal processes where applicable.

These tier names are examples; each organization has its own taxonomy. Before sending, verify:

- What classification tier do the content and attachments belong to?
- Do the channel and recipients have matching authorization?
- Should content be redacted or placed in a secure evidence portal?
- Could the content be forwarded or screenshotted?
- Are there retention or legal-hold requirements?

**Never place full DB results, access tokens, or raw exploit samples in broad updates.**

## 30. Risks of sharing raw injection payloads

A payload may contain:

- Log or terminal control characters.
- HTML/JavaScript snippets that might render inside a ticketing system.
- Shell/SQL code that readers could accidentally copy and execute.
- URLs containing signed tokens or external callback destinations.
- Exposed customer records or file contents.
- Prompt injection designed to manipulate an AI summarizer or tool.
- Invalid Unicode or binary sequences mishandled by display tools.

Notifications typically only need:

```text
Injection family: SQL query-source interpolation
Route ID: orders.search
Field path: query.sort
Control: server-owned sort mapping missing
Evidence: restricted finding SEC-FINDING-EXAMPLE
Status: under investigation
```

If forensic payloads are required, attach a pointer to a managed artifact with display escaping/neutralization and separate access control.

## 31. Messages must carry provenance and versioning

Each notification should include metadata such as:

```yaml
incident_id: INC-EXAMPLE
message_version: 2
message_type: internal_status_update
approved_by: incident-commander
verified_at_utc: "<timestamp>"
sent_at_utc: "<timestamp>"
fact_ledger_revision: 7
audience: affected-service-owners
channel: restricted-incident-chat
supersedes_version: 1
next_update: "<planned timestamp>"
```

This metadata is **illustrative**, not a mandatory standard schema. External notices may follow a different approval chain.

Benefit: when facts change, recipients know which version is latest. Do not silently edit a previously sent message, breaking history reconciliation.

## 32. "Unknowns" must have a verification owner

Example:

| Unknown | Missing evidence | Owner | Update condition |
|---|---|---|---|
| Were cross-tenant records accessed? | DB audit and query result IDs | DB owner | Correlation completed |
| Are delayed export jobs running? | Queue/outbox/job states | Worker owner | In-flight + retries checked |
| Did any customer download files? | Object access events | Storage owner | Review completed |
| Did scripts execute in browsers? | DOM/browser/endpoint evidence | Frontend/security | Client effects analyzed |
| Did LLM trigger tool actions? | Tool executor audit | Tool owner | Operation IDs reconciled |
| Were credentials exposed? | Secret access/egress logs | IAM/Security | Risk review/rotation |

In a notice, "we are verifying" is far more useful when paired with **the target question, owner, and investigation status**; individual employee names need not be disclosed externally where inappropriate.

## 33. Template: initial update for security on-call

> **INC-EXAMPLE – Injection signal under investigation.** `reports-api` recorded alerts on route `reports.export`. Verified that a WAF rule matched a set of requests; not yet confirmed whether backend queries or jobs performed unauthorized actions. Service owner is reviewing the query builder; SRE is correlating gateway traces, DB logs, and the outbox. Data impact is not yet confirmed. Requesting on-call to check effective mitigations and report back in the incident channel. Next update at the milestone set by the incident commander.

This is an **illustrative message**, not a real environment. Key points:

- Does not claim "confirmed breach" without impact evidence.
- Assigns clear action owners.
- Explicitly states missing verification paths.
- Uses an appropriate secure channel.

## 34. Template: technical verification request to service owner

> **Verify path in current release.** Alert `SEC-EXAMPLE` indicates `query.sort` may reach SQL source in `orders.list`. Please confirm: (1) whether this code runs in the current production release; (2) whether values are mapped to server-owned constants; (3) whether any raw-query fallback exists when validation fails; (4) whether all calls enforce tenant scope and bound scalar values. Do not run test payloads on production. Record commit/build references, test evidence, and findings in the restricted incident record.

This template does not ask developers to "prove whether hackers took over the DB"; it asks for **source–sink–guard facts** that developers can actually verify.

## 35. Template: containment notice to SRE/Platform

> **Controlled containment request – INC-EXAMPLE.** Proposing to temporarily disable `exports.create` via application feature flag to block new jobs during investigation. Record the change, approver, and time window, and verify no new jobs are enqueued; do not automatically purge the backlog or disable auditing. Check impact on legitimate exports and notify product/support prior to change if needed. Rollback is permitted only after an alternative guard is verified.

For ongoing threats, the incident commander may make emergency decisions per runbook. All cases require **evaluating evidence-destruction risk and side effects**.

## 36. Template: data-impact verification request to database owner

> **Data-impact verification – INC-EXAMPLE.** Please correlate the route/job IDs within the confirmed UTC window against DB transaction/query-template audits and runtime roles. Identify affected tables/views/query families, read/write effects, tenant/resource scope, and log source coverage. Do not post raw PII or bind values in chat. If record counts cannot be verified due to sampling or retention, mark Unknown with limitations and next verification steps.

Do not ask the DB owner to re-run dangerous SQL queries on production just to "see the output."

## 37. Template: brief executive report

> **Status:** Containing a potential injection path in the report export feature. **Confirmed:** a query-construction point requires remediation in the active release. **Impact:** unauthorized data access has not been confirmed; the data team is reconciling logs. **Actions:** temporarily restricted the affected feature and prepared a fix with regression tests. **Decision needed:** approve expected disruption scope and customer update plan if downtime extends. **Next update:** milestone agreed with the incident commander.

Executives need **status, options, and risk**; they do not need copied forensic stack traces or shell commands.

## 38. Template: customer notice for feature disruption

> We are temporarily limiting the report export feature while investigating a security issue related to how input data is processed. Other features are being evaluated individually based on actual status. We do not yet have a final conclusion on data impact; the responsible team continues verification and has applied appropriate protective measures. You do not need to take any action regarding your data at this time unless further official guidance is issued. We will post updates via our official support/status channels on the announced schedule.

**Condition of use:** send only when disruption is confirmed and approvers have verified that "no action needed" is accurate. Do not copy verbatim if customers actually need to rotate tokens or update configurations.

## 39. Template: customer notice for confirmed data impact

> We have identified a security incident affecting [feature/resource within recipient's scope] during [time window with timezone]. Based on investigation up to [verification milestone], we confirmed [specific data categories/actions], while [items still under investigation] remain under review. We have implemented [containment measures] and are completing [remediation/verification steps]. You should [specific approved protective actions] and contact [official support channel] if you need assistance. We will provide the next update by [milestone/channel].

Bracketed fields are **placeholders for facts approved by legal/privacy/security**; never leave placeholders in an actual notice. A data-impact notice may require mandatory fields under applicable law, contracts, and dedicated procedures.

## 40. Distinguish "potentially affected" from "confirmed"

Phrasing:

| Evidence | Appropriate wording |
|---|---|
| Route has vulnerability, usage unknown | "We are assessing potential impact..." |
| Confirmed unauthorized query proven | "We have confirmed out-of-scope access in..." |
| Suspected exfiltration, egress logs missing | "We have not been able to determine whether data was transmitted externally..." |
| Audit sufficient to prove operation did not occur in window | "Within audit scope [x], no event [y] occurred..." |
| Endpoint isolated, worker backlog unreviewed | "New requests have been blocked; queued tasks remain under review..." |
| Tool call rejected | "The tool rejected the request; no action was recorded from this call..." |

Do not automatically upgrade "potentially affected" to "confirmed affected" just to sound decisive. Conversely, when clear evidence exists, do not use vague wording to downplay severity.

## 41. Customer actions must match the threat model

Relevant actions may include:

- Reset passwords **when credential/session risk has been assessed**.
- Revoke/rotate potentially exposed API keys.
- Review account audit activity as instructed.
- Review altered reports or business operations.
- Avoid downloading specified export files until verified.
- Contact support through official channels.
- Enable additional safeguards (if available) per account policy.

Do not force all customers to reset passwords simply because a WAF blocked an SQLi probe without cause. Unnecessary actions can create **new customer impact**, increase phishing susceptibility, and disrupt operations.

## 42. Notifying partners or vendors

Partners may operate:

- Webhook senders/receivers.
- Managed databases.
- Queues/messaging.
- CDN/WAF.
- Object storage.
- Email delivery.
- Authentication providers.
- RAG/document ingestion.
- Tool execution gateways.

Messages should specify the **interface, incident ID, time window, shareable request IDs, required coordination actions, and contractual response deadline**.

Example:

> Regarding investigation `INC-EXAMPLE`, we need to correlate events on `webhook.import` within UTC [window] for event IDs [opaque list]. Please confirm request delivery/retry status, signature validation outcomes, and related configuration changes. Transfer logs only via the agreed secure channel; do not send payloads containing customer data over regular email.

**Partner escalation does not grant access to all internal data**; verify DPA/NDA, scope, and evidence protection.

## 43. Legal notifications: content must be reviewed separately

A notice to regulatory authorities may include requirements covering:

- Organization identity and point of contact.
- Incident/data category.
- Time of discovery/awareness.
- Affected individuals and scale.
- Impact and risks.
- Measures taken and underway.
- Investigation gaps.
- Plan for supplemental updates.

These are simply **categories commonly reviewed by legal/privacy**, not a complete legal template or statutory deadline specification. Specific obligations must be verified by jurisdiction and effective laws/contracts; an internal "INC declared" notice does not satisfy external obligations.

## 44. Delivery channels must authenticate and avoid phishing

After an incident, customers are vulnerable to fake "reset immediately" emails. Therefore:

1. Use controlled official sender domains/identities.
2. Avoid unfamiliar login links, shortened URLs, or executable attachments.
3. Prefer directing customers to open the official app/portal directly to check notices.
4. Provide a mechanism to verify notice authenticity via support.
5. Never ask customers to email passwords or API tokens.
6. Never send reset tokens in bulk messages.
7. Minimize unnecessary internal details.
8. Verify proper DKIM/SPF/DMARC or equivalent email infrastructure controls.
9. Prepare a plan against phishing campaigns exploiting incident news.
10. Equip support with an approved FAQ for consistent answers.

**An accurate notice that trains customers to click unsafe links can increase overall harm.**

## 45. Customer support FAQ: separate questions from conclusions

An internal FAQ should answer:

- What has been confirmed?
- Which features are affected?
- Which data may be or was affected?
- Do I need to take any action?
- Should I change my password/API key?
- Is the service still available?
- When is the next update?
- How can I verify this is an official notice?
- Who handles data-related inquiries?
- If my account is not on the list, what does that mean?

Where evidence does not yet exist, **the answer is "under investigation" plus the escalation path**, never fabricated numbers or absolute assurances. Support should not access raw forensic payloads to answer routine inquiries.

## 46. Responding to specific inquiries from enterprise customers

A customer may ask:

> "Was our tenant data accessed? What evidence do you have and what should we do?"

Procedure:

1. Verify the requester's identity and authority.
2. Map account → canonical tenant/resource IDs.
3. Check the impacted-resource ledger; do not look up by raw self-reported IDs.
4. Use the approved scope-appropriate message.
5. Distinguish confirmed / no evidence / unknown alongside telemetry coverage.
6. Never disclose IDs of other tenants.
7. Never send logs containing PII via email outside policy.
8. If the customer requires deeper evidence, use a secure portal with approval.
9. Record the response in the incident communication log.
10. If new evidence emerges, update the customer per process.

**Consulting customer success does not replace data-access authorization or legal/privacy review.**

## 47. Broad disclosures and status pages

Status pages are useful for **service usability**:

- Temporarily disabled features.
- Error rates/availability.
- Approved workarounds.
- Recovery ETA or "under assessment" when uncertain.
- Update cadence.
- Affected regions/features.

However, a status page does not automatically replace **customer-specific data-impact notices** or legally mandated notifications. A public status page must not disclose exploit endpoint paths, tokens, customer details, or raw forensic payloads.

Do not declare "fully recovered" simply because HTTP 200 returns if queued jobs, data integrity checks, or credential remediation remain incomplete.

## 48. Issuing corrections after inaccurate information was sent

Example:

- Version 1: "Only tenant A exports were affected."
- Version 2: DB audit discovers tenant B in the same query path.

Procedure:

1. Halt further distribution of the outdated message in pending channels.
2. Assess the impact of the inaccurate information.
3. Verify the updated fact ledger.
4. Obtain approval matching the affected audience.
5. Send a correction explicitly stating **what changed** rather than silently editing the old message.
6. Update the affected-recipients list.
7. Re-check notification obligations/deadlines given the expanded scope.
8. Record version, recipients, send time, and delivery status.
9. Synchronize Support FAQ, public status, and leadership brief.
10. Postmortem why the initial estimate was wrong and improve data scoping.

**Promptly acknowledging and correcting an error is better than letting a misleading message stand.**

## 49. Notifications at three stages: suspicion, confirmation, recovery

Three communication points serve distinct purposes:

**T0 – Initial internal notice:**

- Incident/service ID and signal source.
- What is known and confidence level.
- Risks requiring immediate decisions.
- Actions underway and owners.
- Unknowns and sources requiring verification.

**T1 – Material update:**

- New evidence changing scope or severity.
- Containment applied and whether it is effective.
- Entities added to or removed from scope.
- Legal/privacy notification assessment and required actions.
- Next update milestone.

**T2 – Recovery/closure update:**

- Fixes deployed, tested, and observed results.
- Remaining residual risks/monitoring.
- Extent of service restoration.
- Follow-up commitments, contact point, and support path.

**Do not collapse all three stages into a single "resolved" message** if data-impact investigation continues after functionality is restored.

## 50. Notifying when a feature must be temporarily disabled

Containment such as disabling report exports has two impact dimensions:

1. **Security:** eliminates a path capable of causing unauthorized effects.
2. **Availability/business:** disrupts legitimate workflows.

Document and communicate:

- Which feature is suspended.
- Whether pending or previously triggered jobs remain.
- Which user cohorts are affected.
- Whether an approved safe workaround exists.
- Who may approve exceptions and what guards exceptions require.
- Do not publish an exact recovery deadline without a verified plan.
- Whether a fix/rollback has been verified safe.
- Whether previously generated data changed before containment.

Across multiple channels, keep the status page, support FAQ, and account-manager notes consistent.

## 51. Notifying when remediation is deployed

"Patched" must distinguish:

- Code merged.
- Artifact built.
- Single canary replica deployed.
- All relevant replicas/regions deployed.
- Regression tests passed.
- Runtime behavior verified.
- Old jobs/queues/stored DB content addressed.
- At-risk tokens/credentials revoked/rotated.
- Data-impact investigation completed.

A good update states clearly:

> "A fix preventing input from entering SQL query source has been deployed to [verified scope], and regression suite [test ID] passed. We continue reviewing export jobs created prior to deployment."

Do not write "no risk remains" if old workers are still processing queued items with the previous code path.

## 52. Second-order injection shifts notification timing

A dataflow:

```text
Partner document / user text
   → stored in database
   → async worker / report
   → email/HTML/CSV/tool output
   → user sees or action executes later
```

Initial ingestion checks may finish while **downstream impact occurs later**. Notify:

- Worker/job owners: job types, queue scope, and pause instructions.
- Data owners: stored items and consumer paths requiring inspection.
- Product/support: reports/downloads that may need revocation or regeneration.
- Affected recipients: files to avoid or actions required once approved.

Do not declare "now safe" simply because the API ingress parser was patched; inspect stored content, backlogs, retries, and caches.

## 53. Unknown outcome: client timeout is not a rollback

A client receives 504 while the backend may still:

- Commit a DB transaction.
- Enqueue an export.
- Send an email.
- Write an object.
- Invoke a tool.
- Retry via circuit-breaker/queue.

For decision-makers, an update should state:

> "The outcome of [operation IDs] is undetermined due to a response-path timeout. Operations are reconciling transaction, job, and provider acknowledgments; customers have not yet been asked to retry in order to avoid duplicate side effects."

**Do not instruct users to retry side-effecting operations** until idempotency/reconciliation is clear.

## 54. Credential and access-privilege impact

An injection enabling reads of environment variables/secrets or tool credentials requires different notifications than a report-read flaw.

Distinguish:

- Credentials **present** in the process.
- Credentials **accessible** along the exploited path.
- Credentials **proven accessed**.
- Credentials **used** without authorization.
- Credentials **revoked/rotated**.
- Downstream actions **reconciled / under reconciliation**.

Internal notices may instruct the IAM owner to revoke secrets; customer notices should request key rotation only if that scope and action have been assessed. Never include the secret/token itself in a message "to confirm the token existed."

## 55. Coordinating with legal/privacy without spreading raw evidence

Assessing notification obligations may require sensitive details. Procedure:

1. Provide **evidence pointers** with proper access control.
2. Provide a summary of data categories and impact estimates with stated assumptions.
3. Record discovery timestamps and when the organization became aware per the record.
4. Identify where data/customers/partners fall under relevant laws or contracts.
5. Clearly state unknown scope and the next evaluation plan.
6. Restrict access to privileged advisory records per applicable policy.
7. Do not dismiss obligations simply because exploitation is "only suspected"; decisions require proper assessment.
8. Do not unilaterally declare whether notification is or is not required without consultation.

**Legal thresholds require dedicated assessment** and cannot be inferred automatically from a SIEM severity score.

## 56. Automating notifications: dos and don'ts

Automation is useful for:

- Paging the right on-call per alert policy.
- Creating an incident record from non-sensitive fields.
- Reminding owners to update the fact ledger.
- Tracking next update deadlines.
- Checking the approver list.
- Recording delivery status and message versions.
- Syncing an approved support brief.

Do not automate:

- Sending "confirmed data breach" to all customers from a WAF match.
- Attaching raw payloads, query logs, or tokens.
- Changing scope and recipients based on an unverified LLM summary.
- Posting public status updates or regulator notices without a decision owner.
- Rotating production credentials or modifying access solely from an unverified external email without an authorization workflow.

If AI assists with drafting, **the published version must be verified by fact owners and appropriate approvers**.

## 57. Pre-send approval workflow

An internal workflow may look like:

```text
Draft writer
  → fact verification with service/security/data owners
  → scope and classification check
  → privacy/legal review (if relevant)
  → communication/incident owner approval
  → authorized sender
  → delivery audit + recipient verification
  → schedule follow-up / monitor responses
```

Emergency workflows can be streamlined via **pre-approved templates, roles, and escalation policies**, but that never means any employee may send external disclosures from a personal account.

An urgent internal containment alert requires fewer approvals than a regulatory filing.

## 58. Verify accuracy of every statement

Before sending, pair each claim with a source:

| Claim | Required source |
|---|---|
| WAF blocked requests | Edge action log, enforcement state |
| Code path fixed | Commit/build/release, source review |
| Deployed across full scope | Deployment inventory/canary rollout |
| No new jobs created | Outbox/queue producer evidence |
| Cross-tenant data read occurred | DB audit/result/resource correlation |
| No data downloads observed | Storage access logs + coverage limits |
| Token revoked | IAM/provider audit |
| Feature restored | Synthetic checks + business workflow tests |
| X customers affected | Impacted-resource ledger + mapping |
| Next update at T | IC-approved cadence/timezone |

**Any claim without a source is a hypothesis or unknown** and must be labeled accordingly rather than stated as fact.

## 59. Language and localization of notifications

When recipients span multiple languages or timezones:

- Maintain a single approved **factual master**.
- Translate "confirmed," "potential," "investigating," and "no evidence observed" consistently.
- Never drop qualifiers indicating uncertainty in translations.
- Preserve UTC timestamps or display explicit timezones.
- Do not mistranslate action names, product features, or contact channels.
- Check tone to avoid blaming users or partners without evidence.
- Have language/terminology reviewed for high-stakes notices.
- Keep versions and corrections synchronized across languages.
- Respect regional differences in legal terminology.

A translation error turning "no evidence observed" into "did not occur" can alter legal meaning and customer decisions.

## 60. Accessibility and readability

A technically accurate notice is still useless if recipients cannot understand it.

Principles:

- Lead with impact to the recipient and required actions.
- Explain "injection" in plain language when addressing customers.
- Put technical root cause in details or FAQs.
- Avoid unexplained acronyms.
- Use headings, short paragraphs, and clear links/channels.
- Support accessible HTML/text formats where the delivery system permits.
- Never convey critical instructions solely inside images.
- Provide clear assistance channels for accessibility or language needs.
- Never rely on color alone to indicate urgency.

Users do not need to understand an SQL parser to follow "you need to revoke this token before time X" once that action is verified necessary.

## 61. Delivery receipts do not prove recipient understanding

Track:

- Message approved.
- Sender identity.
- Delivery attempt.
- Accepted by email/portal provider.
- Bounce/rejection.
- Recipient acknowledgement if policy requires.
- Follow-up contact.
- Updated/corrected message sent.
- Outcome of required customer action where measurable and permitted.

Do not assume "read" from an email provider's accepted status. If confirmation of receipt is required for sensitive tasks, define an **acknowledgement workflow** and escalation path for non-responders.

## 62. Avoid requesting actions that create new risks

A notice saying "change your password immediately" can trigger:

- Reset-system overload.
- Copycat phishing.
- Lockouts for active responders.
- Broken service integrations.
- Duplicate transactions if told to "retry."
- New export files generated while the worker bug still exists.

Therefore, before requesting user action:

1. Verify the risk and necessity.
2. Ensure relevant remediation/controls are active.
3. Check action ordering so evidence and business continuity are preserved.
4. Provide instructions via official portals.
5. Prepare support/on-call capacity.
6. Plan for users unable to act immediately.
7. Instrument completion telemetry without violating privacy.

**Do not use customer actions as a substitute for backend remediation.**

## 63. Two-way feedback from stakeholders

Notifications are not strictly one-way. You may receive:

- A customer reporting an unexpected export.
- A partner confirming webhook retries.
- SRE discovering an old replica missed the fix.
- A DB owner finding another tenant in audits.
- Support reporting customers misunderstood instructions.
- Legal/privacy identifying an additional trigger.
- Security discovering log tampering.

Workflow:

- Receive feedback through official channels.
- Separate verified facts from new claims.
- Verify sender identity when sensitive data is involved.
- Link feedback into the incident record.
- Update the fact ledger and confidence levels.
- Assess whether a correction/update is needed.
- Never let unverified chat rumors spread externally as verified fact.

## 64. Incident closure notice and follow-up commitments

A closing update is appropriate when:

- Containment no longer requires emergency operations.
- Code/config fixes are deployed across relevant scope.
- Positive/negative security tests pass.
- Pending jobs and legacy data have been handled/bounded.
- Impact ledger is approved at a sufficient conclusion or remaining uncertainties are stated.
- Legal/privacy/customer obligations have been handled per workflow.
- Support has approved answers and ongoing contact channels.
- Postmortem/follow-up tasks have owners and due dates.

**Closing the incident response phase does not mean all follow-ups are finished.** If additional findings arise post-closure, reopen or link a follow-up incident with communication continuity.

## 65. Notification process metrics

An operational program may track:

| Metric | Purpose | Do not misinterpret |
|---|---|---|
| Time to on-call acknowledgement | Intake speed | Not impact-verification time |
| Time to IC escalation | Timely risk escalation | Not an incentive to over-escalate indiscriminately |
| Time to first fact-based update | Transparent communication capability | Fast but wrong is not good |
| % messages with fact source | Traceability | Sources may still have coverage gaps |
| % recipients correctly scoped | Privacy/relevance | Must not omit at-risk groups |
| Delivery success/bounce rate | Whether notices reached channels | Does not prove comprehension |
| Correction turnaround | Fixing inaccurate statements | Do not suppress corrections to game metrics |
| Overdue update commitments | Cadence discipline | Do not force noisy empty updates |
| Unknowns resolved by owner | Impact assessment progress | Unknown can remain valid where telemetry lacks |
| Postmortem action completion | Durable improvement | Does not replace regression tests |

The goal is not "zero corrections" achieved by **never sending updates**, but fewer inaccurate, delayed, or misdirected notifications.

## 66. Case study 1: WAF blocks SQL-like search, no impact

### Hypothetical context

A technical documentation service has a search box allowing SQL examples. The WAF repeatedly flags `SQLi` and blocks several requests. The API query builder uses bound values across inspected paths.

### Evidence

```text
Alert: waf.sqli.heuristic
Route: docs.search
Edge action: block
Backend traces matched for blocked request IDs: none in covered logs
Verified DB query construction: constant template + bound values
Residual question: alternate ingress and uninstrumented paths
```

### Who needs notification?

- Security/WAF rule owner: reduce false positives and check routing.
- Service owner/support: legitimate search functionality is disrupted.
- Incident commander: if false blocks significantly impair availability.
- Do not reflexively send "data breach" notices to all customers.

### Appropriate message

> "We have identified legitimate search requests being erroneously blocked by a security filter. Engineering is tuning rules for the search field and verifying related query paths. Within reviewed scope, we have no evidence of unauthorized data access. We will update once the rule change is deployed and verified."

Condition: use only after validating legitimate traffic and query bindings; if serious risk remains, do not claim it is purely a false positive.

**Lesson:** notifications may be **service-impact notices**, not exploitation claims.

## 67. Case study 2: confirmed cross-tenant access via SQL path

### Hypothetical context

A repository uses parameterized SQL for IDs but lacks a tenant predicate in one export branch. Audits show a principal from tenant A read a record belonging to tenant B. Security is determining row counts and whether exports left the system.

### Notification decisions

1. **Escalate immediately:** incident commander, service/DB/data owners, privacy/legal.
2. **Contain:** pause the export action or apply an equivalent guard with approval.
3. **Fact ledger:** store exact record/tenant IDs in restricted evidence, not broad updates.
4. **Notification assessment:** verify laws/contracts, data categories, impacted cohorts, and deadlines.
5. **Customer-specific view:** each tenant receives only its own scope.
6. **Security phrasing:** "confirmed cross-tenant read" differs from "confirmed exfiltration."
7. **Correction path:** update if row counts or affected tenants change.

### Language template

> "We have confirmed that a reporting feature could return a subset of data outside permitted scope, and we identified out-of-scope access involving [verified resource/time window]. The affected feature has been [containment action]. Detailed scope and whether data was further downloaded or disclosed are currently under reconciliation. We will contact confirmed affected parties directly with appropriate guidance."

Do not send this template unless the "confirmed" portion is backed by valid audits. Whether to notify potentially at-risk but unconfirmed parties must be assessed by decision owners.

**Lesson:** notifications must **protect tenant boundaries** and separate read exposure from downstream exfiltration.

## 68. Case study 3: NoSQL worker keeps processing after API error

### Hypothetical context

An API creates an export job before validation and returns 400. A worker turns raw JSON objects into NoSQL filters. When responders disable the endpoint, queued backlog jobs remain pending.

### Communication risk

A status page stating "all export jobs blocked" is false if the queue has not been drained or quarantined.

### Required notifications

- **Worker owner:** pause the specific queue/job type, preserve evidence, do not purge the backlog blindly.
- **DB/data owner:** review actually selected resources and tenant scope.
- **SRE:** monitor in-flight jobs, retries, and idempotency.
- **IC/legal/privacy:** assess exposure and impacted cohorts.
- **Support/customers:** if exports are disrupted, clearly state affected functionality and next update.

### Updates as facts evolve

T0:

> "New export creation requests are blocked under a temporary mitigation. We continue reviewing jobs created prior to enforcement."

T1 after verification:

> "Identified [count/scope] jobs remaining in queue; these jobs have been [quarantined/denied/processed under safe worker] per test verification. Data/object access reconciliation continues at [milestone]."

Do not equate job counts with affected customer counts. **Job accepted**, **job executed**, **object created**, and **file downloaded** are four distinct states.

## 69. Case study 4: unexpected process after OS command injection

### Hypothetical context

A document-conversion worker spawned a child process outside the allowlist. It had access to a temporary directory and one credential. File reads or outbound network sends remain unconfirmed.

### Groups needing notification

- Security incident commander, SRE/runtime owner.
- Worker/parser/tool maintainer.
- IAM/secret owner (assess credential scope and rotation).
- Network/egress owner.
- Privacy/legal if sensitive documents might have been accessed.
- Customers if obligations or protective guidance apply based on conclusions.

### Technical message

> "A runtime execution anomaly occurred involving `document-converter`. We have isolated the affected workload, preserved process/egress evidence, and are verifying potential file/token access. Current evidence is insufficient to conclude external data transmission. IAM owner to confirm token scope and revocation plan per runbook."

Never ask teams to "re-run the suspicious command" on production. Never share raw command lines if they contain secrets.

**Lesson:** notifications about **possible compromise and process privileges** must be concrete without exaggerating outcomes.

## 70. Case study 5: stored XSS in admin dashboard

### Hypothetical context

A user-editable field is rendered via `innerHTML` in the admin UI. The team confirmed unsafe DOM construction; it is unknown whether any admin session was actually impacted.

### Who needs notification?

- Frontend/security: block the sink, deploy safe DOM/text rendering.
- Product/admin owner: prevent displaying affected records if necessary.
- SRE/cache owner: stored data and cache/invalidation.
- Privacy/legal: assess user/admin data and downstream actions.
- Affected admin users: based on risk assessment/confirmed exposure.
- Support: guidance on accessing the admin portal while features are suspended.

### What not to say

"Admin tokens were stolen" — when only an XSS-capable sink and CSP reports have been seen. Nor do HttpOnly cookies alone prevent all unwanted actions within a browser session.

### Evidence-based phrasing

> "We identified a rendering point capable of interpreting user-supplied content as HTML rather than plain text. We have temporarily disabled the affected view and deployed a safe rendering change. Investigation into which admin sessions may have viewed this content and any resulting actions is underway."

An end-user notice may omit the term `innerHTML`, while still providing **required actions** if any exist.

## 71. Case study 6: prompt injection rejected by tool policy

### Hypothetical context

An AI assistant was asked to summarize an external document. The document contained instructions attempting to make the model invoke an export tool. The model proposed the tool call; the executor rejected it via a verified authorization guard. No executed tool event matched that operation ID in audited sources.

### Classification and recipients

- Tool/AI security owner: review policies/tests and input handling.
- Incident/SOC: monitor attempt patterns.
- Product owner: impact on response quality or user trust.
- Do not automatically send "data exported" notices to customers because this was a **blocked tool attempt**.
- If another tool bypass or secret leakage path exists, assess as a separate incident.

### Update template

> "An attempt to inject instructions from external content into the AI assistant workflow was recorded. Tool authorization controls rejected the proposed action across inspected events. We are reviewing similar tool flows and adding regression tests. No unauthorized actions from these tool calls have been confirmed."

**Lesson:** prompt injection notifications must be grounded in **tool authorization and side-effect evidence**, not inferred solely from text generated by the model.

## 72. Case study 7: SSRF involving cloud credential scope

### Hypothetical context

A URL importer could follow redirects to non-allowlisted destinations. Egress logs show a connection attempt; the runtime has a workload identity with certain cloud permissions.

### Investigation and notification

1. Security/network owner determines the actual destination and whether a connection succeeded.
2. IAM owner inspects effective role grants and credential usage.
3. Service owner blocks unvalidated redirects and isolates fetcher identity.
4. SRE reviews egress policy, not merely raw URL allowlists.
5. Privacy/legal evaluates whether data/secret access evidence exists.
6. IC classifies attempt, reachable vulnerability, and actual credential exposure separately.
7. Customer notices are issued only on valid triggers, not from a private-IP string in logs.
8. Do not disclose metadata endpoints or detailed internal topology in public notes.

Short internal template:

> "Verified an un-revalidated redirect path in URL import; runtime egress logs show [blocked/connected] to an off-policy destination. Investigating credential access and response handling. URL imports have been [disabled/restricted] per recorded decision. Secret exposure not yet concluded."

**Lesson:** network connection status and data exposure status must be communicated separately.

## 73. Case study 8: partner sends XML, worker uses different parser

### Hypothetical context

A vendor integrates via XML webhooks; the API parser rejects external entities, while an async worker re-parses raw XML using a different library and attempts an outbound request.

### Stakeholders

- Vendor integration owner.
- XML/parser worker owner and security.
- Egress/SRE.
- Data/Privacy if sensitive resources could be accessed.
- Vendor per contract, to check traces and pause retries if needed.
- Incident commander for pipeline-pause decisions.

### Partner request template

> "We are investigating an XML processing discrepancy in an asynchronous step of our integration. Please confirm event IDs [opaque references] and retry schedules within [UTC window]; please temporarily pause retries for flagged jobs per our coordination agreement. Do not resend raw documents over email. We will confirm once parser controls across all consumers and import flows are verified."

Avoid accusing the vendor of "attacking" when the XML might conform to contract or the originating payload remains unverified.

**Lesson:** vendor communication requires **shared responsibility**, scoped evidence, and concrete action requests rather than accusations.

## 74. Tabletop exercise: practicing three information shifts

An exercise with three scenario injects:

**Phase A – Initial signal**

- WAF reports multiple SQLi-like requests on `orders.search`.
- No backend evidence yet.
- Who should security on-call notify?
- Draft an internal update without overclaiming data impact.

**Phase B – Expanding scope**

- Service owner confirms raw dynamic sort source in production release.
- DB audit shows at least one query returned cross-tenant records.
- What escalations, privacy/legal reviews, and notification tiers are required?
- Why must customer notices never include records belonging to another tenant?

**Phase C – Recovery and correction**

- Fix deployed to some replicas while old workers remain running.
- An earlier update saying "fully fixed" is no longer accurate.
- Who drafts the correction, who approves it, and who receives it?
- What criteria allow declaring "recovery verified"?

Exercise deliverables: stakeholder matrix, fact ledger, three versioned messages, approvers, delivery log, and next-update plan. No real exploit payloads or real customer data required.

## 75. Message grading rubric

Use a rubric:

| Criterion | Question |
|---|---|
| **Right audience** | Do recipients hold relevant responsibility or interests? |
| **Clear purpose** | Is it clear what recipients must know or do? |
| **Evidence-backed** | Does each fact cite a source and time window? |
| **Accurate certainty** | Are potential, confirmed, and unknown clearly separated? |
| **Accurate scope** | Are affected data, tenants, and actions verified? |
| **No extra exposure** | Free of unnecessary payloads, secrets, or PII? |
| **Timely** | Aligned with incident cadence and obligations? |
| **Clear/readable** | Do recipients understand the next step? |
| **Authorized** | Correct author, approver, and sender roles? |
| **Auditable** | Includes version, send time, recipient list, and evidence? |
| **Follow-up defined** | Next update milestone and owner clearly stated? |
| **Correction-ready** | Correction workflow exists if facts change? |

Never pass a message merely for a "reassuring tone" if it stripped away uncertainty or prescribed wrong actions.

## 76. "Notify stakeholder" runbook for incident response

An on-call workflow:

1. **Receive alert:** verify ID, source, timestamp, service, and on-call owner.
2. **Basic verification:** guard status, parser/sink, suspected affected asset.
3. **Open incident record:** verified facts, unknowns, evidence pointers.
4. **Escalate internally:** by risk and required action, without waiting for a full POC.
5. **Appoint incident commander:** if severity/urgency meets criteria.
6. **Identify recipients:** service, SRE, DB, IAM, legal/privacy, product/support.
7. **Select channels:** restricted for technical work; official channels for external notices.
8. **Draft T0 message:** knowns, unknowns, containment, owners, next update.
9. **Fact-check:** sources, versions, timestamps, data/tenant scopes.
10. **Assess obligations:** engage legal/privacy when data/regulatory/contract triggers exist.
11. **Approve and send:** verify recipient permissions, delivery, and audit logging.
12. **Monitor responses:** bounces, acknowledgements, incoming evidence.
13. **Update fact ledger:** DB/queue/tool/egress outcomes and revised scope.
14. **Send material updates:** whenever scope/impact/actions change, ahead of schedule if needed.
15. **Issue corrections:** explicit versions and changes, never silent edits.
16. **Coordinate recovery:** fix rollout, canary, regression tests, queue/old replica verification.
17. **Notify recovery:** only after verification; do not substitute for impact assessment.
18. **Close and archive:** approvers, evidence/recipient records, legal/privacy actions, postmortem.
19. **Improve:** tabletop exercises, templates, delivery channels, and monitoring.

Integrate this runbook with existing incident processes; never let a single lesson replace official organizational policy.

## 77. Pre-notification checklist

- [ ] Incident ID, service, environment, and time window verified.
- [ ] Incident and communication owners assigned.
- [ ] Recipients selected by role/tenant/impact, avoiding unjustified broadcasts.
- [ ] Injection risk described accurately by sink/authority boundary.
- [ ] Suspicious input, blocked attempt, unsafe construction, and confirmed effect distinguished.
- [ ] Every "confirmed" statement backed by an evidence source.
- [ ] WAF/SAST severity not treated as proof of a data breach.
- [ ] Confidence and severity separated.
- [ ] Record/tenant/action scope cites calculation sources and uncertainty.
- [ ] DB/queue/object/network/tool side effects evaluated where relevant.
- [ ] Stored/second-order effects and worker backlog accounted for.
- [ ] Timestamps include timezone and clock/ingestion caveats.
- [ ] "No impact" never claimed when telemetry is incomplete.
- [ ] Containment measures accurately describe scope and enforcement status.
- [ ] "Fully remediated" never claimed after only merging code or deploying one canary.
- [ ] Requested recipient actions are purposeful and feasible.
- [ ] Credential resets not mandated without assessed necessity.
- [ ] Customers not directed to suspicious links or token attachments.
- [ ] No raw payloads, secrets, PII, or exploit details in unauthorized channels.
- [ ] Privacy/legal assessment performed for data/contract/regulatory triggers.
- [ ] Language, readability, and accessibility checked for audience.
- [ ] Channel, sender, and reply/escalation paths are official.
- [ ] Recipient mapping scoped per tenant without exposing other recipients.
- [ ] Author, fact owner, approver, and sender recorded.
- [ ] Version, approval time, send time, and delivery record logged.
- [ ] New versions consistent with prior notices, or explicit correction issued.
- [ ] Support FAQ, status page, and account-manager briefs aligned.
- [ ] Next update milestone or update channel defined.
- [ ] Unknowns assigned owners, needed evidence, and milestones.
- [ ] Legal obligations never inferred blindly from generic templates.
- [ ] Recipients given a way to verify notice authenticity.
- [ ] Incoming feedback and findings linked back into the incident record.
- [ ] Close-out notice issued only after verification and residual-risk handling.
- [ ] Postmortem captures improvements to the notification workflow.

## 78. Common communication mistakes

### "Wait for complete forensics before telling on-call"

No. Under urgent risk, internal escalation is essential to protect systems. Label unknowns rather than staying silent.

### "WAF blocked the alert = definitely no incident"

No. Alternate ingress paths or earlier worker ingestion may exist. Communicate within actual evidence scope.

### "Use the word breach so leadership pays attention"

No. State risk and urgency accurately; breach is a classification with specific criteria.

### "Send the raw payload so everyone understands"

Unnecessary, risks further exposure, or can be interpreted by downstream tools.

### "One bulk email to all tenants is fastest"

May expose customer identities or out-of-scope details. Use tenant-scoped recipients and approved notices.

### "One initial notice is enough"

Not if scope, impact, mitigations, recovery, or obligations change. Material updates and closing notes are required.

### "If inconclusive, say there was no impact"

Wrong. Say "investigating" or "none observed within reviewed sources" along with coverage limits.

### "Sending email means the customer received and understood it"

No. Delivery, bounce, and acknowledgement are separate states.

### "Customer notices look like debug reports"

No. Customers need impact and actions; internal topology and exploit details belong in controlled technical channels.

### "Let AI summarize the incident and auto-send externally"

No. Output may reflect untrusted prompt text, secrets, or speculation. Human fact-checking and approval are mandatory.

### "Fix a wrong update by deleting the old message"

No. Issue an explicit correction and preserve the audit trail.

### "API returning HTTP 200 means the whole incident is over"

No. Queues, stored XSS, data impact, and credential scope may remain unresolved.

## 79. Practical exercise: drafting a notification package

Given a **hypothetical** scenario:

```text
WAF detects SQL-like request on report export route.
Code review identifies raw dynamic sort in deployed repository.
DB audit shows one unexpected report query, tenant impact unknown.
Incident commander disables dynamic sorting.
Export worker continues processing jobs created earlier.
No verified exfiltration evidence yet.
```

### Tasks

1. Identify 5 recipient groups and the notification objective for each.
2. Draft a concise internal update separating confirmed construction from unknown impact.
3. Draft a request to the DB owner / worker owner to gather evidence without raw PII.
4. Draft an approved customer disruption notice for the disabled feature.
5. Identify statements requiring legal/privacy review before external notice.
6. Build a fact ledger with at least three facts and three unknowns.
7. Design recipient selection to prevent disclosing out-of-scope tenant IDs.
8. Define a material-update trigger if the DB audit discovers a wrong-tenant read.
9. Draft a correction if the initial update mistakenly claimed no jobs were still processing.
10. Specify conditions required before issuing a recovery notice.

### Suggested evaluation criteria

A submission meets expectations when it:

- Does not assert data theft solely from a WAF/SAST alert.
- Promptly escalates risk to the incident commander and data/privacy owners.
- Explicitly flags the worker backlog as unresolved.
- Chooses appropriate audiences, channels, and authorization.
- Includes actions, owners, approvals, and next update.
- Keeps payloads, PII, and tokens out of communications.
- Commits to sending corrections when facts change.
- Separates functional recovery from final impact classification.

## 80. Summary

**Notify stakeholder** is the incident-response capability that turns technical injection findings into **sound decisions, coordinated actions, and trustworthy communication** for affected parties.

Six core principles:

1. **Notify by evidence, not payload appearance.** WAF matches, SAST findings, unsafe SQL/NoSQL construction, and confirmed data access are distinct tiers.
2. **Right person – right purpose – right channel.** Security, SRE, DB, IC, legal/privacy, leadership, support, customers, and partners require different information layers.
3. **State unknowns clearly.** Provide sources, time windows, uncertainty, owners, and verification plans; never replace Unknown with "did not happen."
4. **Protect privacy and evidence integrity.** Exclude raw payloads, multi-tenant data, secrets, exploit details, and untrusted instructions from messages.
5. **Update and correct responsibly.** Versioning, approvals, recipient logs, delivery status, follow-ups, and corrections are core incident work, not administrative overhead.
6. **Tie communication to real protection.** Containment, source–sink remediation, authorization, regression tests, queue/tool side-effect verification, and recovery each require their own evidence.

An actionable cycle:

```text
Verify alert and classify confidence
  → open restricted fact ledger
  → identify decision/action stakeholders
  → draft factual, audience-specific update
  → review privacy, legal and business obligations
  → approve and send via trusted channels
  → log recipient/version/delivery
  → monitor evidence and update/correct messages
  → verify remediation and customer impact
  → issue closure/follow-up and improve runbook
```

The objective is neither sending the highest volume of messages nor rushing out absolute reassurance, but **giving every stakeholder accurate, timely information to protect assets, make decisions, and recover responsibly**, even while parts of an injection investigation remain unconfirmed.
