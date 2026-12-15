# When Is an Impact Assessment Needed?

> **Chapter:** DPIA and PIA  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — protecting privacy throughout the entire personal data lifecycle, from purpose specification and data minimization to transparent notice and data subject rights; practicing Privacy by Design, managing sharing, retention, deletion, and privacy impact assessments.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **PIA** (*Privacy Impact Assessment*) and **DPIA** (*Data Protection Impact Assessment*) and explain why the assessment decision must be made **before** deploying processing activities.
2. Identify situations likely to pose **high risks to the rights and interests of individuals**, such as large-scale monitoring, behavioral profiling, automated decisions with significant impact, or processing sensitive data.
3. Perform **DPIA/PIA screening** for new projects, or changes in purpose, scale, data, technology, recipients, or retention lifecycle.
4. Distinguish **mandatory legal assessment obligations**, **risk-based assessments**, and **voluntary assessments under organizational policy**.
5. Document the rationale for "full DPIA needed / not needed," approval accountability, review milestones, and immediate controls required.
6. Connect assessment decisions with **data minimization, transparency, subject rights, sharing, retention, deletion**, and Privacy by Design.

## 2. What Questions Do PIA and DPIA Solve?

An application may use personal data exactly as intended yet still cause major unforeseen impacts: combining data sources so an individual becomes identifiable, collecting overly granular location, automatically denying services, or sending information to partners users did not expect.

**PIA (Privacy Impact Assessment)** is a structured review to determine how an activity, product, or system may affect individuals' privacy, expectations, and control over data; then select risk-reduction measures and record accountability.

**DPIA (Data Protection Impact Assessment)** usually refers to a more formal process focused on personal data processing and risks to data subjects' rights and interests under a specific legal framework or standard. For instance, the European Union's GDPR uses the term DPIA and requires performing it prior to processing likely to result in a high risk. Other countries or sectors may have different form names, scopes, obligations, and timelines.

**Do not treat the two terms as completely identical across all laws.** In this course:

- **PIA** is the broad term for privacy impact assessment activities, including during the design phase when a legal DPIA requirement may not yet be triggered.
- **DPIA** is an in-depth assessment of personal data processing activities, performed per applicable legal requirements or risk governance decisions.
- **Screening** is a brief step to decide whether a full assessment is required and why; screening **does not replace** a DPIA when a DPIA is mandatory.

### 2.1. Assessing Risk for Whom?

A DPIA/PIA must look from the perspective of the **affected individual**, not only from business loss or system attack risk.

| Perspective | Example Questions |
|---|---|
| Technical security | Can servers be accessed without authorization; can data be leaked or altered? |
| Privacy | Does processing cause individuals to be tracked, discriminated against, lose control, or have sensitive information inferred? |
| Practical rights and interests | Could individuals be denied opportunities, suffer financial loss, reputational or safety harm, or face difficulty exercising rights? |
| Governance and compliance | Are purpose, processing basis, notice, recipients, retention, and accountability clear? |

A **very strongly encrypted** system may still require a DPIA if it collects large amounts of unnecessary data or uses data to make automated decisions that heavily affect people.

## 3. Three Sources Leading to an Assessment Decision

Not every processing activity automatically requires writing an in-depth DPIA. However, **every significant activity should have a way to determine assessment needs**, aligned with policy and applicable law.

### 3.1. Source 1 — Legal Regulations or Competent Authorities

A legal framework may:

- Require an assessment for a **specific type of processing activity**, data category, or processing actor role.
- Define criteria such as **high risk**, data characteristics, systematic monitoring, or use of new technologies.
- Issue a **list of activities requiring a DPIA**, an exemption list, or sectoral guidance.
- Specify forms, dossiers, receiving authorities, deadlines, update procedures, and separate consultation or notification duties.
- Impose additional procedures regarding **cross-border data transfers**, separate from or alongside processing impact assessments.

**Principle:** check effective laws, guidance documents, and policies **at the time the project takes place**, by country and processing role. Do not take a GDPR criterion or deadline and apply it by default to Vietnam or every other region. If there is a mandatory legal requirement, a low internal risk score **does not erase that obligation**.

### 3.2. Source 2 — Activities Likely to Pose High Risk

Even when not named on an explicit statutory list, consider a DPIA if the activity could create **significant privacy risks**.

