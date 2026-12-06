# Sharing Post-Incident Reports with Appropriate Detail and Scope

## Learning Objectives

After completing this lesson, learners will be able to:

1. Explain the purpose of post-incident reports and distinguish public reports, customer-specific reports, partner technical appendices, and internal postmortems.
2. Identify audience, intended use, service/tenant/time scope, and access rights before choosing content to share.
3. Present timeline, impact, response, recovery, root causes, and contributing factors matched to evidence; separate facts, inferences, hypotheses, and inconclusive items.
4. Select appropriate detail so recipients understand what happened, what was fixed, remaining risks, and next actions.
5. Protect personal data, customer secrets, credentials, security-sensitive details, contractual info, and third-party data when drafting reports.
6. Perform controlled redaction/minimization while preserving material meaning and avoiding using privacy protection to conceal relevant impact.
7. Establish technical, business, Security/Privacy, Legal/Compliance, and Comms review workflows; approve matching authority, version, audience, and channel.
8. Distribute reports securely, verify recipients, manage NDAs/access, versions, retention, corrections, and audit trails.
9. Handle post-incident inquiries, requests for deeper detail, and report updates when new findings alter conclusions.
10. Evaluate report quality, convert remediation into owned actions with acceptance criteria, and sustain blameless postmortems.

This lesson belongs to the **External Communications** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from detection, severity classification, and Incident Command organization through investigation, mitigation, and recovery verification; alongside emergency communications, blameless postmortems, runbook improvements, and response drills. This lesson focuses on **sharing post-incident reports with appropriate detail, scope, and access controls for each recipient group**.

> **Principle:** Reports must be honest about impact, what the organization knows, what remains inconclusive, and improvements underway. Detail varies by audience and access rights; material truth must never be distorted during summarization or redaction.

Service names, incident IDs, timestamps, metrics, customers, organizations, and examples in this lesson are **hypothetical for training**. Do not treat content as legal advice, data classification policy, or default disclosure commitments. Real notification obligations, sharing authority, retention periods, and approvals must follow contracts, applicable regulations, and organizational authority.

---

## 1. Why Share Post-Incident Reports?

During an incident, status updates focus on current state, impact, and user actions. After services stabilize, stakeholders need a more structured explanation:
- What happened?
- Who or which systems were affected?
- How did the organization detect and respond?
- What restored service?
- Which causes were confirmed?
- What remains unclear?
- What will change to reduce recurrence?

Post-incident reports help customers assess impact, partners adjust integrations, Support close remaining inquiries, and the organization learn. Well-crafted reports build clarity and trust by presenting facts, decisions, limits, and accountability systematically.

### 1.1. Post-Incident Reports Differ from Status Updates

| Artifact | Purpose | Typical content |
| --- | --- | --- |
| **Status update** | Timely state during active incident | Current impact, state, workaround, next update. |
| **Recovery notice** | Confirm recovered scope and open work | Recovery criteria, remaining work, customer guidance. |
| **Post-incident report** | Explain incident after sufficient evidence | Summary, impact, timeline, response, causes, remediation. |
| **Internal postmortem** | Internal learning and system fixes | Technical specifics, contributing factors, decision context, systemic actions. |
| **Regulatory/contractual notification** | Fulfill statutory/contractual obligations | Content, deadlines, recipients, format per dedicated authority. |

An external post-incident report can draw from postmortem findings, yet not every part of an internal postmortem is fit for external release.

### 1.2. A Report Is Not a Self-Defense Piece

Reports should not cherry-pick what went right or blame an individual, vendor, or customer. Their job is describing events, impact, response, evidence, and improvements.

Never downplay verified impact, dodge tough questions with vague phrasing, or present a flattering hypothesis as fact. Nor expose internal technical internals that fail to aid audience understanding while introducing risk.

### 1.3. Multiple Valid Versions Can Coexist

A public summary and a partner technical appendix may differ in depth while staying consistent across:
- Incident identity and timeframe.
- Verified impact scope.
- Recovery state.
- Causes/conclusions matched to evidence.
- Limitations and unknowns.
- Publicly committed remediation.
- Report timestamp and version.

## 2. Identify Audience, Purpose, and Scope Before Writing

Never start by asking "how long should the report be?" Start with "who needs this report to decide what?"

### 2.1. Common Audiences

| Audience | Purpose | Typically suitable detail |
| --- | --- | --- |
| Public/general users | Understand service disruption and current status | High-level impact, duration, recovery, broad improvements. |
| Affected customers | Understand impact to their service/tenant and remediation | Customer scope, relevant timeline, transaction/data follow-up, related fixes. |
| Enterprise/account stakeholders | Assess business continuity, obligations, follow-ups | Customer-specific impact, approved service commitments, owners, action dates. |
| Partner/API consumers | Tune integrations and handle related events/data | API/region, error semantics, callback/replay behavior, technical timeline/actions. |
| Internal engineering/ops | Technical learning and system hardening | Evidence, architecture, log references, decision context, detailed fixes. |
| Security/Privacy/Legal/Compliance | Assess specialist obligations and risk | Restricted details per role and dedicated processes. |
| Leadership/governance | Understand business impact, risk, ownership, investments | Executive summary, systemic causes, risk reduction, action tracking. |

### 2.2. Each Audience Needs Different Answers

- End users want to know whether they were affected and need to act.
- Enterprise buyers want affected tenants, workloads, and support commitments.
- Partners want API/event behavior and whether to alter retry/replay logic.
- Engineering needs deep evidence to eliminate causes.
- Leadership needs systemic risk visibility and mitigation progress.

Never send a sprawling technical deep-dive to all end users; nor send a generic summary to a partner needing integration adjustments.

### 2.3. Bounding Report Scope

State clearly:
- Incident ID/title.
- Service/component.
- Region/availability zone.
- Tenant/customer segment.
- User journey/API.
- Impact start and end timestamps.
- Analyzed time window.
- Out-of-scope parts.
- Segments lacking enough evidence to conclude.

Clear bounds prevent customers from reading a single-component report as covering the entire platform.

### 2.4. Distinguish Audience from Recipient

