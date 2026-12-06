# Publishing Lessons Within Appropriate Scope While Protecting Sensitive Information

A major incident has been resolved. The team completed a postmortem containing timelines, logs, dashboard screenshots, internal service names, configurations, vendor exchanges, affected customer scope, and improvement actions. Engineering wants to share lessons company-wide so other teams avoid repeating it. Support needs an explanation they can send to customers. A partner asks whether the incident affected their integration. Communications proposes posting a public summary.

Sending the raw postmortem to everyone could expose personal data, contract details, system topology, unpatched vulnerabilities, account names, tokens, or details helping attackers map the environment. Stripping too much makes the lesson useless: readers cannot tell what happened, why controls failed, or what needs changing. Delaying indefinitely out of uncertainty over redaction costs the organization learning opportunities and deprives affected parties of needed updates.

**Publishing lessons is a decision about audience, purpose, level of detail, timing, and access control.** A canonical postmortem serves as the governed source of truth from which tailored editions are derived for each audience. Every edition must preserve verified facts, convey uncertainty accurately, withhold info unnecessary for that audience, and ship only after authorized review.

This lesson belongs to the **Post-Incident Analysis** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from detection, impact classification, and Incident Command organization to investigation, mitigation, and recovery verification, alongside emergency communication, blameless postmortems, runbook improvements, and response drills. This lesson focuses on turning analysis outputs into shareable lessons while protecting data, people, customers, partners, and systems.

## 1. Learning Outcomes

After completing this lesson, you can:

1. Distinguish a canonical postmortem, restricted evidence annexes, and summaries tailored for different audiences.
2. Define publication purpose and target audiences before selecting detail levels.
3. Classify sensitive information including personal data, auth secrets, security details, contracts, customer info, and supplier info.
4. Spot re-identification risks from timestamps, locations, rare counts, topology, and seemingly anonymous details.
5. Redact/edit using data minimization while preserving technical and organizational lessons.
6. Separate verified facts, hypotheses, unknowns, impact, causal factors, and action items.
7. Build an audience matrix and internal, restricted, customer/partner, and public editions.
8. Coordinate reviews across Incident Owner, Security, Privacy, Legal, Data Owner, Communications, and stakeholders per policy.
9. Decide publication timing, embargoes, or justified delays with explicit owners.
10. Maintain version history, approvals, corrections, and traceable evidence links.
11. Share blameless lessons without blaming individuals or concealing systemic issues.
12. Measure lesson adoption and track actions post-publication.

## 2. Why Control Publication Scope?

### 2.1. Learning Needs Sharing; Protection Needs Purpose-Bound Limits

A postmortem helps the organization understand what happened, what impact occurred, how systems and processes interacted, which controls failed to detect or prevent it, which mitigations worked, what remains uncertain, and which actions are needed.

These lessons benefit many teams. Yet not everyone needs account names, IP addresses, internal queries, customer data, contract terms, or security configs. Over-sharing can:

- Expose personal data or trade secrets.
- Supply attackers with topology, versions, control gaps, or exploit details.
- Breach confidentiality duties, contract clauses, or disclosure procedures.
- Cause unverified hypotheses to be misread as settled conclusions.
- Deter participants from reporting future incidents.
- Make documents impossible to retract once downloaded or forwarded.

Conversely, over-restricting keeps teams sharing the same dependencies from learning, leaves customers unclear on impact and remediation, and erodes trust.

### 2.2. Publishing Does Not Mean Making Everything Public

Lessons can be shared across tiers:

- Engineers on related teams need failure modes, signals, guardrails, and runbook changes.
- Broader engineering needs patterns and control improvements to apply to similar services.
- Executives need business impact, residual risks, action owners, and milestones.
- Customers need affected services/transactions, steps they should take, and relevant remediation.
- Public audiences need accurate, clear, approved info without sensitive operational details.
- Security responders may need a restricted annex for investigation, yet that access does not automatically extend widely.

One incident can have multiple derivative editions traced to one source of truth, each with appropriate scope, owner, approval, and retention.

## 3. Document Model: Canonical Source and Derivative Editions

### 3.1. Three Content Layers

| Layer | Purpose | Typical Content | Access Control |
|---|---|---|---|
| **Canonical postmortem** | Official analytical record for the incident | Timeline, impact, causal analysis, decisions, evidence refs, action items, approvals | Authorized incident/postmortem group and owners |
| **Restricted evidence annex** | Supports investigation, audits, or specialized handling | Log/trace refs, identifiers, detailed topology, security findings, contract details as needed | Least privilege; justified, logged access |
| **Audience-specific publication** | Shares needed lessons and info | Summary, audience-fit impact, lessons, actions, recovery/status, guidance | Tailored by audience and approved channel |

The canonical postmortem does not need every raw log; it can reference protected evidence stores. The annex holds details unsuitable for broader copies. Publications are edited from the canonical source rather than rewriting facts arbitrarily.