Risk is assessed by **nature, scope, context, and purpose of processing**, along with sensitivity, affected subjects, likelihood, and consequence severity. One cannot conclude based solely on row counts in a database or number of data fields.

### 3.3. Source 3 — Policy and Privacy by Design Decisions

An organization may require a PIA/in-depth assessment when:

- Developing a new product based on user behavior.
- Starting cooperation with processors or broader data sharing.
- Significantly changing identification, retention, analytics, or access methods.
- Piloting a technology without sufficient privacy evidence.
- Incidents, complaints, or audits show an old assessment is no longer appropriate.

**Early assessment is a design tool.** Once documentation is only done after the system has collected and shared data, changing architecture, UI, and partner arrangements becomes much harder.

## 4. Indicators That Usually Trigger an In-Depth DPIA/PIA

The table below lists **screening signals**, not a mandatory legal checklist uniform everywhere.

| Indicator | Example | Why Worth Assessing |
|---|---|---|
| **Systematic evaluation/scoring of people** | Credit scoring, risk profiling, ranking candidates or employees | Can affect opportunities, entitlements, introduce bias, and be hard to contest |
| **Automated decisions with significant effects** | System automatically rejects loans or access to critical services | Hard to explain; errors can cause severe and lasting consequences |
| **Regular or systematic monitoring** | Continuous location tracking, cross-site behavior, public area observation | Can build behavioral profiles and create a surveillance effect |
| **Processing sensitive data** | Health, biometrics, detailed financial info, or sensitive data under applicable law | Exposure, inference, or misuse can cause substantial harm |
| **Large-scale processing** | Analyzing behavior of large customer volumes over long periods | Increases affected headcount, linkability, and systemic impact |
| **Combining multiple data sources** | Joining purchase history, location, app behavior, and external data | Can generate new information users did not anticipate |
| **New technologies or uses** | Facial recognition, AI attribute inference, new sensor systems | Risks and explainability/verifiability are unclear |
| **Vulnerable or dependent individuals** | Children, patients, employees in imbalanced power relationships | Ability to refuse, self-protect, or exercise rights may be limited |
| **No genuine choice** | Essential service forces users to accept excessive tracking | Users struggle to avoid impact or alter decisions |
| **Multi-party / cross-border sharing** | Transferring personal profiles to multiple vendors or foreign affiliates | Hard to control recipients, copies, rights, and deletion execution |
| **Prolonged retention or hard to delete** | Indefinite detailed records, many copies, or model training data | Increases exposure window and hinders exercising subject rights |
| **Behavior misaligned with expectations** | Using delivery data for ads or inferring private life | May constitute purpose creep and break initial transparency |

**Having one indicator does not mean identical legal conclusions in every jurisdiction.** On the other hand, several moderate indicators can combine into high risk. For example, a dataset that is not huge yet combines **biometrics, children, and automated decisions** still warrants serious assessment.

### 4.1. "Large Scale" Is Not Just One Number

To gauge scale, examine together:

- Number of individuals or proportion of the population involved.
- Volume and granularity of data per person.
- Processing duration, frequency, and continuity of tracking.
- Geographical reach, channels, organizations, and recipients.
- Ability to join records to infer personal profiles.

For example, 50,000 events does not mean 50,000 people; a system with 500 people logging location every minute for years poses a different risk than 50,000 people holding minimal booking details.

Do not use a threshold like "over 10,000 people definitely requires a DPIA" unless **the applicable legal/policy source actually specifies it**.

### 4.2. When Is "New Technology" a Signal?

Using AI, cloud, or microservices does not automatically mandate a DPIA. What matters is the **novelty of the processing approach and consequences for individuals**:

- Does it create new inferred data types, such as health or emotion, from originally non-sensitive signals?
- Does it track continuously at unprecedented granularity?
- Is it hard to explain or correct decisions when the model errs?
- Is it hard to remove data from models, embeddings, training sets, or vendors?
- Does it markedly alter user control, recipients, or data scope?

An internal chatbot answering questions strictly from public docs differs in nature from a chatbot reading **full patient records** and automatically recommending changes to service eligibility.

## 5. Timing for Screening and Assessment

**Perform screening early in the project lifecycle**, ideally as soon as purpose, data, and processing flows are clear; complete mandatory or necessary DPIAs before putting high-risk activities into live operation.