Audience is the group with need and access rights. Recipient is the specific person/organization receiving the file. Before sending, confirm each recipient belongs to the audience, holds contractual/access rights, and is cleared for any attached appendices.

## 3. Tiering Reports and Detail Levels

You can structure a multi-tier report package linked by shared incident ID and report version.

### 3.1. Report Tiers

| Tier | Name | Content |
| --- | --- | --- |
| **Tier 1** | Public summary | Event overview, verified impact, timeframe, recovery, lessons, suitable improvements. |
| **Tier 2** | Customer-specific report | Tenant/customer scope, business impact, relevant timeline, case follow-ups, related fixes. |
| **Tier 3** | Partner technical appendix | API/region, event delivery, retry/replay semantics, sharable interface behavior/actions. |
| **Tier 4** | Internal postmortem | Technical details, evidence, decision context, hypotheses, architecture, internal actions. |
| **Specialized annex** | Security/Privacy/Legal/Regulatory | Restricted content controlled by corresponding functions and authorities. |

Not every incident needs all tiers. Produce only tiers serving real needs and obligations.

### 3.2. Public Summary

Should include:
- Plain-language incident summary.
- Affected services/regions/user journeys.
- Grounded impact timeframe.
- Verified impact and data limits.
- High-level detection and response.
- Recovery scope.
- Publishable improvements.
- Any remaining user instructions or support links.

Exclude credentials, sensitive topology, exploit details, personal data, and tenant-specific records.

### 3.3. Customer-Specific Report

May add:
- Specific tenant and services.
- Verified customer impact.
- Timeline of events affecting that tenant.
- Transaction/case follow-ups via safe references.
- Relevant workarounds and recovery.
- Customer-relevant remediation.
- Owners and next updates.
- Data limitations where full conclusions are unavailable.

Share tenant data strictly with verified, authorized contacts.

### 3.4. Partner Technical Appendix

May add:
- API/endpoint/version/region.
- Error behavior and timing.
- Event/webhook delivery impact.
- Queue/backlog or ordering effects.
- Approved retry/backoff/idempotency guidance.
- Interface changes and preventive actions.
- Sufficient validation evidence for partner adjustments.

Exclude internal secrets, private topology, other partners' data, or exploitable details.

### 3.5. Internal Postmortem

Internal docs may include:
- Detailed timelines and source references.
- Architecture/dependency maps.
- Alert, trace, log, and change links.
- Tested hypotheses and results.
- Decision context and coordination gaps.
- Contributing factors.
- Systemic remediation and owners.
- Role-restricted sections.

Internal access still follows need-to-know; "internal" does not automatically mean company-wide readable.

## 4. Choosing Content: Fixed Core vs. Audience-Specific

Consistent structure makes reports easy to read and compare across incidents.

### 4.1. Suggested Report Outline

1. **Title and metadata:** incident ID, report version, date, authoring owner, audience classification.
2. **Executive summary:** what happened, primary impact, current state.
3. **Scope:** services/components/regions/tenants/user journeys and bounds.
4. **Customer impact:** symptoms, duration, extent, data/transaction implications.
5. **Timeline:** detection, declaration, mitigation, recovery, follow-up.
6. **Response:** key roles, decisions, and main actions.
7. **Cause and contributing factors:** confirmed root cause if any, contributing factors, uncertainty.
8. **Recovery and validation:** criteria, evidence, scope.
9. **Remaining work:** backlog, reconciliation, customer cases, partner/security follow-up.
10. **Corrective/preventive actions:** action, owner, due date/status/acceptance criteria.
11. **Lessons learned:** what the organization is changing.
12. **Contact and references:** public sources, account contacts, support channels.

Not every report needs every heading. Omit inapplicable sections or mark "not applicable / insufficient basis" instead of leaving confusing blanks.

### 4.2. Executive Summary Must Stand Alone

Readers scanning only the opening should grasp:
- Which service was impacted.
- Primary impact.
- Timeframe.
- Current service status.
- Open remaining work.
- What the organization did/is doing to lower risk.

Never force readers to hunt through technical sections to piece these together.

### 4.3. Do Not Dump Raw Timelines as the Whole Report

Timelines provide evidence, yet reports must explain connections:
- Which signal triggered response.
- Why key decisions were chosen.
- Which actions helped.
- What slowed recovery.
- Which moments hit users.

Push granular timelines into appendices when audiences need them; keep the main body focused on meaningful milestones.

## 5. Presenting Impact Accurately with Explicit Bounds

Impact is what customers care about most. State verified figures, measurement methods, and data limits.

### 5.1. Impact Dimensions

- Availability: unable to access or complete journeys.
- Performance: degraded latency or throughput.
- Correctness: inaccurate or inconsistent business results.
- Data: lost, delayed, missing, stale, or duplicated.
- Security/privacy: security/data events if confirmed and cleared for disclosure.
- Financial/operational: disrupted transactions, reporting, order handling, or workflows.
- Customer effort: retries, support tickets, or manual workarounds.

### 5.2. Separate Metrics from Affected Users

Spiking API error rates do not directly reveal affected customer counts. Support ticket counts do not represent the full user base. State estimation methods and limits.

Examples:
- "During window X, telemetry recorded Y% failed requests on route Z."
- "The count of tenants experiencing at least one failed request is under reconciliation."
- "The full count of transactions with uncertain final outcomes cannot yet be determined."

Never turn request counts into unique customer counts without matching measurements.

### 5.3. Use Ranges and Qualifiers Properly

When exact counts are unavailable, use "estimated," "at least," "within telemetry scope," "under reconciliation," or method-backed ranges. Never use qualifiers to obscure a verified material impact.

### 5.4. Mention Unaffected Parts When Evidenced

Stating "Web Checkout was unaffected during window X" helps if verified across the right scope—never inferred from missing alerts or tickets. Cite sources, coverage, and verification timing.

## 6. Timeline: Meaningful Milestones and Timezones

Timelines must clarify incident progression without exposing every internal shell command.

### 6.1. Common Milestones

- First observed signal.
- Alert/first report.
- Incident declared and severity assigned.
- Customer impact confirmed.
- IC/roles established.
- Mitigation started/completed.
- Recovery criteria reached.
- Stable monitoring completed.
- Incident status changed.
- Follow-up workstreams transferred/closed.

