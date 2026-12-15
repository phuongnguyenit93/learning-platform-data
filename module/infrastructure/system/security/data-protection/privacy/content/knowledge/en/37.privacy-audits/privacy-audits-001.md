# What is a privacy audit

An application can have a clear privacy policy and encrypt its database yet still collect more data than necessary, retain closed accounts for too long, or continue sending information to an analytics SDK after a user changes their choice. These issues are hard to detect merely by reviewing design documents. Organizations need to inspect **how systems and people actually process personal data** and compare that against defined requirements.

A **privacy audit** is a systematic, criteria-based, and evidence-based evaluation activity aimed at determining whether the management, processing, and protection of personal data meet applicable requirements and the organization's commitments. An audit examines both **control design** and **operating effectiveness**: are the written procedures appropriate, and is there evidence that those procedures are executed consistently?

In the **Assessment and Audits** chapter of the **Data Protection and Privacy** module (`SECURITY_DATA_PROTECTION_PRIVACY`), privacy audits span the entire data lifecycle: purpose specification, collection minimization, transparent notice, respect for data subject rights, Privacy by Design, controlled sharing, retention, deletion, and impact assessments. Audits help uncover the gap between **what an organization says it will do** and **what is actually happening**, turning those gaps into corrective measures with accountable owners.

After this lesson, learners will be able to:

1. Explain the objectives, scope objects, criteria, and outputs of a privacy audit.
2. Distinguish a privacy audit from a PIA/DPIA, risk assessment, security testing, and continuous monitoring.
3. Scope an audit based on risk and build an examination program across the personal data lifecycle.
4. Collect, evaluate, sample, and protect audit evidence.
5. Describe findings, classify severity, assign remediation, retest, and report substantiated conclusions.

## 1. What does a privacy audit examine?

A privacy audit typically answers six core questions:

| Question | Examples of items to verify |
|---|---|
| **What data is being processed?** | Inventory of data categories, API fields, inferred data, logs, copies, and data received by vendors. |
| **For what purpose and under what conditions is it processed?** | Approved purposes, actual scope of use, and processing conditions/bases under applicable law and policy. |
| **Have relevant individuals been informed and given control?** | Understandable notices, effective choices, and processes for access/correction/deletion/objection requests where applicable. |
| **Who can access and receive the data?** | Role-based/object-level permissions, service accounts, SDKs, vendors, partners, and data transfer flows. |
| **How is the data protected and for how long is it retained?** | Encryption, logging, export controls, retention schedules, and deletion across primary systems, caches, queues, backups, and recipients. |
| **Who is accountable and is there evidence?** | Data owners, change approvals, PIA/DPIA records, risk decisions, testing, incidents, and remediation. |

**The audit object is not only the application.** It can include business processes, how employees work, APIs, internal systems, vendor contracts, cloud configurations, analytics tools, reports, data exported to spreadsheets, and customer support channels.

For example, auditing an "account deletion" feature does not end when the delete button works in the UI. It is necessary to verify that the request is validly received, the data to be deleted is identified, jobs are executed across responsible systems, retention exceptions are justified, timelines are tracked, and deleted data is not inadvertently restored from copies.

### Criteria, evidence, and conclusion

A privacy audit relies on three indispensable components:

1. **Criteria:** specific requirements to compare against, with a clear source and version—for example, retention policy `RET-01` or the processing conditions applicable to an activity.
2. **Evidence:** observations, records, test data, configurations, or logs that are sufficiently reliable regarding how a control is designed and executed.
3. **Conclusion:** an assessment of how well the audited object meets criteria within the **examined scope, period, and sample**, along with evidence limitations and findings that must be addressed.

An audit conclusion is not a guarantee that "the system will never leak" or that every case across the entire organization has been examined. The **assurance level, scope, and limitations** must be clearly stated.

## 2. How does a privacy audit differ from related activities?