### 3.2. Relationships Between Editions

~~~mermaid
flowchart TD
    E["Verified incident evidence"] --> C["Canonical postmortem"]
    E --> R["Restricted evidence annex"]
    C --> I["Internal learning version"]
    C --> X["Executive summary"]
    C --> K["Customer / partner version"]
    C --> P["Public statement / learning summary"]
    R -. "Approved facts only" .-> C
    I --> A["Internal action tracking"]
    X --> A
    K --> F["Customer / partner follow-up"]
    P --> M["Public learning and trust"]
~~~

Every edition must trace back to the incident ID and canonical source. When corrections occur, owners check which audiences received prior editions and whether a correction notice is needed.

### 3.3. Never Create Multiple Sources of Truth

- Canonical postmortem has one owner and version history.
- Each release records audience, version, and created/reviewed/published timestamps.
- Core facts must match across all editions.
- Differences in detail depth must be intentional and documented.
- Never let a public summary replace the internal incident record.
- Never edit published documents without preserving history and correction notes.

## 4. Defining Audience and Publication Purpose

### 4.1. Start by Asking What Recipients Need to Do With the Info

Before editing, determine:

1. Who are the recipients and what are their roles?
2. What do they need to know to operate, decide, support customers, or understand impact?
3. Do they need technical details to apply guardrails/runbooks?
4. Are they authorized to view the mentioned data?
5. Do they need follow-up actions or purely awareness?
6. Which channel is approved for this data classification?
7. Who approves content and who owns corrections?

Do not pick audiences based solely on mailing lists or seniority. Use stakeholder maps, service ownership, contract duties, and disclosure policies.

### 4.2. Reference Audience Matrix

| Audience | Purpose | Appropriate Detail | Typically Restricted Detail |
|---|---|---|---|
| Incident responders / service owners | Fix and strengthen controls | Failure modes, metrics, dependencies, runbooks, action evidence | Secrets, unneeded PII, out-of-scope raw data |
| Broader engineering | Learn patterns and adopt guardrails | Architecture at needed level, signals, failure modes, prevention | Sensitive internal endpoints, credentials, exploit details |
| SRE / reliability community | Share engineering practices | Patterns, SLO impact, mitigation trade-offs, resilience actions | Customer-identifying data, unreviewed security details |
| Executive / business leadership | Resource and risk decisions | Business impact, duration, customer impact, residual risks, owners, milestones | Raw logs, secrets, unnecessary low-level mechanics |
| Customer / affected users | Understand impact and required steps | Service impact, affected windows/cohorts where fit, customer actions, remediation | Other customers' data, internal topology, exploit details |
| Partner / supplier | Coordinate dependencies and obligations | Integration-specific impact, needed evidence, actions, and timelines | Other customers'/partners' data, out-of-scope contracts |
| Public audience | Transparency and shared learning | Verified summary, publishable impact, corrective actions | PII, secrets, undisclosed vulnerabilities, confidential info |
| Regulator / auditor / legal counsel | Fulfill formal obligations | Records and evidence within required scope | Unauthorized external sharing, broken chain of custody |

An audience may require its own restricted edition. "Internal" does not mean every employee is authorized to see everything.

### 4.3. Separating Audience from Channel

Audience defines who receives it. Channel defines how info is transmitted and protected. Someone authorized to receive info still might not be permitted to receive it via standard email, unapproved chat, or public file shares. Verify membership, guest access, retention, download rights, and data residency per policy.

## 5. Classifying Sensitive Information Before Editing

### 5.1. Common Categories

| Category | Examples | Risk If Improperly Published |
|---|---|---|
| Personal data / PII | Names, emails, phone numbers, account IDs, addresses, support tickets | Privacy breach, re-identification |
| Authentication secrets | Passwords, tokens, API keys, private keys, MFA/recovery codes | Unauthorized access |
| Security-sensitive detail | Unpatched vulnerabilities, exploit paths, detection gaps, firewall rules, admin endpoints | Increased attack risk |
| Infrastructure topology | Internal hostnames, IPs, subnets, cluster IDs, account/project IDs, region layouts | Exposes structure and attack surface |
| Customer/business data | Transaction IDs, orders, contracts, revenue, tenant configs | Exposes customer data or trade secrets |
| Supplier/partner info | Case refs, SLA clauses, support contacts, private incident reports | Breaches contract duties or partner trust |
| Employee info | Individual names, shifts, performance notes, private messages | Blaming, privacy breach, chilling effect |
| Legal/regulatory material | Legal advice, investigation details, privileged communications | Loss of privilege or legal harm |
| Internal operational detail | Private runbooks, thresholds, escalation numbers, maintenance windows | Operational exposure or confusion |
| Evidence metadata | Exact timestamps, request IDs, screenshot metadata, file paths | Data linkage and re-identification |

