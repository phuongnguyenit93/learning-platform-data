# Assessing Impact, Exploitability, and Detectability

## Objectives

In threat modeling, merely listing a vulnerability or a new attack path only tells you what could happen. The development team also needs to assess the consequences if the scenario occurs, how easily an attacker can carry it out, and how well operations can detect the event. Those three perspectives determine which risks must be addressed first, which controls reduce risk, and what evidence proves the controls are working.

This lesson places assessment within the scope of application input and output security: untrusted data flows through APIs, UIs, file parsers, databases, queues, logs, and processing components; at each point, data may be interpreted as syntax, code, or commands. A validation, canonicalization, sanitization, or output encoding flaw can have vastly different consequences depending on the affected asset and where the weakness sits in the flow.

After this lesson, learners will be able to:

1. Describe impact in terms of concrete consequences to data, users, services, and business operations.
2. Assess exploitability based on reachability, prerequisites, required privileges, and scenario complexity.
3. Assess detectability both during pre-release testing and when attacks occur in production.
4. Distinguish inherent risk from residual risk after controls.
5. Document assumptions, evidence, confidence levels, and rationale for remediation priority.
6. Select mitigations and monitoring signals suited to each scenario.

## 1. Grounding Assessment in a Specific Threat Scenario

Never score a generic label like "XSS," "dangerous upload," or "missing API validation" without describing the actual path. The same class of weakness can have different impact and exploitability depending on its location, privileges, and the data it reaches.

A minimal threat scenario must specify:

- **Actor:** who can trigger the event, such as an anonymous user, authenticated user, internal employee, partner, or compromised service.
- **Asset:** data, functionality, accounts, services, or processes that may be affected.
- **Entry point:** API, form, webhook, file upload, header, cookie, URL parameter, queue, or configuration.
- **Processing path:** components that parse, store, forward, or consume the data.
- **Interpretation point:** where data can become SQL, HTML, JavaScript, a URL, a shell command, a filesystem path, or log content.
- **Success conditions:** privileges, victim interaction, configuration, system state, or combination of weaknesses.
- **Consequences:** effects on confidentiality, integrity, availability, privacy, and operations.
- **Signals:** what data is recorded, what alerts can fire, and who responds.

For example, "possible XSS" is too broad. A more useful scenario is: an external user submits a comment that is stored; an admin portal renders the comment inside a high-privilege support agent's session; data is not handled properly at the HTML output point; rendering can affect the agent's session or actions. This scenario enables concrete assessment of assets, attack conditions, and detectability.

Each scenario should have a clear scope. If two attack paths have different actors, assets, conditions, or consequences, record them as two separate scenarios rather than merging them into a single score.

## 2. Assessing Impact: If the Event Occurs, What Is Affected?

Impact measures the severity of consequences when a threat scenario succeeds. Impact assessment must answer: which data or functions are affected, who is impacted, how broad the scope is, how long consequences last, and what the organization must do to recover.

### 2.1. Examining Types of Consequences

Start with the three foundational security properties:

| Property | Question | Example consequences |
|---|---|---|
| Confidentiality | Who can view data they are not authorized to see? | Exposure of customer records, tokens, payment details, or internal data |
| Integrity | Who can modify, add, delete, or corrupt data and decisions? | Altering orders, changing permissions, skewing reports, or injecting content into an admin portal |
| Availability | To what extent can the service or data be disrupted? | Exhausting CPU/memory during file parsing, backing up queues, or rendering APIs unavailable |

Do not stop at these three properties. For real-world applications, also consider:

- **Privacy:** categories of personal data, number of data subjects, sensitivity, and re-identification risk.
- **Financial impact:** erroneous transactions, fraud, remediation costs, chargebacks, or lost revenue.
- **Operational impact:** halted workflows, staff unable to work, manual data recovery or processing.
- **Legal and contractual impact:** breach notification obligations, terms of service, retention requirements, and audits.
- **Reputation and trust:** effect on customers, partners, and willingness to continue using the service.
- **Human safety:** consequences if the application supports decisions or workflows affecting health, safety, or essential rights.