### 6.2. Distinguish Timestamp Types

- When the event actually started.
- When systems detected it.
- When on-call received alerts.
- When the organization confirmed impact.
- When notices published.
- When recovery criteria passed.
- When follow-up workstreams closed.

If an event began at 09:00 and was detected at 09:12, do not write "detected at 09:00" if evidence only backs the onset time.

### 6.3. Standardize Timezones

Keep UTC as canonical storage per policy; when sharing with audiences, write timezone and date clearly. Avoid "Monday morning" or "end of day" for multi-region readers.

### 6.4. Timeline Table Example

| Time (UTC) | Event | Evidence/owner | Relevance |
| --- | --- | --- | --- |
| 02:10 | First alert on Checkout timeouts | Monitoring event | Detection |
| 02:18 | Incident declared | Incident record | Coordination |
| 02:25 | Mobile scope confirmed | Synthetics + service owner | Impact |
| 02:42 | Traffic shift started | Change record | Mitigation |
| 03:05 | Web flow meets recovery criteria | E2E checks | Partial recovery |
| 03:30 | Mobile remains under validation | Synthetic results | Remaining impact |
| 04:10 | Incident state changed per policy | IC decision | Status |
| 04:30 | Reconciliation transferred to owner | Follow-up record | Post-incident work |

Illustrative timestamps only. Real timelines trace every entry to sources and timezones.

## 7. Root Causes, Contributing Factors, and Unknowns

Few incidents have a single tidy root cause. Honest reports separate confirmed mechanisms from open questions.

### 7.1. Four Conclusion Categories

| Type | Meaning | Phrasing |
| --- | --- | --- |
| **Confirmed root cause** | Primary mechanism proven by evidence | "Analysis confirmed…" |
| **Contributing factor** | Condition raising likelihood/impact or slowing recovery | "A contributing factor was…" |
| **Hypothesis under investigation** | Unproven hypothesis | "Teams are evaluating whether…" |
| **Unknown/undetermined** | Cannot yet conclude | "There is currently insufficient evidence to confirm…" |

Never force a hypothesis into root cause just to look decisive.

### 7.2. Systemic, Blameless Analysis

Ask:
- Which controls allowed the fault through?
- Why did alerts/monitoring detect slowly?
- What conditions or info did runbooks miss?
- Where did dependency/ownership blind spots sit?
- What information shaped decisions at the time?
- Did tooling/permissions/handoffs slow response?
- Why did tests or deploy guards miss it?
- Did organizational/capacity factors contribute?

Avoid conclusions like "engineer X forgot…". Describe systemic conditions, mechanisms, and control gaps.

### 7.3. Tailor Cause Depth by Audience

Public summaries describe mechanisms broadly. Partner technical appendices cover interface behavior. Internal postmortems keep architecture and trace links. If details could aid exploitation or leak secrets, obtain Security review and abstract appropriately.

### 7.4. Sharing Reports Before Root Cause Finishes

Release a preliminary report clearly labeled as such:
- State it is a preliminary report.
- Record verified facts.
- State root cause remains under investigation.
- Name ongoing investigation and owner.
- Give milestone or conditions for final report.
- Avoid definitive cause claims.

## 8. Response and Recovery: What to Report?

Reports should show how teams responded and why mitigations were picked, matched to audience.

### 8.1. Response Details

- Incident declaration and coordination.
- Primary workstreams/roles.
- Chosen mitigations and goals.
- Post-mitigation verification steps.
- Key decisions and trade-offs.
- Necessary handoffs/escalations.
- Comms cadence and user guidance.

Skip raw shell commands, hostnames, chat logs, and individual operator keystrokes in public copy.

### 8.2. Tie Recovery to Criteria

State:
- Which services/components recovered.
- Region/client/tenant scope.
- Check types passed.
- Recovery timestamp.
- Stability window if policy defines one.
- Open remaining work.
- Confirming role.

Never write "all systems operational" while a segment or data task still affects customers.

### 8.3. Separate Recovery from Follow-Ups

For instance:
- Checkout Web recovered.
- Mobile recovered afterward.
- Transaction reconciliation continues.
- Partner callback backlog has a dedicated owner.
- Postmortem and preventive actions stay open.

State each item's status clearly instead of hiding them behind "incident resolved."

## 9. Remediation: Turning Lessons into Verifiable Actions

Saying "we will improve monitoring" is empty. Each action needs an outcome, owner, due date, dependencies, and acceptance criteria.

### 9.1. Remediation Categories

- **Immediate containment:** reduce current risk.
- **Corrective action:** fix underlying fault mechanism.
- **Detection improvement:** catch issues sooner.
- **Response improvement:** runbooks, paging, ownership, tooling.
- **Resilience improvement:** redundancy, capacity, isolation, graceful degradation.
- **Data/customer remediation:** reconciliation, repair, customer follow-up.
- **Governance/training:** policy, reviews, drills, communications.

### 9.2. Verifiable Action Item Model

| Field | Example |
| --- | --- |
| Action ID | ACT-042 |
| Finding | Mobile timeouts went undetected early in one segment |
| Action | Add synthetic coverage for corresponding flow |
| Owner | Service Reliability Lead |
| Due date | Agreed target date |
| Priority | Per risk policy |
| Acceptance criteria | Test coverage, alert routing, and runbook links verified |
| Status | Planned/In progress/Done/Verified |
| Evidence | PR, dashboard, drill result, or sign-off |

### 9.3. Distinguish Done from Verified

- **Planned:** agreed to execute.
- **In progress:** underway.
- **Done:** implementer marked work complete.
- **Verified:** acceptance criteria tested and proven.
- **Deferred/Accepted risk:** formal decision with authority and rationale.
- **Cancelled:** justified and approved.

Never announce "permanently fixed" just because an engineering ticket flipped to Done.

### 9.4. Sharing Action Items by Audience

Public reports share improvement themes and publicly committed actions. Customer reports highlight remediation relevant to their service and update clocks. Partner appendices cover interface changes. Internal reports track full owners, dependencies, and verification evidence.

Never promise external due dates without owner and authority confirmation.

