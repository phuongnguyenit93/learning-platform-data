# Reviewing the Report with Participants and Accountable Stakeholders

> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Chapter:** Post-Incident Analysis

Once the team has reconstructed events and analyzed contributing factors, the post-incident report must be reviewed before publication. Direct participants can spot inaccurate timestamps, missing decision context, or hypotheses presented as facts. Service owners, platform teams, support, security, operations management, and other accountable stakeholders can contribute perspectives on impact, obligations, improvement actions, and follow-up tracking.

Reviewing is not an approval loop allowing an individual or team to erase unfavorable conclusions. The goal is ensuring the report is **accurate, fair, evidence-backed, appropriately protects sensitive information, and translates lessons into owned actions**. Differing viewpoints must be documented and resolved using data sources, conclusion boundaries, and clear decision processes.

This lesson sits within service incident management capabilities: from detection, impact classification, and Incident Command to investigation, mitigation, recovery verification, emergency communication, blameless postmortems, runbook improvement, and response drills. Reviewing the report connects technical analysis to organizational improvement accountability and learning.

## 1. Learning Outcomes

After completing this lesson, learners can:

1. Plan a review tailored to the scale, severity, and sensitivity of the report.
2. Identify the right reviewers and distinguish roles providing facts, domain expertise, approvals, and action ownership.
3. Verify accuracy of timelines, facts, impact, decisions, causes, and contributing factors.
4. Triage feedback by type: factual corrections, missing context, analytical challenges, security concerns, or action adjustments.
5. Resolve disagreements without turning the review into personal arguments or negotiations to soften conclusions.
6. Document unresolved views, evidence limitations, and rationale for keeping or revising content.
7. Confirm owners, deadlines, completion criteria, and effectiveness metrics for action items.
8. Manage versioning, approvals, access permissions, and publication per organizational policy.

## 2. Purpose and Boundaries of the Review Cycle

The review cycle must answer four questions:

- **Is the report accurate?** Do events, numbers, timestamps, scope, and citations match sources?
- **Is the report fair and contextual?** Can readers see what participants knew and which options existed at the time?
- **Is the report actionable?** Do lessons yield concrete improvements, owners, and verification criteria?
- **Is the report safe to share?** Does content comply with access, security, privacy, and communication duties?

Reviews can clarify or revise the report; they do not require unanimous agreement on every interpretation. If evidence is insufficient to conclude, state confidence levels or open questions. If reasonable disagreement persists, preserve the viewpoints and evidence rather than pressuring participants to sign off on conclusions they dispute.

### Reviews Do Not Replace Other Processes

- Does not replace security, legal, HR, or compliance investigations when signs warrant specialized workflows.
- Does not replace production change approvals or action execution.
- Is not an individual performance evaluation meeting.
- Is not an editorial pass to hide impact, downplay severity, or protect a team's image.
- Does not mean everyone must agree on root causes.

A technical report may require distinct types of sign-off. Content owners must clarify who verifies facts, who approves publication, and who is merely consulted.

## 3. Identifying Reviewers and Role Responsibilities

Not every incident participant needs to edit every section of the report. Select reviewers by relevant knowledge and accountability.

| Role | Review Contribution | What to Confirm |
|---|---|---|
| **Incident Commander** | Coordination context, severity, decisions, and escalation | Coordination timeline, decision rationale, severity shifts |
| **Technical Lead / Service Owner** | Technical analysis, dependencies, mitigations, and recovery | Mechanism accuracy, conclusion scope, technical limits |
| **On-call / direct responders** | Direct observations, available info, and actions taken | Facts, decision context, runbooks, and constraints then |
| **Scribe / Postmortem author** | Compiles report, evidence, comments, and versions | Consistency, citations, and change history |
| **Action owner** | Feasibility of improvements and verification methods | Action scope, dependencies, deadlines, completion criteria |
| **Communications / Support** | Customer impact, messaging, and commitments | Timing, content, and scope of communications |
| **Security / Privacy / Legal / Compliance** | Domain obligations and sensitive information | Data handling, evidence retention, notification duties |
| **Management / service accountable owner** | Priorities, resources, risks, and follow-up oversight | Improvement ownership, resourcing, tracking mechanisms |

