# Privacy Assessment for an AI Feature

## 1. Exercise Objective

An online learning platform wants to add an AI assistant to explain wrong answers, recommend next lessons, and help teachers spot students needing help. The feature can improve learning experiences, yet it may also collect chat contents, learning histories, student profiles, and guardian data; send prompts to a model provider; generate inferred profiles; and store logs across multiple systems.

Your task is to **conduct a privacy impact assessment before releasing the AI feature**. You will act as a cross-functional team spanning product, engineering, security, privacy, legal, and operations. Identify purposes, roles, and processing bases; map data flows; identify risks to students, parents, and teachers; select mitigations; define test evidence; and issue a conditional release decision.

This exercise belongs to the **Scenario Exercises** chapter in the **SECURITY_DATA_PROTECTION_PRIVACY** module. The module aims to protect privacy across the entire personal data lifecycle: purpose specification, collection minimization, transparent notice, subject rights, Privacy by Design, sharing management, retention, data deletion, and privacy impact assessment.

Upon completion, learners will be able to:

1. Identify processing activities and data categories in a multi-component AI feature.
2. Distinguish user-submitted data, system-fetched data, derived data, prompts, outputs, logs, and model artifacts.
3. Screen for PIA/DPIA needs and express risks by cause, event, and impact on individuals.
4. Propose data minimization, access controls, transparency, vendor controls, retention, and subject rights.
5. Translate safeguards into testable criteria and demonstrable release conditions.
6. Handle post-release scenarios like deletion requests, vendor changes, and data exposure incidents.

> **Legal scope:** This scenario is fictional for educational purposes. Whether a DPIA is mandatory, which processing bases apply, children's ages and representative authority, incident notification timelines, or data transfer duties must be determined under specific laws and activities. This exercise does not prescribe a universal age threshold or legal deadline across all markets.

## 2. Organization Profile and Proposed Feature

### 2.1. Organization Context

**EduNova** operates an online learning platform used in K-12 schools and homes. The product serves:

- Students across multiple age groups.
- Parents/guardians creating family accounts, paying, and viewing progress.
- Teachers assigning lessons, reviewing results, and supporting students.
- Technical support staff handling account requests and incidents.

Infrastructure spans web/mobile apps, an API gateway, account and lesson microservices, profile databases, an event broker, an analytics warehouse, monitoring systems, and several SaaS vendors.

### 2.2. New AI Feature

Product proposes **AI Study Companion**, with three capabilities:

1. **Answer explanation:** students submit an answer or question; the model generates grade-appropriate explanations.
2. **Lesson recommendations:** the model uses lesson history, completion levels, and error categories to suggest next content.
3. **Teacher support summaries:** teachers view progress summaries and topics where students frequently struggle.

The team's initial proposal:

- Send prompts containing student ID, class, question, answer, learning history, and select profile details.
- Call an external model provider's API.
- Log prompts/responses for debugging and quality improvement.
- Record interaction events in the analytics warehouse to measure usage.
- Retain granular records for 24 months to compare effectiveness across semesters.
- Allow support staff to view conversations when parents report inappropriate AI answers.

This is an **initial proposal**, not approval of those data fields or practices. The assessment team's role is to test whether the feature can meet its goals with less data and lower risk.

### 2.3. Stakeholders

| Stakeholder | Core Needs | Risks to Examine |
|---|---|---|
| Student | Receive understandable, appropriate explanations | Chat contents reveal identity, health, family circumstances, or sensitive info |
| Parent/guardian | Oversee child's account and experience | Lack clarity on what reaches AI, difficulty exercising rights or managing choices |
| Teacher | Understand progress, offer timely help | Inaccurate summaries or harmful student labeling |
| School | Ensure educational operations and governance | Over-scoped access, sharing beyond purpose |
| EduNova | Operate product safely and reliably | Purpose creep, vendor sprawl, excess retention, incidents |
| AI Provider | Process requests per service | Prompt storage, model improvement use, subprocessors, and processing regions |

## 3. Proposed Dataset and Processing Flows

### 3.1. Data Categories Potentially Appearing

| Source | Fields/Data | Potential Sensitivity | Questions to Ask |
|---|---|---|---|
| Account profile | Student ID, name, class, age band | Can identify child and link school records | Does the model need names or account IDs? |
| Guardian profile | Name, email, phone, relationship | Reveals identity and family links | Does AI need this data at all? |
| Learning history | Viewed lessons, timestamps, durations, scores, attempts | Builds behavioral profiles and infers learning traits | Can error categories or lesson types be aggregated? |
| User-entered content | Questions, free-text answers, chats | May hold health, address, family issues, or third-party info | Is PII and sensitive content filtered? |
| Teacher data | Remarks, support notes, feedback | May hold subjective judgments or sensitive info | Do free-text notes need to drive recommendations? |
| Technical data | IP, device, request ID, timestamps, errors | Can link activity to individuals | Can event IDs and minimal metadata suffice? |
| AI-derived data | Struggle topics, support tier, recommendations, summaries | Can create profiles or labels affecting children | Who views it, what decisions use it, is it correctable? |
| Prompt/response | Inputs sent to model and generated outputs | Can echo entire inputs and inferences | What is stored, where, and for how long? |