A single scenario can trigger multiple types of consequences simultaneously. For example, exposing a token in logs compromises authentication confidentiality, may enable unauthorized data access, and incurs investigation and credential-revocation costs.

### 2.2. Measuring Scope and Depth of Impact

Assess impact using concrete questions:

1. **Data classification:** public, internal, confidential, personal data, or authentication secrets?
2. **Volume:** a single record, one account, one customer, one tenant, or the entire system?
3. **Affected privileges:** regular user, support agent, administrator, or service account privileges?
4. **Propagation:** is the data replicated to caches, logs, backups, data warehouses, partners, or analytics systems?
5. **Persistence:** is the data exposed in one request, retained long-term in logs, or continuously distributed across systems?
6. **Recoverability:** can tokens be revoked, records restored, copies purged, or the full scope of access determined?
7. **Cascading impact:** can a compromised component leverage its privileges to access other components?

Impact scope is not merely record count. A single admin token can affect many accounts even if only one value leaks. A file-parsing flaw can affect an entire shared worker pool if jobs share privileges and resources.

Distinguish **direct consequences** from **secondary consequences**. An improperly stored comment may initially alter displayed content; if that content appears in an admin portal, subsequent consequences may involve the staff member's session or accessible data. A compressed file exhausting worker resources can stall the entire queue and impact unrelated jobs.

### 2.3. Using an Impact Scale with Clear Criteria

An organization may use a qualitative 1-to-5 scale. The following example is an illustrative convention; adapt it to your organization's data classification, risk appetite, and obligations.

| Level | Description | Example |
|---|---|---|
| 1 – Negligible | Minor, localized, easily recoverable impact; no sensitive data | A public notice displays incorrectly for a short period |
| 2 – Low | Affects a single feature or small number of users; low remediation cost | A few non-sensitive records render incorrectly |
| 3 – Medium | Clear impact on a user group, a workflow, or internal data | Exposure of a limited internal dataset or disruption of an important feature |
| 4 – High | Affects sensitive data, many customers, high privileges, or critical operations | Unauthorized access to significant personal records or tampering with transaction data |
| 5 – Critical | Widespread, hard-to-recover impact, or severe legal, financial, or safety consequences | Exposure of broad-privilege credentials, destruction of critical data, or disruption of essential services |

When scoring, record the rationale and scope rather than storing only a number. If a scenario has differing impact levels across dimensions, record each dimension. You may take the highest severity as a composite score for triage, but never let a composite score obscure the fact that one specific dimension carries critical consequences.

Do not lower impact simply because there is currently no evidence of an incident. Impact describes the consequences if the scenario succeeds; likelihood and existing controls are evaluated in separate steps.

## 3. Assessing Exploitability: How Easily Can the Scenario Be Executed?

Exploitability measures how favorable the conditions are for an actor to turn a weakness into a harmful action. This is not just a binary question of "is there a vulnerability?"; it depends on entry-point reachability, prerequisites, required privileges, and practical barriers.

### 3.1. Factors to Examine

| Factor | Assessment question | Signs of higher exploitability |
|---|---|---|
| Reachability | Can the entry point be called from the Internet, internal network, or only a privileged environment? | Public endpoint with no caller restrictions |
| Authentication | Must the actor log in, or can they send anonymous requests? | No account needed or easy self-registration |
| Required privileges | Does it require regular user, staff, or admin privileges? | Low privileges suffice to affect high-value assets |
| Victim interaction | Must another person open a page, download a file, or approve an action? | Impact triggers automatically when data is processed |
| Complexity | Are rare conditions, special configurations, or multi-step coordination needed? | Repeatable under normal operating conditions |
| Repeatability | Is the outcome reliable across multiple attempts? | Easily automated and tested at scale |
| Exposure scope | Can it target multiple tenants, accounts, or workers? | One entry point serving many customers |
| Existing barriers | Are rate limits, authorization, sandboxes, and content checks working? | Barriers missing, easily bypassed, or inconsistently applied |

Also consider the actor's capabilities and resources. A scenario requiring an internal account, configuration knowledge, and prolonged access may be harder than a simple public request. However, never assume only highly skilled actors pose risks: flaws can be automated or exploited by moderately skilled attackers.

