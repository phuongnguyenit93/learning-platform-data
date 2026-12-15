# Consulting Stakeholders

A product team wants to analyze usage behavior to personalize experiences. Engineers find the solution feasible, yet support realizes users do not understand how long data is tracked; security discovers info will pass through a new vendor; a group of users worries data will rank them without a way to fix wrong results. If a privacy impact assessment is conducted solely by the feature designer, many consequences can be missed.

**Consulting stakeholders** is the proactive process of gathering, verifying, and responding to input from people who hold responsibility, expertise, or may be affected by personal data processing. Within the **DPIA and PIA** chapter of **Data Protection and Privacy** (`SECURITY_DATA_PROTECTION_PRIVACY`), consultation brings **Privacy by Design** into decisions on purposes, data minimization, transparent notices, data subject rights, sharing, retention, deletion, and risk control.

After this lesson, you will be able to:

1. Identify which groups should be consulted in a PIA/DPIA and the value of each group's perspective.
2. Organize consultations safely, timely, with clear goals and methods.
3. Gather evidence on real-world impacts on individuals, especially vulnerable groups.
4. Translate feedback into risks, design options, controls, accountable owners, and test evidence.
5. Distinguish internal consultation, consulting affected individuals, and procedures with competent authorities when required by applicable law.

## 1. Why Does a PIA/DPIA Need Consultation?

**Privacy Impact Assessment (PIA)** and **Data Protection Impact Assessment (DPIA)** are structured assessments of personal data processing activities, necessity, proportionality, individual impacts, and controls. Terminology, mandatory criteria, dossier content, and legal duties vary by jurisdiction, data type, and organization. This lesson uses **PIA/DPIA** broadly for assessment work, without assuming a single legal form or timeline.

While architecture diagrams show where data flows, consultation helps answer:

- **Who is affected?** Are there people, groups, or usage contexts overlooked by designers?
- **How might they be impacted?** Information leaks, loss of control, surveillance, misclassification, discrimination, financial harm, or safety risk?
- **Are there less intrusive options?** Collect fewer fields, process on-device, aggregate data, shorten retention, limit recipients, or drop unneeded features?
- **Can controls operate in practice?** Do real users understand how to withdraw choice? Can engineers purge caches and vendor data? Are access rights tested?

Meaningful consultation differs from circulating docs for end-of-project sign-off. Consulted parties must understand scope, have a chance to raise challenges **before hard-to-reverse decisions**, and receive feedback on how their input was handled.

**Consultation does not replace approval accountability.** Majority support for a feature does not prove all processing is lawful or low risk. A grounded warning from a small group can still determine that a product needs redesign.

## 2. Identifying Stakeholders

Map people who **decide**, **design/operate**, **assess controls**, **receive data**, and **are affected**. Do not invite only people on the org chart.

| Group | Knowledge or Perspective | Topics to Consult |
|---|---|---|
| Product / business owners | Purposes, needs, and rollout options. | What data is truly needed? Are less intrusive choices available? |
| Data owners | Sources, classification, quality, and data lifecycle. | Who holds authority to decide sharing and deletion? |
| Engineering, architecture, operations | APIs, data flows, caches, logs, backups, and system limits. | Where is data copied? Can controls be enforced? |
| Information security / IAM | Authorization, encryption, monitoring, attack scenarios, response. | What unexpected access or disclosure paths exist? |
| Privacy/DPO if present | Individual rights, processing principles, risk governance. | What privacy impacts and measures were overlooked? |
| Legal / compliance | Market laws, obligations, contracts, and procedures. | When are DPIA, consultation, or regulatory notice required? |
| Customer care, UX, user research | Complaints, real behavior, comprehension, and accessibility. | Can users understand and adjust choices? |
| Data subjects or suitable representatives | Real-life consequences, perceived control, expectations. | How do this data and these decisions affect them? |
| Vendors / data processors | External services, subprocessors, stored data, deletion limits. | Are there undescribed recipients or copies? |
| Vulnerable groups or representative bodies | Specific hazards by age, accessibility, power dynamics. | What impacts might general surveys miss? |

It is unnecessary to invite every group for every activity. Prioritize based on **risk level**, **potential harm**, **decision accountability**, **information gaps**, and **sharing scope**. Record who was invited, who lacked representation, why, and how evidence gaps were compensated.