## 10. Data Classification Before Sharing

Reports blend sensitivity levels. Classify every paragraph, table, screenshot, log snippet, and appendix before sharing externally.

### 10.1. Reference Classification Tiers

| Tier | Example | Handling |
| --- | --- | --- |
| **Public** | Service name, impact summary, approved timeline, high-level fixes | Publishable broadly post-approval. |
| **Customer-confidential** | Tenant scope, contract impact, customer references | Send strictly to authenticated, authorized contacts. |
| **Partner-confidential** | Interface behavior, partner event IDs, integration details | Share strictly with exact partner within contract scope. |
| **Internal** | Detailed architecture, ops notes, internal ticket links | Restrict by role/need-to-know. |
| **Restricted/security-sensitive** | Secrets, exploit paths, vulnerability details, investigation indicators | Exclude from routine reports; Security owner governs handling. |
| **Personal data** | Names, emails, IPs, account IDs, identifiable transaction references | Minimize, redact, or restrict to authorized channels/authorities. |

Reference model only; follow official organizational classification policy.

### 10.2. Watch for Indirect Re-Identification

A log stripped of names yet keeping exact timestamps, tenant codes, IPs, and transaction IDs can still identify people or customers. Assess combined fields, not single columns.

### 10.3. Scrub Sensitive Details from Images

Screenshots, charts, console captures, and attachments often leak:
- User emails/names.
- Account/tenant IDs.
- Tokens in URLs/headers.
- Internal hostnames/IPs.
- Queries holding personal data.
- Background browser tabs or desktop alerts.

Inspect visuals, file metadata, and hidden text before attaching.

## 11. Redaction and Minimization Without Distorting Truth

Redaction cuts exposure, yet sloppy redaction can mislead readers about impact or response.

### 11.1. Minimization Rules

- Include only data needed for the audience to understand and decide.
- Aggregate when individual records aren't necessary.
- Swap sensitive IDs for controlled references.
- Strip credentials and secrets completely.
- Separate restricted appendices from public reports.
- Preserve material timeframes, scopes, and impact severity.
- Note when privacy/security redactions occurred if omission affects reading.

### 11.2. Redaction Must Not Erase Impact

Do not delete an entire transaction impact section merely because raw logs hold transaction IDs. Replace IDs with verified aggregate numbers or scoped descriptions, directing individual lookups to authenticated support.

### 11.3. Redaction Note Template

```text
[REPORT NOTE]
Certain tenant and transaction identifiers have been omitted from
this shared version to protect customer confidentiality. Verified
impact scope and conclusions are preserved at an aggregate level.
Authorized customers needing dedicated details may contact their
account representative via authenticated channels.
```

Use only with matching workflows and sharing rights. Never hide behind redaction notes to omit material impact.

### 11.4. Preserve Controlled Originals

Store source/internal evidence per retention/access policy. Track versions, editors, reviewers, and approvals on redacted outputs. Never overwrite originals or break auditability.

## 12. Security-Sensitive Details and Responsible Disclosure

Reports may touch vulnerabilities, abuse patterns, or configs. Details useful internally can create risk if broadcast broadly.

### 12.1. Content Requiring Specialist Review

- Exploit paths or reproduction steps.
- Unpatched vulnerabilities or undeployed mitigations.
- Credentials, keys, certificates, tokens.
- Internal topology, private endpoints, firewall rules.
- Detection gaps showing how to evade monitoring.
- Ongoing security investigations.
- Indicators affecting active investigations.
- Third-party vulnerability details.

### 12.2. Share on a Need-to-Know Basis

Public reports can state broadly that controls were hardened. Customers/partners may need targeted technical guidance to protect integrations, cleared by Security owners, verified recipients, and secure channels. Internal postmortems hold restricted details for cleared staff.

### 12.3. Never Conceal Notification Obligations

If personal data, security incidents, or statutory notification triggers apply, route to Security/Privacy/Legal/Compliance authorities immediately. Never self-declare "no notice needed" or delay obligations by relabeling a report.

## 13. Public Reports vs. Contractual Reports

A customer contract may entitle them to deeper reporting, yet never entitles them to raw internal records or other customers' data.

### 13.1. Checking Sharing Rights

- Does the contract/SOW specify post-incident reports?
- What deadlines and formats apply?
- Who are authorized contacts?
- Do NDA/confidentiality clauses apply?
- Are security incident notification rules triggered?
- Are they entitled to root cause, remediation plans, or evidence?
- Are third-party details restricted?
- Are language/timezone formats required?
- Who holds internal approval authority?

Account Managers never interpret contracts alone—consult Legal/Account/Service Owners as needed.

### 13.2. Never Reuse One Private Report Across Customers

Keep a shared core plus customer-specific appendices. Every appendix must match exact tenant, impact, recipients, and permissions. Never let Customer A's name or metrics slip into Customer B's report.

### 13.3. When Details Cannot Be Shared

Explain appropriately:
- Detail is restricted or involves third-party info.
- Organization can provide verified high-level conclusions.
- Explain formal request process if an authorized path exists.
- Never promise future sharing lacking approval.

## 14. Pre-Release Review and Approval

Post-incident reports carry root-cause claims, remediation pledges, contractual statements, and sensitive data. Use an owned review workflow.

### 14.1. Review Layers

| Reviewer | Responsibility |
| --- | --- |
| Incident/Service Owner | Confirms scope, state, recovery, and incident timeline. |
| Technical Lead/SRE | Verifies technical cause, response, and evidence. |
| Business/Data Owner | Confirms transactions, customer impact, data accuracy. |
| Security/Privacy | Evaluates security details, personal data, disclosure risks. |
| Legal/Compliance | Reviews obligations, contracts, and statutory content as needed. |
| Comms | Readability, tone, audience fit, consistency, public claims. |
| Account/Partner Owner | Customer scope, relationship pledges, recipients. |
| Approver | Authorizes matching authority, version, and channel. |

Not every report needs every reviewer—select by content/risk and policy, locking one clear final approver.

### 14.2. Review Workflow