### 3.2. Evaluate Exploitability by Path, Not by Vulnerability Name

For applications processing untrusted data, trace the steps:

- How can the actor introduce data into the system?
- Which parsers or validation layers does the data pass through?
- Can the data's representation, type, or structure be altered along the path?
- Does any component decode, normalize, or re-interpret the data again?
- Does the point of use separate data from syntax?
- If a control fails, how far do the processing component's privileges reach?

For instance, a path traversal flaw in file handling has different exploitability depending on whether the API accepts a raw path directly or only a server-managed file ID; which directories the process can read; and whether paths are canonicalized before opening files. It cannot be scored solely on whether an input string accepts suspicious characters.

Similarly, an HTML insertion point only becomes a stored XSS scenario if the data reaches a rendered page and is interpreted as markup or executable code. If the display point uses a safe text API or content is properly handled at the boundary, the success condition may no longer hold.

### 3.3. Distinguish Weakness, Exploitability, and Evidence of Exploitation

These three states are not the same:

- **Weakness present:** code review or testing shows a processing path lacks a control.
- **Exploitable:** conditions in the deployed environment allow an actor to execute the scenario.
- **Exploited:** evidence exists that an actual incident has occurred.

Lack of exploitation evidence does not mean something is unexploitable. Conversely, suspicious-looking code is insufficient to conclude an attack path is viable if prerequisites are missing or an effective control exists at the point of use.

Evidence should come from code paths, deployment configurations, authorized testing, actual permissions, network flows, and observed results. Clearly document what has been verified versus what remains an assumption.

### 3.4. Illustrative Exploitability Scale

| Level | Description |
|---|---|
| 1 – Very low | Hard to reach; requires multiple rare conditions, special privileges, or complex interaction |
| 2 – Low | Significant barriers; reachable only by a limited group of actors |
| 3 – Medium | Achievable when common conditions are met or with user interaction |
| 4 – High | Easily reachable entry point, few prerequisites, repeatable with common privileges |
| 5 – Very high | Public entry point, little or no authentication, easily automated and scalable |

This scale measures how favorable an attack path is within a specific context. Do not use it to describe the general sophistication of an attack technique.

## 4. Assessing Detectability: Will the Team Notice the Event in Time?

In this lesson, **detectability** covers two related but distinct questions:

1. **Pre-release weakness detection:** can the development team catch flaws in design, source code, dependencies, or configuration prior to deployment?
2. **Runtime attack detection:** can security and operations teams recognize signs of exploitation, scope the incident, and respond in time?

Do not collapse these two questions into one. A vulnerability easy for SAST to flag may still produce zero signals when exploited at runtime. A system with strong runtime alerting may still ship bugs without proper pre-release testing.

### 4.1. Pre-Release Weakness Detection

Check whether verification sources cover the processing path:

- **Code review:** do reviewers identify where data is interpreted as HTML, SQL, URL, shell, or paths?
- **SAST:** do analysis rules trace data from source to sink? Do they detect dangerous APIs and framework misuse?
- **DAST:** does dynamic testing reach the relevant endpoints, user roles, and data flows?
- **SCA:** do dependencies include outdated or known-vulnerable parsers, sanitizers, or file-processing libraries?
- **Schema testing and fuzzing:** are wrong types, oversized inputs, multi-layer encodings, deep nesting, and edge cases tested?
- **Integration testing:** is data re-verified when traversing queues, caches, workers, or other services?
- **Configuration checks:** are escaping modes, file permissions, resource limits, sandboxes, and logging settings verified in production-like environments?

A tool reporting zero findings does not prove the system is bug-free. Document scan scope, excluded components, credentials and login state used, test payloads, tool version, and known limitations.

### 4.2. Runtime Attack Detection in Operations

Runtime detectability depends on four pillars:

- **Signal coverage:** do critical components emit logs, metrics, traces, or audit events?
- **Signal quality:** do events carry enough context to distinguish legitimate from anomalous activity?
- **Detection speed:** do alerts fire within minutes, hours, or only when someone reports an issue?
- **Investigability:** can responders correlate requests, actors, tenants, files, jobs, and subsequent actions to determine scope?