### Participants May Have Conflicts of Interest

Vendors may assert their service is secure yet have commercial incentives to be selected. Developers may prioritize speed; employees may hesitate to oppose monitoring tools proposed by management. Separate **expert input** from **authorized decisions**, record contributor roles, and create independent feedback channels where appropriate.

## 3. When Should Consultation Happen?

Consultation must begin **while time remains to choose lower-data processing**, then repeat at significant change milestones.

```mermaid
flowchart LR
    A[Define purpose] --> B[Early consult: who is affected?]
    B --> C[Map data and options]
    C --> D[Consult experts and users]
    D --> E[Assess risk, design controls]
    E --> F[Feedback and resolve disagreements]
    F --> G[Approve / redesign]
    G --> H[Test and monitor]
    H -->|Data, purpose, or risk changes| B
```

| Milestone | Consultation Questions | Outputs |
|---|---|---|
| Initiation | Is processing genuinely needed? Who is affected? | Purpose, alternatives, subject groups. |
| Preliminary design | Which fields, recipients, flows, and durations are necessary? | Processing diagram, data inventory, and risk hypotheses. |
| Before key decisions | Which mitigation measures actually fit? | Feedback, decisions, projected residual risk. |
| Pre-release | Have access rights, deletion, notices, and complaints been tested? | Test evidence and release conditions. |
| In operations | What complaints, incidents, or changes invalidate old assessments? | PIA/DPIA updates, owners, and review plans. |

**Changes potentially requiring re-consultation:** adding purposes, sensitive data, user groups, or recipients; deploying new AI/profiling; changing vendors or processing countries; extending retention; altering permission structures; serious incidents or user reports. Review cadence depends on change magnitude, obligations, and approved governance policies.

## 4. Planning Consultation

A consultation plan should record:

1. **Objective:** identify impacts, compare options, or verify measure feasibility?
2. **Scope:** features, data, affected people, sharing flows, and unassessed parts.
3. **Participants:** roles, representative selection, group diversity, potential conflicts of interest.
4. **Methods:** workshops, interviews, surveys, UI testing, doc reviews, or independent challenge.
5. **Information protection:** provided materials, permitted identifying data, channels, view rights, and retention.
6. **Schedule and duties:** who facilitates, logs input, decides, tests, and replies to participants.
7. **Completion criteria:** which inputs must be resolved pre-release, which risks require tier escalation.

Example plan for a lesson-recommendation feature:

| Activity | Participating Groups | Content | Output |
|---|---|---|---|
| Technical workshop | Product, Engineering, Data Owner, Security | Can recommendations work without location/contacts? | Data diagram and minimal option. |
| Policy review | Privacy/DPO, Legal | Purpose, processing conditions, child users if any, rights. | Condition list and missing items. |
| User interviews | Diverse users and valid reps when needed | Do they understand data usage and opt-out? | Experience and transparency risks. |
| Processor review | Procurement, Security, Vendor Owner | Which fields does SDK send, where, how is deletion supported? | Vendor profile and control gaps. |
| Decision meeting | Project owner, Privacy, Security | Are measures backed by evidence? | Residual risk, owners, and decision. |

For hard-to-reach groups, plans should note barriers and alternatives. Avoid inviting only product fans or easy-to-reach staff and claiming that sample represents all users.

## 5. Selecting Consultation Methods

| Method | Strengths | Limits to Control |
|---|---|---|
| Semi-structured interviews | Uncovers unforeseen privacy impacts. | Leading questions; response data can be sensitive. |
| Cross-functional workshops | Finds cross-system risk points and splits duties. | One group or management tier may dominate. |
| Surveys | Reaches many people and gauges comprehension trends. | Self-selected samples may skew; closed questions miss harms. |
| UI testing | Directly tests comprehension and changing choices. | Needs realistic context and diverse participants. |
| Architecture review / threat modeling | Spots risks via APIs, IAM, logs, caches, processors. | May over-focus on security, missing social harms. |
| Independent challenge | Reduces bias when projects hold conflicts or high risk. | Must supply full evidence and state review limits. |
| Assisted-access consultation | Captures views from underrepresented groups. | Requires context-appropriate language, format, and reps. |

