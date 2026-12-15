# Identifying Impacts on Individuals

> **Chapter:** DPIA and PIA  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — exploring privacy protection across the entire personal data lifecycle, from purpose specification, collection minimization, transparent notice, and data subject rights to Privacy by Design, managing sharing, retention, deletion, and privacy impact assessments.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why **the central focus of a DPIA/PIA is the affected individual**, and distinguish harm to individuals from organizational operational, financial, or reputational risks.
2. Identify impacts that can arise at **every stage of data processing**, even without a security intrusion or data breach.
3. Translate an abstract processing activity into **concrete risk scenarios**: which data, which mechanism, who is affected, and what real-world consequence follows.
4. Assess severity, likelihood, persistence, and uncertainty; distinguish initial risk from residual risk after safeguards.
5. Gather input from affected individuals, build an impact register, and propose verifiable mitigation measures within Privacy by Design.

## 1. DPIA/PIA Must Start with People

**DPIA (Data Protection Impact Assessment)** and **PIA (Privacy Impact Assessment)** are structured approaches to examine how an activity, system, or change may affect human rights and interests. In some legal frameworks, a DPIA is a procedure with specific mandatory conditions, timing, and content; PIA may also be a broader term for an organization's privacy assessment activities. Determine applicable requirements by context rather than treating the two terms as legally identical in obligations.

When identifying impacts, the key question is not merely:

> "Could the system be hacked and the company fined?"

But also:

> "If processing operates exactly as designed, or suffers foreseeable errors, what control, opportunity, safety, or interests will the **individual whose data is processed** lose?"

For instance, an app may protect its database very well yet still require users to share continuous exact location for a feature needing only an approximate area. **No breach** does not equal **no adverse impact**: unnecessary tracking, overly long retention, or off-purpose sharing can all cause harm.

### 1.1. Distinguishing Organizational Risk from Individual Risk

| Risk Statement | Focus | Sufficient to Identify Individual Impact? |
| --- | --- | --- |
| "The company could be fined for violating data regulations" | Organizational legal liability | **No.** Must describe which people could be affected and the consequences for them |
| "The app loses trust if customer info leaks" | Organizational reputation | **No.** Must identify customer risks of fraud, harassment, stigma, or loss of control |
| "Users' addresses and phone numbers could be accessed off-purpose by partners, leading to harassment or scams" | Safety, privacy, and assets of individuals | **Yes.** Identifies data, mechanism, and plausible consequence |
| "A predictive model misscores profiles, causing users to be denied service with little recourse" | Opportunities, fair treatment, and ability to exercise rights | **Yes.** Impact arises even when the system works as designed |

Organizational risks still require evaluation in other governance activities, but **do not use fine amounts or brand damage size as a proxy for harm to individuals** in a DPIA/PIA.

### 1.2. Three Conceptual Layers

- **Processing activity:** what data is collected, analyzed, linked, stored, shared, or deleted; who decides; what it is used for.
- **Impact on individuals:** potential adverse changes to privacy, autonomy, safety, equality, opportunities, finances, reputation, or ability to exercise rights.
- **Risk:** an adverse scenario along with **severity** and **likelihood** in real context, accounting for existing controls and uncertainty.

A change can benefit users while simultaneously carrying risk. For example, health monitoring helps detect anomalies early, yet sending metric history with identifiers to marketers increases the risk of inferring medical conditions. Do not use general benefit to automatically offset or ignore a severe risk to a small group.

## 2. Identifying Who Could Be Affected

Do not evaluate only "registered users." A system may process information about family members, employees, guests, people mentioned in free-form text, or people who have never used the service.

| Subject Group | Data Potentially Involved | Easily Missed Impacts |
| --- | --- | --- |
| Logged-in users | Profile, behavior, order history, location, device IDs | Tracked beyond expectations, misclassified, behavior exposed, or lost opportunities |
| Unauthenticated users | IP, cookies, device, page views, unsubmitted form inputs | Visits linked or recognized without proper explanation |
| Children and minors | Photos, school/class, schedule, learning records, location, interactions | Safety risks, bullying, stigma, long-lasting digital footprint, limited self-protection |
| Elderly, digitally constrained users | Care data, contact details, privacy settings | Hard to understand notices, hard to exercise rights, scam risk |
| Employees/candidates | Attendance, performance reviews, location, recruiting files | Disproportionate monitoring, pressure, misjudgment, lost job opportunities |
| Relatives/contacts | Address books, delivery phone numbers, relationships | Brought into the system without directly interacting with the service |
| Groups with inferable traits | Health status, financial capacity, support needs | Stigma, harmful targeting, discrimination, or exploitation |
| Indirectly affected people | Household members, caregivers, small-cohort members | Identity or circumstances inferred from another person's data |