An innocent-looking question like "Why did I miss school last week?" can prompt a student to type health or family details. Thus, assessment cannot look only at database column names; evaluate **actual content likely submitted through the feature**.

### 3.2. Initially Proposed Data Flow Diagram

~~~mermaid
flowchart TD
    A[Student / guardian] --> B[Web or mobile app]
    B --> C[API Gateway and auth]
    C --> D[Student profile service]
    C --> E[Learning history service]
    C --> F[AI orchestration service]
    D --> F
    E --> F
    F --> G[Prompt builder]
    G --> H[AI Provider]
    H --> I[AI response]
    I --> B
    G --> J[(Prompt/response log)]
    I --> J
    F --> K[Event broker]
    K --> L[(Analytics warehouse)]
    I --> M[Teacher summary service]
    M --> N[Teacher dashboard]
    O[Support tools] --> J
~~~

The diagram highlights at least five distinct points to examine: profile service, learning history, AI provider, prompt/response logs, and analytics warehouse. Assessing only the primary database misses downstream copies and recipients.

### 3.3. Data-Minimized Target Design to Consider

~~~mermaid
flowchart TD
    A[Student / user] --> B[App and transparent notice]
    B --> C[Permission and purpose check]
    C --> D[Privacy filter / data minimization]
    D --> E[AI orchestration with minimal data]
    E --> F[AI Provider under approved contract and config]
    F --> G[Output safety and permission check]
    G --> H[App / authorized teacher]
    E --> I[Data-minimized event metadata]
    I --> J[(Retention-scoped analytics)]
    K[Consent / preference / DSR service] --> C
    K --> D
    L[Restricted audit metadata] --> M[(Control store)]
~~~

This is a target design for discussion. It does not prove the system meets requirements; each component needs an owner, testing, and attached evidence.

## 4. Task 1 – Define Purposes, Roles, and Processing Bases

Answer these questions before jumping to technical solutions:

1. Which purpose is essential to answer learning questions?
2. Which purposes support operations, product analytics, or debugging?
3. Are any purposes profiling, evaluating proficiency, or supporting teacher decisions?
4. What role does EduNova play per flow: controller, processor, or another role under applicable law?
5. Do schools, parents, and EduNova have distinct decision rights or instructions?
6. What notices do students and guardians need? Is presentation age- and context-appropriate?
7. Are choices/consent needed for optional purposes? How do objection or withdrawal mechanisms apply?
8. Which processing bases fit each purpose under applicable rules? Never assume having an account permits all AI activities.

### 4.1. Suggested Response

Separate at least three activities:

| Activity | Purpose to Articulate | Do Not Auto-Expand Into |
|---|---|---|
| Answer explanation | Provide requested in-session learning support | General model training or advertising |
| Lesson recommendation | Suggest content using needed learning signals | Comprehensive evaluation of ability, behavior, or family circumstances |
| Teacher summary | Help teachers view learning topics for assigned classes | Automated labels deciding discipline, grading, or student privileges |
| Operations/debug | Diagnose errors, latency, and service quality via minimal metadata | Retaining full plaintext conversations indefinitely |
| Product analytics | Measure usage or quality at an appropriate level | Individual tracking outside defined purposes |

**Reference conclusion:** document each purpose, role, and processing basis individually, then check laws, school contracts, notices, and vendor terms. An AI feature does not create one blanket basis covering all inputs, outputs, and telemetry.

## 5. Task 2 – Screen for DPIA/PIA Need

Check factors that can elevate risk:

- [ ] Processing children's data.
- [ ] Using detailed learning data at large scale.
- [ ] Behavioral analysis or profiling individuals.
- [ ] Generating scores, predictions, or labels affecting student decisions.
- [ ] Sending data to external AI providers.
- [ ] Storing prompts, responses, and derived data.
- [ ] Linking multiple sources, including profiles, learning history, and teacher notes.
- [ ] Processing free text capable of revealing sensitive info.
- [ ] Risk of model memorization or data extraction.
- [ ] Difficulty fulfilling access, rectification, or erasure across copies and models.

### 5.1. Interpreting Results

Multiple indicators here call for **deep privacy screening and assessing whether a DPIA/PIA is mandatory or appropriate under applicable law/policy**. In particular, children's data, behavioral profiling, data linkage, and external AI sharing can create substantial risk.

Avoid concluding "DPIA required because AI" or "no DPIA needed because it's just a study helper." Assess nature, scope, scale, technology, potential impact, and specific legal criteria. Screening records should document:

| Item | Required Output |
|---|---|
| Processing activity | Clear description of each feature and purpose |
| Subject groups | Students, guardians, teachers |
| Data categories | Raw inputs, history, prompts, outputs, telemetry, features |
| Scale/frequency | Estimated user count, frequency, duration, and geographic scope |
| Technology | LLM/API, embeddings if any, moderation, analytics |
| Recipients | AI provider, cloud, analytics, subprocessors |
| Risks to individuals | Re-identification, profiling, chat exposure, adverse decisions |
| Decision | Screening-only, PIA update, DPIA, or new assessment; rationale and approver |