| Activity | Core question | Typical timing | Output |
|---|---|---|---|
| **Privacy audit** | Does actual data processing meet the selected privacy criteria? | Periodically, risk-based, or after changes/incidents. | Evidence-based findings, severity, conclusions, remediation, and retesting. |
| **PIA/DPIA** | What risks will a planned or changing processing activity pose to individuals, and what measures are needed? | Early in design and when risks change. | Processing description, necessity/proportionality, risks, controls, and decisions. |
| **Privacy risk assessment** | Which harm scenarios are likely, what are their consequences, and how are they prioritized? | During design, investment prioritization, or risk reviews. | Risk register, risk levels, and treatment plans. |
| **Security audit/penetration test** | Do security controls or technical vulnerabilities meet requirements? | On schedule, pre-release, or after security changes. | Misconfigurations/vulnerabilities, controlled exploitation proof, and fixes. |
| **Compliance review** | Does an activity meet a specific set of rules, laws, standards, or contracts? | According to obligations and compliance plans. | List of met/unmet requirements and required actions. |
| **Continuous monitoring** | Do signals indicate controls are drifting or risks are increasing? | In day-to-day operations. | Alerts, dashboards, trends, and handling tickets. |

These activities **complement one another**. A DPIA may propose "retain data for only 90 days" as an illustrative assumption; a post-launch privacy audit checks deletion configurations, copies, actual data, and evidence that the retention schedule has functioned properly. A pentest proving an API has no broken object-level access still does not answer whether the API collects excessive fields or uses data outside disclosed purposes.

Filling out a checklist without verifying evidence should not be called a "comprehensive audit." Conversely, if an audit only inspects source code and ignores people, contracts, and individual rights, the privacy scope remains uncovered.

## 3. Principles of a credible audit

- **Objectivity and appropriate independence:** assessors need the ability to raise issues and reach conclusions free from influence by system owners; avoid self-assessment and self-approval without independent challenge.
- **Based on verifiable evidence:** distinguish verbal descriptions, design documents, current configurations, and operational results; conclusions must trace back to sources.
- **Risk-based:** devote inspection depth proportional to impact on individuals, especially sensitive data, children, tracking, broad sharing, and high-impact decisions.
- **Transparent scope and criteria:** explicitly record systems, time period, datasets, requirements, and exceptions; do not extrapolate conclusions beyond the evaluated scope.
- **Confidentiality of audit information:** auditors do not have a default right to read all personal data. Prefer metadata, aggregated data, redacted evidence, and testing on synthetic data.
- **Accountability and improvement:** findings must include cause, impact, owner, action, due date, verification, and closure evidence.
- **Respect for auditees:** ask clear questions, provide opportunities to verify facts and respond, and record substantiated disagreements; do not conceal issues to make reports look better.

**Independence** is a governance design matter: internal audits may be performed by an independent function within the organization; external audits can provide objective evaluation within a contracted scope. Hiring an external party does not automatically guarantee quality if scope, criteria, evidence access, or conflicts of interest are unclear.

## 4. How should audit scope be defined?

It is impossible to inspect every data field and every event across an entire organization in every audit cycle. The scope must be **purposeful, sufficiently risk-focused, and demonstrable**.

### Scoping dimensions

| Dimension | Example questions |
|---|---|
| **Processing activities and purposes** | Account registration, customer support, marketing, scoring, behavioral analytics, recruitment? |
| **Subject groups** | Customers, employees, candidates, children, trial users, contacts? |
| **Data categories** | Identifiers, contact details, location, health records, transactions, inferred data? |
| **Systems and environments** | Web, mobile, APIs, microservices, data warehouses, backups, development/test environments? |
| **Units and third parties** | Data owners, departments, integration partners, cloud providers, SDKs? |
| **Time period** | Currently operating processes, data within a specific time window, newly released changes? |
| **Jurisdictions and applicable requirements** | Specific countries or regulations, contracts, transparency commitments, internal standards? |

Example of a sufficiently clear scope name: "Audit of collection, sharing, retention, and deletion request fulfillment for the customer care system, including APIs, CRM, email channel, and two processing vendors, during [specified time period]." Avoid describing it vaguely as a "company privacy audit" if only one product was actually examined.

### Risk-based prioritization

An illustrative prioritization matrix:

| Factor | Indicators that raise priority |
|---|---|
| Scale and sensitivity | Large number of subjects, health records, precise location, children's information. |
| Impact on individuals | Automated decisions, opportunity restrictions, surveillance, safety or reputational impact. |
| Sharing and dependencies | Numerous SDKs, external vendors, cross-border data transfer flows. |
| Change and complexity | New purposes, data reuse, new APIs, cloud migration, AI/analytics. |
| History and warning signals | Complaints, incidents, broad permissions, unclosed prior audit findings. |
| Controllability | Unknown data owner, missing processing register, difficult deletion, missing logs or tests. |

Do not turn total scores into a mechanical decision: a case with few records that poses severe danger to an individual may still require a high-priority audit.

### Data boundary map