Ask open questions like **"If this data appears on a lock screen, what could happen?"** rather than **"Do you agree this notification is safe?"**. Present real options: not deploying, aggregated data, local processing, collecting less, or shorter retention; do not ask only whether participants accept a single option.

## 6. Consulting Affected Individuals Safely

Affected people need not know the term "DPIA," yet they understand usage situations: shared devices, off-hours tracking, inability to refuse collection, wrong predictions, or difficulty deleting accounts. Describe **via everyday examples**, explaining risks and choices rather than handing over technical specs.

Before gathering input, inform participants:

- Who organizes, consultation purpose, and info collected during the process.
- Whether participation is voluntary, how to skip questions or withdraw where appropriate.
- Whether audio/video is recorded, who sees responses, whether quotes or IDs are published.
- How long feedback data is kept, contact channel, and relevant rights under applicable rules.
- How input may inform decisions; do not promise every suggestion will be adopted.

**Agreeing to an interview does not equal consenting to product data collection for the activity being assessed.** Purposes and processing conditions for research vs. product features must be defined separately.

### Considering Vulnerable Groups

For **children**, participation must suit age, capacity, the child's best interests, and legal representative rules under applicable law. Avoid asking children to share sensitive personal stories just for quotes.

For **employees**, surveys on monitoring tools run by management make staff hesitate to object. Consider independent channels, de-identifying responses, and preventing outputs from feeding performance reviews.

For **people with disabilities, low tech access, or language barriers**, pick clear formats and needed support. If direct consultation is unfeasible, note limits and use secondary research, experts, representative orgs, or supplemental testing.

### When Direct Consultation Is Not Possible

Sometimes anti-fraud mechanics must stay confidential, suitable samples cannot be recruited, or asking creates added risk. Record **specific reasons**, approve exceptions if workflows require, use quality alternative evidence, state limits, and set review dates. **Never interpret "no comment" as "consent."**

## 7. Risk-Based Consultation Question Set

| Topic | Question | Evidence to Inspect |
|---|---|---|
| Purpose | Without this field, does the feature still work? | Business scenarios and alternatives. |
| Minimization | Can age brackets, aggregates, or on-device processing work? | Schemas, SDKs, queries, and test data. |
| Transparency | Do users understand purposes and recipients? | Notice samples and comprehension test results. |
| Individual rights | Can users access, fix, delete, object/withdraw when applicable? | UI, APIs, and request-handling workflows. |
| Authorization | Who sees per-person data? Are role checks sufficient? | Object-level permissions, logs, and negative tests. |
| Third parties | Who receives data; for which onward purposes may they use it? | Contracts, recipient lists, network flows. |
| Retention | How long does data sit in backups, queues, caches, analytics? | Retention rules, deletion and restore tests. |
| AI / profiling | How could wrong results cause harm or unfairness? | Model evaluations, appeal paths, human oversight. |
| Unintended impacts | What worst-case real-life scenarios could happen? | Scenarios and user feedback. |
| Operations | Who checks controls remain effective post-release? | SLAs, monitoring, bug reports, and owners. |

Never compel participants to disclose medical records, family circumstances, live accounts, or traumatic experiences when hypothetical scenarios suffice for assessment.

## 8. Auditable Logging and Feedback Response

PIA/DPIA should not merely write "consulted." Record at minimum **feedback ID**, participating group and capacity, timestamp, method, reviewed design version, linked risks, decision, rationale, implementer, verification evidence, and status.

| ID | Source | Feedback | Risk ID | Handling Direction | Status |
|---|---|---|---|---|---|
| `F-01` | Test user | Push notification reveals sensitive info on lock screen. | `R-03` | Switch to generic alert, view details post-auth. | Accepted, awaiting testing. |
| `F-02` | Analytics team | Wants longer behavioral history to measure efficacy. | `R-07` | Test aggregated metrics and shorter limits. | Needs verification. |
| `F-03` | Vendor | Does not yet support log deletion within proposed window. | `R-09` | Evaluate switching vendor or changing data flow. | Open. |

Illustrative data structure template *for organizations to customize*:

```yaml
consultation_id: PIA-CONSULT-014
assessment_ref: PIA-2026-017
design_version: 3
participant_group: affected_users
method: moderated_usability_test
feedback_id: F-01
issue: lock_screen_preview_exposes_context
risk_ref: R-03
proposal: neutral_push_and_authenticated_detail
owner_role: mobile_product_owner
decision: accepted
decision_reason: reduces_unnecessary_disclosure
evidence_required: lock_screen_privacy_test
status: awaiting_verification
```

Separate participant identities from summaries whenever possible; keep verbatim interviews out of tickets, widely shared docs, or source repos. **Accepting a measure does not mean it has been implemented or tested successfully.**

### Turning Feedback into a Clear Decision

```mermaid
flowchart LR
    A[Feedback and evidence source] --> B[Link to risk/opportunity]
    B --> C[Verify impact and root cause]
    C --> D[Compare measures]
    D --> E[Reasoned decision]
    E --> F[Assign owner and test]
    F --> G[Assess residual risk]
    G --> H[Provide appropriate feedback on outcome]
```

If **rejecting** input, log verifiable reasons: e.g., proposal fails mandatory goal, other facts refute initial estimate, or equivalent controls fully address the risk. Writing "unsuitable" without explanation fails audits. If **accepting** input yet fixes remain unfinished, keep the risk open.

## 9. From Feedback to the PIA/DPIA Risk Register

Impact assessments must focus on **risks to individuals' rights and interests**, not just financial, brand, or sanction risks to the organization. Consequences include lost control, private-life exposure, excessive monitoring, lost opportunities, discrimination, or personal safety hazards.

One way to connect feedback to a risk register:

| Field | Example |
|---|---|
| Risk ID | `R-03: location-sharing-exposure` |
| Affected subjects | Users sharing devices or facing unsafe household situations |
| Cause | Location sharing enabled by default, lacking viewer and time limits |
| Consequence | Route exposure, loss of control, and stalking risk |
| Consultation evidence | `F-07`: users did not realize they were sharing continuously |
| Option | Drop continuous location if unneeded; if needed, default off and limit recipients/duration |
| Control owner | Product owner and authorization engineer |
| Verification | Test defaults, test revocation, unauthorized API tests, check logs and caches |
| Residual risk | Re-assess post-testing; never lower solely on commitments to implement |

### Distinguishing Hypotheses, Evidence, and Conclusions

- **Unverified feedback:** "Users might accidentally share location unintentionally." Log as a hazard requiring investigation and UI testing.
- **Reproducible evidence:** tests show sharing flows stay open after users toggle off. Clearer grounds to raise risk and fix bug.
- **Control commitment:** "Will add authorization." Not yet evidence of reduced risk.
- **Completion evidence:** object access tests, revocation tests, and approved config records confirm the control works.
- **Residual risk:** right after controls pass, exposure can still happen via shared devices or recipient screenshots; assess this separately.

Whenever feedback alters **purpose, collected data, recipients, retention, or subject rights**, update all processing diagrams and related docs; do not edit just one cell in a risk table.

## 10. Handling Disagreements, Conflicts of Interest, and Dissent

Business teams may want granular analytics, security wants investigative logs, users worry about tracking, engineers want fast launches. Consultation places each argument alongside **purpose, legal rules, impact, evidence, and alternatives**.

Disagreement resolution process:

1. **Reframe into testable questions:** "Need continuous GPS" becomes "Which business metrics are impossible using aggregated areas or point-in-time confirmation?"
2. **List real options:** do not build, minimize collection, process locally, restrict sharing, or retain shorter.
3. **Separate mandatory limits from preferences:** commercial benefits never erase rights and processing rules.
4. **Record all sides' reasoning:** including minority views, unknowns, sample representativeness, and missing checks.
5. **Escalate by authority:** authorized approvers decide based on residual risk assessment, consulting privacy/legal when needed.
6. **Explain decisions:** report back to participants appropriately without disclosing others' data.

Never equate **silence** with consensus. Non-responding groups should be marked "no input yet" and checked whether outreach needs supplementing prior to decisions. Never turn survey tallies into mechanisms legitimizing processing violating principles or applicable law.

**Disagreement example:** Product wants to keep full user chat logs "to improve AI." Privacy proposes synthetic test data and de-identified feedback. A sound decision process assesses how model quality is impacted, whether valid purposes/processing conditions exist, how users are informed and given control, and whether records and vendors can delete data. Until answered, do not treat the risk as accepted.