**Pay attention to differences in self-protection capability.** The same location data can carry vastly different consequences for young children, people under threat, employees in dependent relationships, or people needing urgent medical care.

### 2.1. Do Not Infer Vulnerability from a Single Label

Do not conclude "all elderly users do not understand technology" or "every user can opt out on their own." Instead examine **actual conditions**: are there alternative channels, are screens understandable, does refusal cut off essential services, does the person need a legal representative, is the appeal right practical? One person may face multiple barriers at once; assessment teams should consult appropriately and avoid introducing further stigma in the report itself.

## 3. Identifying Impacts by Consequence Type

A form with only a "PII leak" box misses most scenarios. Start from consequences people may experience:

| Impact Category | Concrete Example | Signals to Look For in Design |
| --- | --- | --- |
| **Loss of privacy confidentiality** | Health info or counseling history viewed by others | Sensitive data passing through logs, reports, shared screens, or third parties |
| **Loss of autonomy/control** | User tracked continuously with no effective opt-out | Over-collection, unclear choices, purpose creep, ineffective withdrawal |
| **Surveillance and behavioral chilling** | Workers skip breaks because every movement is logged | Overly granular location/behavior tracking, tracking beyond expectations, power asymmetry |
| **Discrimination and unfair treatment** | Automated score yields adverse outcomes for a group | Proxy variables, skewed data, lack of fairness validation and contestability |
| **Financial loss** | Transaction info exploited for fraud or unfair pricing | Identity linkability, mis-scoped access, automated financial decisions |
| **Loss of opportunity/service** | A data error rejects hiring, insurance, or aid | Stale data, untrusted sources, hard-to-correct decisions |
| **Reputational or social harm** | Exposure of seeking psychological support leads to stigma | Out-of-context sharing, inference from events or small groups |
| **Psychological harm** | Anxiety, embarrassment, or lost sense of safety after schedule leaks | Intimate, sensitive, immutable, or widely exposed data |
| **Physical safety risk** | Exposure of child pickup locations or shelter addresses | Exact location, real-time updates, unauthorized viewers |
| **Inability to exercise rights** | Unknown which parties hold data or deletion requests miss targets | Missing inventory, untraceable IDs, vendor lacks support, backup resurrection |
| **Harm from inaccurate/lost data** | Medication record wrongly altered leads to flawed care decisions | Lack of integrity controls, provenance, versioning, and rectification |
| **Long-term/cumulative impact** | Persistent pseudonym builds behavioral dossier over years | Long retention, cross-device/cross-context linking, multi-source aggregation |

**Not every scenario relies on unauthorized access.** Records can be misused by an employee with valid permissions, systems can infer uncollected attributes, or automated decisions can yield adverse outcomes without any security flaw.

### 3.1. Direct, Indirect, and Cumulative Impacts

- **Direct:** a person's health info is sent in error to another party, or service is denied due to a flawed decision.
- **Indirect:** from one member's data, the system infers location, relationships, or circumstances of others in the household.
- **Cumulative:** each individual location ping seems low-sensitivity, yet months of data reveal residence, routines, and social venues.
- **Persistent:** photos or identifiers once circulated can still be searched and copied after the original is deleted.

Investigating an impact must consider **time, joinability with other sources, reuse, and spread**, not just a single field's content at one moment.

## 4. Turning Technical Descriptions into Concrete Impact Scenarios

A statement like "risk of data leak" is too vague to select controls. Write using the structure:

> **Source and data** → **activity/mechanism causing issue** → **potentially affected people** → **consequences for them** → **conditions making consequences occur or worsen**.

Example:

**Vague:** "Location API has high privacy risk."