In smaller incidents one person may wear multiple hats, yet the report must still clearly identify who authored it, who verified facts, who owns actions, and who holds release authority.

### Distinguishing Four Accountabilities

1. **Author:** compiles content and triages review comments.
2. **Fact reviewer:** verifies facts within their domain of knowledge.
3. **Accountable owner:** accountable for decisions or improvements in their service/process scope.
4. **Approver / publisher:** confirms release readiness under policy.

Release approvers should not arbitrarily alter verified technical facts without evidence. Technical reviewers do not automatically hold authority to clear sensitive disclosures.

## 4. Preparing the Report Draft for Review

Before sending out, the author must assemble a structured draft and mark incomplete sections clearly. Never circulate scattered notes as if they were final conclusions.

A typical report includes:

- Executive summary and user impact.
- Scope, timeframe, and involved services.
- Sourced timeline with time zones.
- Confirmed facts.
- Direct causes and contributing factors, with confidence levels.
- Key decisions and context at decision time.
- What went well, what needs improvement, and lessons.
- Action list with owners, deadlines, and verification methods.
- Evidence appendix or access-controlled links to sources.

### Labeling Confidence Levels

Use consistent distinctions:

| Label | Meaning | Phrasing |
|---|---|---|
| **Confirmed fact** | Backed by reliable sources within stated scope | "Metrics in region A recorded..." |
| **Supported finding** | Backed by multiple evidence sources, with noted limits | "Sampled traces indicate..." |
| **Hypothesis** | Explanation requiring further checks | "One possibility is..." |
| **Unknown / open question** | Insufficient data to conclude | "Not yet determined..." |
| **Decision** | Choice made by authorized person | "IC decided..." |
| **Action** | Improvement work to execute | "Owner will add..." |

Never promote a hypothesis to fact just because many people agree. Never use absolute phrasing if evidence covers only part of traffic, one region, or sampled traces.

### Preparing the Evidence Index

Every major conclusion should link to retrievable sources:

| Evidence ID | Content | Source | Scope / Limitations |
|---|---|---|---|
| E-01 | 5xx alert switched to firing | Alert event | Production, region A |
| E-02 | Downstream trace timeouts | Trace store | Sampled failing traces |
| E-03 | Config change completed | Change record | Specific service and timestamp |
| E-04 | Synthetic checkout failed | Probe result | Test account, location A |

Evidence paths need appropriate access controls and must avoid tokens or personal data. Where retention is short, record IDs, timestamps, and archival locations per policy.

## 5. Designing the Review Process and Deadlines

A clear review loop defines scope, recipients, response deadlines, and comment resolution rules. Deadlines depend on severity, organizational obligations, and team availability; never enforce one rigid day-count across all incidents.

### Suggested Workflow

~~~mermaid
flowchart TD
    A["Author completes draft and evidence index"] --> B["Identify reviewers by domain and accountability"]
    B --> C["Send versioned draft with scope and deadline"]
    C --> D["Reviewers check facts, context, analysis, and actions"]
    D --> E["Author categorizes and resolves comments"]
    E --> F{"Remaining disagreements or sensitive issues?"}
    F -- "Yes" --> G["Consult authorized owner/specialist; record rationale"]
    G --> E
    F -- "No" --> H["Verify action owners, approvals, and sharing rights"]
    H --> I{"Ready for publication?"}
    I -- "Not yet" --> E
    I -- "Ready" --> J["Publish final version and track actions"]
~~~

### What to State When Sending for Review

- Incident title and report ID.
- Draft version and update date.
- Specific sections the reviewer should check.
- Feedback type requested: fact check, technical review, action feasibility, privacy/security, or approval.
- Response deadline and how to flag inability to review on time.
- Where to leave comments and who coordinates resolution.
- How non-responses are handled.

Never treat silence as factual confirmation or agreement unless organizational policy explicitly defines it for a specific approval type. If a reviewer does not respond, record pending status and escalate to accountable owners where needed.

## 6. Layer-by-Layer Content Review

A layered checklist prevents reviewers from editing prose while overlooking critical inaccuracies.