```mermaid
flowchart LR
    A[Data Subject] --> B[Web / Mobile / Support]
    B --> C[API / Backend]
    C --> D[Primary Store]
    C --> E[Analytics / Event Queue]
    C --> F[Notifications / Partners]
    D --> G[Backup / Export]
    E --> H[Processing Vendor]
    I[Data Permissions and Policies] --> C
    I --> E
    I --> F
    I --> G
```

This diagram merely illustrates a system. In practice, an audit must also verify "invisible" branches such as HTTP logs, crash reports, CSV files downloaded by staff, caches, test environments, and scheduled jobs; these copies are often what prevent data deletion promises from being fully fulfilled.

## 5. Where do audit criteria come from?

An audit finding must be compared against **predefined criteria**, not based on vague remarks like "the app seems to lack privacy."

Common sources of criteria include:

1. **Applicable laws and guidance:** obligations applying based on processing location, subject groups, organizational role, and specific activities.
2. **Contracts and stakeholder commitments:** data processing terms, security requirements, notification obligations, retention or deletion terms.
3. **Public organizational statements:** privacy policies, notices at collection, descriptions of user rights.
4. **Internal policies and procedures:** access control, data classification, retention/deletion, data subject request handling, vendor management, incident response.
5. **Approved designs and safeguards:** PIA/DPIA records, API privacy contracts, configuration templates, risk mitigation measures.
6. **Reference standards and frameworks:** relevant control sets or frameworks the organization chooses to adopt, with a clear scope.

**There is no single universal legal checklist for all organizations.** Accountable personnel must verify the source, version, effective date, and applicability of criteria. A reference document can help select audit test questions, but it does not itself create legal obligations.

### Example of translating requirements into checks

| Original requirement | Measurable criterion | Audit check |
|---|---|---|
| Collect only data needed for the purpose | Every field in forms, SDKs, and APIs has an approved purpose; no out-of-catalog fields appear. | Compare schemas with live traffic; inspect recently added fields. |
| Share according to granted permissions | Consumers and partners receive only the authorized data groups, purposes, and scope. | Inspect access controls, contracts, connector configurations, and sample transactions. |
| Fulfill valid deletion requests | Eligible requests are processed across responsible systems within applicable deadlines. | Sample tickets and trace to deletion jobs, caches, vendors, and requester responses. |
| Limit retention | Timeframes/conditions exist per data category along with expiry handling mechanisms. | Inspect policies, TTL configurations, actual overdue data, and exceptions. |
| Transparent notice | Content displayed at collection points reflects active data flows. | Compare UI, notice versions, and backend/SDK processing. |

Having appropriate documentation only tests **design**. Additional operational samples must be checked to see whether controls **actually operated** during the evaluated period.

## 6. Roles and independence in privacy audits

| Role | Key responsibilities |
|---|---|
| **Program sponsor / approver** | Defines objectives and access authority, receives conclusions, decides remediation priorities. |
| **Audit lead / audit team** | Designs plan, criteria, and sampling; assigns checks; ensures evidence quality and reporting. |
| **Privacy lead / DPO (if applicable)** | Explains policies, supports identifying risks/legal criteria, and tracks measures by role. |
| **System owner / data owner** | Provides architecture, records, and points of contact; explains processes; receives and remediates findings. |
| **Security, Engineering, SRE, IAM** | Demonstrates access controls, logs, configurations, source code, and relevant test results. |
| **Legal / compliance** | Verifies legal obligations, contracts, notice content, and authority when needed. |
| **Procurement / Vendor Owner** | Collects processor evidence, contracts, and management of onward sharing. |
| **Remediation owner** | Fixes root causes, provides evidence, coordinates retesting, and monitors effectiveness. |

In a small organization, one person may wear multiple hats. Self-review risk must be mitigated by having a competent and appropriately independent reviewer examine key conclusions, criteria, and evidence. Do not assign "self-certifying compliance" to the exact person who designed the control without independent review when needed.

## 7. End-to-end privacy audit process

```mermaid
flowchart TD
    A[Define objectives, scope, and criteria] --> B[Assess risk and build plan]
    B --> C[Request records and prepare tests]
    C --> D[Interview, inspect, observe, and sample]
    D --> E[Compare evidence against criteria]
    E --> F[Discuss and validate findings]
    F --> G[Report, rate risks, and assign owners]
    G --> H[Remediate and retest]
    H --> I[Monitor trends and update program]
```

### Step 1: Initiate and agree on scope