**Concrete:** "The app collects exact employee coordinates every minute and keeps 12 months of history. A manager has permission to view all routes off-hours. Employees may have private routines monitored, feel pressured, or suffer adverse treatment, especially without an option to separate work/off-hours."

Another example:

**Vague:** "AI model may be wrong."

**Concrete:** "Risk scores based on purchase behavior and residence area are used to automatically reject service sign-ups. Low-income people or residents of stereotyped areas may be rejected despite qualifying, and struggle to learn how to correct data or request human review."

### 4.1. Impact Chain Diagram

~~~mermaid
flowchart LR
    A["Processing activity<br/>collect, use, link, share"] --> B["Risk source<br/>design, human, technical"]
    B --> C["Event or condition<br/>triggering impact"]
    C --> D["Affected individuals / groups"]
    D --> E["Consequences: rights, opportunities,<br/>assets, safety, autonomy"]
    E --> F["Severity,<br/>likelihood, duration, uncertainty"]
    F --> G["Controls and residual<br/>risk assessment"]
~~~

Distinguish **risk source** from **consequence**. "No RBAC" is a control weakness. "Relatives can view a user's psychological counseling details leading to stigma or relationship harm" is the individual impact. One weakness can cause multiple harms; one harm can also stem from multiple mechanisms.

### 4.2. Risk Sources to Examine

| Source Type | Example | Identification Question |
| --- | --- | --- |
| Product design | Mandatory birth date for a feature not needing it | Are individuals forced to hand over excess data to receive service? |
| Business logic | Automated score rejects applications without manual check | How do errors affect opportunities? Is there an appeal/correction path? |
| Input data | Incomplete, stale data, inferred attributes | Can evaluated people see and fix inaccurate info? |
| Technical security | Broken API auth, public files, weak keys | Who can access/alter data and what happens when they do? |
| Operations | Staff use support privileges to browse personal files | Can anyone be tracked, stigmatized, or exposed off-purpose? |
| Partner ecosystem | SDK sends identifiers to advertisers | Can recipients join data or keep it longer than original purpose? |
| Retention/deletion | Logs and backups remain after profile expires | Does data keep getting used or reappear after deletion? |
| Social context | Dependent work relations, children, small cohorts | Can affected people realistically refuse or contest? |

## 5. Following the Data Lifecycle to Avoid Missing Impacts

In the `SECURITY_DATA_PROTECTION_PRIVACY` module, impact identification must span the entire lifecycle:

| Stage | Questions on Impact to Individuals | Risk Examples |
| --- | --- | --- |
| **Purpose definition** | Is purpose clear, proportionate, and aligned with expectations? | Collect detailed behavior to "improve experience" while actually building ad profiles |
| **Collection** | Which fields are truly needed? Do users have practical choice? | Force health condition input for a feature needing only age |
| **Notice and choice** | Do users understand where data goes and how to withdraw? | Misleading banners; opting out of tracking has no real effect |
| **Storage and protection** | Who can read data; if permissions fail, who suffers? | An employee sees sensitive counseling history |
| **Analysis and inference** | Does the system create profiles or new conclusions about users? | Infer illness risk or spending power from behavior |
| **Decision-making** | Does data affect rights, opportunities, pricing, or service access? | Users automatically rejected without a review channel |
| **Sharing** | Who receives data; do they merge or use for own purposes? | Analytics SDK links behavior across multiple services |
| **Long-term retention** | Does retention benefit remain proportionate to abuse potential? | Multi-year location allows reconstructing private life |
| **Exercising rights** | Can requests to access, fix, delete, or object target the right subject? | Vendor lacks deletion API by user ID |
| **Termination and recovery** | Do copies on devices, queues, logs, archives, backups still cause harm? | Account deleted yet data resurrected after restore |

**Encryption and masking** help reduce certain breach or unauthorized access scenarios; they do not fully solve impacts from over-collection, unnecessary surveillance, flawed profiling, lack of transparency, or unfair decisions.

## 6. Likelihood and Severity: Reasoned Assessment

Do not rate an impact "low" merely because no incident has been recorded yet. In a DPIA/PIA, the assessment team must describe a **clear enough scenario** then estimate likelihood and consequences, noting assumptions and uncertainty.