## 11. How Does Consulting Competent Authorities Differ from Stakeholder Consultation?

Distinguish **project consultation** from **prior consultation, registration, dossier filing, or seeking regulatory opinions** under specific laws.

Depending on country, controller/processor roles, data types, activity scope, and residual risk level, organizations may have to run DPIAs, retain or submit dossiers, and in certain cases consult competent authorities before processing. No single procedure and timeline applies universally.

Privacy/legal leads must clarify:

- Which legal regime governs the data, subjects, recipients, and processing regions?
- Which role does the organization hold in each processing activity?
- Do conditions trigger regulatory consultation, notification, or filing procedures?
- Which content, forms, deadlines, milestone triggers, and signatories does the procedure require?
- Which residual risks, unresolved inputs, and evidence limits must be disclosed?
- Who receives regulatory feedback and updates measures, decisions, and launch timing?

Consulting independent advisors or civil society orgs **does not replace mandatory legal procedures**; conversely, regulatory opinions do not execute technical controls by themselves. Keep clear records of documents, decisions, and accountable owners.

## 12. Protecting the Privacy of Consulted Participants Themselves

Consultation activities can generate **new personal data**: participant rosters, feedback on medical files, location, family hardships, employee info, recordings, or surveys. Apply defined purpose, minimization, authorization, and bounded retention to the consultation itself.

| Risk in Consultation | Appropriate Measure |
|---|---|
| Participant list exposes membership in a vulnerable group. | Use participant codes, restrict identity lists, never publish personal groupings. |
| Interviews capture extensive private-life details. | Use hypothetical scenarios, allow skipping questions, strip identities in summaries. |
| External survey tools auto-capture IP, device ID, answers. | Assess vendor, data fields, recipients, storage location, and duration. |
| Minutes or recordings get widely shared. | Disclose recording conditions per applicable rules, restrict access, use minimal summaries. |
| Employees fear evaluation for voicing dissent. | Separate identities from analysis, use independent channels or appropriate confidentiality. |
| Retaining raw records indefinitely post-PIA. | Set purpose- and rule-based retention; delete or de-identify when unneeded. |

Do not quote identifiable stories verbatim in widely distributed reports. If illustrating real cases, assess re-identification potential, strip details, and restrict readers.

## 13. Practice Scenario: Location-Based Attendance App

**Context:** A learning platform proposes taking student attendance via phone GPS. Product wants to reduce manual steps while capturing coordinates every 5 minutes to analyze commute times and let representatives track routes.

### Step 1 — Identify Affected People and Experts

- **Students and valid representatives:** risk of off-school surveillance, shared devices, no-phone cases, consequences if location leaks.
- **Teachers and schools:** attendance needs, handling late arrivals, fixing wrong attendance.
- **Privacy/legal:** conditions for processing children's data and relationships across school, vendor, and representatives.
- **Engineering/security:** GPS accuracy, APIs, access rights, logs, SDKs, and stopping collection.
- **Map or device vendors if any:** data leaving devices, storage location, reuse, or deletion support.

### Step 2 — Ask Neutral Questions

"Does attendance need to know a child is in class at one moment or require a continuous route?"; "If GPS is wrong or the battery dies, is the student marked absent and how is it fixed?"; "Can teacher roll call, class codes, or school devices work without collecting GPS?"; "Who views locations, for how long, and how can it be revoked?"

### Step 3 — Map Feedback to Measures

| Feedback / Risk | Option | Evidence Needed |
|---|---|---|
| Student lacks phone or GPS errs. | Alternative attendance channel and result correction. | Tests across varied devices, networks, and situations. |
| Continuous tracking unneeded to confirm presence. | Drop periodic location capture, consider non-GPS solutions. | Inspect code, SDKs, transmitted payloads, and logs. |
| Overly broad location viewers. | Do not build continuous tracking or enforce relationship/purpose policies. | Object permission tests and access history checks. |
| Location SDK stores data out of scope. | Swap SDK, restrict fields, or omit integration. | Vendor dossier and network traffic checks. |
| Student cannot fix wrong attendance. | Correction request flow, approver, evidenced response. | Testing with students and teachers. |

### Step 4 — Record Decision