Classification must follow your data classification policy and legal obligations. This table is an identification checklist, not a substitute for policy or legal counsel.

### 5.2. Sensitive Info Is More Than Secret Strings

A paragraph with zero passwords can still leak:

- Specific component names and versions.
- Exact timestamps when a control was disabled.
- Rare regions/tenants containing a single customer.
- Transaction counts small enough to pinpoint a customer.
- Inter-service relationships and traffic paths.
- On-call names alongside absence windows.
- Screenshots showing browser tabs, URLs, account avatars, or metadata.
- Separate public details that combine to identify organizations or users.

Therefore, reviews must inspect full context and appendices, not just scan for secret-like patterns.

### 5.3. Sensitivity Varies by Purpose and Time

A detail permissible inside the response team may be unfit for public release. A vulnerability may be shared with a restricted remediation group before coordinated disclosure. Customer-specific impact details belong to that specific customer, not others. Access may evolve post-remediation, yet never turns public automatically.

## 6. Redaction and De-Identification Without Losing the Lesson

### 6.1. Principles

- Remove info unnecessary for the audience's purpose.
- Preserve verified facts, causal links, and uncertainty levels.
- Generalize identifying specifics when exactness isn't needed.
- Use consistent placeholders for masked entities.
- Never alter numbers in ways that distort conclusions.
- Never erase caveats or residual risks to make publications sound rosier.
- Keep originals/evidence under retention and access policies; redacted copies are versioned derivatives.
- Inspect text, images, attachments, metadata, and hidden text.

### 6.2. Meaningful Placeholders

| Original Detail | Better Shared Phrasing | Lesson Preserved |
|---|---|---|
| Specific prod DB hostname | `[payment database cluster]` | Database dependency overloaded |
| Engineer's email | `[on-call engineer]` | Team role and action |
| Specific customer name | `[an enterprise customer]` or suitable cohort | Scope of impact |
| Specific internal IP | `[internal service endpoint]` | Dependency/network path involved |
| Token / API key | `[revoked credential]` | Control/rotation lesson |
| Exact transaction ID | `[transaction reference]` | Transactions needed reconciliation |
| Unpatched exploit detail | `[security finding handled via restricted channel]` | Need to improve detection/patching |

Avoid placeholders so vague that readers cannot tell which component or control needs fixing. Internal technical editions can keep logical service names or dependency classes if policy allows.

### 6.3. Generalization, Suppression, and Aggregation

- **Generalization:** replace exact timestamps with windows, narrow regions with broader areas, exact counts with bands where lessons remain intact.
- **Suppression:** omit fields or passages when unnecessary and high-risk.
- **Aggregation:** group data by cohort or time window to cut identifiability.
- **Pseudonymization:** swap identities for consistent codes when tracking within restricted docs; protect the mapping separately.
- **Anonymization:** use "anonymous" only after rigorously assessing re-identification risk in context. Swapping names for IDs does not automatically make data anonymous.

### 6.4. Caution with Hashes and Stable Tokens

Hashing an email, customer ID, or IP can still correlate the same person across releases; never assume hashing guarantees safety. Where record linkage is needed, use controlled references or tokens whose mapping sits in a restricted store. Never include salts, mapping tables, or keys in publications.

### 6.5. Before and After Example

**Before — unfit for wide sharing**

> During the incident window, internal DB host X spiked connections after service account Y replayed jobs for named customer Z. An engineer disabled a security rule to restore requests.

**After — preserves lesson, trims sensitive specifics**

> During the incident window, a replay operation on the payment queue increased database connection load and created duplicate-processing risk. Procedures then did not require checking idempotency, capacity headroom, or domain-owner approval before replaying. The organization added read-only pre-checks, staged replays, two-person verification, and post-action transaction reconciliation.

The revised version preserves the failure mode and control gap. Investigative specifics stay in the restricted evidence annex.

## 7. Preserving Analysis Quality and Blameless Spirit

### 7.1. Redact Identities, Not System Conditions

A useful postmortem highlights:
- Context available to on-call at decision time.
- Tooling, alerts, runbooks, and guardrails.
- Time pressures and dependencies.
- Reasonable yet incomplete assumptions.
- Why actions made sense then.
- Conditions causing actions to produce side effects.
- How the organization will change systems to reduce risk.

Avoid writing "careless engineer," "team failed to comply," or "human error." If a step was skipped, ask why procedures didn't make it easy, why systems allowed skipping, whether training/alerts/tools fit, and whether authority was clear.

### 7.2. Do Not Turn Blameless Into Dodging Accountability

Blameless does not mean ignoring facts or skipping owners. You may log acting/approving roles for traceability, yet evaluate conditions and decisions using evidence rather than imputing motives or traits. Action items still require owners, deadlines, and acceptance criteria. Handling deliberate policy violations, if any, belongs to separate authorized, confidential processes—never put HR personnel info into public learning docs.