Document the objective, processing objects, systems, period, user groups, criteria, assessment format, roles, schedule, and access boundaries. Clearly state exclusions and associated risks; a scope exclusion must be documented, not silently skipped.

### Step 2: Prepare inventory and assess risk

Gather data flow maps, processing inventories, permissions, vendors, PIA/DPIAs, incident history, complaints, and prior-period findings. From there, select processes and control groups for deep inspection.

### Step 3: Build the audit test program

Each procedure should specify **control ID → criterion → subject/system → expected evidence → method → sample scope → exception evaluation approach**. For example, `PRV-RET-03` tests deletion of expired data in the CRM and analytics copy.

### Step 4: Collect evidence

Use interviews, operation observation, policy reviews, configurations, data request samples, testing on synthetic data, and aggregate queries. Limit extracted real data to the minimum needed to verify. If evidence cannot be accessed, record it as an **audit limitation** whose impact on the conclusion must be evaluated.

### Step 5: Evaluate and validate findings

Compare results against criteria, distinguishing confirmed deviations from risk hypotheses. Give system owners an opportunity to provide context or new evidence; auditors evaluate independently. Do not downgrade a finding merely for consensus.

### Step 6: Report responsibly

State scope, methodology, assurance level, key results, impact on individuals, root causes, actions, priority, and due dates. Separate the executive summary from sensitive evidence appendices; restrict access on a need-to-know basis.

### Step 7: Remediate and retest

Owners remediate root causes, supply evidence, and add regression prevention tests. The audit team independently verifies that measures satisfy the criteria; do not close a finding based solely on a "fixed" promise.

### Step 8: Update the program

New risks, changes in purpose, recipients, laws, data, or incidents may require adjusting the next audit cycle's plan. Previous results help deepen inspection where deviations recur.

## 8. Evidence inspection and sampling techniques

A privacy audit does not require downloading all personal records into a new repository to inspect them. Choose methods with sufficient probative value using the minimum amount of data.

### Common techniques

| Technique | Example | Limitations |
|---|---|---|
| **Inquiry** | Asking the support team how they verify deletion requests. | Answers reflect only stated accounts and require record verification. |
| **Inspection** | Reviewing retention policies, ACLs, and deletion job configs. | Configurations may be correct now but could have been wrong during the audit period. |
| **Observation** | Watching a data access request handled in a test system. | A single observation does not prove consistent operation. |
| **Reperformance** | Using a test account to request data download/deletion; testing cross-object access. | Must be safely designed without affecting real data. |
| **Data analytics** | Counting overdue records, accounts with excess permissions, after-hours exports. | Log source quality and completeness affect conclusions. |
| **Third-party confirmation** | Asking a vendor to demonstrate deletion schedules/control reports. | Certifications or attestations may not cover the right service or scope. |

**Reliable evidence** is relevant to the criterion, covers sufficient scope/time, comes from a trustworthy source, is reproducible, and preserves integrity when needed. A settings screenshot can be useful, but you need to know which environment, account, timestamp, and policy version it represents.

### Designing test samples

Suppose a system received 12,000 data subject requests in a period. The audit does not have to inspect every single record; it can use **risk-based and stratified sampling**:

- Stratify by request type: access, correction, deletion, objection/choice withdrawal where applicable.
- Stratify by status: on time, near deadline, overdue, rejected, in progress, exception.
- Stratify by channel and system: app, support, vendor, or manual workflow.
- Randomly sample within sufficiently large strata, while **purposively selecting** high-risk/exception cases.
- Document the population, period, method, sample size, selection logic, and generalizability of the conclusion.

For example, selecting 60 cases—part random and part overdue/complaint cases—is **only an illustrative design**. You must not use the error rate of a risk-targeted sample to extrapolate the error rate across all 12,000 cases as if it were a representative random sample. Appropriate sample size depends on assurance objectives, risk level, data quality, selection method, and the organization's audit practices.

### Testing design and operating effectiveness

An audit can test at two levels:

| Evaluation level | Question | Typical evidence |
|---|---|---|
| **Control design** | Is the control sufficient to prevent/detect/correct the risk if executed as described? | Policies, diagrams, intended permissions, procedures, test criteria. |
| **Operating effectiveness** | Was the control executed consistently during the evaluation period? | Logs, change history, actual requests, data samples, tests, and exception-handling evidence. |

For instance, having an "Account Delete" button that satisfies UI design is not enough. You must prove the action triggers deletion jobs, checks copies, handles failed requests, logs exceptions, and notifies outcomes per policy.