| Timing | Expected Action |
|---|---|
| **Idea initiation / business requirements** | Record purpose, data types, subject groups, processing roles, and risk indicators; run initial screening |
| **Architecture design / vendor selection** | Check data boundaries, sharing mechanisms, necessity, and less intrusive options |
| **Before collecting, testing with real data, or operating** | Finalize necessary assessment, controls, approval, and launch conditions |
| **During pilot / phased rollout** | Verify assumptions, limit participants, monitor risks, and update on deviations |
| **Before significant changes** | Re-screen for new purposes, tech, data, scope, vendors, or recipients |
| **Periodic review or trigger events** | Revisit safeguards and risks upon incidents, complaints, new findings, law or flow changes |
| **End of processing activity** | Confirm retention limits, deletion, handover, copies, and post-processing duties |

**Do not use a DPIA as a post-launch rubber stamp.** Once real data enters testing, the project has already begun processing. If screening determines pre-assessment is required, build the assessment into design and respective pilot approvals.

### 5.1. Must We Re-Assess If an Old DPIA Exists?

An **existing assessment can be updated** when it remains the relevant processing activity, but evaluate how changes affect initial assumptions.

Examples of significant changes:

- Moving from visit counts to long-term behavioral tracking by individual ID.
- Moving from adult data to adding children's data.
- Moving from domestic storage only to sharing with a vendor in another region.
- Moving from decision support for staff to automated decisions without human review.
- Moving from 30-day retention to keeping records for years or using them for model training.
- Moving from single-source processing to linking location, transactions, and third-party profiles.
- Moving from internal exports to publishing or sharing with a broader recipient group.
- An actual incident showing recipients can re-identify data previously considered low risk.

For minor changes covered by an existing DPIA, one may **add a supplemental note deciding a full re-assessment is unnecessary**, with rationale and approver. Do not assume every UI tweak requires a new DPIA.

## 6. Screening Process to Decide Whether a Full DPIA Is Needed

A short workflow reduces oversights and avoids overusing lengthy forms for low-risk changes.

```mermaid
flowchart TD
    A["Project or processing activity change exists"] --> B["Identify purpose, data, subjects, recipients, and lifecycle"]
    B --> C{"Applicable regulation or mandatory list requires assessment?"}
    C -- "Yes" --> G["Perform required DPIA / dossier"]
    C -- "No or undetermined" --> D["Screen risk indicators for individual rights"]
    D --> E{"Likely high risk or insufficient evidence to rule out?"}
    E -- "Yes" --> G
    E -- "No" --> F["Record screening decision, rationale, and baseline controls"]
    F --> H["Deploy per approval and monitor re-trigger conditions"]
    G --> I["Define safeguards, residual risk, owner, and approval"]
    I --> J{"Residual risk and legal requirements addressed?"}
    J -- "No" --> K["Adjust design, limit scope, or consult per regulations"]
    K --> I
    J -- "Conditions met" --> H
```

**Note on the "undetermined" branch:** never treat lack of legal knowledge as a sign of "no obligation." Ask the responsible department to check. While awaiting determination, testing with high-risk personal data must be controlled per policy and applicable requirements.

### 6.1. Ten Core Screening Questions

| Question | Example Answers Increasing Scrutiny |
|---|---|
| 1. Are the purpose and processing basis clear and aligned with the original purpose? | "Reuse service logs for ad profiling" |
| 2. Is there sensitive data or inference of sensitive attributes? | "Infer medical conditions from usage behavior" |
| 3. Are there vulnerable subjects or dependent relationships? | "Tracking children or employees" |
| 4. Is there regular/systematic monitoring? | "Minute-by-minute GPS throughout working hours" |
| 5. Are there automated decisions with significant impact? | "Automatically block accounts receiving essential support" |
| 6. Is there long-term, large-scale processing, or multi-source linking? | "Join 5-year profiles with partner data" |
| 7. Is data shared with new parties or transferred to a new scope? | "Add 3 ad partners, transfer to a new region" |
| 8. Do users know, have choice, and meaningfully exercise rights? | "No way to object or delete analytics records" |
| 9. Can it be replaced with less data, aggregated, or evaluated anonymous data? | "Only need trends but keeping per-user location" |
| 10. If wrong, who is affected, how severely, and how easily remediated? | "A wrong decision causes loss of job opportunity" |