### 6.1. Impact and Scope

Check:

- Are affected services, journeys, regions, tenants, and customer cohorts accurate?
- Are error counts, latencies, durations, and transaction numbers sourced?
- Is confirmed impact separated from estimates?
- Are unmeasured user groups or systems noted?
- Are recovery claims backed by agreed criteria?

If figures change after aggregation, document the time window and reason for adjustment. Never round numbers in ways that misrepresent impact severity.

### 6.2. Timeline and Decisions

Check:

- Do timestamps clearly state time zones and timestamp types?
- Was event time confused with alert send time or human recognition time?
- Do decisions state decision-maker, rationale, and info available then?
- Do mitigations document scope, results, and risks?
- Does the timeline reflect late-arriving data or subsequent corrections?

### 6.3. Technical Analysis and Contributing Factors

Check:

- Do conclusions link to evidence and explain mechanisms?
- Are root causes distinguished from triggers, symptoms, and contributing factors?
- Are unverified hypotheses flagged?
- Are counter-evidence and telemetry limits noted?
- Were critical dependencies or system conditions overlooked?

Never accept a conclusion simply because it matches a reviewer's intuition. Require sources or downgrade confidence.

### 6.4. Describing People and Decisions

Check:

- Does the report describe actions and context rather than labeling character?
- Does hindsight bias judge earlier choices?
- Does it capture info, tools, authority, and constraints operators had then?
- Does any phrasing imply blame without evidence?
- Were positive contributions by participants omitted?

If any sentence implies one individual was the sole cause, re-examine mechanisms and system conditions.

### 6.5. Actions and Ownership

Check:

- Does every action state desired outcome, owner, and timeframe?
- Did the owner confirm feasibility and authority to execute?
- Are there dependencies or resourcing needing accountable-owner resolution?
- Are completion criteria and effectiveness verification clear?
- Do actions address contributing conditions rather than telling individuals to "be more careful"?

### 6.6. Security, Privacy, and Shareability

Check:

- Are unnecessary credentials, tokens, PII, payloads, or customer data absent?
- Are sensitive vulnerability details or configs restricted?
- Do notification or evidence-retention duties require specialist input?
- Should a wide-distribution copy strip sensitive details while preserving technical conclusions?
- Do storage locations and access controls match policy?

When redacting sensitive content, preserve the original in an access-restricted store per policy and note the redacted edition. Never delete source evidence or alter conclusions to conceal issues.

## 7. Classifying and Resolving Comments

Authors should classify comments before editing. Every comment needs a responder and status.

| Comment Type | Example | Handling |
|---|---|---|
| **Factual correction** | Wrong timestamp, wrong metric, wrong service | Check source, fix, and cite evidence |
| **Missing context** | Omitted info on-call had at decision time | Add context if verifiable |
| **Technical challenge** | Root-cause mechanism unproven | Require evidence, test hypotheses, adjust confidence |
| **Interpretation disagreement** | Two teams read the same facts differently | Record both views, rationales, and open gaps |
| **Action feasibility** | Owner lacks authority or timeline is unrealistic | Adjust owner, dependencies, resourcing, or deadline |
| **Privacy/security concern** | Token or sensitive data present | Route to specialist reviewer and handle per policy |
| **Style / clarity** | Long sentence, unclear terms | Edit without changing meaning |
| **Approval request** | Needs sign-off to publish or fund | Route to accountable approver |

### Every Comment Needs a Status

Simple status scheme:

- **Open:** not yet reviewed.
- **Under review:** being verified or discussed.
- **Accepted:** agreed to edit.
- **Declined with rationale:** unchanged, with explanation and sources.
- **Resolved:** edit applied and verified.
- **Deferred:** moved to follow-up or future version, with owner and reason.

Never close comments with just "noted." Point to where the edit landed or why no edit was made.

### Sample Comment Log