### 7.3. Separating Facts, Causal Factors, and Conclusions

| Type | How to Record |
|---|---|
| Fact | Verified from evidence; cite source/time where audience permits |
| Observation | What the team observed then |
| Hypothesis | Explanation under/after testing; state confidence and outcome |
| Contributing factor | Condition making incident likelier or raising impact |
| Root/causal explanation | Evidenced model with clear limits; avoid single cause in complex systems |
| Unknown | Undetermined or lacking sufficient evidence |
| Action | Concrete change cutting likelihood/impact or speeding detection/recovery |

Never strip unknowns just to make a publication tidy. "Not yet determined" is more honest than unsupported certainty.

## 8. Building Editions for Each Audience

### 8.1. Broad Internal Learning Edition

Goal: help other teams recognize patterns and harden similar systems.

Should include:
- Services/capabilities at suitable abstraction.
- Summary, impact categories, and banded durations if needed.
- High-level timeline without unneeded identifiers.
- Failure modes and contributing factors.
- Detection/mitigation/recovery lessons.
- Guardrails and actions with owner roles, deadlines, or milestones.
- Links to shareable runbooks/training.

Should exclude:
- Credentials, PII, customer-specific data.
- Sensitive internal endpoints/topology.
- Unremediated/undisclosed vulnerabilities.
- Legal advice or restricted contracts.
- Unsanitized raw logs/screenshots.

### 8.2. Restricted Edition for Technical/Security Groups

May include specific component/service identifiers, evidence references, detailed metrics, dependency/architecture details required for remediation, detection gaps, control weaknesses, bounded reproduction steps, action owners, and technical acceptance criteria.

Grant access strictly on a need-to-know basis. Never let restricted channels become unowned archives lacking retention rules.

### 8.3. Executive Edition

Focus on:
- Customer, operational, financial, or obligation impact.
- Key milestones and recovery status.
- Understandable causal factors.
- Residual risks and remaining unknowns.
- Priority actions, owner roles, milestones, and needed resources.
- Decisions requiring leadership sign-off.

Omit raw logs or exploit details unless essential to a decision. Never hide severity, residual risks, or overdue actions.

### 8.4. Customer/Partner Edition

Depending on contracts and policies, may include:
- Affected services and capabilities.
- Impact window or scope for that specific customer/partner.
- Verified impact and what remains unconfirmed.
- Actions customers should take, if any.
- Recovery steps and relevant improvements.
- Support channels and next update times.

Never disclose other customers' data or incidents, irrelevant internal details, or unverified conclusions. Never promise the incident can never recur. Use clear language acknowledging both knowns and unknowns.

### 8.5. Public Edition

A public summary needs a concise, accurate, accessible description; publishable impact levels; recovery status; confirmed or in-flight improvements; appropriate contact/follow-up info; release date; and accountable owner/organization.

Never post raw postmortems or technical annexes by default. Security disclosures must follow coordinated processes and approved timing. If exploitable risk persists, consult Security and disclosure authorities before publishing attacker-useful details.

## 9. Review and Approval Process Before Publication

### 9.1. Review Gates

| Gate | Question | Typical Reviewing Roles |
|---|---|---|
| Accuracy | Are facts, impact, timeline, and conclusions right? | Incident Owner, Service/Technical Owners |
| Privacy/data | Any PII, customer/employee data, or re-identification risk? | Privacy/Data Owner |
| Security | Any secrets, exploit paths, unpatched flaws, sensitive topology? | Security |
| Legal/contract | Confidentiality, privilege, notifications, or contract limits? | Legal/Compliance/Contract Owner |
| Business/customer | Accurately describes impact and commitments to audience? | Business Owner, Customer/Partner Owner |
| Communications | Clear, consistent wording without speculation or blame? | Communications |
| Publication authority | Who clears release for the specific audience/channel? | Designated approver per policy |

Not every document needs every gate. Trigger reviews by data class, incident type, audience, contracts, and policy. However, authors must never self-approve sections governed by Security, Privacy, Legal, or Data Owners.

### 9.2. Section-Based Reviews, Not Sending the Full Annex to Everyone

- Reviewers inspect sections matching their authority.
- Provide restricted evidence links via approved repositories.
- Keep versioned review copies separate from released versions.
- Log reviewer, decision, conditions, and timestamp.
- If feedback conflicts, the publication owner coordinates with the right authority rather than picking the easiest text to ship.

### 9.3. Redaction Review Checklist