If several answers are unclear, the screening result should be **"more information needed"** or escalated to in-depth assessment, rather than checking "no" just to finish the workflow.

### 6.2. Screening Results Have Three Practical States

- **Full DPIA/PIA required:** applicable obligations, high-risk indicators, or organizational policy require it; must assign an owner and completion deadline prior to processing.
- **Full assessment not currently needed:** clear rationale exists that the activity is low risk and outside mandatory triggers; record controls and **re-assessment triggers**.
- **Inconclusive:** missing data on recipients, purpose, impact, technology, or regulations; require additional information and restrict uncontrolled rollout.

Avoid offering only two "Yes/No" buttons when the project team does not yet know which fields the activity will send to an external SDK.

## 7. Examples of Cases Typically Needing In-Depth Assessment

### 7.1. Facial Recognition in the Workplace

**Proposal:** company uses facial recognition cameras for attendance and access control.

**Signals:** processing biometric traits; systematic tracking; employment relationship with power imbalance; decisions affecting work hours and benefits; risk of biometric template exposure.

**Screening decision:** escalate to **in-depth DPIA/PIA and legal obligation check** before piloting with real data.

**Alternatives to examine:** employee badges, device authentication, less intrusive attendance tracking; restrict camera coverage, avoid biometrics if unnecessary.

**Key questions:** does the attendance purpose truly require collecting facial recognition; who can view it and how is data deleted upon departure?

### 7.2. Health App Sharing Information with an Analytics Platform

**Proposal:** app collects symptoms, medication times, and location to analyze engagement, then shares user-level events with a cloud vendor.

**Signals:** sensitive health data, source linking, long duration, external recipient, re-identification potential, and risk of inferring medical conditions.

**Screening decision:** requires in-depth DPIA/PIA and checks on specific rules for sharing, contracts, processing location, data transfer, and retention.

**Mitigations to consider:** cohort aggregation, reduce location fields, separate identifiers, shorten retention, restrict access, ensure users are informed and can exercise rights.

### 7.3. AI System Deciding Service Eligibility

**Proposal:** AI scoring model automatically approves/rejects subsidy or loan applications.

**Signals:** systematic human evaluation, potential significant consequences, bias/error risk and low explainability; multiple data sources and reuse cycles.

**Screening decision:** should conduct in-depth DPIA/PIA; also check obligations regarding automated decisions, fairness, and human review under applicable law.

**Mitigations:** test necessity of input features, evaluate group disparities, review process, appeal channels, and cap the influence of machine outputs.

### 7.4. Continuous Tracking of Courier Location

**Proposal:** delivery app logs GPS every few seconds, including off-shift hours, and keeps data for several years.

**Signals:** systematic location monitoring, employment relationship, high precision, long retention, and ability to infer home or personal routines.

**Screening decision:** requires strict screening; likely needs a full DPIA, especially if data is analyzed for performance reviews or shared with third parties.

**Mitigations:** locate only during active delivery trips, lower precision when appropriate, limit viewers, shorten retention, stop off-hours capture, and clarify objection paths.

### 7.5. Merging Two Customer Datasets

**Proposal:** join customer purchase history with social media and device data to predict income and health trends.

**Signals:** purpose change, source linking, and generating sensitive new attributes; hard for users to anticipate or restrict inferences.

**Screening decision:** should perform in-depth assessment **before running the join on real data**, checking basis for the new purpose and user explanations.

**Mitigations:** restrict input variables, use evaluated aggregated/anonymized analysis, drop unnecessary sensitive inferences, design rights and deletion for derived data.

## 8. When Can Screening and Routine Controls Suffice?

Some activities have small scope, clear purpose, no sensitive processing or significant impact, no new tracking/source joining, and existing controls. Examples:

| Scenario | Illustrative Handling |
|---|---|
| Changing app UI colors without adding data collection/use | Note no change in data processing; usually no full DPIA needed |
| Website remembers dark mode preference in `localStorage`, never sent to server | Brief screening on storage location, duration, and lack of personal ID linkage |
| Adding a "preferred language" field for UI display | Check purpose, storage, permissions, and transparency; may not need full DPIA |
| Changing order confirmation email routing between two internal services without adding data/recipients/retention | Update flow diagram and controls; re-assess if adding a new vendor |
| Counting total monthly orders, retaining no individual-level data in outputs | Check small-group risk and pipeline from source data; screening may suffice over full assessment |
| API bug fix not altering data, purpose, recipients, or access | Record change scope, verify no new impacts |