Examples of useful signals:

| Scenario | Observable signals | What to avoid |
|---|---|---|
| Probing anomalous API inputs | Spike in error request rates, schema violations by endpoint, actor, or caller | Counting generic errors without correlation IDs |
| Anomalous file uploads | Content type mismatches, quarantined files, parser timeouts, abnormal size or decompression ratios | Logging full file contents or secrets |
| Unauthorized file access | Authorization deny events, out-of-bounds path attempts, unusual download frequencies | Logging only system errors without actor and file ID |
| Potential XSS or stored malicious content | Sanitizer rejection events, content policy violations, CSP reports, and related access flows | Assuming request logs prove whether a browser executed code |
| API data exposure | Unusual record counts returned, policy-violating sensitive fields appearing, bulk access | Logging full responses containing personal data or tokens |
| Log forging or abuse | Control characters stripped, log fields exceeding limits, altered event patterns | Writing raw untrusted data directly into log lines |

Signals need context while adhering to data minimization. Never log passwords, tokens, cookies, secret keys, or full sensitive payloads just to make alerts "easier to investigate." Use correlation IDs, event codes, controlled actor IDs, resource types, and policy outcomes instead.

### 4.3. Measuring Detectability Through Testing

Do not rely merely on "logs exist" or "we have a SIEM." Verify end-to-end:

1. Generate an authorized test event in an appropriate environment.
2. Confirm the source component emits a structured event.
3. Verify the event reaches the collector without being dropped by sampling or misconfiguration.
4. Confirm the detection rule triggers at the expected threshold.
5. Measure elapsed time from event to alert.
6. Verify the alert contains sufficient information for triage and investigation.
7. Drill assignment, containment, evidence collection, and incident closure.
8. Confirm no sensitive data is exposed in logs, alerts, or tickets.

Evaluate both false positives and false negatives. Noisy alerts get ignored; overly narrow alerts miss unusual behavior. Mean Time to Detect (MTTD) is a useful metric, but must be evaluated alongside alert handling rate, coverage, and investigation quality. A low MTTD for one event type does not prove all scenarios are well detected.

### 4.4. Score Direction and Level Conventions

"Detectability" can be interpreted in two opposite directions. To prevent confusion, assessment records should explicitly distinguish:

- **Detection capability:** higher capability is better.
- **Detection gap:** larger detection gap means higher risk.

When comparing risks, record the detection gap so it aligns in direction with impact and exploitability. Illustrative scale:

| Gap level | Meaning |
|---|---|
| 1 – Very low | Reliable signals, tested alerts, fast response, and investigable |
| 2 – Low | Most critical paths emit signals; minor blind spots remain |
| 3 – Medium | Basic logging exists, but lacks correlation or has slow detection |
| 4 – High | Many components lack telemetry; discovered only via manual reports or indirect signs |
| 5 – Very high | Virtually impossible to notice or scope the event with existing data |

Level 5 does not mean detection is impossible by any means; it describes the organization's current capability for the scenario under review. If an organization chooses to score "detection capability" directly, the scale direction must be inverted and the convention explicitly documented. Never mix both conventions in the same table.

## 5. Combining Three Perspectives to Prioritize Risk

Impact, exploitability, and detection gap answer three distinct questions:

- Impact tells you the consequences if the scenario succeeds.
- Exploitability tells you how favorably an actor can execute it.
- Detection gap tells you how likely the event is to go unnoticed or be detected only after consequences spread.

A high-impact but low-exploitability scenario may still require a remediation plan, especially if it involves critical data or functions. A medium-impact scenario that is easy to automate on a public endpoint and hard to detect may also warrant high priority due to repeatability and cumulative scope.

### 5.1. Qualitative Profiles

The table below can guide discussions before choosing a scoring method:

| Impact | Exploitability | Detection gap | Consideration |
|---|---|---|---|
| High | High | High | Urgent priority; restrict entry paths, reduce privileges, and add detection |
| High | Low | Low | Verify hard-to-exploit conditions and maintain controls; schedule time-bound remediation |
| Medium | High | High | Address early because it is easily repeatable and can accumulate into major impact |
| Low | High | Low | Consider rate limits, operational cost, and scope-expansion risk |
| High | High | Low | Must fix the weakness; good monitoring helps detect but cannot prevent initial harm |
| Low | Low | High | Monitor and improve signals if remediation cost is low or context changes |