## 6. Task 3 – Minimize Data Before Sending Prompts

Engineering proposes the initial prompt:

~~~json
{
  "student_id": "STU-2026-00182",
  "student_name": "Nguyen Van A",
  "school": "Truong Trung hoc Demo",
  "grade": 7,
  "guardian_email": "parent@example.test",
  "birth_date": "2013-05-17",
  "lesson_history": [
    {"lesson_id": "ALG-01", "score": 42, "time_spent_seconds": 823},
    {"lesson_id": "ALG-02", "score": 38, "time_spent_seconds": 910}
  ],
  "student_question": "I don't understand why my answer is wrong.",
  "teacher_note": "Recently seems stressed due to family issues."
}
~~~

This is an illustrative payload, not a real record. Mark each field:

1. **Drop completely** if unneeded for the task.
2. **Generalize/aggregate** if only a high-level signal is needed.
3. **Project-pseudonymize** if event linkage within scope is genuinely required.
4. **Keep temporarily at source** if only internal services need it.
5. **Do not send to vendor** if unneeded for the task or lacking basis/approval.

### 6.1. Reference Minimization Proposal

~~~json
{
  "task": "explain_math_answer",
  "learner_context": {
    "grade_band": "middle_school",
    "topic": "introductory_algebra",
    "error_category": "equation_balance"
  },
  "question": "I don't understand why my answer is wrong.",
  "response_style": "age_appropriate_explanation",
  "request_ref": "req_demo_001"
}
~~~

This design strips names, guardian emails, exact birth dates, specific school names, free-text notes on family circumstances, and unnecessary detailed history. `request_ref` is solely a technical reference; it still requires assessing linkability, lifespan, and access controls.

### 6.2. Additional Questions

- Does the model truly need to know the student's identity?
- If learning history is needed, can error categories or aggregate states replace raw events?
- Do teacher notes need to be used? Who confirms content and purpose?
- Is user-entered personal data filtered before sending?
- Are size, file type, image, and attachment limits enforced?
- Which content should be blocked or routed to human support instead of AI?

**Expected deliverable:** a per-task field allowlist with rationale and owners. Never use one generic payload for explanations, recommendations, analytics, and debugging.

## 7. Task 4 – Identify Risks to Individuals

Write risks using the structure:

**Cause → event → consequence for student/guardian/teacher.**

### 7.1. Sample Risk Register

| ID | Risk Scenario | Consequence to Individuals | Safeguards to Consider |
|---|---|---|---|
| R-01 | Prompts carry student names and profiles to vendor beyond necessity | Exposure of identity and learning history | Data minimization, pseudonymization, payload checks |
| R-02 | Student types health/family details into chat | Disclosure of sensitive or third-party info | Warnings, PII filtering, guidance against sensitive input, human support flow |
| R-03 | Vendor stores prompts or uses them to improve models beyond purpose | Data reused or retained longer than intended | Terms, tenant config, retention, practical verification |
| R-04 | Support staff can read all conversations | Unnecessary internal access, child info exposure | Ticket-scoped access, masking, just-in-time access, audits |
| R-05 | AI summary labels student "unmotivated" from flawed data | Stigma, harms teacher-student relationship | Never use as automated conclusion, explain limits, human review, correction |
| R-06 | Prompts/responses logged into APM or debug logs | Creates shadow sensitive store hard to purge | Source redaction, metadata-only logging, TTL |
| R-07 | Student IDs linkable across multiple customers/tenants | Cross-scope tracking | Per-tenant/project IDs, tenant isolation tests |
| R-08 | User requests deletion yet prompts, queues, warehouse, and vendor retain copies | Subject rights unfulfilled within scope | Data lineage, DSR orchestration, recipient confirmations and exceptions |
| R-09 | AI output leaks another student's data or fabricates sensitive claims | Exposure or misinformation affecting children | Context isolation, leakage tests, output review, reporting channel |
| R-10 | Swapping vendors or enabling new logging without re-assessment | Data flows and retention exceed scope | Change screening, DPIA updates, privacy gate |

### 7.2. Risk Scoring

An internal scale can help prioritize:

| Level | Likelihood | Severity of Consequence |
|---|---|---|
| 1 | Rare under current conditions | Limited, easily remediable |
| 2 | Possible in some scenarios | Significant yet bounded scope |
| 3 | Likely when adverse conditions arise | Serious or affects many people |
| 4 | High likelihood absent controls | Very serious or hard to remediate |

Hypothetical examples:

| Risk | Inherent | Why Prioritize |
|---|---:|---|
| R-03 – Storing prompts beyond purpose | L3 × S4 = 12 | Can affect many children and copies are hard to recall |
| R-04 – Support reads all chats | L3 × S3 = 9 | Broad internal access, rich contextual data |
| R-06 – Logs record raw prompts | L3 × S3 = 9 | Copies spread to monitoring and backups |
| R-05 – AI labels affecting children | L2 × S4 = 8 | Lasting harm even without a data breach |