**Examples are not legal exemptions.** Even a project deemed low risk may need documentation under applicable rules or industry policies. Actual decisions must rely on data, technology, recipients, and applicable law.

### 8.1. No Full DPIA Needed Does Not Mean No Privacy Protection Needed

Even if screening concludes no in-depth DPIA is needed, the team must still:

- Define purpose and appropriate processing basis.
- Collect, share, and retain only necessary fields.
- Provide transparent notice and honor subject rights per regulations.
- Control access, logs, encryption, incident response, and data deletion.
- Record who decided, under what conditions, and when to review again.

These are **Privacy by Design** controls, not tasks performed only when a DPIA document exists.

## 9. Risk Assessment: Quantitative Criteria Support, Not Replace, Law

An organization may use an impact and likelihood table to **prioritize screening and determine the depth of study required**. For example:

| Consequence Level | Example Impact on Individuals |
|---|---|
| **Low** | Minor inconvenience, quick fix, no lasting consequences |
| **Medium** | Disclosure of private info causing significant nuisance or reduced control |
| **High** | Risk of discrimination, financial loss, lost opportunity, or clear reputational harm |
| **Very high** | Personal safety danger, severe hard-to-reverse harm, or impact on vulnerable groups |

| Likelihood | Review Cue |
|---|---|
| **Rare** | Requires multiple unlikely simultaneous conditions and has verified controls |
| **Possible** | Feasible attack/misuse path exists or controls still rely on manual steps |
| **Likely** | Product exposes information by default or many parties hold excess access |
| **Very likely** | Impact is part of the design intent itself, e.g., continuous surveillance |

Risks can be presented **pre-control** and **post-control**, recording scenarios, affected people, uncertainty levels, and supporting evidence.

Do not add up scores and conclude "7 points definitely needs no DPIA." **There is no universal arithmetic formula** replacing legal conditions; a very high-consequence risk needs assessment even if probability is hard to estimate.

### 9.1. A Common Scoring Mistake

A project team scores "hacker breach probability low thanks to strong encryption" and rates the whole project low risk. Yet the project **intentionally** records employee meetings to infer emotions and rank performance.

Privacy risks are not only about hackers. Inferring and evaluating people can cause impacts even without any attack. DPIA/PIA must examine **the impact of the processing itself operating as designed**, alongside misuse and incidents.

## 10. What Makes a Good Screening Record?

The template below is an **illustrative record**, using fictional values and conclusions needing approval under internal workflows; it is not a mandatory form from any authority.

```yaml
screening_id: "privacy-screen-2026-014"
project: "Feature usage trend statistics"
owner: "Product Analytics Team"
reviewed_on: "2026-11-30"
purpose: "Report daily usage counts"
data_categories:
  - "Non-identifying event code"
  - "Date"
  - "Feature group"
data_subjects: "App users"
processing_context:
  profiling: false
  automated_significant_decisions: false
  sensitive_data: false
  systematic_tracking: false
  combining_external_sources: false
  new_recipients: false
  large_scale_or_long_retention: false
applicable_legal_duty_checked: "Pending legal confirmation"
preliminary_result: "Inconclusive"
open_questions:
  - "Does the SDK automatically generate a device identifier?"
  - "Is raw IP sent to partners?"
actions:
  - "Inspect actual payloads before pilot"
  - "Privacy/Legal confirm applicable regulations"
reassessment_triggers:
  - "Adding per-user tracking"
  - "Adding analytics vendor"
```

**Why is the result "Inconclusive"?** A field named "non-identifying event code" does not prove the SDK is not collecting IPs or device IDs. The responsible party must check **actual data flows**, contracts, configurations, and outputs before deciding.

### 10.1. Minimum Fields to Record When Concluding

- **Project and version identifier:** which component, feature, and environment.
- **Purpose and processing basis:** whether purpose changes; which conditions apply.
- **Scope:** data categories, affected subjects, scale, systems, and recipients.
- **Risk indicators:** yes/no/unclear, with evidence and exceptions.
- **Legal and policy sources:** applicable version/documents, who checked them.
- **Conclusion:** full DPIA needed, not needed yet, or inconclusive; state reasons.
- **Immediate controls and pre-launch conditions:** data reduction, access separation, architecture changes, transparency.
- **Owner, reviewer, and re-assessment milestones:** who holds decision authority and what conditions trigger review.