| ID | Comment | Reviewer | Decision | Status |
|---|---|---|---|---|
| C-01 | Deploy timestamp uses UTC while caption says ICT | Release reviewer | Fix time zone label, verify against deployment event | Resolved |
| C-02 | Conclusion blaming provider lacks independent evidence | Payment reviewer | Downgrade to hypothesis, add unknown | Resolved |
| C-03 | Action assigns Platform team without named owner | Accountable owner | Assign service owner and deadline | Resolved |
| C-04 | Shared draft includes trace with customer data | Privacy reviewer | Replace with controlled trace reference | Resolved |

## 8. Resolving Disagreements and Dissenting Views

Disagreements do not always mean the report is flawed. Teams may hold different datasets, terminology, or scopes of responsibility. Match resolution to the nature of the disagreement.

### Disagreements Over Facts

Return to sources, queries, timestamps, units, sampling, and scope. If two sources measure different things, report both rather than arbitrarily picking one.

### Disagreements Over Technical Interpretation

Ask each view to state supporting facts, counter-evidence, and a test that could differentiate them. If unresolved, state limitations clearly and preserve multiple hypotheses.

### Disagreements Over Decision Context

Let decision-makers describe what they knew then. Reviewers can add facts they themselves knew that operators may have lacked. Separate retrospective evaluation from local rationality at action time.

### Disagreements Over Actions or Resources

Accountable owners prioritize within their authority and document rationale. If actions exceed authority or require budget, escalate to an authorized decision-maker. Never turn resource disagreements into arguments over who is at fault.

### When Consensus Is Not Reached

The report can state:

- Verified points all parties agree on.
- Each party's interpretation and supporting evidence.
- What remains undetermined.
- Who holds authority for operational or release decisions.
- Decision rationale and conditions to revisit.

Never demand participants sign off that they agree with every sentence. Confirming they read it, verifying domain facts, and agreeing with every interpretation are three separate things.

## 9. Ensuring Review Never Becomes Veto Power

A person or team may own the analyzed system, yet that does not grant authority to delete inconvenient facts. Reviews need balanced governance:

- Reviewers may demand evidence and flag inaccuracies.
- Authors must address feedback and document reasons when declining edits.
- Accountable owners decide actions and resourcing.
- Approvers confirm publication compliance with policy, without arbitrarily deleting verified facts.
- Dissenting views can be attached or noted in limitations if unresolved.
- If conflicts of interest arise, route reviews or approvals to a more independent party.

If a reviewer demands removing an evidence-backed conclusion without grounds, the author records the request, cites sources, and escalates to the accountable owner or governance body. Never edit reports just to appease senior titles.

## 10. Confirming Actions with Accountable Stakeholders

A report drives improvement only when actions are executable and tracked. Before publishing, authors confirm:

1. Actions define systemic issues to solve, not vague wishes.
2. Owners are specific roles or individuals who accepted accountability.
3. Owners hold authority, skills, and resources—or know where to escalate.
4. Deadlines or review milestones have grounded rationale.
5. Cross-team dependencies are explicitly recorded.
6. Completion criteria are testable.
7. Post-completion effectiveness has metrics or drill verification.

### Strong vs. Weak Actions

| Weak Action | Verifiable Action |
|---|---|
| "Improve monitoring" | "Observability owner adds regional checkout timeout alerts; verified via test alert and on-call routing drill" |
| "Train on-call" | "Service owner runs rollback drill with active migration; evaluated via checklist and completion time" |
| "Strengthen coordination" | "Incident management owner updates rosters and escalation paths; verified via full-role tabletop exercise" |
| "Monitor provider better" | "Payment owner adds outbound latency and error-classification dashboard; verified with production data and synthetic tests" |

If an action owner declines or cannot take the work, do not assign them anyway and mark it settled. Document the blocker, who decides resourcing, and the escalation date.

## 11. Versioning, Change History, and Approvals

Maintain one canonical source document so parallel copies are not edited independently. Each review round should record version/revision ID, update date, and editor.

### Version Control Rules

- Initial review draft marked Draft.
- After resolving comments, increment revision and summarize changes.
- Never overwrite comment histories or evidence.
- Every change to facts, conclusions, severity, or actions must cite rationale and sources.
- If updated post-release, publish a new revision noting what changed.
- Maintain access permissions matching content sensitivity.

### Separating Confirmation Types