1. Author drafts from qualified evidence and internal postmortem.
2. Tag audience classification and proposed recipients.
3. Technical/business owners verify facts, timeline, impact, and actions.
4. Security/Privacy/Legal vet domain sections.
5. Comms checks readability, consistency, and certainty.
6. Account/Partner owners verify recipients/scope if applicable.
7. Approver signs off exact version.
8. Publisher verifies channel, access permissions, and attachments.
9. Scribe logs approval record and distributed version.

### 14.3. Approvals Are Not Generic Checkmarks

Record:
- Approver and authority.
- Report ID/version.
- Audience/recipient class.
- Permitted appendices.
- Date and time.
- Conditions or limitations.
- Whether post-approval edits invalidate approval.

If scope or conclusions shift materially, prior approval becomes invalid.

## 15. Versioning, Preliminary Reports, and Final Reports

Customers sometimes need reports before every detail is settled. Release clearly labeled preliminary reports followed by final reports or addenda.

### 15.1. Report States

- **Draft:** in writing.
- **In review:** under verification/review.
- **Approved:** cleared for specific audience.
- **Preliminary:** interim release containing open questions.
- **Final:** scoped conclusions verified.
- **Addendum:** new facts appended post-final.
- **Corrected:** fixes factual/scope/wording errors.
- **Superseded:** replaced by newer version.
- **Withdrawn:** pulled by authorized decision.

### 15.2. Preliminary Reports

Should state:
- Why an interim report is issued.
- Verified facts.
- Which root cause or impact details remain open.
- Which sections will update later.
- Owner and milestone/conditions for the final report.
- Contact path for customer-specific help.

Never label a preliminary report as final or bury inconclusive status in footnotes.

### 15.3. Final Report Does Not Mean All Actions Finished

Final means event analysis within scope is ready to publish; remediation tickets may stay In progress. State action statuses clearly and where updates track.

### 15.4. When an Addendum or Correction Is Required

- New findings change impact/cause.
- Metrics get recalibrated.
- Prior conclusions fail validation.
- Remediation actions change or cancel.
- Recipients catch valid errors.
- Redaction obscured key meaning needing clarification.

Keep old versions with change logs. Never silently swap files already distributed.

## 16. Secure Distribution and Recipient Management

An accurate report still causes incidents if misdirected or over-permissioned.

### 16.1. Pre-Distribution Checks

- Confirm organization legal entity names.
- Verify emails/contacts via CRM or approved directories.
- Verify recipients hold access rights for report/appendices.
- Check To/CC/BCC and mailing lists.
- Verify share links/attachments and ACLs.
- Check link expiration settings if used.
- Never use public links for customer-confidential reports.
- Confirm version and approval match.

### 16.2. Distribution Channels

Use customer portals, secure file exchange, or channels approved for the report's classification tier. Email suits some tiers yet is not automatically safe for every appendix.

Never put secrets, personal data, or restricted evidence in uncontrolled links or public chat.

### 16.3. Delivery, Access, and Acknowledgement

Separate:
- Sent: dispatched.
- Delivered: provider confirmed delivery.
- Accessed: recipient opened/downloaded where logged.
- Acknowledged: recipient confirmed receipt.
- Accepted/Reviewed: recipient responded per workflow.

Never equate "sent" with "customer read and agreed."

### 16.4. Distribution Record Example

```yaml
report_id: PIR-INC-20260416-0042
version: 2
classification: CUSTOMER_CONFIDENTIAL
audience: "Affected enterprise customer"
scope: "Tenant-specific Checkout impact"
approved_at: "2026-04-20T08:00:00Z"
approver: "<authorized-approver>"
distribution:
  channel: "Approved customer portal"
  recipient_group: "<verified-customer-contacts>"
  sent_at: "2026-04-20T08:15:00Z"
  delivery_state: DELIVERED
  acknowledgement_state: PENDING
access_review:
  expiry: "<policy-defined>"
  owner: "<account-owner>"
```

Illustrative example only. Never store real identifying customer data in training materials.

## 17. Retention, Access Reviews, and Revocation

Post-incident reports serve audit and contractual needs yet require access hygiene and defined retention.

### 17.1. Retention Follows Policy, Not Guesswork

Clarify:
- Which copy is canonical.
- Where source evidence resides.
- Retention period per policy/contracts/law.
- Any legal or investigation holds.
- Who holds read/download/share permissions.
- When access reviews occur.
- How drafts and superseded copies are handled.

Never invent retention windows. Escalate unclear cases to Records/Legal/Compliance owners.

### 17.2. Revoking Access

When share links expire, contacts change roles, or contracts end, review permissions per policy. Note that revoking links never deletes copies recipients already downloaded—factor that limitation into sharing decisions and agreements.

### 17.3. Never Delete Audit Trails

If a report went out in error, revoke access where possible while retaining full distribution audits: what went out, to whom, when, and remediation steps per retention policy. Never erase history to hide mistakes.

## 18. Public Report Structure Template

Short public post-incident report template. Replace bracketed placeholders strictly with verified, approved facts.

```markdown
# Post-Incident Report: <service/journey>

**Incident reference:** <public incident ID>  
**Report version:** <version>  
**Published date:** <date/time/timezone>  
**Scope:** <service/component/region/user journey>

## Summary

During <time window>, some users may have experienced
<verified symptoms>. Impact was confirmed within <scope>.
The service <recovery state> as of <time>, verified against
<high-level validation criteria>.

## Impact

- Service/journey: <scope>
- Impact duration: <verified window>
- Symptoms: <verified impact>
- Data limitations: <known limitations>

## What Happened

<Summary timeline covering detection, response, mitigation, and recovery.>

## Response and Recovery

<Main mitigation steps and appropriate recovery verification summary.>

## Cause and Contributing Factors

<Confirmed root cause if verified; otherwise explicitly note ongoing investigation.>

## Ongoing Follow-Up

<Remaining customer-impacting work, owners/contacts, and next update if any.>

## Improvements

<Publishable actions, statuses, and how progress can be tracked.>

## Contact

<Official support/account channel>
```

### 18.1. Public Report Verification

- Zero tenant/customer-specific details.
- Zero PII, secrets, or internal endpoints.
- Evidenced impact and timeframes.
- Root cause stays within verified bounds.
- Planned remediation never phrased as completed.
- Includes contact and guidance for affected users.