Scores illustrate methodology only and are not legal standards. Assess data, headcount, accessibility, children's circumstances, remediation difficulty, and control effectiveness. Never average scores to downplay a scenario with severe consequences.

## 8. Task 5 – Assess the AI Vendor

Before sending data to a vendor, verify at minimum:

| Topic | Questions Needing Answers | Evidence to Seek |
|---|---|---|
| Role | Processes on instructions or uses data for own purposes? | Contracts, DPA, terms of service |
| Training | Are prompts/responses used to train or improve models? | Tenant/tier config and contractual commitments |
| Retention | How long are requests, safety logs, backups, and abuse-monitoring held? | Retention policy, toggles, scoped confirmation |
| Subprocessors | Which subprocessors exist and how do changes occur? | Subprocessor list, change notices, objection mechanism if any |
| Processing location | Where is data processed/stored? | Data residency and transfer disclosures |
| Human access | Who can view prompts for support or abuse investigation? | Access workflows, conditions, and audits |
| Security | How are encryption, IAM, tenant isolation, and incident response handled? | Assurance docs, controls, relevant reports |
| Subject rights | Can sent data be retrieved, deleted, restricted, or processed for requests? | APIs, workflows, SLAs/contracts, test evidence |
| Models/outputs | Are request IDs, prompts, outputs, embeddings, or feedback stored? | Data flows, schemas, logging configs |
| Contract termination | How are data and copies returned/deleted? | Terms, deletion certificates, backup handling |

**Reading marketing pages or generic certifications is not enough.** Verify the exact product, service tier, organizational configuration, and processing activity used. If the vendor cannot answer regarding retention or data usage purposes, log the gap and assess residual risk.

## 9. Task 6 – Transparency Notices and Choices

Notices must tell students and guardians:

- What the AI feature does and does not do.
- Which data is used from user inputs, learning profiles, or other sources.
- Whether data goes to an AI provider; recipient categories and roles insofar as disclosable.
- Whether prompts/responses are stored, why, and for how long.
- How outputs may be viewed or used by teachers to assist them.
- Whether a human reviews before important decisions.
- How to object/disable the feature, access, correct, or request deletion within applicable rights.
- AI limitations and how to report inaccurate, harmful, or leaking outputs.

### 9.1. Short Notice Example

> **AI Study Companion helps explain lessons.** When you use it, your questions and minimal learning info may be processed to generate answers. An AI provider selected by EduNova may process requests under applicable configurations and agreements. Do not enter passwords, ID numbers, home addresses, or unnecessary private details. Learning summaries may be shared with teachers authorized to support you. You and your representative can review privacy guidance, manage feature choices, and submit requests via EduNova's support channels.

This is only a **product copy example**, not a complete notice or legal substitute. Adapt to actual operations, recipients, bases, rights, and market regulations.

### 9.2. Testing Choices

Designs must specify:

- If the AI feature is optional, is it enabled by default?
- If a user declines or withdraws choice, do client and backend halt the corresponding flow?
- How are queued AI-bound requests handled?
- Which profiles and scope does a representative's choice govern?
- When a child reaches statutory age or rights shift, how is status updated?
- Can core learning functions continue if the user declines the AI feature?

Never assume a "Turn off AI" toggle satisfies every right or processing basis. Explicitly define what stops, what continues for other purposes, and how that is communicated.

## 10. Task 7 – Access Control and Output Safeguards

### 10.1. Reference Permission Matrix

| Role | Raw Prompts | Student Conversations | Learning Summaries | Model Config |
|---|---|---|---|---|
| Student | Create and view own chats within appropriate scope | View own chats | View own suggestions | No |
| Verified guardian | Per rights and applicable rules | Per representative rights and policy | View permitted info | No |
| Assigned teacher | No default access to raw prompts | Only when feature and purpose permit | View assigned students/classes | No |
| Support staff | Access only per ticket and needed approval | Restricted, masked, short-lived | Status needed to resolve issue | No |
| Ops engineer | Metadata and request references | No default plaintext access | Operational metadata | Duty-scoped deployment rights |
| Model service account | Minimal input for authorized requests | Session- and scope-bound only | No arbitrary cross-profile access | Assigned config only |
| AI provider | Contract/config payload only | No access to EduNova chat store outside approved flow | Not by default | No |

### 10.2. Mitigating Impacts of AI Summaries

Summaries like "lazy student," "has family problems," or "unable to keep up" turn speculation into harmful labels. Instead:

- Summarize only observable learning signals with sources and timestamps.
- Separate facts from inferences; display uncertainty where appropriate.
- Never infer health, psychological, or family circumstances absent dedicated purpose and assessment.
- Never use outputs as the sole basis for discipline, grading, support allocation, or learning opportunities.
- Provide teacher review, correction, and feedback mechanisms; log when outputs are overridden.
- Test fairness and bias across student groups proportionate to the goal.

## 11. Task 8 – Logging, Analytics, and Retention

The team initially wanted 24-month prompt/response retention. Determine whether debugging and analytics goals can be met with less sensitive metadata.