## 9. Controls to examine across the data lifecycle

Below is a **reference test program** that can be tailored to the product and applicable criteria:

| Control domain | Objective | Suggested evidence and procedures |
|---|---|---|
| **Processing inventory** | Know what data is processed, where, and who is accountable. | Compare processing inventory with API schemas, data stores, SDKs, events, vendors, and exports. |
| **Purpose / processing conditions** | Each purpose has an appropriate condition/basis; no out-of-scope reuse. | Compare approved purposes, token/consent policies, processing jobs, and actual received data. |
| **Collection minimization** | Do not require fields beyond legitimate needs. | Inspect forms, SDK traffic, requests/responses, DB tables, and field requirement flags. |
| **Transparent notice** | Do users receive accurate information about processing? | Compare UI and active notices against actual collected data and recipients. |
| **User rights and choices** | Valid requests are received and resolved. | Sample tickets; inspect verification, execution, responses, deadlines, and exceptions. |
| **Access control** | Only authorized people/systems read or modify the right objects. | Role matrix, IAM, BOLA/IDOR tests, export permissions, service accounts, revocation history. |
| **Sharing / vendors** | Recipients and sharing purposes are controlled. | Contracts, connector configs, subprocessor lists, deletion evidence, and incidents. |
| **Retention and deletion** | Data past purpose is handled per applicable schedules/exceptions. | TTLs, deletion jobs, copies, caches, backups, job errors, samples of aged records. |
| **Security and logging** | Protect and detect anomalous access without over-logging. | Encryption, ACLs, audit logs, alerts, sample data in traces, key management. |
| **Privacy by Design / PIA-DPIA** | Risky changes are identified early and safeguards are verified. | Change records, assessments, approvals, security/privacy tests, open risk decisions. |
| **Children's / sensitive data** | Enhanced safeguards match data type and subject group. | Default settings, representative/guardian roles, age-appropriate notices, permission tests. |
| **Incidents and data breaches** | Detection, assessment, notification, and response processes exist. | Incident logs, timelines, role assignments, drills, notification evidence where applicable. |
| **AI, profiling, analytics** | Data and predictions are used for approved purposes with impact controls. | Data lineage, training sources, contestation measures, bias testing, appeal rights. |

**Sensitive data does not reside only in fields labeled "sensitive."** Combining fields, behavioral history, free-text fields, or inferred outputs can elevate impact. Audits must examine the consequences of data linkage as well as visibility in logs, reports, and data exports.

### Example end-to-end check of a deletion request

1. Select a valid deletion request within the audit period and verify the requester was appropriately authenticated.
2. Determine the data scope, purposes, mandatory retention rules, and valid exceptions; avoid assuming every deletion request means deleting all data.
3. Cross-check the ticket against the handling decision, timestamps, accountability, and response notification.
4. Trace jobs and outcomes in primary systems, search indexes, caches, queues, data warehouses, and relevant processors.
5. Check failed/errored tasks, retry mechanisms, vendor confirmations, and controls preventing deleted data from reappearing upon backup restoration.
6. Record distinctions between "job scheduled," "job succeeded," "data processed per policy," and "user notified."

One component may process a request properly in CRM while data persists in analytics. The audit must find the **root cause of workflow breaks**, rather than fixing one record and closing the finding.

## 10. How can automated checks help?

Automated rules assist in detecting recurring deviations: API schemas adding sensitive fields, new partners appearing, access permissions lasting too long, failed deletion jobs, expired data, missing consent metadata, or SDKs transmitting out-of-catalog data. They **do not replace assessments of legality, proportionality, or real-world impact on people**.

Example **illustrative** control specification, not the configuration of any standard audit tool:

```yaml
control_id: PRIV-RET-03
name: retention_expiry_verification
purpose: verify_deletion_of_records_past_approved_retention
scope:
  system: customer_profile_service
  data_class: personal_data
criteria:
  retention_policy_ref: RETENTION-CUSTOMER-01
checks:
  - expired_records_are_absent_or_have_approved_exception
  - deletion_job_failures_are_investigated
  - downstream_processors_are_accounted_for
frequency: weekly
owner_role: data_platform_owner
audit_evidence:
  - aggregated_expired_record_count
  - deletion_job_execution_summary
  - exception_register_reference
escalate_on:
  - confirmed_unapproved_expired_record
  - unavailable_evidence_for_critical_data_store
```