## 19. Customer-Specific Report Template

Customer reports explain their exact scope and what they need to stay operational.

```markdown
# Incident Report for <customer>

**Incident reference:** <incident ID>  
**Report version:** <version>  
**Classification:** Customer Confidential  
**Recipient:** <verified contact/group>  
**Tenant/service scope:** <verified scope>

## Summary

<How the incident affected the tenant/customer, over what window,
current status, and ongoing work.>

## Impact to Your Environment

- Service/component: <scope>
- User journey/workload: <scope>
- Time window: <verified timestamps>
- Impact: <confirmed customer-specific impact>
- Data/transaction status: <confirmed state and limitations>

## Relevant Timeline

<Milestones relevant to this tenant/customer only, with clear timezones.>

## Response and Recovery

<Mitigations, recovery criteria, and confirmation within customer scope.>

## Open Items

| Workstream | Status | Owner/contact | Next update |
| --- | --- | --- | --- |
| <item> | <state> | <role/contact> | <time> |

## Related Improvements

<Approved actions, owners, and states. No unverified commitments.>

## Support

<Secure support/account contact>
```

### 19.1. Customer-Specific Appendices

Place transaction references, filtered logs, or tenant evidence in restricted appendices with dedicated recipient lists and ACLs. Never attach full raw internal logs merely because a customer asks for "all evidence."

## 20. Partner Technical Appendix Template

Partners often need interface specifics to evaluate retries, event delivery, and integration changes.

```markdown
# Technical Appendix: <service/API incident>

**Incident reference:** <ID>  
**Version:** <version>  
**Partner audience:** <verified partner contacts>  
**Scope:** <API/version/region/event type>

## Interface Impact

<Verified endpoint/event/API behavior.>

## Timeline

<UTC timestamps, observed behavior, mitigation, and recovery.>

## Delivery/Data Semantics

<Verified queue, callback, ordering, idempotency/replay implications.>

## Partner Actions

<Strictly actions approved by Partner/API owners.>

## Corrective Actions

<Interface-related changes, owners, states, and effective versions.>

## Open Items

<Backlog, reconciliation, tests, or partner follow-ups.>

## Contact and Version

<Technical owner, secure channel, report version.>
```

Omit secrets, credentials, private topology, and other partners' data. Route vulnerability specifics to Security-controlled workflows.

## 21. Internal Postmortem Outline Template

Internal postmortems need depth to harden systems while obeying access controls.

```markdown
# Internal Postmortem: <incident title>

**Incident ID:** <ID>  
**Owner:** <incident/postmortem owner>  
**Classification:** Internal / Restricted  
**Review date:** <date>

## Executive summary

## Scope and customer impact

## Detection and alerting

## Detailed timeline and evidence references

## Response coordination and decision context

## Mitigation and recovery validation

## Root cause and contributing factors

## What went well / what was difficult

## Unknowns and limitations

## Corrective and preventive actions

| Action | Owner | Due date | Acceptance criteria | State |
| --- | --- | --- | --- | --- |

## Lessons and runbook changes

## Follow-up and review
```

Internal docs retain deeper technical evidence and decision context; read permissions still follow role and need-to-know.

## 22. Responding to Requests for Deeper Detail

Customers may request raw logs, root-cause specifics, security assessments, transaction lists, or remediation proof. Never answer yes/no automatically; classify requested material and check rights.

### 22.1. Request Handling Workflow

1. Verify requester and organization.
2. Clarify purpose and exact items requested.
3. Classify data types and sensitivity tiers.
4. Check contracts/NDAs/notification rules.
5. Consult technical, Security/Privacy, Legal, or Data owners.
6. Propose suitable aggregates, redacted extracts, or restricted appendices.
7. Identify approver and secure delivery channel.
8. Log request, decision, recipients, version, and dispatch.
9. If declining, explain limits and offer permitted alternatives.

### 22.2. Holding Template While Reviewing

```text
Thank you for requesting additional information. We are reviewing
the requested details to determine what can be shared safely within
your authorized scope. We can provide the impact summary and verified
conclusions first; specific logs or identifying records require separate
access and sharing-scope review. Your representative will update you on
this request at <time/timezone>.
```

Never promise restricted documents before approval.

### 22.3. Helpful Partial-Decline Template

```text
Certain raw logs and configuration details contain security-sensitive
information or data belonging to other parties, so we cannot share them
verbatim through this channel. We can provide verified conclusions,
the timeline relevant to your environment, and applicable remediation.
If you require additional evidence for a specific purpose, please share
that scope so we can review through our formal sharing process.
```

## 23. Corrections, Addenda, and Updated Reports

Published reports may need updates as new data arrives or mistakes surface. Separate corrections from addenda.

### 23.1. Correction

Use when the prior report stated wrong facts, scope, metrics, or wording:
- Identify recipients who received the flawed version.
- Assess whether they acted on it.
- Create a corrected version.
- Explain what changed and why appropriately.
- Send to all affected recipients/audiences.
- Update portals and records.
- Keep prior versions in history per policy.

### 23.2. Addendum

Use when the prior report was accurate within its release scope, yet new info arrives:
- Root cause later confirmed.
- Reconciliation completed.
- Remediation verified.
- Impact scope updated.
- Additional lessons or follow-ups identified.

Never rewrite history to make new findings look known from day one.

### 23.3. Addendum Template

```text
[POST-INCIDENT REPORT ADDENDUM]
This addendum links to report <ID/version> published on <date>.
Following additional verification, teams confirmed <new approved finding>.
This supplements the scope described earlier and leaves other facts
unchanged except as noted here: <changes>. Remaining open follow-ups:
<items/owners/next update>.
```

## 24. End-to-End Scenario: Checkout APAC and Multiple Audiences

**Simulated** context: Checkout Mobile APAC timed out. Web Checkout recovered earlier; some unclear transactions require reconciliation; partner callback backlog persists. Confirmed root cause was a dependency change slowing a request subset, while alert coverage contributing factors remain under review.

### 24.1. Audiences and Report Package