### 11.1. Proposed Lifecycle Matrix

| Data | Purpose | Control Approach | Retention to Define |
|---|---|---|---|
| Plaintext prompts | Generate per-request response | Process in-session; do not log by default | Minimal per architecture and valid need |
| Plaintext responses | Deliver to user | Store history only if feature needs it under controls | Per learning/chat history purpose |
| Request ID | Debug latency and errors | Random ID; embed no identifiers in value | Per monitoring need |
| Error codes and latency | Service operations | Metadata-only | Per observability policy |
| Support-scoped chats | Resolve specific tickets | Ticket-scoped access, masking, approvals | Until ticket and valid need end |
| Analytics events | Measure feature effectiveness | Strip prompt content; use minimal/aggregate events | Per analytics purpose |
| Training datasets | Train/improve models if separate basis exists | Data contracts, minimization, re-id checks | Per decision and obligations |
| Model artifacts/checkpoints | Operate models | Access limits, leakage testing, lifecycle | Per model governance |

Never assign a single lifespan to every data type. Separate session data, user history, technical logs, analytics, and model artifacts; define bases, necessity, copies, backups, and deletion mechanisms for each.

### 11.2. Log Testing

In testing, send a synthetic marker like `PII_CANARY_EDUNOVA_7F31` inside a test prompt. Inspect:

- App logs, API gateway, APM traces, and error reports.
- Event brokers, dead-letter queues, and analytics.
- Support tickets or debugging tools.
- Vendor-side logs where verifiable under agreements.

The marker must not appear anywhere forbidden. If it does, log a finding and fix redaction at the source; never merely delete the spotted log line and leave the behavior active.

## 12. Task 9 – DSR: Access, Rectification, and Erasure

A verified parent requests knowing what AI data exists for their child and asks to delete chat history. Describe the workflow:

1. Verify requester and representative authority per law, age, and linked records.
2. Identify which accounts, features, timeframes, and data types the request covers.
3. Trace sources and copies: profiles, prompt/response stores, caches, queues, analytics, support tickets, backups, and vendors.
4. Distinguish deletable data, correctable data, exportable copies, and parts under valid retention duties.
5. Dispatch requests to processors within responsibility scope; track confirmations and exceptions.
6. Assess model artifacts/checkpoints if data entered training; never assume deleting source rows deletes it from models.
7. Update statuses (received, processing, completed/exceptions) and respond per workflow.
8. Keep minimal audit metadata; never copy full chat contents into DSR tickets.

### 12.1. Traceability Matrix

| Data Location | Discovery Method | Action to Define |
|---|---|---|
| Conversation store | User/subject reference | Delete or export copy per valid request |
| Prompt/response logs | Request ID and retention index | Check if deletable or if minimal ops log part must remain |
| Caches | Key/TTL and invalidation | Remove retrievability per policy |
| Queues/DLQs | Event reference | Block out-of-purpose retries/replays after rights change |
| Analytics | Dataset lineage | Delete, aggregate, or handle per basis and workflow |
| Support tickets | Ticket reference | Mask/delete attachments where appropriate |
| AI provider | Provider request reference | Send handling/deletion request per contract |
| Models/checkpoints | Dataset lineage and model version | Assess retraining/unlearning or other measures |
| Backups | Backup catalog and restore policy | Apply expiration, legal holds, and prevent policy-violating resurrection |

## 13. Task 10 – Designing Pre-Release Privacy Tests

Propose tests with **inputs, preconditions, actions, expected outcomes, and evidence**. Below is a baseline:

| Test ID | Scenario | Expected Result | Evidence |
|---|---|---|---|
| PAI-01 | Student submits normal question | Only allowlisted fields sent to AI | Minimized test payload |
| PAI-02 | Prompt has fake email/ID number | Filter detects/blocks/masks per policy | Test output and redaction logs |
| PAI-03 | User lacks required choice | Optional flow does not initialize | Browser network and backend events |
| PAI-04 | User withdraws choice while event is queued | Worker does not send event against choice | Queue test and egress audit |
| PAI-05 | Class A teacher tries viewing Class B student chat | Denied by relationship and tenant | API test, audit decision |
| PAI-06 | Support staff without ticket reads prompt | Denied or shown only needed metadata | Access test |
| PAI-07 | AI output mentions another student's data | Out-of-context data blocked; detection/reporting works | Leakage test |
| PAI-08 | Prompt marker appears in APM | Plaintext not stored outside allowed scope | Canary scan |
| PAI-09 | Test account deletion request | In-scope locations handled and status logged | DSR test report |
| PAI-10 | Vendor changes subprocessor | Review/notification workflow triggered | Vendor change record |
| PAI-11 | Model summary makes psychological assertion | No out-of-purpose inference; human review present | Output evaluation |
| PAI-12 | Learning record enters training pipeline | Data contract blocks unapproved fields | Schema validation and training manifest |

### 13.1. Pass Conditions

Each test must state:

- Environment, build, model version, tenant, and timestamp.
- Synthetic data and executing role.
- Expected behavior tied to policy/control IDs.
- Evidence artifacts: test results, redacted request metadata, config screenshots, or audits.
- Untested scope and result limitations.