- [ ] No passwords, tokens, API keys, private keys, or MFA/recovery codes remain.
- [ ] PII and customer identifiers removed or minimized for purpose.
- [ ] Screenshots, logs, attachments, metadata, and hidden text inspected.
- [ ] Hostnames, IPs, account IDs, tenants, regions, and topology match audience.
- [ ] Contracts, supplier cases, and confidential business info reviewed.
- [ ] Security findings routed through disclosure processes.
- [ ] Exact timestamps, cohort sizes, and rare counts pose no re-identification risk.
- [ ] Facts, hypotheses, unknowns, and causal claims separated.
- [ ] Action items remain specific enough to apply and have owners.
- [ ] Links and file permissions restricted to the target audience.
- [ ] Version, approver, publication date, and correction owner recorded.
- [ ] Originals and evidence preserved per policy.

## 10. Publication Timing, Embargoes, and Responsible Disclosure

### 10.1. No Single Deadline Fits All Postmortems

Publication timing depends on:
- Certainty of facts and causal analysis.
- Remediation progress and residual risk.
- Active exploitation or unpatched vulnerabilities.
- Legal, contractual, or policy notification duties.
- Customer/partner needs.
- Evidence preservation or investigation holds.
- Required approvals and review time.

Never use "waiting for postmortem" to delay urgent mandatory notifications. Customer/regulatory notices may carry separate timelines; coordinate with Legal/Privacy/Compliance under applicable rules rather than assuming a generic deadline here.

### 10.2. Controlled Embargoes

If part of a publication must be held back:
- State clearly what is withheld and why.
- Assign an owner and embargo-approving authority.
- Define triggers/times to re-evaluate.
- Publish safe portions if audiences need them.
- Never use embargoes to hide impact or dodge accountability.
- Reassess and log decisions when conditions change.

### 10.3. Responsible Disclosure

For vulnerabilities/security weaknesses:
- Route technical details to Security and disclosure owners via restricted channels.
- Assess exploitation status, affected systems, remediation, and evidence.
- Coordinate with suppliers/vendors or researchers per approved processes.
- Publish details only when authorities confirm timing and depth.
- Learning editions can describe high-level control gaps while exploit details remain restricted.

Never include proofs-of-concept, admin endpoints, or exploit steps in public docs merely to make a postmortem sound more technical.

## 11. Versioning, Corrections, and Audit Trails

### 11.1. Version Metadata

Each published edition should record:
- Incident ID and postmortem ID.
- Audience/classification.
- Document version.
- Owner/editor.
- Reviewers/approvers and approval scope.
- Created, reviewed, and published timestamps (with time zone).
- Source canonical version.
- Redaction/de-identification summary.
- Next review/expiry if applicable.
- Correction contact/owner.

### 11.2. Post-Publication Corrections

If an error is found:

1. Verify facts and evidence sources.
2. Assess impact of the inaccurate information.
3. Identify audiences that received or could access it.
4. Decide whether to edit, retract, or issue a correction note based on severity.
5. Obtain needed approvals if changes affect impact, causal claims, or disclosures.
6. Retain prior versions in audit records per retention policy while retiring them from active circulation.
7. Notify affected audiences through proper channels.
8. Update links/sources of truth and track ACKs if required.

Never silently alter published documents when edits materially affect conclusions or commitments.

### 11.3. Sample Version History

| Version | Audience | Changes | Approval / Status |
|---|---|---|---|
| 0.1 | Restricted reviewers | Analysis draft and evidence refs | In review |
| 1.0 | Internal engineering | Redacted edition for broad learning | Approved |
| 1.0-C | Customer A | Customer-specific scoped derivative | Approved by designated owners |
| 1.1 | Internal engineering | Impact-window correction | Correction approved |
| 1.0-P | Public | Public summary from canonical v1.1 | Public release approved |

Illustrative example, not a mandatory naming scheme. What matters is tracing every edition back to its source and release authority.

## 12. Case Study: Sharing Payment Lessons Without Exposing Data

This scenario is entirely hypothetical. Service names, timestamps, and figures represent no real organization or customer.

### 12.1. Incident and Canonical Analysis

Timeouts in payment confirmations left a subset of cohorts in pending states. During mitigation, the team raised consumer concurrency while database replication lag was elevated. Queue age fell, yet write saturation spiked and signs of duplicate processing appeared. The team halted scaling, checked idempotency, reconciled transactions, and applied approved concurrency limits. Service recovered; some transactions needed continued reconciliation.

Canonical postmortem holds:
- Exact timeline and incident/change IDs.
- Metrics and evidence references.
- Transaction samples in a restricted store.
- Service dependencies and provider case refs.
- Decisions, authority, and action owners.
- Causal analysis: capacity guardrails did not couple queue concurrency to DB headroom; change coordination was unclear; replay/retry checks missed a step.
- Unknowns: some transactions still needing reconciliation.

### 12.2. What Must Stay Out of Broad Editions

- Customer names and transaction IDs.
- Internal hostnames, IPs, cluster/account identifiers.
- Service credentials or tokens.
- Contractually bound provider contacts and case details.
- Raw logs containing emails or payment references.
- Exact exploit/security details for unresolved findings.
- Personal remarks about on-call staff.