| Audience | Document | Scope |
| --- | --- | --- |
| Public | Public post-incident summary | Checkout APAC, aggregate impact, timeline, high-level fixes. |
| Enterprise customer A | Customer-specific report | Tenant A and permitted transaction references. |
| Partner P1 | Technical appendix | Callback/API behavior and partner backlog. |
| Internal SRE | Full postmortem | Dependencies, traces, change records, detection gaps. |
| Security/Privacy | Restricted review | Only relevant parts if data implications arise. |

### 24.2. Shared Facts

- Incident start and end per verified timestamps.
- Web and Mobile recovered at different times.
- Some transactions require reconciliation.
- Partner callback backlog carries its own owner.
- Root cause confirmed within defined scope.
- Alert coverage remains under review as a contributing factor, not final conclusion.
- Remediation actions carry individual statuses.

### 24.3. Prohibited Actions

- Putting Tenant A transaction IDs into public reports.
- Saying all transactions succeeded or failed.
- Calling alert coverage root cause before concluding.
- Sending raw traces to partners exposing internal topology/other customers.
- Claiming remediation finished when merely Planned.
- Sending one identical report to all recipients ignoring permissions.

### 24.4. Expected Outcome

Every audience understands the incident within relevant bounds, receives fitting evidence, and knows what stays open. Reports differ in depth while preserving one shared truth traceable to canonical briefs/versions.

## 25. Counter-Scenario: Request for Raw Logs and Security Details

An enterprise customer demands full raw logs, IP addresses, account identifiers, and vulnerability reproduction steps post-incident.

### 25.1. Analysis

Such extracts may expose other customers, personal data, security-sensitive details, or exploit vectors. Never ship raw files merely because the buyer is enterprise or signed an NDA.

### 25.2. Handling

1. Account Manager verifies requester, contract, and purpose.
2. Security/Privacy/Data owners classify each evidence item.
3. Engineers filter logs strictly to that tenant.
4. Prepare approved aggregate/redacted extract or secure appendix.
5. Legal/Compliance reviews if obligations require.
6. Approver confirms recipients and channel.
7. Record report version, access, and retention.
8. If partially declining, share verified conclusions and explain bounds.

### 25.3. Pitfalls to Avoid

- Sharing multi-tenant mixed logs.
- Leaving credentials or tokens in appendices.
- Giving exploit steps to unauthorized recipients.
- Claiming zero data exposure without conclusions.
- Using redaction to hide verified impact.

## 26. Counter-Scenario: Root Cause Open While Customer Needs a Report

A customer faces an internal deadline demanding a report while root cause investigation continues. Impact and timeline already have solid evidence.

### 26.1. What a Preliminary Report Can Deliver

- Verified impact and scope.
- Detection/response/recovery timeline.
- Actions executed.
- Current state.
- Open root cause status.
- Follow-ups and owners.
- Timing or conditions for final/addendum.

### 26.2. Preliminary Statement Template

```text
This is a preliminary report for incident <ID>. Impact scope and
timeline herein are verified against currently available data.
Root cause analysis continues; we have not yet reached final
conclusions on contributing factors. This report will be updated
once review completes or sufficient new evidence is ready to share.
```

Never withhold verified impact solely because RCA isn't done; never insert speculative causes into preliminary reports.

## 27. Common Anti-Patterns

| Anti-pattern | Risk | Better practice |
| --- | --- | --- |
| Sending full internal postmortem to everyone | Leaks data, secrets, topology, third-party info | Build audience-fit variants from shared facts. |
| Vague public summary | Customers miss impact and follow-ups | State scope, timeframe, recovery, bounds. |
| Over-summarizing away material impact | Minimizes reality | Preserve material impact; explain redactions. |
| Promoting hypotheses as root cause | Wrong conclusions and lost credibility | Tag certainty levels and owners. |
| Timelines missing timezones | Readers misread sequences/times | Standardize timestamps and timezones. |
| Converting request counts to customer counts | Wrong figures | State exact metric and method separately. |
| Blaming an individual | Fails to harden systems | Analyze conditions and control gaps. |
| Saying action finished when Planned | Broken pledges | Distinguish Planned, Done, Verified. |
| Failing to separate customer/partner data | Cross-tenant leaks | Scoped, recipient-specific appendices. |
| Sharing private reports via public links | Unauthorized access | Secure distribution and access reviews. |
| Omitting versions/approvals | Unauditable trail | Log report ID, version, approver, recipients. |
| Silently editing distributed reports | Recipients keep stale copy | Versioned corrections/addenda with history. |
| Omitting preliminary labels | Readers mistake hypotheses for final | Mark Preliminary and open questions explicitly. |
| Using redaction to dodge questions | Erodes transparency | Explain limits and offer safe alternatives. |
| Promising unapproved remediation deadlines | Unowned commitments | Confirm authority and acceptance criteria. |

## 28. Pre-Sharing Report Checklist

**Audience and scope:**

- [ ] Purpose and readers defined.
- [ ] Incident ID, service, component, region, tenant scope explicit.
- [ ] Report tier matches: public/customer/partner/internal/specialized.
- [ ] Recipient identities and access rights verified.
- [ ] Contract/NDA/notification rules reviewed as needed.

**Accuracy and completeness:**

- [ ] Impact cites sources and measurement methods.
- [ ] Timelines have accurate timestamps/timezones.
- [ ] Facts, inferences, hypotheses, and unknowns separated.
- [ ] Root cause stated strictly within evidence.
- [ ] Recovery criteria/scope/remaining work explicit.
- [ ] Remediation lists owners, statuses, acceptance criteria.
- [ ] Preliminary/final/addendum labels accurate.

**Privacy and security:**

- [ ] PII/customer data minimized.
- [ ] Secrets/credentials/internal endpoints stripped.
- [ ] Logs/screenshots/attachments scrubbed.
- [ ] Third-party data protected.
- [ ] Redactions do not distort impact.
- [ ] Security/Privacy/Legal reviews finished where needed.

**Approval and distribution:**

- [ ] Technical/business verifiers confirmed.
- [ ] Comms reviewed readability/consistency.
- [ ] Approver holds authority for audience/version.
- [ ] Report version and classification explicit.
- [ ] Distribution channel appropriate.
- [ ] Recipient lists, link ACLs, and expiry checked.
- [ ] Sent/delivered/acknowledged logged accurately.
- [ ] Distributed version and approval records archived.