Suppose after consultation, the team decides **not to deploy continuous GPS collection**, switching to in-class attendance via a lower-data approach. The PIA/DPIA dossier should log: considered options, feedback sources, rationale, processing conditions of the new solution, remaining measures, owners, verification results, and residual risks.

**Lesson:** effective consultation can lead to **eliminating an unnecessary processing activity altogether**, not just layering encryption over excessive collection.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Asking only developers. | Misses real-life impacts and recipient risks. | Map affected people and independent expertise. |
| Asking after signing contracts or launching. | Zero room left to change design. | Consult from purpose definition and before decision gates. |
| Treating high approval rate as sole basis. | Masks severe harm to minorities. | Weigh consequences, representativeness, and specific duties. |
| Confusing survey participation with data-processing consent. | Wrong processing purpose and conditions. | Separate consultation from product processing behavior. |
| Writing only "consulted." | Cannot trace reasoning and accountability. | Link feedback ID, risk ID, decision, owner, and tests. |
| Accepting measures without testing. | Risk drops on paper yet persists in practice. | Keep open until effectiveness evidence exists. |
| Collecting lots of sensitive data during interviews. | The PIA itself creates new privacy risks. | Trim questions, use codes, restrict viewers and duration. |
| Not replying to participants. | Erodes trust and misses unresolved findings. | Share outcomes within suitable scope and stay open to follow-up. |

## 15. Measuring Consultation Quality

Consultation cannot be judged merely by meeting count or survey response rate. Useful indicators include:

- **Coverage:** how thoroughly affected groups, experts, recipients, and key vendors participated?
- **Timeliness:** did input arrive before hard-to-reverse architecture/contract/launch gates?
- **Evidence quality:** are there tests, scenarios, and facts rather than generic sign-offs?
- **Reasoned feedback handling rate:** were inputs accepted, rejected with reasons, pending verification, or undecided?
- **Risk-reduction efficacy:** which measures are deployed and evidenced; any related post-release incidents or complaints?
- **Safety and accessibility:** did participants have independent, understandable channels without coercion to reveal excess info?
- **Updatability:** when purposes, data, partners, or risks change, is the consultation plan reopened?

The goal is **explainable, verifiable decisions**, not achieving the highest "consensus" percentage.

## 16. Pre-Sign-Off Checklist for PIA/DPIA

- [ ] Processing activity, purpose, data, subject groups, and recipients clearly defined.
- [ ] Stakeholder roster, selection rationale, underrepresented groups, and gap handling documented.
- [ ] Privacy/DPO if present, legal, security, data owners, engineering, and affected people consulted commensurate with risk.
- [ ] Input gathered while design changes, data reduction, or vendor switches remain feasible.
- [ ] Neutral questions; participants understand options and response paths.
- [ ] Safe participation, age appropriateness, accessibility, and power dynamics considered.
- [ ] Consultation itself has purpose, access limits, retention, and participant-data protection workflows.
- [ ] Each input has source, ID, risk link, decision, rationale, owner, and evidence.
- [ ] Silence or convenience samples never treated as proof everyone consents.
- [ ] Mitigation measures **implemented and verified**, not merely described on paper.
- [ ] Disagreements, evidence limits, and residual risks escalated to authorized decision makers.
- [ ] Consultation/dialogue obligations with competent authorities reviewed under applicable rules.
- [ ] Feedback mechanism for participants and post-launch issue intake in place.
- [ ] Re-review plan ready when data, purposes, subjects, vendors, or impacts change.

### Self-Check Questions

1. Why are developer and product owner views alone insufficient for a PIA/DPIA?
2. How can employees object to a monitoring system without pressure from management?
3. When does feedback from a small group matter more than overall satisfaction rates?
4. When affected individuals cannot be consulted directly, what limits and alternative evidence must be recorded?
5. Distinguish "consulted," "decided," and "mitigation measure verified."
6. Why must participants' identities and answers also be protected during assessment?

Consulting stakeholders turns PIA/DPIA into a **learning and accountable decision-making process**. Doing it well means inviting the right people, asking the right questions, welcoming dissenting feedback, minimizing unnecessary data in both the product and consultation itself, then tying every finding to decisions, controls, and evidence. This approach protects data subject rights from design through operations and whenever processing evolves.