### 12.3. Internal Technical Learning Edition

> **Lesson:** Queue backlogs can drop while database write saturation and transaction risk climb. Capacity guardrails must watch queue age, consumer concurrency, database headroom, and data-integrity signals together. Concurrency changes require staged rollouts, domain approval, stop conditions, and post-replay/retry reconciliation.

Actions:
- Add guardrails coupling consumer concurrency to database saturation.
- Add idempotency/reconciliation checks to runbooks.
- Create a shared change register for workstreams sharing databases.
- Drill scenarios where queue age drops while duplicate signals rise.

### 12.4. Executive Edition

> An incident in the payment confirmation flow left some transactions pending. During handling, a background-processing adjustment raised database load and added duplicate-processing risk. The team halted scaling changes, inspected transaction states, and restored service under control. Priority improvements target capacity guardrails, change coordination, and reconciliation checks. Several actions remain tracked to completion.

This preserves business impact and actions while omitting raw metrics, internal topology, and identifiers.

### 12.5. Customer/Partner Edition

> During a service window, some payment confirmation requests remained incomplete immediately after submission. We have restored processing and reconciled related transactions. If your transaction still shows pending or unclear, please contact your designated support channel and do not resend payment details over standard email or chat. We continue monitoring and will share verified updates.

Publish only if accurate to actual impact, customer instructions, and approvals. Never broadcast identically across customers whose scopes differ.

### 12.6. Public Edition

> We resolved an incident affecting part of the payment confirmation flow. During response, we identified improvements needed in regulating background processing load and verifying transaction consistency. Services have been restored; reconciliation steps and control improvements are underway. We will post updates if further user-facing information is needed.

Public summaries must not claim all transactions are reconciled while work remains open, nor disclose config specifics that raise risk.

### 12.7. Comparing Editions

| Attribute | Internal Technical | Executive | Customer/Partner | Public |
|---|---|---|---|---|
| Failure mode | Detailed enough to apply guardrails | High-level | Service-relevant portions only | Accessible summary |
| Customer impact | Policy-fit cohorts/metrics | Aggregated business impact | Recipient's own scope | Publishable scope |
| Technical topology | May use restricted refs | Rarely needed | Not needed | None |
| Data identifiers | Restricted tokens/refs | None | Customer's own data via proper channel | None |
| Actions | Technical acceptance criteria | Owners/milestones/risks | Customer follow-up | Cleared improvements |
| Unknowns | Explicitly stated | Stated for decisions | Anything affecting customers | No speculation |

## 13. Common Publication Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Sending raw postmortem company-wide | Leaks data, topology, and restricted details | Build audience-specific derivatives |
| Swapping names while leaving other IDs | Still re-identifiable | Inspect full context and metadata |
| Hashing customer IDs and calling them anonymous | Linkable across releases | Use controlled tokens/refs or aggregates |
| Stripping all technical detail | Lessons unusable | Keep failure modes, control gaps, and guardrails |
| Deleting unknowns for a tidier story | Crafts false certainty | Clearly state evidence limits |
| Blaming individuals | Cuts reporting and learning | Analyze system conditions, keep action ownership |
| Using public summaries as canonical records | Loses operational/audit detail | Maintain source of truth and restricted annex |
| No release approver | Unclear disclosure accountability | Define publication authority |
| Sending via unapproved channels | Loses access/retention control | Check classifications and channels |
| Disclosing flaws before remediation | Raises exploitation risk | Follow responsible disclosure |
| Indefinite embargoes with no review date | Lessons stay buried | Set review triggers and owners |
| Quietly editing published docs | Destroys auditability and trust | Version and issue correction notes |
| Public promises that it can never recur | Unprovable commitments | Describe controls and residual risks |
| Rare numbers published unaggregated | Could identify customers | Aggregate or generalize |
| Screenshots containing browser/account metadata | Leaks off-screen details | Sanitize and inspect metadata/hidden text |
| Sharing customer specifics with other partners | Breaches confidentiality | Separate derivatives by recipient |
| Publishing without tracking actions | Lessons create zero change | Owners, due dates, and acceptance criteria |

## 14. Runbook: Preparing and Publishing Post-Incident Lessons

~~~markdown
# Post-incident learning publication runbook

## A. Source and ownership
- Incident ID:
- Canonical postmortem ID/version:
- Incident/Postmortem Owner:
- Evidence store/reference:
- Publication Owner:
- Target publication date or trigger:

## B. Purpose and audience
- Publication purpose:
- Audience(s):
- What the audience needs to know/do:
- Channel and access model:
- Required derivative(s):
  - [ ] Restricted technical
  - [ ] Internal learning
  - [ ] Executive
  - [ ] Customer/partner
  - [ ] Public
  - [ ] Regulatory/legal (through designated process)