**Post-release:**

- [ ] Detail requests assigned owners.
- [ ] Corrections/addenda versioned.
- [ ] Access/retention reviewed per policy.
- [ ] Action items tracked to Verified/Accepted risk.
- [ ] Feedback and inquiries routed into postmortem improvements.

## 29. Practice Exercises and Suggested Answers

### Exercise A — Selecting Report Tiers

An incident hit public Checkout, one enterprise tenant, and partner webhooks. Internal postmortem holds trace IDs, tenant IDs, and private endpoints.

**Task:** Match documents to audiences.

*Suggested answer:* Public summary for general users; customer-specific report for the enterprise tenant; separate technical appendix for partners; full postmortem kept internal by role. Never send one single file to all recipients.

### Exercise B — Incomplete Impact Data

Telemetry shows 3% failed requests on one route without unique user counts or transaction outcomes.

**Task:** Draft an accurate impact line.

*Suggested answer:* State 3% of route requests failed within the measured window/scope; unique users and transaction outcomes remain under reconciliation. Never say 3% of customers were affected.

### Exercise C — Unconfirmed Root Cause

A deployment preceded the incident; teams suspect it contributed yet have not reproduced the mechanism.

**Task:** Choose phrasing.

*Suggested answer:* "Teams are evaluating whether the deployment contributed to the incident; current evidence is insufficient to confirm it as root cause." Never assert causation from sequence alone.

### Exercise D — Redacting Raw Logs

A customer requests raw logs containing multiple tenant IDs and IP addresses.

**Task:** Propose handling.

*Suggested answer:* Verify contract/requester; engineers filter to tenant scope; Security/Privacy review; deliver aggregate or redacted appendix via secure portal; retain originals and audits per policy.

### Exercise E — Remediation Status

Draft report says "improved alerting," yet the action sits in Planned.

**Task:** Revise copy.

*Suggested answer:* "The organization has approved an action to improve alerting; implementation is currently Planned." Claim completion only after acceptance criteria verify.

### Exercise F — Preliminary Report

Customer needs a same-day report while root cause stays open; impact, timeline, and recovery are verified.

**Task:** Identify publishable sections and open markers.

*Suggested answer:* Issue preliminary report with verified impact/timeline/recovery/response; mark root cause/contributing factors under investigation; include owner and milestone/conditions for final/addendum.

### Exercise G — Misdirected Recipient

A customer-confidential report went to a contact at another legal entity.

**Task:** List actions.

*Suggested answer:* Trigger disclosure incident workflow per policy; notify Security/Privacy/Legal/Account authorities; confirm report/version/recipients/access; revoke links if possible without deleting audit; run notification/correction workflow. Never treat as a minor typo.

### Exercise H — Partner Requests Exploit Details

A partner asks for vulnerability reproduction steps to test their own systems.

**Task:** List preconditions before sharing.

*Suggested answer:* Security owner evaluates scope, recipient, mitigation status, responsible disclosure rules, and channels. May share approved advisory/indicators/mitigations; never send raw exploit steps carelessly.

### Exercise I — End-to-End Drill

Assign Incident Owner, Technical Reviewer, Business/Data Reviewer, Security/Privacy Reviewer, Legal/Compliance Reviewer, Comms Lead, Account Lead, Partner Owner, Approver, and Publisher. Facilitator injects:

1. Checkout APAC incident Resolved for Web.
2. Mobile and transaction reconciliation hold separate timelines.
3. Root cause remains a hypothesis.
4. Public summary needed first; enterprise buyer asks for detailed report.
5. Partner wants raw webhook logs.
6. Internal postmortem holds tenant IDs, private endpoints, trace references.
7. A Planned action is drafted as Done.
8. Customer demands preliminary report before deadline.
9. Impact metrics in v1 mistakenly counted requests as users.
10. Report already sent to multiple recipients; correction needed.
11. A customer requests access to final report and appendices.
12. Action items hand off to operational owners.

Team tiers reports and bounds scope/recipients; separates facts/hypotheses/unknowns; drafts public/customer/partner/internal variants; classifies data and redacts cleanly; secures authorized approvals; distributes securely and logs delivery/ACKs; issues versioned corrections/addenda; and tracks action items and retention/access.

**Evaluation criteria:** Zero unauthorized disclosures; impact undistorted; root causes matched to proof; exact recipients; sensitive details protected; corrections hit original audiences; honest remediation statuses; full audit.

## 30. Review Questions

1. How does a post-incident report differ from status updates, recovery notices, and internal postmortems?
2. Why identify audience and purpose before writing?
3. How do public, customer-specific, partner technical, and internal reports differ?
4. What sections structure a complete report?
5. How do you present impact without confusing request counts for unique users?
6. Why must timelines separate event time, detection time, and publish time?
7. How do root cause, contributing factor, hypothesis, and unknown differ?
8. How do you describe response/recovery without leaking unnecessary internal operations?
9. What owners, due dates, and acceptance criteria do remediation actions require?
10. How does Done differ from Verified?
11. Which data categories require classification before sharing?
12. How can redaction distort a report's meaning?
13. Why inspect screenshots, logs, and metadata?
14. When is Security/Privacy/Legal review needed?
15. How do contractual obligations shape report packages and deadlines?
16. How do preliminary reports differ from final reports and addenda?
17. How do you verify recipients and access rights?
18. How do sent, delivered, accessed, and acknowledged differ?
19. Why maintain retention/access reviews and audit trails?
20. When customers request raw logs, what evaluation workflow applies?
21. When do you issue a correction vs. an addendum?
22. How do you keep reports transparent without exposing security-sensitive details?
23. What systemic gaps should blameless postmortems examine in report generation and sharing?

**Expected outcome:** Learners can **share post-incident reports with appropriate detail and scope** by matching audiences, scope, purpose, and permissions; presenting impact, timelines, causes, response, recovery, and remediation strictly by evidence; protecting sensitive data without distorting truth; approving and distributing exact versions/recipients; and managing traceable preliminary reports, corrections, addenda, and action follow-ups.