| Sign-Off | Means | Does Not Mean |
|---|---|---|
| **Fact checked** | Reviewer confirms facts within their scope | Agreement with entire analysis |
| **Technical reviewed** | Technical analysis has been examined | Absolute certainty in root cause |
| **Action accepted** | Owner accepted action and completion criteria | Action is finished |
| **Privacy/security cleared** | Content meets domain review within scope | Safe to share externally with anyone |
| **Approved for release** | Authorized lead cleared publication per policy | Everyone agrees with every interpretation |

Even if processes do not require formal signatures, record who confirmed, confirmation scope, and timestamp. Never use a single generic "Approved" stamp for every review type.

## 12. Publishing the Report and Communicating Results

Before publishing, verify:

- Incident title, version, date, status, and accountable owner.
- Impact summary aligns with verified facts.
- Conclusions and evidence limitations are clearly stated.
- Actions have owners, deadlines, and verification criteria.
- Major comments are resolved or documented.
- Sensitive content handled per policy.
- Target audience and release channels approved.

### Audience-Specific Editions

Organizations may need multiple presentations from one source of truth:

- **Internal technical edition:** full evidence, dependencies, timeline, and actions.
- **Executive edition:** impact, risks, lessons, priorities, and resourcing.
- **Support/customer success edition:** user impact, customer talking points, and shareable action statuses.
- **Public/customer edition:** cleared information only, excluding PII, credentials, or sensitive security details.

Editions must stay consistent on facts and conclusions. Sensitive or unneeded details can be omitted for an audience, yet never alter event nature or misstate impact severity. If info cannot yet be disclosed, note restricted scope and approvers.

## 13. Practical Example: Reviewing a Checkout Report

### Initial Draft

Draft states: "checkout-api deploy caused system-wide outage. On-call was slow to roll back. Payment provider was the cause. Need to retrain on-call team."

During review, stakeholders submit comments:

- Release reviewer confirms deploy preceded rising errors, yet lacks evidence the deploy directly caused them.
- On-call notes dashboards showed only aggregate totals then, without regional segmentation.
- Payment reviewer points to adapter trace timeouts, yet provider status wasn't independently verified.
- Support notes some customers still completed orders, making "system-wide" inaccurate.
- Action owner rejects "retrain team" for lacking goals and measurable criteria.

### Resolution

| Content | Review Outcome |
|---|---|
| "Deploy caused outage" | Revised to "Errors rose post-deploy; causal link under investigation" |
| "On-call slow to roll back" | Added dashboard view, scope, and options available at decision time |
| "Provider was the cause" | Downgraded to hypothesis; requested outbound evidence and provider source |
| "System-wide" | Scoped by region, tenant, and verified metrics |
| "Retrain on-call team" | Replaced with actions for dashboard segmentation, rollback runbook, and drills |

### Outcome

The final report accurately scopes checkout degradation, separates facts from hypotheses, captures on-call decision context, and defines concrete actions. Unverified points stay in open questions rather than being scrubbed to fake completeness.

## 14. Sample Review Record and Comment Log

The template below illustrates tracking review state. Replace sample values with real data and store in an approved repository.

~~~yaml
report_id: PIR-EXAMPLE-001
incident_id: INC-EXAMPLE-001
revision: 2
status: in_review
author: "Postmortem author"
review_window:
  opened_at: "2026-12-02T09:00:00Z"
  due_at: "Per agreed review schedule"
reviewers:
  - role: "Incident Commander"
    scope: "Timeline, severity, decisions"
    status: completed
  - role: "Service owner"
    scope: "Technical findings and service impact"
    status: completed
  - role: "Privacy reviewer"
    scope: "Sensitive data and sharing scope"
    status: pending
comments:
  - id: C-01
    category: factual_correction
    reviewer: "Release reviewer"
    status: resolved
    resolution: "Fixed timestamp against deployment event"
  - id: C-02
    category: technical_challenge
    reviewer: "Payment owner"
    status: resolved
    resolution: "Downgraded provider conclusion to hypothesis"
  - id: C-03
    category: action_feasibility
    reviewer: "Platform owner"
    status: open
    resolution: null