### 6.1. Assessing Severity

An *illustrative internal* qualitative scale:

| Level | Description of Consequences to Individuals | Example |
| --- | --- | --- |
| **Low** | Limited inconvenience or loss of control, easily fixed, short-lived | Wrong privacy setting caught and fixed before data sharing |
| **Medium** | Notable impact on privacy, time, distress, or usability; requires effort to recover | Non-sensitive access history viewed under wrong permission for a limited time |
| **High** | May cause financial loss, discrimination, sensitive exposure, lost opportunity, or hard-to-reverse impact | Health records shared with unauthorized party or erroneous credit decision hard to appeal |
| **Very high** | May cause severe harm to safety, livelihood, vulnerability, or lasting consequences | Shelter location of threatened person exposed; automated system cuts off emergency care |

This is an **internal discussion tool**, not fixed statutory thresholds. An impact can be severe even if affecting just one person. Examine reversibility, autonomy, scale, context, persistence, sensitivity, and secondary consequences.

### 6.2. Assessing Likelihood

| Level | Practical Description | Evidence to Inspect |
| --- | --- | --- |
| **Rare/unlikely** | Requires multiple independent conditions; proven effective controls exist | Design, tests, permission bounds, history, and independent verification |
| **Possible** | One or more plausible paths exist or controls remain incomplete | SDK flows, count of privileged staff, error logs, boundary tests, system assumptions |
| **Likely** | Conditions occur frequently, lack controls, or impact is a direct result of design | Default collection, always-on sharing, overly broad access, frequent reuse |

If an impact is a **direct consequence of the design** (e.g., continuous location tracking programmed to execute), do not describe likelihood as "very rare" just because no attack occurred. Conversely, do not automatically label "certainly exploited" if facts only show a technical possibility; distinguish observed reality from envisaged scenarios.

### 6.3. Combining and Recording Uncertainty

Qualitative matrices help prioritize work, yet do not turn multiplied scores into objective truth. For instance, the same composite score can represent a **very high safety risk that is rare** or a **medium impact occurring daily**; responses and obligations may differ.

In the assessment record, keep separate:

1. **Severity:** how serious are the consequences and for which groups?
2. **Likelihood/exposure:** how likely to happen and how frequently is data exposed?
3. **Uncertainty:** what evidence is missing, what assumptions are relied on?
4. **Safeguards:** which controls exist, is there operational evidence?
5. **Residual risk:** after controls take effect, what levels of impact and likelihood remain?

Do not downgrade ratings merely because a paper policy says "do not view data." Verify whether policy is enforced via authorization, audits, testing, contracts, and technical limits.

## 7. Context Specificity and Consequence Amplifiers

Two systems holding identical data types can create different impact levels depending on user circumstances and design.

### 7.1. Factors Increasing Risk

- **Particularly sensitive data:** medical conditions, biometrics, finances, exact location, private life, or info inviting stigma.
- **Vulnerable subjects:** children, victims of violence/threats, people dependent on one essential provider, people struggling to reach appeals.
- **Hard to refuse:** must share to learn, work, receive aid, or use an essential function.
- **Scale and frequency:** continuous observation, tracking millions of events, repeated decisions, or ever-accumulating data.
- **Linkability:** identifiers shared across products, joining profiles from multiple sources, data enabling inference of extra traits.
- **Complex recipients:** numerous SDKs, subprocessors, data crossing jurisdictions, lack of deletion or reuse controls.
- **Hard to remediate:** viral copies, public content, consequential decisions already taken, immutable biometric data.
- **Power imbalance:** users cannot understand, negotiate, or meaningfully object.

### 7.2. Combining Data Can Change Impact Nature

A value like age, region, or device ID may reveal relatively little alone. Joined with timestamps, classroom, location, and search history, it can identify someone or infer things they prefer not to share. When assessing, account for data **that the organization or recipient can reasonably access and combine**, not only fields sent in one request.

### 7.3. Deletability Does Not Equal Deleting Consequences

Deleting a photo from the source store does not stop someone who downloaded it from reusing it. Fixing an inaccurate record in the system might not automatically reverse a hiring rejection already issued. Describe **harms incurred, reversibility, support/recovery measures, and duration of impact**. That is why "has TTL" alone cannot serve as proof that all consequences are resolved.