This table is only a discussion guide. Final priority also depends on legal obligations, asset criticality, active exploitation, release deadlines, and remediation cost.

### 5.2. Scores Are Only a Triage Tool

If quantification is needed, an organization can define a 1–5 scale for impact, exploitability, and detection gap, then use a simple aggregation to rank items. Illustrative example:

    Triage score = Impact x Exploitability x Detection gap

    Maximum score on 1-5 scale = 125

This formula is not a universal standard and does not produce incident probability. It only helps order scenarios when all teams apply the same criteria. Do not treat the gap between 20 and 40 as double the real-world risk. Never let a low score mask a severe consequence; establish mandatory priority rules for highly sensitive data, administrative privileges, essential systems, or incidents with active exploitation evidence.

When using another method, document scale versions, handling of missing data, weights, and priority thresholds. Avoid mixing CVSS scores, DREAD scores, scanner severity levels, and internal risk scores into one number without a defined conversion.

### 5.3. Distinguishing Inherent Risk and Residual Risk

**Inherent risk** describes the scenario before accounting for existing controls. **Residual risk** is the risk level after evaluating the actual effectiveness of controls.

For example, a public API may accept untrusted data and return customer information. Inherent risk may be high. If the API enforces schema validation, per-resource authorization, query bounds, output minimization, and tested logging and alerting, residual risk may be reduced. However, listing control names is insufficient: evidence of configuration, testing, coverage scope, and operational execution is required.

When evaluating controls, ask:

- Does the control apply to all endpoints and all paths?
- Can it be bypassed via legacy API versions, background jobs, or internal flows?
- Is it configured identically between staging and production?
- Are regression tests run when code or dependencies change?
- Who owns the control and who receives alerts when it fails?

A preventive control can reduce exploitability or impact. A detective control primarily reduces detection gap and attacker dwell time. Strong detection does not erase damage already done; therefore, never use logging or alerting as a substitute for a feasible preventive control.

## 6. Assessment Example: Comment Stored and Displayed in an Admin Portal

Suppose an application lets users submit comments. Content is stored in a database and support staff view it via an admin portal. The portal has access to customer data and several business operations.

**Scenario:** comment data is not properly handled at the HTML output point, allowing content to be interpreted by the browser as markup or executable code when staff open the page.

### 6.1. Impact

- Assets: support staff sessions, customer data, and administrative functions.
- Confidentiality: potential access to data the staff member is authorized to view.
- Integrity: potential interference with actions or data if the session has modification privileges.
- Scope: depends on how many staff view the content, each role's privileges, and how many pages share the display component.
- Secondary consequences: the incident can spill into support workflows, erode trust, and require session revocation or action audits.

Illustrative rating: impact 4 if the admin portal holds high privileges and sensitive data. If comments appear only on a public page with no privileged sessions, impact may be lower. Always base ratings on real environment privileges and data.

### 6.2. Exploitability

- Entry point: the comment-submission API can be called by regular users.
- Conditions: content must be persisted and subsequently opened by a staff member with an active session.
- Interaction: requires someone to view the content; if the system automatically opens previews or sends notifications containing the content, conditions may differ.
- Controls: verify whether templates auto-escape, whether any raw HTML rendering exists, whether sanitizers use proper configurations, and whether data passes through another component before display.

Illustrative rating: exploitability 3 or 4 depending on API exposure, likelihood of staff viewing the content, and effectiveness of existing controls. You cannot conclude exploitability merely from the fact that comments are stored in a database.

### 6.3. Detection Gap

- API logs record the sender and comment ID, but do not indicate how content rendered in the browser.
- No periodic checks verify that every template uses escaping.
- CSP reports may be collected, but lack triage rules or an assigned responder.
- No correlation links the comment, submitting account, viewing staff member, and subsequent anomalous events.

Illustrative rating: detection gap 4 if only comment-storage logs exist without useful telemetry on the admin portal. Practical testing is needed to confirm this rating.