Codes `PRIV-RET-03` and `RETENTION-CUSTOMER-01` are examples only. Retention durations, exception handling, and alert levels must come from effective policies. It is unnecessary to export full lists of names, emails, or user IDs to count overdue records; queries can run in a protected environment returning aggregate counts with controlled verification.

A dashboard showing "0 overdue records" is only trustworthy if input data covers **every store in scope**, jobs are running, clocks are accurate, and the system can properly recognize exceptions. The audit must evaluate measurement quality, not just read the number.

## 11. Classifying and writing audit findings

A good **finding** clarifies the affected criterion, what was actually observed, the cause, the risk to individuals, and the corrective action. A reference structure includes:

| Component | Question |
|---|---|
| **Criteria** | Which requirement, source, version, and applicable scope? |
| **Condition** | What was observed, in which system, over what period, with what evidence? |
| **Cause** | Why did the deviation occur? Missing ownership, configuration, process, or testing? |
| **Effect / Risk** | What consequences could individuals face? Has it occurred or is it potential? |
| **Recommendation** | What needs to be fixed at the root cause, and what evidence testing is required? |
| **Owner / Due date** | Who is accountable, remediation milestones, dependencies, risk acceptance status? |

### Finding severity levels

| Illustrative level | Evaluation criteria |
|---|---|
| **Critical** | Signs of severe ongoing impact or failure of a key control requiring immediate response activation. |
| **High** | Significant deviation involving sensitive data, broad sharing, or high potential for harm; requires priority fix and close tracking. |
| **Medium** | Incomplete control or deviation with notable impact but more limited scope/consequences. |
| **Low** | Localized weakness or improvement opportunity currently assessed as low risk. |

These are **reference** levels, not a legal ranking table. Evaluation depends on consequence and likelihood, scale, sensitivity, exploitability, persistence, existing safeguards, and actual conditions. Small data volumes that directly endanger an individual's safety can still be severe.

### Example of a complete finding

**Finding ID:** `F-RET-002`  
**Criteria:** Retention schedule `RETENTION-CUSTOMER-01` mandates that analytics data be processed when its purpose/applicable period expires.  
**Condition:** Within the test sample, a set of expired test records was found remaining in the analytics warehouse; logs show the deletion job failed without alerting the owner.  
**Evidence:** Job ID, timestamps, aggregate count query results, and configuration version stored in the access-controlled audit repository.  
**Effect:** Data persists longer than necessary and could be accessed or used beyond the approved period; no evidence of unauthorized access was observed in this sample.  
**Suspected cause:** Missing status monitoring and retry/escalation mechanism; to be verified with the operations team.  
**Remediation:** Fix the job, review all related stores, add alerting/retries, restrict access, inspect downstream deletion flows, and add regression tests.  
**Owner / Due date:** Specified in the management response; finding closes only after verifying remediation evidence and testing an appropriate sample.

Do not use phrases like "violated the law" or "data was stolen" if the audit has not proven it and competent authorities/legal have not confirmed it. You can state "does not meet policy X criteria" or "risk of processing past the retention limit" with concrete evidence.

## 12. Reporting audit results

A good report must help recipients **understand what decisions are needed**, not just show a red/amber/green table.

### Suggested structure

1. **Executive summary:** key results, impact on individuals, remediation priorities, coverage level, and decision points.
2. **Objectives, scope, period, and criteria:** units, systems, purposes, referenced regulations/policies, and exclusions.
3. **Methodology and assurance level:** interviews, observations, sampling, testing, data sources, and limitations.
4. **Findings:** ID, condition, criteria, evidence, risk level, cause, remediation, owner, and due date.
5. **Controls operating well:** state the tested scope clearly; do not generalize to "everything is compliant."
6. **Auditee management response:** feedback, additional evidence, and remaining disagreements if any.
7. **Remediation and retest plan:** priorities, milestones, verification method, and accountable owners.
8. **Confidential appendix:** evidence catalog, reference IDs, and technical details restricted on a need-to-know basis.

Executive reporting can be summarized and highlight resource decisions. Technical appendices require access controls. If signs of an ongoing personal data incident are discovered, **activate the appropriate incident response process immediately** rather than waiting for the periodic audit report to finish.

### Sample remediation tracking table