## 8. Gathering Evidence and Input from Affected Individuals

Impact assessment solely from an engineering perspective may miss how users understand the product and real-life effects. Combine multiple sources:

| Source | Questions to Clarify | Limitations to Note |
| --- | --- | --- |
| Product/UX research | How do users expect data to be used and shared? | Participants may not picture hidden data flows |
| User interviews/surveys | What impacts cause worry, discomfort, or lost opportunities? | Avoid over-probing sensitive experiences; protect participation |
| Representatives/community voices | Do vulnerable groups face unique barriers? | Do not treat one spokesperson as speaking for an entire group |
| Engineering/security | Which fields, endpoints, permissions, logs, SDKs, and copies exist? | Design docs may differ from production behavior |
| Customer support/incident history | What difficulties did users face fixing/deleting data? | Low ticket counts do not prove zero impact |
| Legal/privacy/compliance | Which rights, duties, and limits apply? | Must verify current rules and specific circumstances |
| System testing | Do permissions, decisions, consent, deletion, and sharing work properly? | Tests need full platforms, states, and representative data |

When consulting children or groups needing special protection, use approaches suited to age, accessibility, and risk level. Minimize collecting extra personal data for assessment purposes; define feedback intake and participant protection duties.

**Do not wait for user complaints before logging risks.** Many impacts happen silently: inferred traits, altered pricing, misclassifications, or data flowing via SDKs unbeknownst to users.

## 9. Building an Impact Scenario Register in DPIA/PIA

Each scenario should be recorded as a **traceable entry**. If one activity generates multiple distinct harms, use multiple entries or branches so details are not lost when choosing controls.

### 9.1. Recording Table Template

| Field | Content to Record |
| --- | --- |
| `impact_id` | Scenario ID to trace changes, decisions, and tests |
| `processing_activity` | Activity and purpose; related data, sources, and flows |
| `affected_people` | Direct/indirect subject groups, including potentially vulnerable groups |
| `risk_source` | Origin point or condition leading to risk |
| `impact_scenario` | Chain of condition → affected people → consequence |
| `severity` | Consequence level and rationale, including persistent/hard-to-reverse harm |
| `likelihood` | Probability/frequency and basis for judgment |
| `existing_controls` | Deployed measures and operational evidence |
| `gaps_and_uncertainty` | Missing info, assumptions, items needing verification |
| `mitigation_actions` | Reduction tasks, owner, and deadline |
| `residual_risk` | Risk level after measures take effect, with rationale |
| `decision` | Approve, require adjustments, halt processing, or consult per applicable rules |
| `review_trigger` | Changes in SDK, purpose, data categories, recipients, incidents, or legal requirements |

**Abbreviated record example** — all values are for learning illustration only:

~~~yaml
impact_id: IMP-LOC-03
processing_activity: "Collect exact location to suggest pickup point"
affected_people:
  - "Application users"
  - "People at risk of unwanted tracking"
risk_source: "SDK sends continuous GPS even outside feature usage"
impact_scenario: >
  Exact location is stored and linked by device ID;
  recipients or internal privileged staff can infer private routines,
  home address, or protected venues, causing loss of autonomy and safety risks.
severity: "high - location and schedules can be hard to remediate once exposed"
likelihood: "likely if auto-collection is enabled"
existing_controls:
  - "HTTPS in transit"
gaps_and_uncertainty:
  - "No background SDK request test results yet"
mitigation_actions:
  - "Disable background location capture"
  - "Prefer approximate location or manual entry"
  - "Exclude coordinates from analytics and limit retention"
residual_risk: "unassessed - awaiting test evidence"
decision: "do not release background location collection feature"
review_trigger: "change SDK or location usage purpose"
~~~

`severity`/`likelihood` values must be explained in the context of the real system. **Never mark residual risk "low" simply because a bug-fix ticket was created**; reassess only after verifying the control and confirming it operates on real flows.

### 9.2. Evidence to Link to Records