A passing staging test does not prove all production tenants pass. Verify effective configs, rollout/canaries, and post-release monitoring.

## 14. Task 11 – Release Decision

Post-assessment, recommend one decision:

- **Go:** critical conditions verified; residual risks fall within valid acceptable bounds.
- **Conditional go:** limited release to a cohort/scope with explicit safeguards, monitoring, and conditions.
- **No-go:** critical risks remain, mandatory conditions missing, or safeguards unverified.
- **Defer/reassess:** insufficient data to conclude or design requires revision.

### 14.1. Release Condition Matrix

| Condition | Required Evidence | If Unmet |
|---|---|---|
| Clear purposes/bases and roles | Processing record, legal/privacy review | Halt undefined flows |
| Data minimization | Prompt allowlists, schemas, payload tests | Block excess fields |
| Vendor assessed | Contract/DPA, retention, subprocessors, region | Do not send real data |
| Transparency and choices | Notice review, consent/preference tests | Do not enable unfulfilled purposes |
| IAM and tenant isolation | Negative access tests | Block relevant user groups |
| Logging/retention | Canary tests, lifecycle evidence | Disable raw prompt logging or storage |
| DSR/deletion | End-to-end tests and vendor workflows | Hold release if core rights unenforceable |
| Output safety/human review | Evaluation, escalation, and correction workflows | Disable or restrict impactful summaries |
| DPIA/PIA and approvals | Assessment, residual risk, decision | Complete mandatory steps before processing |

### 14.2. Reference Decision

Given EduNova's initial facts, **do not approve the proposal as-is**. Consider a conditional go for **in-session question explanations** after:

- Stripping direct identifiers and guardian data from prompts.
- Adding content filters and user guidance against entering unnecessary sensitive details.
- Verifying vendor terms/configs for prompt usage, retention, and access.
- Disabling default 24-month prompt/response storage; using minimal metadata and separate retention.
- Testing access controls, logging, choices, and subject rights workflows.
- Completing PIA/DPIA screening and required review/consultation procedures under applicable law.
- Bounding rollout, monitoring harmful outputs, and maintaining a kill switch.

**Suggested response:** defer teacher summaries until inference labeling risks and human review are resolved; defer using data for training/model improvement until separate purposes, bases, notices, and assessments exist. Partial release makes sense only when safeguards and rights apply consistently across the active scope.

## 15. Post-Release Incident A – Parent Requests Conversation Deletion

Two months after launching question explanations, a verified parent asks to delete their child's chat history. Support deletes the records in the conversation store and replies "deleted."

One week later, the data team discovers:

- Some prompts remain in the DLQ from retries.
- APM logged request bodies.
- The vendor retains request metadata under its own retention mechanism.
- Some prompts entered an internal evaluation dataset.

### 15.1. Exercise

Answer:

1. Why was the "deleted" response insufficient?
2. Which systems belong in data lineage and DSR workflows?
3. Must the purpose and scope of using prompts in evaluation sets be reassessed?
4. How do you verify the vendor received and processed the request?
5. Must any data remain under other bases, who approves, and for what duration?
6. How should the parent be updated if the earlier response was inaccurate?

### 15.2. Reference Handling

- Log the discrepancy and bound exact data scope, timeframe, and copies.
- Block unauthorized retries/replays, clear DLQs, and fix DSR propagation.
- Audit APM: scrub plaintext contents, restrict access, delete/minimize records per policy and duties.
- Inspect evaluation datasets: provenance, purpose, fields, and methods to remove/transform records as needed.
- Send scoped vendor requests under contract; archive confirmations and practical limits.
- Separately evaluate backups, legal holds, or retention obligations if any; never keep indefinitely by default.
- Update workflows so `completed` marks only after in-scope locations are verified or exceptions accurately explained.
- Update the parent clearly and accurately per applicable procedures.

**Lesson:** deleting in one DB does not prove total deletion. Every copy needs an owner, lineage, status, and handling path; rights responses must reflect verified scope.

## 16. Post-Release Incident B – Harmful AI Output

A teacher receives an AI summary: "This student seems unmotivated and has family issues." It was generated from several missed classes and one free-text question. The teacher copies the remark into support notes.

### 16.1. Exercise

- Is this an observed output or an inference?
- Does any purpose allow generating labels about family circumstances?
- Can the student or guardian learn of, view, and request correcting inaccuracies?
- Did the teacher use the output as a decision basis?
- How must copies of the AI remark in dashboards, notes, and reports be handled?
- What controls prevent similar inferences in future model versions?

### 16.2. Reference Handling

1. Pause or restrict output fields producing unauthorized inferences.
2. Identify inputs, prompt templates, model versions, and recipients of the output.
3. Separate observable behaviors from speculative conclusions; never treat absences as proof of family issues.
4. Assess student impact, teacher review workflows, and correcting/deleting derived notes per applicable rights and obligations.
5. Update system prompts, output schemas, and policies to yield only source-backed learning signals, bound certainty, and route human-review cases.
6. Re-test across diverse scenarios, including missing, inaccurate, and special-circumstance data.
7. Revisit DPIA/PIA since actual purposes or risks may diverge from initial assumptions.