| Finding | Risk | Owner | Remediation | Closure criteria | Status |
|---|---|---|---|---|---|
| `F-RET-002` | Expired data in analytics | Data Platform | Fix job, add alerts, scan downstream | Successful job logs, expired sample processed, retry test passes | In progress |
| `F-ACC-004` | Cross-profile reading in API | Backend Owner | Enforce per-object auth, negative tests | Attempt by A to read B denied, regression tests pass | Pending verification |
| `F-VEN-006` | Unclear subprocessors | Vendor Owner | Update register, inspect contracts and flows | Evidence of approved recipients, purposes, and permissions | Open |

Do not close a finding simply because a ticket moved to "Done." Closure conditions must be tied to **outcomes on the live system**, operating effectiveness, and evidence verified by an accountable reviewer.

## 13. Tracking remediation, risk acceptance, and retesting

An audit result only creates value when issues are addressed. The cycle should include:

```mermaid
flowchart LR
    A[Confirmed finding] --> B[Owner + plan + due date]
    B --> C[Remediate root cause]
    C --> D[Evidence and testing]
    D --> E{Retest meets criteria?}
    E -- No --> F[Reopen and apply additional fixes]
    F --> C
    E -- Yes --> G[Close finding and monitor continuity]
```

In some cases, an organization decides to **accept residual risk** after evaluating and weighing safeguards. The decision must have proper authority, rationale, scope, review expiration date, and appropriate compensating controls; it cannot legitimize failing to meet a mandatory obligation. If evidence is missing or remediation cannot yet occur, the status should accurately reflect that rather than defaulting to "resolved."

During retesting, assessors must verify both **remediation of current state** and **prevention of recurrence**. For example, manually deleting 20 expired records does not fix why the deletion job failed; the next scheduled run, failure alerts, and handling of copies must be tested.

## 14. Practical scenario: auditing an e-commerce application

**Context:** A shopping app provides ordering, delivery, and promotional notifications. Public documentation states location is collected only to help select a delivery address when users actively use that feature. The product team recently integrated an analytics SDK and added an "account deletion" feature.

### Step 1: Scope and hypotheses

The audit focuses on three flows: **location data**, **sharing with the analytics SDK**, and **account deletion request handling**. Auditors identify mobile systems, APIs, the SDK catalog, consent/preference tables, analytics warehouse, deletion jobs, caches, and recipients.

### Step 2: Gather evidence

- Inspect the location permission flow, notice text, SDK configuration, and actual outbound network traffic in a test environment.
- Compare approved location usage purposes against every receiving field and endpoint.
- Sample deletion requests across completed, failed, and exception statuses; trace status to backend and analytics stores.
- Inspect vendor contracts/confirmations regarding purposes, data types, retention limits, and deletion capabilities.

### Step 3: Illustrative findings

| Finding | Inspection evidence | Risk | Recommended remediation |
|---|---|---|---|
| SDK sends location when the user is not using the address feature. | Test traffic shows location fields outside permitted flows. | Collection/sharing beyond described purposes. | Disable automatic collection or reconfigure; review purposes, SDK, notices, and processing conditions. |
| Account delete button only deletes the primary profile. | Ticket closed while analytics copy still retains data. | Over-retention; data rights not fully fulfilled. | Add downstream deletion flow, error monitoring, and completion verification. |
| Privacy notice not updated with new recipient. | Displayed notice differs from active SDK catalog. | Lack of sharing transparency. | Review notice content, processing conditions, and new-integration review processes. |

These are **hypothetical scenarios for learning the process**, not conclusions about any specific product.

### Step 4: Formulate a properly bounded conclusion

The audit team can conclude: "Within the tested flows and samples, three controls related to location collection, notices, and data deletion did not meet the selected criteria," while stating untested gaps. Do not conclude that the entire system "violates all regulations" or definitely suffered a data breach without evidence.

### Step 5: Retest

After the product team fixes the SDK, updates documentation, and completes the deletion job, retest on the corresponding release, inspecting actual outbound data, new/old request samples, job alerts, and downstream processing evidence. Close only findings that meet criteria; monitor post-deployment trends.

## 15. Metrics for a privacy audit program