- Data flow diagrams, API schemas, field inventories, and recipients.
- Permission policies, choice UI, notice copy, and consent states if applicable.
- Permission, network, SDK auto-collection, export, and recovery/deletion test results.
- Provenance and quality of data used for classification/decisions; rectification capability.
- Partner processing/sharing terms, retention periods, access rights, and data-rights support mechanisms.
- Input gathered confidentially from affected groups; decisions to accept or change design.

Attach **access-restricted links to evidence**, rather than copying real personal data into every assessment file or ticket.

## 10. Scenario 1: School Pickup Management App

A school deploys an app to send child pickup alerts and suggest meeting points. Developers propose collecting continuous exact location from parents' devices, retaining for 12 months, and sending part of the data to an analytics vendor to evaluate route quality.

### 10.1. Who May Be Affected?

- **Students:** schedule data or pickup spots can be inferred from caregivers' movement behavior.
- **Parents/guardians:** personal movement history may be tracked outside pickup hours.
- **School staff:** dispatch dashboards may expose work schedules or grant access beyond duties.
- **Indirectly affected people:** other household members sharing the device or traveling together.

### 10.2. Impact Scenarios

| Scenario | Condition | Personal Consequence | Mitigation Direction |
| --- | --- | --- | --- |
| **Pickup spot exposure** | API lacks authorization across families or guessable links | Unauthorized parties learn where/when children are picked up; heightened safety risk | Record-level auth checks, time-limited links, access logs, stop displaying when unneeded |
| **Excessive tracking** | SDK captures GPS continuously despite needing only pickup point lookup | Parents lose control over private schedules; behavioral profile forms | Capture on user action only, approximate location, disable background tracking |
| **Off-purpose sharing** | Analytics receives coordinates with persistent device ID | Third party can link activity across sessions | Strip coordinates/IDs from analytics, govern SDKs and contracts |
| **Inaccurate pickup info** | Stale profiles not updated or sync errors | Caregivers arrive at wrong location, disrupting child pickup | Version control, verify updates, and direct correction mechanism |
| **Over-long retention** | Detailed history kept 12 months without specific purpose | Easy to reconstruct habits, heightened harm on future breach | Cut duration, aggregate stats, delete details on schedule |

### 10.3. Appropriate Design Proposal

The app only needs to determine an **appropriate pickup spot at the time requested**. Allow users to pick spots manually, use approximate location, and delete temporary coordinates post-action. For coordination, store "en route / picked up" states instead of continuous GPS history if safety needs are still met.

Do not assume "the parent granted location permission" covers every purpose or every involved person. OS permissions, notices, processing bases, and children's rights must be assessed under applicable rules. Child-location risks must be examined even when record counts are small.

### 10.4. Acceptance Criteria

Test the app when users have not granted, granted, granted approximate only, revoked permissions, and backgrounded the app. Observe SDK/analytics requests, test that family A cannot view family B data, test updating pickup spots, and test that expired data does not reappear after restore.

## 11. Scenario 2: Automated Decisions Based on Customer Profiles

A business uses transaction data, relative location, and interaction history to rank repayment likelihood, thereby suggesting credit limits and rejecting some service requests. Data is encrypted at rest, APIs use TLS, and only authorized staff access scorecards.

**A DPIA/PIA is still needed**, because those security controls do not prevent flawed, biased, or hard-to-contest decisions.

### 11.1. Impacts to Identify

| Cause or Condition | Affected Individuals | Plausible Consequences |
| --- | --- | --- |
| Score relies on stale data | Customers whose financial situation changed | Unfairly low limits or rejections |
| Location variable proxies social status | People in underserved areas | Disparate treatment or unfair service access |
| Unable to explain decision rationale | Rejected applicants | Do not know how to fix data or request review |
| Joined with off-purpose web browsing | Users browsing products | Loss of control, classified by private behavior |
| Sharing scores with marketing partners | People in sensitive financial states | Targeted by unsuitable ads or exploitation |

### 11.2. Narrowing the Impact

Re-verify which variables are **truly necessary and appropriate**, check data quality/sources, test outcome disparities across potentially affected groups, limit purposes and usage rights of scores. Provide explanation mechanisms and review/rectification requests per applicable obligations; where required, design meaningful human review instead of merely "rubber-stamping" the machine.