## 17. Post-Release Incident C – Vendor Changes Processing Terms

The AI provider announces a service update: enabling extra request storage to improve abuse prevention; a new subprocessor joins in another region. EduNova's API names and endpoints remain unchanged.

### 17.1. Exercise

- Is DPIA/PIA re-screening needed? Why?
- Which data could be affected by retention/subprocessor changes?
- Must contracts, notices, and user choices be reviewed?
- Can real data keep flowing prior to verification?
- What evidence is needed from the vendor and runtime configs?

### 17.2. Reference Handling

- Log a change trigger and assess impacts on purpose, processing location, recipients, retention, access rights, and transfers.
- Verify scope of the new storage mode: request bodies, metadata, safety logs, backups, accessors, and lifespans.
- Review subprocessors, regions, contracts, and transfer procedures under applicable law.
- Update data maps, vendor inventories, assessments, and notices if real operations changed.
- Inspect active tenant configs; never rely solely on release notes.
- Restrict or pause sensitive data flows until conditions hold; consider alternative vendors or synthetic-only testing.
- Document residual risk decisions and authorized sign-off.

**Lesson:** unchanged endpoints do not mean unchanged processing. Changes to subprocessors, retention, or purposes are triggers requiring re-assessment.

## 18. Sample Assessment Package

A PIA/DPIA package for an AI feature should link at least the following:

| Record | Contents | Suggested Owner |
|---|---|---|
| Activity description | Feature, purposes, subject groups, roles | Product + Privacy |
| Data inventory | Fields, sources, classifications, retention | Data owner |
| Data flow diagram | Client, API, services, AI provider, logs, warehouse, recipients | Architect |
| Necessity/proportionality | Why each field is needed; lower-data options | Product + Legal/Privacy |
| Legal/contract review | Bases, roles, DPA, transfers, school terms | Legal |
| Risk register | Scenarios, impacts, likelihood/severity, residual risks | Privacy + Security |
| Vendor assessment | Retention, subprocessors, access, deletion, incidents | Procurement + Security |
| Technical controls | IAM, filtering, encryption, logging, output controls | Engineering |
| DSR and retention workflow | Traceability, rectification, deletion, exceptions, evidence | Privacy Ops |
| Test evidence | API, client, queue, logs, vendor, outputs, deletion | QA + Security |
| Decision record | Go/no-go, conditions, owners, deadlines, approvals | Authorized decision maker |
| Monitoring plan | KPIs, alerts, drift, feedback, review triggers | Product Ops |

### 18.1. Sample Risk Record

~~~yaml
assessment_id: PIA-EDUNOVA-AI-DEMO
feature: ai_study_companion
risk_id: R-03
scenario:
  cause: "Vendor retains prompts beyond request-support purpose"
  event: "Student chat contents held or reused outside expected scope"
  impact: "Exposure of children's learning content and personal info"
affected_subjects:
  - learner
  - guardian
inherent_risk:
  likelihood: 3
  severity: 4
controls:
  - "Minimize data before sending"
  - "Contract and config prohibit secondary prompt use"
  - "Bound retention and access permissions"
  - "Test and verify vendor"
residual_risk:
  status: pending_validation
owner: privacy_and_vendor_owner
decision:
  status: pending
  evidence_refs: []
~~~

This is an illustrative template. Risk scores must follow your organization's methodology and real context; never substitute example numbers for actual assessment.

## 19. Grading Rubric for Learner Submissions

Instructors can score 0–3 per criterion:

| Criterion | 0 – Unsatisfactory | 1 – Basic | 2 – Good | 3 – Strong |
|---|---|---|---|---|
| Purpose and basis | Undefined | Broad/vague | Splits purposes and flags items to verify | Clearly separated by activity, role, basis, and conditions |
| Data minimization | Keeps raw payload | Strips only name/email | Has allowlist and generalization | Per-field justification, pipeline, and tests blocking new fields |
| Data flow | Mentions DB only | Includes AI provider | Includes logs, analytics, and vendor | Covers copies, queues, backups, outputs, DSR, and deletion |
| Risk assessment | Writes only "data leak" | Lists a few risks | Connects causes to impacts | Covers children, profiling, vendors, model leakage, and rights |
| Controls | Generic safeguards | Has encryption/consent | Has owners and test criteria | Technical, organizational, recipient controls, and residual risk |
| DSR/retention | Omitted | DB delete only | Multi-location tracing | Handles vendors, backups, models, and evidenced exceptions |
| Decision | Go/no-go without rationale | High-level rationale | Explicit conditions | Gates, owners, evidence, monitoring, and rollback triggers |

Max score is 21. Internal thresholds aid discussion, yet **never use total scores to override mandatory legal requirements or critical findings**. A high-scoring submission still needs revision if it overlooks children's risks or vendor controls.

## 20. Group Capstone Exercise

Break into teams and produce these outputs:

1. **One-page scope:** feature, subjects, purposes, roles, sources, and recipients.
2. **Data map:** before/after minimization flows; highlight prompts, responses, logs, analytics, and model artifacts.
3. **Field allowlist:** keep/drop/generalize/pseudonymize decisions per field with rationale.
4. **Screening:** PIA/DPIA decision and bases needing verification.
5. **Risk register:** at least 8 risks with individual impacts and safeguards.
6. **Vendor review:** list of questions and evidence to obtain.
7. **Control/test matrix:** at least 10 tests with expected results and evidence.
8. **Retention/DSR map:** handling access/deletion requests across copies.
9. **Launch decision:** Go, conditional go, no-go, or defer; state conditions and owners.
10. **Monitoring plan:** KPIs, alerts, feedback, change triggers, and appropriate review schedule.

### 20.1. Presentation Rules

- Link every risk to one or more requirements/controls.
- Assign an owner and test evidence to every safeguard.
- Separate known facts, unverified assumptions, and who must verify them.
- Use synthetic data in demos; keep real prompts or student info out of slides/tickets.
- Distinguish observed data, AI inferences, and human decisions.
- Never claim "anonymized" if only names were stripped or IDs replaced.

## 21. Reference Synthesis Solution

A strong solution need not share identical details, yet should reach these core conclusions:

1. **Separate purposes:** on-demand explanations, lesson recommendations, teacher summaries, analytics, and debugging require separate evaluation; never default prompts into general training.
2. **Minimize data:** omit names, guardian emails, IDs, exact birth dates, payments, or family notes unless needed; use grade bands, topics, and error categories when sufficient.
3. **Screen deeply:** children's data, learning histories, profiling, AI providers, and derived data signal the need for impact assessment under applicable rules.
4. **Govern recipients:** verify vendor roles, purposes, retention, subprocessors, locations, access rights, and deletion.
5. **No default raw prompt logging:** prefer request IDs, latency, error codes, and metadata; open support chats strictly per ticket with limits.
6. **Outputs are not facts:** inferential labels affecting children must be restricted, explained, human-reviewed, and correctable.
7. **Full-lifecycle subject rights:** trace conversation stores, queues, logs, analytics, vendors, checkpoints, and backups; respond only after scope verification.
8. **Substantive launch gates:** never ship full features while critical purpose, vendor, permission, logging, retention, and DSR conditions remain unresolved.
9. **Post-release monitoring:** test drift, outputs, incidents, vendor changes, feedback, and update assessments when assumptions shift.
10. **Controlled recordkeeping:** retain only accountability essentials; keep plaintext out of assessments, tickets, and evidence.

### 21.1. Claims That Must Be Challenged

- "With AI, send all context to boost accuracy."
- "Deleting names makes data anonymous."
- "It's a famous vendor, so no review needed."
- "Logged-in teachers can view every chat."
- "Delete endpoint returned 200, so all copies are gone."
- "The model only makes suggestions, so impact is negligible."
- "We have a consent banner, so backend tracking is definitely blocked."

Each statement ignores part of the data lifecycle or individual impact. Reviewers must demand **evidence, scope, and assumptions** before accepting them.

## 22. Reflection Questions

**Question 1.** If a prompt omits names yet includes class, school, schedule, and a rare family story, can it still be personal data?

**Hint:** Possibly yes. Attribute combinations and rare narratives can identify or link to a student. Evaluate context and auxiliary data.

**Question 2.** Should all prompts/responses be stored for 24 months purely for debugging?

**Hint:** Not by default. Must prove necessity; try metadata, error codes, request IDs, controlled sampling, or shorter retention. Separate ticket-scoped support data from telemetry.

**Question 3.** When a vendor changes subprocessors and regions without changing APIs, is re-assessment required?

**Hint:** Re-screen because recipients, processing locations, transfers, and risks may change.

**Question 4.** A teacher uses an AI summary to decide a student "lacks effort." Where is the privacy issue?

**Hint:** Speculative outputs exceeding observed data risk adverse consequences, lack transparency, and impede correction rights. Define purpose, boundaries, human review, and related rights.

**Question 5.** Does deleting a chat from the UI fulfill an erasure request?

**Hint:** No. Trace backend copies, queues, logs, analytics, vendors, backups, and evaluate model artifacts if used for training.

**Question 6.** If an AI feature has high utility yet cannot clearly explain prompt retention purposes or vendor terms, should it ship?

**Hint:** Never send real data until required conditions are clarified and risks addressed under proper authority, law, and policy.

## 23. Takeaways

Privacy assessments for AI features must examine **the entire processing activity**, from user inputs, profiles, and learning histories to outbound prompts, outputs, logs, analytics, derived data, model artifacts, and vendor copies. Start with purposes and bases, minimize fields pre-send, evaluate children's risks, verify vendors, bound access, provide transparent notices, govern retention, and fulfill subject rights. Then translate each safeguard into **tests with expected outcomes and evidence**, enforce go/no-go gates, and monitor post-release changes. **AI does not diminish data protection duties**; feature quality must be judged simultaneously by learning value, safety, and affected individuals' control over their data.