actions:
  - id: PIR-A01
    owner: "Observability owner"
    accepted: true
    due: "Per improvement plan"
    verification: "Test alert by region"
approvals:
  fact_review: completed
  technical_review: completed
  privacy_security_review: pending
  release_approval: pending
unresolved_disagreements:
  - "Insufficient evidence to determine whether provider or adapter initiated timeouts"
release:
  version: null
  published_at: null
~~~

Comment logs should retain feedback, sender, date, decision, and rationale. Avoid storing sensitive data inside comment fields when controlled evidence references work.

## 15. Common Review Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Sending drafts without version or deadline | Reviewers don't know which version or when to reply | Add revision, scope, and response deadline |
| Inviting only managers, skipping frontline responders | Misses operational context | Invite on-call and direct actors within scope |
| Reviewers edit directly without rationale | History lost and untraceable | Use comment logs and change summaries |
| Treating silence as agreement | Facts or actions remain unconfirmed | Log pending status and escalate |
| Letting one group erase unfavorable findings | Report loses integrity | Rely on evidence, rationale, and independent governance |
| Forcing unanimous consensus | Suppresses valid dissent | Record unresolved disagreements and conclusion limits |
| Proofreading style only | Numerical or logical errors survive | Review layer by layer |
| Actions without owners or verification criteria | Lessons never happen | Confirm owners, deadlines, and verification |
| Broadly sharing raw technical reports | Leaks data or security details | Build audience-appropriate editions and control access |
| Publishing without tracking actions | Report becomes mere paperwork | Link actions to work tracking systems |

## 16. Self-Check Exercises

**Question 1.** A service owner asks to delete a fact about outage duration because it makes the team look bad, yet metrics and incident logs support the figure. What should the author do?

**Guidance:** Ask for evidence if the number is claimed inaccurate; re-verify windows and sources. If accurate, keep it with appropriate scope and context. Log the declined edit with rationale and escalate through governance if pressured to distort facts.

**Question 2.** A reviewer disagrees that the provider caused the outage. How should the report handle it?

**Guidance:** Inspect outbound evidence, traces, provider status, and competing hypotheses. If insufficient, downgrade to hypothesis or open question; do not force consensus.

**Question 3.** An action owner says the deadline is unfeasible due to another team's dependency. Should the action be dropped?

**Guidance:** Never drop unilaterally. Record the dependency, ask the owner to coordinate or escalate to an accountable manager for priority/resourcing. Adjust the deadline with rationale and a checkpoint.

**Question 4.** The privacy reviewer asks to strip customer payloads from the shared edition. Does this compromise report integrity?

**Guidance:** No, provided originals/evidence stay stored per policy and the shared copy removes only unnecessary data while keeping facts, scope, and conclusions intact. Document versioning and access controls.

**Question 5.** A reviewer confirmed facts yet disagrees with the interpretation section. Can they be recorded as approving the whole report?

**Guidance:** No. Record exact scope: fact checked, technical review, or approval. Where disagreements remain, log rationales and who holds release authority.

## 17. Review Completion and Publication Checklist

- [ ] Draft includes revision, author, scope, and update date.
- [ ] Reviewers assigned by expertise and accountability.
- [ ] Direct participants had a chance to verify context and decisions.
- [ ] Facts, timeline, impact, and evidence links verified.
- [ ] Root causes, triggers, contributing factors, and hypotheses separated.
- [ ] Language is blameless and avoids hindsight bias.
- [ ] Comments categorized with status and rationale.
- [ ] Unresolved disagreements documented without forced consensus.
- [ ] Actions have confirmed owners, deadlines, dependencies, and completion criteria.
- [ ] Privacy/security/legal reviews completed where required.
- [ ] Approvals recorded with exact scope and authorized leads.
- [ ] Published edition stays consistent with facts and conclusions.
- [ ] Access permissions and distribution targets match policy.
- [ ] Actions tracked in a system with post-release effectiveness reviews scheduled.

**The output of the review cycle** is a credible report with clear edit history and scoped sign-offs; remaining disagreements are represented honestly; improvement actions have accountable owners and verification methods. This turns the post-incident report into an organizational learning and reliability-improvement asset rather than a formality to close a ticket.