Do not declare a "fair model" solely because an average metric hits a target. Assess real impacts on opportunities and relevant groups, while noting that fairness measurement itself may process sensitive data and must be protected.

## 12. Moving from Impacts to Mitigation Measures

Impact identification has value when it leads to **concrete design decisions and verifiable evidence**. Each safeguard must tie to a scenario and have an owner.

| Impact | Potentially Suitable Safeguard | How to Prove Effectiveness |
| --- | --- | --- |
| Unneeded location tracking | Capture on action only, coarsen precision, disable background, short retention | Network tests pre/post revocation, inspect SDK and retention |
| Unauthorized profile exposure | Resource/tenant access control, encrypt in transit/at rest, access logs | IDOR/BOLA tests, role tests, verify exports and backups |
| Off-purpose sharing | Event/payload allowlist, restrict SDKs, contracts and recipient controls | Compare real payloads to field inventory, review vendors |
| Harm from wrong data | Rectification workflow, source checks, versioning, quality monitoring | Test edit/appeal requests, verify decisions post-update |
| Unfair decisions | Evaluate data/proxies, measure group impacts where appropriate, human review | Test reports, feedback workflow, post-remediation stats |
| Unclear or unrefusable | Transparent copy, proper choices, alternative paths where feasible | UX tests, client and server opt-out/withdrawal state tests |
| Unable to execute deletion | Inventory flows and recipients, deletion API, TTL and backup management | Deletion drills, evidence of handling copies |
| Viral spread and persistence | Shorten retention, restrict exports, expiring links, automated detection | Expiry checks, access controls, and incident response |

### 12.1. Prioritize Data Minimization by Design

If a field does not need collecting, **not collecting it** is often the most effective safeguard across many scenarios. If only aggregates are needed, avoid persistent IDs; if only "delivered" status is needed, do not store full GPS tracks. Encrypting data does not change the question: **does the organization need to process that data?**

### 12.2. Do Not Downgrade Risk Just Because a "Policy Exists"

A policy saying "only authorized staff may view" lacking technical enforcement and tests may barely reduce risk. A "delete data" button lacking SDK, partner, and backup handling does not prove erasure works. Distinguish:

1. **Planned safeguard:** decision and owner exist.
2. **Implemented safeguard:** configs/code/processes exist.
3. **Effective safeguard:** tested on live data paths, evidenced, and continuously monitored.

Only level (3) forms a strong basis to adjust residual risk ratings.

## 13. Common Mistakes When Identifying Impacts

| Mistake | Why Inaccurate | How to Fix |
| --- | --- | --- |
| "Risk is fines or lost reputation" | Fails to state consequences to data subjects | Specify which individuals could lose rights, opportunities, safety, or assets |
| "With encryption, privacy impact is low" | Encryption stops neither over-collection, off-purpose use, nor unfair decisions | Assess both legitimate processing and leaks/mis-access |
| "No email or real name means anonymous data" | Persistent IDs, location, joined data can still identify | Assess linkability, pseudonyms, recipients, and auxiliary sources |
| "Fewer people affected means less severe" | One high-safety-risk case can be exceptionally severe | Assess by consequence severity per individual/group |
| "Assessing once at launch is enough" | Purposes, SDKs, models, recipients, tech, and rules evolve | Set re-assessment triggers and change-control checks |
| "No complaints means no impact" | Users may be unaware or unable to report | Use testing, research, and independent evidence sources |
| "Consent / OS permission waives all duties" | Choices have scope and conditions; other purpose and rights duties remain | Examine processing basis, transparency, minimization, and choice efficacy |
| "Unimplemented controls still count as reducing risk" | Lacks operational evidence | Separate current risk from planned and post-verification residual levels |
| "Composite score is an objective conclusion" | Can mask very severe yet low-probability risks | Keep harm severity, probability, uncertainty, groups, and decisions separate |
| "Withdrawing consent / deleting DB means all data gone" | Data may persist in logs, caches, recipients, and backups | Inspect full lifecycle and historical data handling rules |
| "Just ask the PM what users need" | Lacks perspective of affected people and vulnerable groups | Interview, consult appropriately, and verify in practice |

## 14. Practical Workflow for Project Teams

### Step 1 — Define Scope and Purpose