## C. Classification and redaction
- Data classification:
- PII/customer identifiers reviewed:
- Secrets/credentials reviewed:
- Security/topology details reviewed:
- Contract/supplier/legal details reviewed:
- Screenshot/attachment/metadata reviewed:
- Re-identification risk assessed:
- Redaction/generalization decisions:
- Restricted annex references:

## D. Accuracy and approvals
- Incident facts verified by:
- Service/Technical Owner:
- Business/Customer Owner:
- Security review (if triggered):
- Privacy/Data review (if triggered):
- Legal/Compliance/Contract review (if triggered):
- Communications review:
- Publication authority:
- Conditions/embargo and next review trigger:

## E. Release
- Document version:
- Audience/classification label:
- Approved channel:
- Published at UTC:
- Link/source of truth:
- Recipients/announcement record:
- Correction owner/contact:

## F. Follow-up
- Corrections or questions:
- Actions/owners/due dates:
- Review date:
- Access/retention review:
- Lessons adopted by other services:
~~~

### 14.1. Quick Checklist for Publication Owners

**Before editing**
- [ ] Canonical postmortem and owner exist.
- [ ] Facts/impact/conclusions backed by evidence.
- [ ] Purpose and audiences defined.
- [ ] Required derivatives identified.

**Before review**
- [ ] PII, secrets, customer, supplier, and employee info classified.
- [ ] Security, topology, and vulnerability details evaluated.
- [ ] Metadata, attachments, hidden text, and screenshots inspected.
- [ ] Re-identification risk assessed.
- [ ] Blameless language preserves causal learning and accountability.
- [ ] Unknowns and residual risks remain visible.

**Before publication**
- [ ] Authorized reviewers/approvers signed off.
- [ ] Channels, permissions, and retention fit policy.
- [ ] Version, source, timestamp, and correction owner are clear.
- [ ] Embargoes have rationale, owner, and review triggers.
- [ ] Customer/partner editions exclude other parties' data.

**After publication**
- [ ] Link/source of truth recorded.
- [ ] Corrections and feedback have owners.
- [ ] Action items tracked.
- [ ] Prior versions handled per policy.
- [ ] Access and retention periodically reviewed.

## 15. Measuring and Improving

### 15.1. Suggested Metrics

| Metric | Meaning | Improvement Question |
|---|---|---|
| Publication lead time | Time from postmortem ready to audience editions shipped | Are reviews bottlenecked? |
| Approval completeness | Share of publications with all required sign-offs | Is authority clear? |
| Redaction defect rate | Sensitive-info leaks caught post-release | Are sanitization/checklists working? |
| Correction rate | Share of publications needing material corrections | Are fact checks and reviews sufficient? |
| Audience usefulness | Whether recipients adopt lessons/runbooks | Does content fit user needs? |
| Cross-service adoption | Number of services adopting similar guardrails/actions | Do lessons translate into changes? |
| Action completion/verification | Share of actions closed with evidence | Are owners/acceptance criteria clear? |
| Stale publication rate | Outdated copies still used or links open outside scope | Are versioning/access controls working? |
| Restricted access review | Share of annexes audited on schedule | Is least privilege maintained? |

Never optimize publication lead time by skipping security/privacy reviews. Segment by incident type, data class, and audience to standardize safe steps.

### 15.2. Publication Process Retrospective

- Did audiences receive the right level of detail?
- Did any sensitive info leak outside scope?
- Were any lessons lost to over-redaction?
- Did reviewers receive sufficient evidence to verify?
- Did approvals come from the right authorities and get logged?
- Did any customer/partner miss a tailored edition they needed?
- Are any embargoes lingering without justification?
- Did corrections reach the right audiences?
- Were actions executed and verified?
- Do templates, data classification guides, or training need updates?

### 15.3. Verifiable Action Items

| Finding | Improvement | Owner Role | Acceptance Criteria |
|---|---|---|---|
| Postmortem leaked IDs inside images | Add media/metadata sanitization step | Publication Owner | Review drill spots and strips metadata |
| Public sign-off authority unclear | Define publication authority matrix | Communications/Legal Owner | Tabletop picks right approver per audience |
| Redaction erased the technical lesson | Separate canonical and audience derivatives | Incident Program Owner | Technical reviewer confirms lesson stays usable |
| Customer received mis-scoped notice | Customer-specific templates and recipient checks | Customer/Business Owner | Exercise leaks zero cross-customer data |
| Embargoes lingered unreviewed | Add expiry/triggers and owners | Security/Publication Owner | Zero embargoes lacking review dates |
| Lessons published yet actions untracked | Link action register and evidence | Reliability Lead | Sample audit shows owners, due dates, verification |

## 16. Practice Exercises and Guided Answers

### Exercise 1 — Selecting Audiences

A postmortem includes a queue failure mode, customer impact, internal hostnames, and a transaction sample.

**Task:** Choose content for broad engineering, executives, and customers.