**Do not put real user records into screening forms.** Describe via data categories, diagrams, counts, references, or dummy examples to avoid creating new risks when storing assessment records.

## 11. Once a DPIA Is Decided Needed, What Must Be Prepared?

This lesson focuses on **timing and trigger conditions**, yet for decisions to be meaningful, it helps to know full DPIA outputs typically must address these areas:

1. **Processing description:** purpose, systems, data flows, processor and recipient roles, copies, retention periods.
2. **Necessity and proportionality:** why these fields must be used, whether less intrusive options exist, whether purpose is clear and appropriate.
3. **Risks to individuals:** scenarios of exposure, inference, tracking, discrimination, difficulty exercising rights, misuse; likelihood and consequence severity.
4. **Risk mitigation measures:** minimization, anonymization/pseudonymization where suitable, encryption, access control, retention limits, third-party controls, transparency, and subject rights.
5. **Residual risk and decision:** who accepts, who must adjust, what conditions block rollout, whether consultation with a competent authority is required under regulations.
6. **Governance and review:** approval docs, tracker, check milestones, control implementation evidence, change-handling process.

Do not view a DPIA as "one-time approval never needing review." If residual risk is high or legal obligations remain unaddressed, the project may have to **adjust design, limit scope, or complete regulatory procedures** before deployment.

### 11.1. Privacy by Design in Impact-Reduction Options

| Issue Found During Screening | Design Options to Consider |
|---|---|
| Continuous location capture when only regional stats needed | Store only broad region, lower frequency, or aggregate on-device |
| Behavioral tracking via permanent ID | Scope ID, duration, reach, and separate purposes |
| Using full profiles for one report | Create minimal projection, group aggregation, and restrict access |
| Third party receives full dataset | Share needed fields only, contract terms, audit, deletion mechanism |
| Automated decisions with significant impact | Appropriate human review, explanation, and appeal/remediation mechanism |
| Hard-to-delete data across many copies | Data lineage, purpose-based TTLs, coordinated deletion, and backup management |
| Subjects do not understand processing | Clear notices, choice rights, rights execution channels, and responses |

The goal is not having a long DPIA document, but **changing how data is processed so risks to users drop demonstrably**.

## 12. Roles and Responsibilities When a DPIA Is Triggered

| Role | Suggested Responsibilities |
|---|---|
| **Project owner / processing purpose owner** | Describe real purpose, data, subjects, options, and risks; do not evade screening with vague wording |
| **Product / Business Analyst** | Translate needs into user flows, explore lower-data options and transparency requirements |
| **Engineering / Architecture** | Map data, storage, APIs, events, SDKs, partners, retention, deletability, and technical safeguards |
| **Security** | Assess unauthorized access, leakage, authentication, encryption, logs, integrations, and incident response |
| **Privacy / DPO or equivalent lead** | Guide screening, subject rights, privacy risks, DPIA, and review conditions |
| **Legal / Compliance** | Determine laws, processing roles, legal obligations, consultation/notice or specific procedures |
| **Procurement / Vendor Management** | Gather recipient info, processing locations, contracts, subprocessors, retention, and deletion |
| **Approving authority** | Make reasoned decisions, require design fixes or halt launch when conditions are unmet |

When a data *processor* provides services to a *controller* determining purposes, specific assignment of duties under law/contracts may differ. **Vendors must supply sufficient information**, while deciding who must prepare or file dossiers depends on actual legal roles. Do not conclude based merely on the title "service owner."

### 12.1. Do Not Turn Screening into an Opinion Vote

Saying "looks safe since everything uses a major cloud" does not replace evidence. Dossiers require inspectable inputs:

- Flow diagrams and sample payloads **with real data stripped**.
- Data inventory and justification for each field.
- List of recipients, SDKs, subprocessors, and storage locations.
- Retention periods of primaries, logs, caches, backups, and exports.
- Consent/notice/objection/opt-out workflows where applicable.
- Deletion scenarios and handling of data subject requests.
- Analysis of human impacts and alternative options.

## 13. Distinguishing DPIA from Related Assessments

Procedures are connected yet answer different questions.