Record the system, feature, or change under assessment; purposes, processing decision maker, and involved platforms. For new features, start before irreversible design choices; never wait until after real data is sent to partners.

### Step 2 — Map Data Flows and Individual Groups

List fields, origin points, storage, transit paths, SDKs, partners, linkage methods, durations, and rights channels. Identify direct, indirect, and high-consequence-risk subjects.

### Step 3 — Write Impact Scenarios

For each processing stage, ask: "If data is used beyond purpose, wrong, incomplete, lost, leaked, linked, or kept too long, what happens to that person?" Also ask: "Even when operating as designed, could choices or decisions cause adverse impacts?"

### Step 4 — Assess Based on Evidence

Record consequence severity, likelihood, harm amplifiers, and missing info. Do not substitute organizational loss figures for human impact. Have relevant specialists verify impacts on children, health, livelihoods, or fundamental rights.

### Step 5 — Select Safeguards and Owners

Prioritize eliminating unneeded collection, separating purposes, and limiting retention; then authorization, encryption, audits, rights support, and partner controls. Tie each task to an owner and **a test proving effectiveness**.

### Step 6 — Determine Residual Risk and Decisions

Verify in practice before lowering ratings. If high risk remains or a group faces severe harm, make an authorized decision to revise, limit, pause, or consult per applicable legal duties. Never assume any risk level can be accepted merely because leadership signs off.

### Step 7 — Monitor and Re-Assess

Set re-assessment triggers: purpose changes, adding SDKs/partners, increasing retention, changing processing countries, adding decision models, expanding to children, handling incidents, or new complaints. Keep version history and rationale for revised conclusions.

~~~mermaid
flowchart TD
    A["Scope, purpose, and context"] --> B["Data flows and stakeholders"]
    B --> C["Consequence scenarios for individuals"]
    C --> D["Severity, likelihood,<br/>evidence, and uncertainty"]
    D --> E["Safeguards, owners,<br/>effectiveness tests"]
    E --> F{"Can residual risk<br/>be handled appropriately?"}
    F -->|"No"| G["Revise/pause<br/>and authorized decision"]
    G --> E
    F -->|"Yes"| H["Record decision, deploy,<br/>and monitor changes"]
    H --> I["Re-assess when scope changes"]
    I --> B
~~~

## 15. Individual Impact Identification Checklist

- [ ] I described the **actual processing purpose**, rather than merely naming technologies or systems.
- [ ] I identified data at sources, APIs, SDKs, logs, backups, reports, and relevant recipients.
- [ ] I identified **who is affected**, including children, unregistered users, relatives, staff, and high-consequence groups.
- [ ] I considered impacts **even without a security incident**: monitoring, inference, automated decisions, lack of transparency, over-collection.
- [ ] Each scenario states the causing mechanism, affected group, and **concrete consequences to them**.
- [ ] I checked direct, indirect, cumulative, persistent, and hard-to-remediate impacts.
- [ ] Severity and likelihood are recorded **separately**, justified, and highlight areas of uncertainty.
- [ ] I did not substitute fine amounts, revenue loss, or organizational image for individual harm.
- [ ] I examined the ability to combine pseudonymous IDs, hashes, location, or multi-source data for identification.
- [ ] I weighed practical barriers to refusing, rectifying, accessing, deleting, and appealing.
- [ ] Mitigation measures tie to scenarios, accountable owners, and technical/operational tests.
- [ ] I only lower risk ratings after safeguards have operational evidence.
- [ ] Contacts exist to confirm DPIA/PIA duties, consultation, and approval per applicable rules.
- [ ] **Re-assessment** triggers exist when purposes, data, models, partners, or risks change.

## 16. Key Takeaways

**Identifying impacts on individuals is the shift from "where does data go?" to "what can happen to people because that data is processed?"** A DPIA/PIA has value when it pinpoints affected people, cause-and-effect chains, severity, likelihood, evidence, and appropriate mitigation measures.

Start with **clear purposes, minimal collection, transparency, and enforceable rights**; assess sharing, retention, and deletion across the entire lifecycle. When tying real individual impacts to design and testing, DPIA/PIA becomes a Privacy by Design tool supporting safe and accountable product decisions.