**Guided answer:** Broad engineering gets the failure mode, control gap, and guardrails; keep internal hostnames/samples only if needed and permitted. Executives get impact, residual risks, and actions/milestones. Customers get only their own scope, verified impact, and guidance—never transaction samples or other customers' data.

### Exercise 2 — Re-Identification

Customer names were replaced with placeholders, yet the release states exact dates, small districts, and tiny transaction counts.

**Task:** Assess the risk.

**Guided answer:** Re-identification remains possible by combining attributes. Generalize time windows/regions, aggregate cohorts, or suppress rare counts; review against public info and audience context.

### Exercise 3 — Unpatched Vulnerability

A postmortem describes an admin endpoint and request pattern reproducing a security flaw. A public edition is slated for tomorrow.

**Task:** What must be done?

**Guided answer:** Halt releasing sensitive details; route to Security/disclosure owner; check remediation/exploitation status and authority. A cleared summary omitting exploit paths may ship if authorized. Record embargo, owner, and review trigger without delaying mandatory notifications under policy.

### Exercise 4 — Over-Redaction

A broad internal copy states only "a config error caused an outage," omitting which guardrail failed.

**Task:** Improve it.

**Guided answer:** Keep non-sensitive failure-mode details: a change on a shared dependency lacked staged validation; alerts missed early saturation; actions add pre-checks, blast-radius caps, and stop thresholds. No exact endpoints or account IDs needed.

### Exercise 5 — Blameless Language

Draft writes "Engineer A forgot to check and caused the outage."

**Task:** Rewrite using system analysis.

**Guided answer:** "Emergency change procedures did not require independent read-back for shared-dependency operations. The runbook omitted stop conditions at the execution step, and the tool permitted changes without change records. The team added guardrails and two-person confirmation." Handle any misconduct separately via authorized channels.

### Exercise 6 — Customers and Partners with Differing Scopes

Two partners share a platform, yet only one had pending transactions.

**Task:** Can one shared copy be sent?

**Guided answer:** A general summary without private data may be shared, yet specific impact, transaction statuses, and instructions require separate per-party derivatives matching permissions and contracts.

### Exercise 7 — Correction

A public update stated "all transactions have been reconciled," yet a cohort later proved still processing.

**Task:** Handle the correction.

**Guided answer:** Verify the cohort/evidence, get approvals, issue a clear correction across the same audiences/channels, publish a versioned update to the source of truth, and state open status plus next update. Never silently edit the old text.

### Exercise 8 — Embargo No Longer Needed

A technical edition was held due to an unpatched flaw. Security confirms remediation deployed and disclosure authority cleared high-level sharing.

**Task:** Next steps.

**Guided answer:** Review residual risk and permitted scope, update redacted copy, complete remaining approvals, release to target audience, log version, and close the embargo with a timestamped decision.

### 30-Minute Tabletop Drill

- **Minutes 0–5:** Facilitator shares a canonical postmortem containing PII, hostnames, provider specifics, and an unknown.
- **Minutes 5–10:** Team defines audiences and goals for engineering, executives, customers, and public.
- **Minutes 10–15:** Facilitator injects screenshot metadata and an unpatched flaw; team classifies and decides what to keep/hide.
- **Minutes 15–20:** Reviewers disagree on detail depth; team identifies authority and embargoes.
- **Minutes 20–25:** A customer-specific fact accidentally enters the shared draft; team runs the correction workflow.
- **Minutes 25–30:** Team completes version metadata, approval records, publication owner, and action follow-ups.

Observer rubric:
- Were audiences and purposes defined before redacting?
- Was the canonical source preserved?
- Were PII, secrets, topology, and re-identification risks spotted?
- Were facts and unknowns preserved accurately?
- Did blameless language maintain causal learning and action ownership?
- Did Security/Privacy/Legal/Business reviews trigger properly?
- Did embargoes and corrections have owners/triggers?
- Did releases clearly show versions, access, and sources?

## 17. Key Takeaways

Publishing post-incident lessons is part of reliability work. Start from purpose and audience, keep the canonical postmortem as the source of truth, separate restricted evidence from shared editions, classify information before editing, and inspect both content and metadata. Redact identities and secrets while keeping failure modes, causal factors, unknowns, residual risks, and actions concrete enough for readers to harden systems.

Not every internal document belongs company-wide; not every customer update fits all customers; not every technical detail belongs in public. Engage Security, Privacy, Legal, Data Owners, Business Owners, and Communications by trigger and authority. Embargoes need rationale, owners, and review triggers. Corrections must be versioned and reach affected audiences. Lessons create value only when actions carry owners, deadlines, and verification evidence.

**Right-sized sharing lets the organization learn broadly while protecting users, customers, partners, and systems.** Protecting information does not mean erasing truth; it means choosing phrasing and detail levels so useful truths reach the right hands safely.