| Activity | Core Question | Cannot Replace |
|---|---|---|
| **PIA / DPIA** | How does processing affect individuals' privacy, rights, and interests? | Does not directly replace technical security controls |
| **Security risk assessment** | What threats, vulnerabilities, and technical consequences exist for systems/info? | Does not assess necessity, fairness, or transparency of purpose |
| **Transfer impact assessment / transfer dossier** | Where does data go, under what legal conditions/mechanisms, and what impact do recipients/authorities at destination pose? | Does not assess internal processing purposes overall |
| **Vendor assessment** | How does the vendor secure, govern, and process data under contract? | Does not replace the data controller's purpose/risk decisions |
| **AI impact / fairness assessment** | Is the model biased, unfair, unexplainable, or how does it impact people? | Does not replace DPIA when personal data processing requires one |
| **Data protection notice / consent flow** | What are users told and how do they exercise choice? | Does not replace impact assessment and data lifecycle controls |

**Example:** transferring customer data to an overseas processor may require the organization to conduct a **processing impact assessment**, a **transfer assessment/dossier**, and a **vendor assessment**, depending on law and context. Do not lump requirements into a few-box checklist and assume all duties are complete.

## 14. Screening Mistakes That Commonly Lead to Missed DPIAs

### 14.1. Considering Only "User-Entered" Data

Personal data can also be **inferred or generated**: credit scores, behavioral traits, risk profiles, predicted locations, or embeddings linked to an individual. Asking only "do we collect national ID or email?" misses many analytics and AI systems.

### 14.2. Considering Only the Primary Database

Data can flow into logs, traces, caches, data warehouses, test environments, exports, support tools, and third parties. Screening must cover **collection through deletion**.

### 14.3. Treating Pseudonymization or Encryption as DPIA-Exempt

Encryption reduces unauthorized reading risk; pseudonymization reduces direct identity linkage. However, holders of keys/mapping tables or auxiliary data can still link records; surveillance purposes and social consequences still require examination.

### 14.4. Caring Only About Affected Headcount

A small activity targeting vulnerable individuals, highly sensitive data, or high-consequence decisions can still warrant in-depth assessment.

### 14.5. Waiting Until Right Before Release

By then third-party contracts, data models, and UI are locked in; switching to lower-collection designs is costly. Screening must appear at **ideation and design**, prior to processing real data if conditions require.

### 14.6. Cloning an Old DPIA Conclusion for a New Purpose

A DPIA for "app stability analytics" does not automatically cover "using technical events for ad targeting." Must re-screen whenever purposes, recipients, or methods change.

### 14.7. Writing "Consent Obtained" as Sufficient

Consent, where relevant, does not eliminate the need to assess risk, necessity, rights fulfillment, or statutory DPIA duties. In dependent relationships, evaluate genuine voluntariness and appropriate processing bases.

### 14.8. Having No Accountable Approver

If screening sits only in a developer's personal file, nobody ensures conclusions remain valid as the product scales. Must tie into change management and a specific owner.

## 15. Integrated Scenario: From Basic Analytics to Customer Profiling

**Phase 1 — E-commerce site counts daily page views.**  
The app sends only event codes containing no persistent IDs and outputs daily count reports. The team verifies no SDK collects unexpected IPs/IDs, retention is short, and no personal profiles are linked. After checking current obligations, the organization may record a **short screening** result if no full DPIA indicators apply.

**Phase 2 — Adding user IDs to track shopping journeys.**  
The product connects events to accounts across multiple devices and retains them long-term. Must **re-screen** due to persistent identifiers, new purpose, and increased behavioral inference capability.

**Phase 3 — Adding location data and partner purchase history to predict economic status.**  
The system combines multiple sources, infers sensitive lifestyle attributes, and shares predicted scores with marketing. Multiple risk indicators exist; should perform an **in-depth DPIA/PIA before deployment**, alongside checking choice, processing basis, recipients, alternatives, and retention.

**Phase 4 — Automatically deciding installment credit limits based on profiles.**  
The activity shifts from marketing suggestions to decisions with potential financial impact. Must **fully re-assess under the new scope**, without using Phase 1's screening as evidence.

### 15.1. Governance Takeaways from the Scenario

The same product can pass through multiple risk levels over time. What decides **is not the product name or library used**, but:

- Data actually collected/received, including inferred data.
- Initial purpose and new usage purposes.
- Level of identification, tracking, and source linkage.
- Number and characteristics of affected subjects.
- Decisions or consequences impacting users.
- Recipients, processing locations, retention duration, and ability to exercise rights.
- Legal obligations and approval conditions at the current time.

## 16. "When Is a DPIA/PIA Needed?" Decision Checklist

- [ ] Processing activity and purpose described specifically enough; **processing basis and applicable law** checked.
- [ ] Identified whether this is a new project or significant change compared to already-assessed activities.
- [ ] Classified direct data, inferred data, sensitive data, and vulnerable subjects.
- [ ] Considered scale, duration, frequency, region, and ability to combine sources.
- [ ] Evaluated systematic monitoring, profiling, automated decisions, and impacts on opportunities/benefits.
- [ ] Listed recipients, SDKs, vendors, processing locations, transfers, and copies.
- [ ] Considered **lower-data** options, purpose limits, retention limits, and deletion methods.
- [ ] Examined whether users are informed and how they can exercise relevant rights.
- [ ] Checked mandatory DPIA lists/conditions under effective law and policy.
- [ ] If key risk factors are unclear, recorded **"inconclusive"** and items to supplement.
- [ ] If DPIA is needed, assigned an owner and blocked launch of high-risk activities until conditions are handled.
- [ ] If full DPIA not yet needed, recorded rationale, reviewer, baseline controls, and **re-assessment triggers**.
- [ ] Distinguished DPIA from security reviews, vendor assessments, and transfer assessments where applicable.
- [ ] Established review mechanisms upon changes in purpose, partners, technology, sensitivity, scale, or incidents.

## 17. Self-Check

**Question 1.** A website only remembers light/dark mode in the browser and never sends the storage key to the server. Is a full DPIA strictly mandatory?

**Hint:** One cannot state a universal legal obligation for all cases. Usually a short screening suffices if data is low risk and no additional processing occurs; still verify applicable rules/policies and actual SDK data.

**Question 2.** A company uses employee facial recognition for attendance, but templates are strongly encrypted. Can it conclude no DPIA is needed because breach probability is low?

**Hint:** No. Must examine necessity, biometrics, employment context, monitoring, and impacts on individuals; encryption mitigates only part of the risk.

**Question 3.** A service completed a DPIA for sending order notifications. Later, marketing wants to use purchase history and location for ad segmentation. Can the old conclusion be reused?

**Hint:** Must screen the new purpose and very likely need a supplemental or full assessment because purpose, data, and recipients changed; also check processing basis.

**Question 4.** The project does not yet know whether the analytics vendor collects device IDs or transfers data abroad. Should it select "no DPIA needed" to meet deadlines?

**Hint:** No. The conclusion is "inconclusive"; must gather data flow, access, and legal condition details before deciding to deploy.

**Question 5.** An automated model denies service eligibility without being hacked. Can privacy risks arise?

**Hint:** Yes. Operating as designed can still cause bias, lack of transparency, unexplainability, or loss of opportunity; a DPIA must assess risks to people, not just security.

**Question 6.** An activity scores low on internal risk yet falls under a mandatory assessment list under applicable law. What is the right decision?

**Hint:** Must perform the assessment per legal obligation. Internal scores do not override regulations.

**Question 7.** An activity screened as not needing a full DPIA six months ago now adds a data recipient and extends retention from one month to three years. Must screening be redone?

**Hint:** Yes. This changes recipients and lifecycle; must re-verify purpose, risks, basis, and conclusion.

**Question 8.** Is the right time to start screening before writing code, before a real-data pilot, or right before release?

**Hint:** Should start at ideation/design when purpose and data flow info are sufficient, updating as design clarifies; complete necessary assessments prior to processing covered by mandatory conditions, including real-data pilots.

### Core Takeaway

**Screen for PIA/DPIA needs when starting or changing a personal data processing activity; conduct an in-depth assessment when required by law/policy or when likely to pose high risks to individuals' rights and interests.** Key indicators include sensitive data, systematic monitoring, profiling and automated decisions, vulnerable subjects, large scale, source linkage, new technology, multi-party sharing, and hard-to-control lifecycles. Decisions must have **evidence, an accountable owner, approval timing, and review conditions**. Effective DPIA/PIA helps **change design before risks materialize**, tightly linked to data minimization, transparency, subject rights, retention, deletion, and Privacy by Design.