### 6.4. Risk Reduction Actions

- Use text rendering or template auto-escaping at every output point; if rich text is permitted, use a maintained allowlist sanitizer.
- Remove unnecessary raw HTML rendering paths and inspect previews, emails, exports, and mobile apps as well.
- Reduce support portal privileges by role and require re-authentication for sensitive actions.
- Deploy CSP as an additional defense layer, test the policy, and collect reports properly.
- Log content creation and viewing events with correlation IDs without storing secrets or full sensitive payloads.
- Create alerts for observable anomalous patterns and drill response playbooks.

After implementation, re-evaluate exploitability and detection gap based on evidence. If output encoding is comprehensively applied and tested across all display points, the attack path may be eliminated. If only alerts are added, exploitability may stay unchanged while detection gap drops.

## 7. Comparison Example: File Upload vs. Data Leakage Through Logs

Both scenarios belong to input/output security yet require different assessment approaches.

| Criterion | File upload causing resource exhaustion | Token written to logs |
|---|---|---|
| Assets | File-processing workers, queues, and service availability | Accounts, APIs, and data accessible via the token |
| Impact | Can slow down or halt processing if workers share resources | Can enable unauthorized access and affect multiple resources |
| Exploitability | Depends on upload permissions, size limits, parsers, and isolation | Depends on token appearing in logs, log-read permissions, and token lifetime |
| Detection gap | Can be high if monitoring only generic errors without timeouts or resource usage | Can be high without secret-pattern scanning and log-access auditing |
| Primary controls | Resource limits, updated parsers, sandboxing, isolation, and rate limits | Pre-write redaction, least-privilege access, token revocation, and retention controls |
| Required evidence | Worker metrics, parser results, enforced limits, isolation events | Logger config, log samples, access permissions, retention periods, and token rotation process |

Do not assume a token in logs automatically carries maximum impact: determine how long the token remains valid, what privileges it holds, whether it is tenant-scoped, and who can read the logs. Likewise, do not view file uploads solely as availability risks; depending on file type and serving mechanism, they can impact integrity or generate active malicious content in browsers.

## 8. Documenting Assessments So Others Can Verify Them

A useful assessment must allow another team to read it and understand why a scenario received its rating. Records should capture:

| Field | Content to record |
|---|---|
| Scenario ID | Unique identifier of the scenario |
| Description | Actor, entry point, processing path, point of use, and consequences |
| Assets | Affected data, services, accounts, and workflows |
| Impact | Level, impact dimensions, scope, and rationale |
| Exploitability | Level, prerequisites, privileges, interaction, and evidence |
| Detection capability | Telemetry sources, coverage, detection latency, and responder |
| Detection gap | Gap level, blind spots, and assumptions |
| Existing controls | Preventive, detective, blast-radius controls, and effectiveness evidence |
| Inherent risk | Assessment prior to controls |
| Residual risk | Assessment after controls |
| Decision | Remediate, mitigate, transfer, or time-bound acceptance |
| Owner | Responsible team or individual |
| Due date | Remediation date and review milestone |
| Re-evaluation triggers | Events requiring the assessment to be updated |

Brief sample record:

    Scenario ID: IO-THREAT-014
    Actor: Authenticated user
    Assets: Comments and support admin portal
    Entry point: Comment creation API
    Point of use: Admin portal HTML template
    Impact: 4 - affects staff sessions and customer data
    Exploitability: 3 - requires a staff member to open the comment
    Detection gap: 4 - no runtime signal correlated to the rendered page
    Controls: Auto-escaping, template checks, CSP reporting, audit events
    Evidence: Code review results, integration tests, and alert drill
    Residual risk: Re-score after verifying all display points
    Owner: Application team
    Due date: Per organizational risk remediation SLA

Ratings in the example merely illustrate record formatting, not an assessment of a real system.

### 8.1. Recording Assumptions and Confidence

If it is unknown whether an endpoint is public, what privileges a token carries, or how long logs are retained, record that as an unverified assumption. Do not pick convenient values just to fill in a table.

Assessment confidence can be recorded as:

- **High:** backed by evidence from source code, deployment configs, testing, and live telemetry.
- **Medium:** most of the path verified, with some remaining assumptions or non-production-equivalent environments.
- **Low:** based primarily on descriptions, outdated docs, or unverified assumptions.

Confidence is not impact. A high-impact scenario with low confidence still warrants early investigation if potential consequences are substantial. Prioritize gathering evidence instead of lowering risk ratings to reflect missing information.

## 9. Selecting Treatment Decisions and Tracking

After assessment, establish a concrete decision and owner:

- **Avoid risk:** remove unnecessary features or data paths, such as stopping acceptance of file types with no business need.
- **Mitigate:** fix validation, canonicalization, sanitizers, output encoding, authorization, or resource limits.
- **Improve detection:** add telemetry, alerts, event correlation, and response playbooks when risk cannot be fully eliminated immediately.
- **Transfer or share:** use specialized services or vendor agreements where responsibilities and limits are clearly defined.
- **Accept:** accept residual risk only when an authorized decision-maker understands the scope, rationale, expiration, and review conditions.

Risk acceptance must carry an expiration date or review trigger. Never reuse an old acceptance for a changed architecture, new endpoints, or new data types.

Set triggers to re-assess when:

- A new API is exposed or authentication changes.
- A feature begins accepting additional data or file types.
- Data moves to another service, queue, cache, or vendor.
- Worker, service account, or staff privileges change.
- Parser, sanitizer, or framework dependencies are upgraded.
- New vulnerabilities, in-the-wild exploitation, or related incidents emerge.
- Logging, alerting, or response playbooks change.

## 10. Common Assessment Mistakes

- **Scoring by vulnerability name:** two flaws with the same name can affect different assets and paths. Assess the concrete scenario.
- **Equating impact with exploitability:** severe consequences do not mean exploitation is easy; document both dimensions separately.
- **Assuming no exploitation means unexploitable:** lack of incident evidence does not prove an attack path does not exist.
- **Assuming logs mean detectability:** logs may lack context, fail to be collected, trigger no alerts, or lack an owner.
- **Inverting detectability scales:** failing to specify whether higher scores mean easier or harder detection skews comparisons.
- **Using alerts instead of prevention:** post-event detection does not stop initial damage.
- **Evaluating only the entry point:** overlooking subsequent decoding, transformation, or interpretation in downstream components.
- **Ignoring component privileges:** a flaw in a broad-privilege worker can produce far greater impact than the same flaw in a restricted sandbox.
- **Treating scores as probabilities:** multiplying qualitative ratings does not produce incident probabilities or financial loss estimates.
- **Omitting assumptions:** subsequent reviewers cannot tell whether results rest on evidence or guesswork.
- **Failing to re-assess:** changes in data, privileges, dependencies, and environments can shift exploitability or impact.

## 11. Scenario Assessment Checklist

Before finalizing priority, confirm:

- [ ] Scenario clearly defines actor, asset, entry point, processing path, and point of use.
- [ ] Impact covers confidentiality, integrity, availability, and relevant business consequences.
- [ ] Impact scope, involved privileges, sensitive data, and propagation potential have been examined.
- [ ] Exploitability is assessed by reachability, authentication, privileges, interaction, and complexity.
- [ ] Preventive controls have been verified across all relevant paths.
- [ ] Pre-release detectability and runtime detectability are evaluated separately.
- [ ] Detection gap has an explicit scoring convention, with signals, latency, and blind spots documented.
- [ ] Inherent risk and residual risk are clearly distinguished.
- [ ] Every rating includes rationale, evidence, assumptions, and confidence.
- [ ] Treatment decision, owner, due date, and re-assessment triggers are defined.
- [ ] Alerts and response playbooks have been tested without exposing secrets or personal data.

Impact, exploitability, and detectability only carry meaning when tied to a specific scenario and concrete evidence. Impact shows what can be lost or altered; exploitability shows how easily an actor can reach that outcome; detection gap shows how long the organization might miss the event and how hard scoping would be. Assessing these three perspectives separately, recording assumptions, and verifying control effectiveness enables development teams to prioritize the right weaknesses, reduce impact, and respond on solid evidence when incidents occur.