| Metric | Meaning | Interpretation notes |
|---|---|---|
| **High-risk object coverage** | Percentage of high-risk systems/flows audited within the cycle. | Requires a reliable processing catalog; missing systems must not count as covered. |
| **Findings by severity and control domain** | Helps identify systemic weaknesses in retention, access control, vendors, DSARs. | High finding counts do not inherently prove a company is worse if the audit is deeper. |
| **On-time remediation rate** | Measures accountability against approved risk deadlines. | Must not be gamed by arbitrarily shifting due dates. |
| **First-pass retest success rate** | Measures quality of fixes and evidence. | Requires consistent verification of closure criteria. |
| **Repeat finding rate** | Indicates root causes were not resolved or controls are fragile. | Distinguish new systems from recurring old defects. |
| **Evidence gaps** | Control areas inconclusive due to missing logs, records, or access scope. | Never turn "no evidence" into "passed." |
| **Critical deviation fix latency** | Time from detection to containment, remediation, and verification. | Separate reaction time from formal closure time. |

**Privacy audits do not aim to generate as many findings as possible.** Quality is judged by the ability to detect real risks, reduce harm to individuals, improve evidence trustworthiness, and prevent issues from recurring.

## 16. Common pitfalls

| Pitfall | Why it causes problems | How to fix |
|---|---|---|
| Asking only "Is there a policy?" | Having a document does not prove controls are followed. | Inspect records, configurations, live samples, and exceptions. |
| Testing only security vulnerabilities | Misses over-collection, improper purposes, missing notices, incomplete deletion. | Apply criteria across the entire data lifecycle. |
| Convenience sampling | Misses overdue cases, complaints, legacy systems, vulnerable groups. | Stratify by risk and document sample limitations. |
| Failing to map requirement sources | Findings sound subjective, hard to remediate or contest. | Link criteria to policies/laws/contracts and versions. |
| Collecting full real records as evidence | The audit itself creates a new personal data store and leak risk. | Prefer metadata, synthetic data, redacted samples, and access-controlled evidence stores. |
| Drawing conclusions broader than scope | Readers assume the entire system is certified safe. | State systems, period, methodology, and assurance level. |
| Ignoring root causes | Errors recur after patching one record. | Fix underlying processes, permissions, jobs, design, or monitoring. |
| Closing findings on verbal confirmation | Controls may remain unimplemented or fail in operations. | Perform independent retesting and retain evidence. |
| Treating privacy audit as one team's job | Product owners, engineering, and processors evade accountability. | Assign owners and accountability per control; track cross-functionally. |

## 17. Checklist for launching a privacy audit

- [ ] Defined objectives, scope, period, subject groups, data, environments, and exclusions.
- [ ] Documented audit criteria with sources, versions, effective dates, or applicable regulations.
- [ ] Prioritized systems/activities by impact on individuals, sensitivity, recipients, and change risk.
- [ ] Obtained reliable data flow maps and processing inventories; reviewed APIs, SDKs, logs, caches, exports, and vendors.
- [ ] Assigned competent audit personnel with appropriate independence/review mechanisms.
- [ ] Built a test program mapping control IDs, criteria, evidence, procedures, samples, and evaluation criteria.
- [ ] Evidence collection minimizes personal data; evidence repository is access-controlled and retention-managed.
- [ ] Tested both control design and operating effectiveness during the evaluation period.
- [ ] Sampling has rationale, documented selection method, and limits on extrapolating results.
- [ ] Findings include condition, criteria, evidence, cause, impact, priority, and accountable owner.
- [ ] Established a process to escalate severe ongoing issues immediately to incident response when needed.
- [ ] Report separates verified items, unknowns, and scope exclusions; sensitive appendices restricted to need-to-know.
- [ ] Defined root-cause remediation plans, milestones, verification methods, and independent retesting.
- [ ] Residual risks, disagreements, and authorized risk acceptance decisions are clearly documented.
- [ ] Scheduled re-audits based on risk and operational signals, not only after incidents.

### Self-check questions

1. How does a privacy audit differ from a PIA/DPIA in terms of core questions and timing?
2. Why is having a data deletion policy insufficient to conclude that a system fulfills deletion rights well?
3. When selecting 60 cases including many complaint and overdue cases, can the sample error rate be used to infer the error rate for all users? Why or why not?
4. What makes audit evidence more trustworthy than verbal confirmation?
5. Why must the privacy of the audit evidence repository itself be assessed?
6. What components should a finding have so the product team knows what to fix and auditors can verify the fix?
7. If signs of an ongoing data leak are discovered during an audit, which mechanism should handle it?

**A privacy audit is an evidence-backed feedback loop:** define requirements and scope, examine actual data processing practices, describe gaps, fix root causes, and verify controls truly operate effectively. Combined with Privacy by Design, PIA/DPIAs, continuous monitoring, and data subject rights processes, this activity helps organizations protect privacy in a demonstrable and continuously improving way.
