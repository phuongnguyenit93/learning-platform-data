# Vendor Assessment Checklist

A learning platform wants to integrate email delivery, behavioral analytics, and AI assignment-feedback services. Procurement has quotes; engineering has API keys; the vendor sent a security overview citing “encryption,” “international standard compliance,” and “privacy is our top priority.” Is that enough to enable the integration and send learner data?

**You cannot conclude from marketing claims or a handful of certificates.** Every vendor can receive different data categories for distinct purposes and roles, across multiple locations and subprocessor chains. What matters is not how many checkmarks sit on a sheet, but whether the organization holds **verifiable answers, bounded approval scope, resolved unknowns, and live technical controls**.

A **vendor assessment checklist** (*vendor privacy due-diligence checklist*) helps product, data, security, privacy/legal, procurement, and operations teams **ask consistent questions before selecting, piloting, deploying, or renewing** a data-processing partner. A strong checklist item pairs **question – scope – evidence – owner – risk level – decision – verification method**. It is never a row of “Yes” boxes used to skip legal requirements.

This lesson belongs to the **Processors and Third Parties** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, covering privacy protection across the personal data lifecycle: purpose specification, collection minimization, transparent notice, data subject rights, *Privacy by Design*, sharing governance, retention and deletion, and privacy impact assessments.

> **Legal Boundary:** Concepts such as *controller*, *processor*, *subprocessor*, legal bases, sensitive-data conditions, cross-border transfers, contract requirements, and PIA/DPIA thresholds are defined by **applicable law and context**. No checklist template or score proves statutory compliance across all jurisdictions. This lesson provides governance methods, design practices, and technical examples; concrete legal rulings require authorized specialists evaluating actual operations.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain the purpose of a vendor checklist and distinguish **screening, due diligence, testing, conditional approval, monitoring, and termination**.
2. Structure checklists by **specific service, processing purpose, and data flow**, not merely vendor legal names.
3. Identify evidence groups required for party roles, legal bases/conditions, notices, data minimization, individual rights, contracts, and processing locations.
4. Assess subprocessors, onward sharing, AI/models, SDKs, logs, backups, and derived data.
5. Distinguish **mandatory prerequisites** from **manageable risks amenable to compensating controls**, never letting average scores mask critical defects.
6. Design technical tests proving live payloads/APIs/SDKs match stated commitments.
7. Record accurate statuses—**verified, unclear, documented N/A, unmet**—rather than forcing everything into binary yes/no.
8. Build decision records with owners, versions, conditions, expiry dates, remediations, and re-assessment triggers.
9. Apply checklists to email, analytics, infrastructure, remote support, and AI vendors on a learning platform.
10. Connect vendor evaluations to data subject rights, retention schedules, data incidents, and offboarding.

## 2. A Checklist Is Not a “Compliance Certificate”

### 2.1. Four Questions Every Checklist Must Answer

1. **Should data be shared with this vendor at all?** Are need, purpose, necessity, and applicable conditions clear?
2. **Which data may be shared, via which path, in what scope?** Inputs, outputs, logs, onward recipients, environments, and duration.
3. **What stops the vendor from misusing, over-retaining, or disclosing onward?** Contracts, governance, security, data contracts, authorization, and live monitoring.
4. **If things change, break, or terminate, what does the organization do?** Kill switches, notices, rights handling, investigations, return/delete, and verification.

### 2.2. Three Traps of Box-Ticking Checklists

- **Checking every box:** writing “Yes” with zero evidence or without knowing which product the answer covers.
- **Averaging scores:** 95% pass while the missing 5% means zero legal basis, unknown data destinations, or cross-tenant exposure.
- **One-and-done reviews:** approved at contract signing yet never revisited when the vendor adds tracking SDKs, subprocessors, or new AI models.

**A good checklist supports conditional, auditable decisions**, never turning mandatory obligations into percentage targets.

### 2.3. Anatomy of a Complete Checklist Item

| Element | Example |
| --- | --- |
| **Item ID** | `PRIV-DATA-03` |
| **Question** | Does the vendor receive free-form assignment contents? |
| **Scope** | AI recommendation service, API v2, production, enterprise tenants. |
| **Required evidence** | Data map, JSON schema, synthetic network trace, reuse terms. |
| **Status** | `pending_evidence` |
| **Owner** | Data engineer and Privacy reviewer. |
| **Decision gate** | Keep real data disabled until input and processing scope are clarified. |
| **Verification** | Serializer/egress tests; verify field allowlist. |
| **Next review** | Whenever payloads or vendor APIs change, plus proportionate periodic cadence. |

A bare row saying “Vendor protects data? Yes.” **cannot be operationalized**.

## 3. When to Apply the Checklist Across Lifecycle Stages

| Stage | Goal | Data to Use | Output |
| --- | --- | --- | --- |
| **Initial screening** | Classify need and catch obvious blockers. | Proposed architecture; prefer zero real data yet. | Question set, preliminary risk tier, proceed/reject decision. |
| **Solution design** | Document purposes, data flows, roles, and lower-data options. | Schemas, synthetic samples, flowcharts. | Processing/data map, proposed scope. |
| **Due diligence** | Assess legal duties, contracts, vendor, subprocessors. | Scoped docs/terms via approved channels. | Met items, gaps, conditions, remediations. |
| **Controlled pilot** | Verify features and technical flows. | Prefer synthetic data; real data only when eligible. | Test results, deviations, residual risks. |
| **Pre-production** | Confirm release blockers resolved. | Test payloads, signed contracts, live configs. | Scoped release decision with owner and version. |
| **Operations** | Track changes, rights requests, errors, active conditions. | Minimal log metadata, vendor notices, periodic checks. | Reviews, remediations, halts when needed. |
| **Renewal or switch** | Compare against baseline terms. | Live flows and current data. | Continue, adjust, or reject decision. |
| **Termination** | Revoke access, handle copies, verify duties. | Inventories, scoped confirmations, revocation tests. | Offboarding/closure record. |

**Never leave PoCs ungoverned.** Any pilot touching real personal data must already meet applicable conditions prior to processing.

## 4. Tier Vendors to Calibrate Assessment Depth

Avoid pushing vendors that **process zero personal data** through massive questionnaires; equally, never treat high-risk partners like simple uptime monitors.

### 4.1. Scenario Tiers

| Scenario | Example | Priorities |
| --- | --- | --- |
| Verified zero personal data in flow. | Uptime aggregator using strictly non-identifiable technical metrics. | Confirm SDKs/logs/metadata do not introduce unexpected personal data. |
| Routine contact data. | Transactional account email service. | Purpose/channel, content, recipients, suppression, retention/deletion, logs. |
| Behavioral or tracking data. | Analytics, session replay, fraud detection. | Collection timing, IDs, proprietary uses, profiling, rights, retention. |
| Free-form content or sensitive data. | AI grading, file storage, support ticketing. | Minimization, third-party rights, subprocessors, reuse, impact. |
| Production admin access. | Infrastructure maintenance, SRE vendors. | JIT, PAM, monitoring, privilege bounds, export controls. |
| High-impact inference/decisions. | Competency scoring, HR profiling. | Purpose, accuracy, transparency, rights risks, PIA/DPIA where needed. |

### 4.2. Signals Calling for Deeper Assessment

- Children, employees, vulnerable groups, or legally heightened sensitive categories.
- Large scale, continuous streams, bulk exports, or long retention.
- Combining multi-source datasets and re-identification risk.
- Vendor proprietary reuse, model training, or broad onward sharing.
- Multi-region footprints or opaque remote support access.
- Hard-to-rectify/erase embeddings, copies, backups, or public data.
- Impact on rights, opportunities, performance reviews, credentials, or major decisions.

### 4.3. Risk Tiers Never Replace Mandatory Conditions

If an activity **lacks a valid legal basis/condition** or **cannot identify recipients**, never rate it “medium” and approve because user counts are small. Operational risk can be tiered; mandatory legal and scope gates **cannot be waived by adding points**.

## 5. Standard Structure of a Vendor Checklist

A governance workbook or tracking system can include these columns:

| Column | Usage |
| --- | --- |
| `item_id` | Stable criterion ID for audits, tests, and remediations. |
| `category` | Domain: purpose, data, legal, vendor, security, rights, lifecycle. |
| `question` | Specific check question. |
| `applicability` | Applicable / not applicable with verifiable rationale. |
| `risk_if_unmet` | Contextual consequence if unmet. |
| `required_evidence` | Docs, configs, tests, or explanations needed. |
| `status` | Not started, pending evidence, met, unmet, unclear, N/A. |
| `reviewer` | Person accountable for concluding the item. |
| `evidence_ref` | Link to evidence in an access-controlled repository. |
| `remediation` | Required fix, owner, and closure criteria. |
| `decision_gate` | Whether it blocks pilot, real data, or production. |
| `review_trigger` | Milestones/events forcing re-assessment. |

**Never copy learner files, prompts, ID documents, or secrets into checklists** as “evidence.” Reference metadata, synthetic test outcomes, and secure pointers.

### 5.1. Statuses More Meaningful Than Yes/No

- `not_started`: unassessed.
- `pending_evidence`: requested yet awaiting proof.
- `needs_clarification`: conflicting or ambiguous info.
- `met_verified`: satisfied within **reviewed scope**, with evidence.
- `partially_met`: partially satisfied with open conditions.
- `not_met`: fails criterion.
- `not_applicable_documented`: N/A **with recorded justification**.
- `retest_required`: changes invalidated prior evidence.

Never pick `N/A` merely because the vendor failed to respond.

## 6. Group A — Purpose, Need, and Processing Basis

Assess this group **before diving into technical features**.

| ID | Question to Answer | Evidence / Decision Point |
| --- | --- | --- |
| A01 | What business need requires a vendor? | Use case, beneficiaries, compared alternatives. |
| A02 | Can the goal work without sending personal data? | Evaluation of synthetic data, local compute, aggregates, or dropped fields. |
| A03 | Which purpose is proposed per data type? | Purpose registry; use case → field → action map. |
| A04 | Who determines essential purposes/means? | Activity-based role analysis, not just contract title. |
| A05 | Are legal bases and conditions vetted under applicable law? | Specialist opinion/sign-off with scope and effective date. |
| A06 | Does the vendor pursue proprietary purposes beyond serving us? | Contracts, terms, training/analytics/marketing policies. |
| A07 | Risk of function creep? | Reuse bans, dataflows, review triggers. |
| A08 | Special rules for employees, children, or sensitive data? | Subject assessment and applicable statutes—no blanket guesses. |
| A09 | Is the purpose bounded in time and function? | Contacts, program scope, end milestone. |
| A10 | When a condition lapses, how do systems halt? | Policy gates, kill switches, permission workflows. |

**Red flag:** vendor demands “all customer data for any current and future improvements” or cannot explain proprietary uses.

### 6.1. One Vendor, Multiple Purposes

One service may send **auth emails**, run **marketing**, and gather **analytics**. Never collapse three activities into one “email vendor approved” check. Define scope and conditions **per purpose**.

### 6.2. Countering “We Already Have the Data”

Data collected for learning **do not automatically become shareable with AI, HR, or marketing**. Checklists must verify **onward-use purpose assessments**, not merely data existence.

## 7. Group B — Input Data, Sources, and Minimization

| ID | Question | Evidence |
| --- | --- | --- |
| B01 | Which exact personal data are transmitted? | Schemas, network payloads, source maps. |
| B02 | Are data auto-collected outside the request body? | SDK/network tests, headers, cookies, device metadata. |
| B03 | Does every field serve a concrete necessary purpose? | Field-to-purpose table and minimization options. |
| B04 | Are sensitive data, files, submissions, chats, or locations sent? | Data classification and synthetic payload samples. |
| B05 | Can scoped IDs replace emails or system-wide IDs? | Scoped pseudonymous ID design tests; linkability review. |
| B06 | Do free-form inputs carry third-party data? | Upload/prompt scenarios, redaction rules, guidance. |
| B07 | Do URLs, traces, exceptions, or logs leak data? | Egress/log reviews. |
| B08 | Are tenants, record sets, and timeframes bounded? | Row filters, API contracts, cross-tenant negative tests. |
| B09 | Are full snapshots sent when deltas or aggregates suffice? | Necessity analysis and reconciliation. |
| B10 | If source schemas add fields, does the serializer block them? | Strict allowlist tests and schema versioning. |
| B11 | Does the vendor demand production data for test environments? | Test data policies; synthetic data feasibility. |
| B12 | Do data reach the vendor before user action or choice? | Startup/SDK telemetry tests aligned with conditions. |

### 7.1. Field Allowlists Instead of Dumping Objects

Calling `JSON.stringify(learner)` accidentally leaks `phone`, `birth_date`, or `assessment_note` as objects evolve. Construct payloads **strictly from vetted field lists**, verifying zero uncontracted fields exit.

### 7.2. Free-Form Content Requires Special Attention

Even with a schema containing only `message: string`, users may type ID numbers, phone numbers, classmates' names, or health issues. Assess **unexpected content risk**, guide users, apply content controls, and align vendor terms.

### 7.3. Pseudonymous IDs Are Not Automatically Anonymous

Replaced names still link back to accounts via mapping tables, timestamps, or rare traits. Classify by **contextual identifiability**, not field formatting alone.

## 8. Group C — Party Roles and Onward Use

| ID | Question | Evidence |
| --- | --- | --- |
| C01 | Are sender and vendor legal roles determined per activity? | Role analysis and actual decision allocation. |
| C02 | Does the vendor act on instructions or set its own purposes? | Terms, configs, instruction workflows. |
| C03 | Who holds data usage rights after primary service ends? | Onward-use, retention, and copy terms. |
| C04 | Can the vendor combine customer data with other datasets? | Matching, analytics, training, fraud policies. |
| C05 | Can the vendor sell, reshare, or let others access data? | Recipient lists, onward-transfer clauses. |
| C06 | Can unneeded purposes like marketing/training be prohibited? | Effective clauses and verified configs. |
| C07 | For subject rights requests, who executes what? | DSR workflows, contacts, task allocation. |
| C08 | Do product/vendor changes introduce new activities? | Change notices and review triggers. |

**Never accept “processor” in a sales proposal as role proof.** A vendor may act on instructions in Feature A while independently deciding purposes in Feature B, requiring evaluation under applicable law.

## 9. Group D — Transparency, Choice, and Individual Rights

| ID | Question | Evidence |
| --- | --- | --- |
| D01 | Are individuals properly informed of recipient types and purposes where mandatory? | Reviewed notices/UI screens aligned with law. |
| D02 | When collection occurs at entry, do notices appear timely? | UX tests, exact SDK/API start timing. |
| D03 | Do consent-based activities satisfy conditions and scope? | Basis analysis, choices, purpose-scoped consent logs where needed. |
| D04 | Does declining or withdrawing choice halt processing where applicable? | End-to-end tests, queues/jobs, vendor coordination. |
| D05 | Are access, rectification, erasure, objection/restriction supported in scope? | DSR flows, APIs, coordination duties. |
| D06 | Are representative/guardian verifications handled safely where needed? | Workflows minimizing verification info. |
| D07 | Do user uploads include third-party personal data? | Redaction guidance, indirect-collection review. |
| D08 | Are valid retention exceptions or separate purposes tracked? | Retention/rights matrix and decision owners. |
| D09 | Can inferred data or impactful automated decisions be explained/reviewed? | AI/assessment reviews and applicable rights. |
| D10 | Do subject notices match live flows and subprocessors? | Data map ↔ notice ↔ network test alignment. |

### 9.1. One Checkbox Cannot Satisfy Every Condition

“I agree to the policy” does not create valid consent for **every purpose, recipient, data category, and retention period**. Equally, not every processing activity relies on consent; determine exact legal bases and conditions.

### 9.2. When Users Object or Change Preferences

An AI job enqueued while eligible yet running after state changes may require **execution-time rechecks**. Checklists must inspect workers, queues, retries, and recipient sync—not just toggling a UI switch to “Off.”

### 9.3. Individuals Who Never Log In Directly

Enterprise admins may import employee rosters. Vendor checklists must cover **indirectly collected data** and applicable notice/rights obligations toward those individuals, not only the admin clicking integrate.

## 10. Group E — Subprocessors, Onward Recipients, and Locations

| ID | Question | Evidence |
| --- | --- | --- |
| E01 | Does the subprocessor/onward list match the exact service used? | Current register, exact products and scope. |
| E02 | Do sub-vendors get raw content, metadata, or infra-only? | Dataflows and per-party roles. |
| E03 | Are change notification/approval mechanisms adequate? | Contracts, change workflows, real examples. |
| E04 | Do protective terms flow down the chain sufficiently? | Contracts, instructions, proportionate assurances. |
| E05 | Where are primary data stored and processed? | Configs, region diagrams, service terms. |
| E06 | Do logs, backups, support, or models use other regions? | Operational models and dataflows. |
| E07 | Is remote access permitted from other regions? | Support/access models and related duties. |
| E08 | Are cross-border transfer conditions evaluated under law where needed? | Specialist conclusions and actual docs. |
| E09 | Can regions or recipients be restricted on demand? | Tests/configs, contract scope. |
| E10 | When a subprocessor changes, can data sends pause? | Triggers/kill switches and accountable owners. |

### 10.1. Selected Region Does Not Prove the Entire Path

A `region A` setting may cover only primary storage while logs, backups, support, CDNs, or sub-vendors leave elsewhere. Answers must map **data types and operations per location**, never treating region names as absolute guarantees.

### 10.2. Never Judge Lawfulness from Country Names Alone

Locations, legal entities, and transfer methods matter under law, yet no uniform global rule fits all data/activities. Record **contextual conclusions** rather than labeling “Country X always safe” or “Y always banned.”

## 11. Group F — Contracts, Commitments, and Independent Evidence

| ID | Question | Evidence |
| --- | --- | --- |
| F01 | Have relevant contracts/DPAs/agreements been reviewed? | Effective docs and role/clause analysis. |
| F02 | Are purposes and data categories described concretely? | Clauses and annexes/data contracts. |
| F03 | Are proprietary reuse rights clearly addressed? | Terms, onward-use, and training clauses. |
| F04 | Are subprocessor and onward-transfer conditions clear? | Clauses and subprocessor lists. |
| F05 | Are rights, incident, and deletion/return duties clear? | Coordination SLAs/workflows aligned with real duties. |
| F06 | Does the vendor supply relevant audits/certifications? | Reports showing scope, period, exceptions. |
| F07 | Do security reports cover the exact integrated product/module? | Service scope, version, audit dates. |
| F08 | Are open exceptions tracked with remediation plans? | Finding registers, remediation evidence. |
| F09 | Do contracts cover changes, termination, and inspections? | Review triggers, rights, evidence mechanisms. |
| F10 | Do commercial terms conflict with privacy commitments? | Cross-check proposals, DPAs, terms, live configs. |

### 11.1. What Certifications Do and Do Not Help With

Certificates or independent reports offer **evidence for certain controls within defined scopes and periods**. They do not prove the vendor **never logs prompts, skips marketing, handles all deletions, or may process children's data**.

### 11.2. When Docs Contradict Network Traces

Suppose the contract says “no content logging,” yet service logs hold full prompts. Checklists must record **unmet/unclear and require fixes**—never trust signed paper over live traces.

### 11.3. Terms Vary by Tier and Configuration

An opt-out from “model improvement” may exist only on higher tiers or specific settings. Evidence must bind to **actual accounts, services, environments, and versions**.

## 12. Group G — Information Security and Access Control

| ID | Question | Evidence |
| --- | --- | --- |
| G01 | Are data protected in transit/rest per risk? | Architecture, configs, appropriate tests. |
| G02 | Are keys/tokens/secrets managed and rotated? | Secret management, rotation policies, tests. |
| G03 | Are tenants isolated and tested against cross-access? | Access models, negative tests, incident history where relevant. |
| G04 | Do vendor staff follow least privilege and unique identities? | Role/access policies, joiner/mover/leaver, reviews. |
| G05 | Is emergency access time-bound, approved, and audited? | JIT/break-glass runbooks, audits. |
| G06 | Are access monitoring and anomaly detection active? | Log metadata samples, alerts, triage workflows. |
| G07 | Are exports, bulk downloads, and content reads controlled? | IAM/API permissions, export tests. |
| G08 | Are vulnerabilities, patches, and secure configs managed? | Relevant reports and remediation workflows. |
| G09 | Are backups, recovery plans, and drills maintained? | BCP/DR evidence, data scope. |
| G10 | Are dev/test/prod segregated with minimized test data? | Data handling policies, synthetic fixtures. |
| G11 | Can vendor accounts/support access be revoked on exit? | Offboarding tests and evidence. |
| G12 | Are audit logs access-controlled, bounded in retention, and protected? | Log policies, data-minimized samples. |

### 12.1. Strong Security Alone Is Insufficient for Privacy

Encryption, MFA, and tenant isolation curb risks, yet if **purposes are improper or data unnecessary**, sending the data may still be wrong.

### 12.2. Session Recordings Are Also Data Processing

Support tools may record screens displaying learner names and submissions. Checklists must ask **who views recordings, whether full capture is needed, where/how long stored, and whether masking applies**.

## 13. Group H — Retention, Deletion, Return, and Lifecycle

| ID | Question | Evidence |
| --- | --- | --- |
| H01 | How long are input data stored, and why? | Data retention schedules per category. |
| H02 | Do logs, error traces, and support tickets have distinct TTLs? | Logging policies, configs, tests. |
| H03 | How are caches, queues, DLQs, and temp files purged? | TTLs, cleanup jobs, tests. |
| H04 | Do backups/snapshots define clear cycles and restore guards? | Backup/restore policies, restriction mechanisms. |
| H05 | How are outputs, embeddings, vectors, and inferences kept? | Derived data inventories, deletion/restriction rules. |
| H06 | Can data be queried per subject for rights fulfillment? | DSAR APIs/processes and verification capability. |
| H07 | Do source edits/deletions propagate to the vendor? | Contracts, jobs, events, scoped confirmations. |
| H08 | On contract end, how must the vendor return/delete/restrict? | Termination clauses, runbooks. |
| H09 | How is post-offboarding verified? | Token tests, detailed confirmations, evidence. |
| H10 | Must any subsets remain under separate restriction rules? | Legal-hold/retention exception analyses. |

### 13.1. Separate Source Deletion from Downstream Deletion

Deleting a record in the platform database **does not remove** vendor prompts, files, logs, or outputs. Define **each copy layer and verification responsibility**.

### 13.2. Never Promise “Instant Absolute Deletion”

Backups and statutory retention rules impose distinct constraints. Checklists should record **technical capabilities, storage criteria, exceptions, and post-restore rules** rather than unprovable absolute promises.

## 14. Group I — Incidents, Investigation Support, and Response

| ID | Question | Evidence |
| --- | --- | --- |
| I01 | How does the vendor detect unauthorized access or misuse? | Incident workflows, alerts, tests where appropriate. |
| I02 | Are contacts, channels, and incident roles clear? | Contact matrices, escalations. |
| I03 | Are breach reporting and coordination terms set per law/contract? | Clauses, procedures, accountability. |
| I04 | Can affected data, timeframes, counts, and subprocessors be traced? | Audits/inventories and event query capabilities. |
| I05 | Can new data transmissions stop immediately when needed? | Kill switches, egress rules, token revocations. |
| I06 | Can the vendor block onward sharing, isolate copies, or cut permissions? | Containment runbooks. |
| I07 | Is investigation evidence obtainable without copying excess data? | Metadata, controlled evidence preservation. |
| I08 | Are root-cause fixes, retests, and follow-ups defined? | CAPAs, post-incident reviews, retests. |

### 14.1. Concrete “Prompt Notification” Terms

Never force one hour count across all laws and roles. Specify **timelines, contents, contacts, and real duties** per applicable scope.

### 14.2. Vendors Unable to Explain Data Lineage Pose High Risk

If a vendor cannot trace which logs, sub-vendors, or copies hold data, scoping incidents and fulfilling rights becomes nearly impossible. **Evaluate traceability upfront**, not mid-incident.

## 15. Group J — AI-Specific and Inferred-Data Risks

These items **supplement** Groups A–I rather than replacing them.

| ID | Question | Evidence |
| --- | --- | --- |
| J01 | Exactly which fields, documents, and context reach the AI? | Prompt builders, retrieval traces, schemas. |
| J02 | Can free-form inputs send third-party or sensitive info? | Input risk reviews, synthetic testing. |
| J03 | May the vendor use inputs/outputs for training or proprietary improvement? | Contracts, terms, tier-specific configs. |
| J04 | Are prompts, files, responses, or embeddings logged? | Retention/usage docs and verification. |
| J05 | Is retrieval filtered by tenant, role, and purpose? | Cross-tenant and unauthorized retrieval tests. |
| J06 | Are new foundation model providers or subprocessors involved? | Vendor chains and onward-use terms. |
| J07 | Do outputs attach labels or assessments to individuals? | Model/data inventories, impact analyses. |
| J08 | Risks of inaccuracy, bias, leakage, or adverse decisions? | Evaluation plans, contextual impact reviews. |
| J09 | Can derived data be rectified, adjusted, or deleted where applicable? | DSR/retention workflows. |
| J10 | Do model, prompt policy, or region shifts trigger reviews? | Change controls, versioning, kill switches. |
| J11 | Can goals work without full learner histories? | Testing lower-data designs. |
| J12 | Are human oversight/review mechanisms set for high-impact outputs? | Decision descriptions, authority, applicable rights. |

### 15.1. Asking “Used for Training?” Is Insufficient

A vendor may skip training while keeping **diagnostic logs, anti-abuse reviews, or derived artifacts**. Separate each storage activity and condition.

### 15.2. Never Treat AI Outputs as Non-Personal by Default

Labels like “slow learner,” “dropout risk,” or `engagement_score` linked to learner IDs can constitute personal data impacting rights and opportunities. Checklists must govern **generated outputs**, not only inputs.

## 16. Group K — SDKs, Analytics, Advertising, and Tracking

| ID | Question | Evidence |
| --- | --- | --- |
| K01 | Does the SDK run at app launch or only when features enable? | Startup runtime/network traces. |
| K02 | Does it auto-collect IPs, device IDs, cookies, URLs, form events? | Payload captures with test data. |
| K03 | Does it track across screens, devices, or products? | SDK feature configs, terms. |
| K04 | Is there ad attribution/marketing beyond operational needs? | Feature toggles and purpose analyses. |
| K05 | Can individual events and fields be restricted? | Event allowlists/denylists, tests. |
| K06 | Are choice/rights conditions enforced before SDK collection? | Timing tests per law/flow. |
| K07 | Does disabling the feature halt network requests and downstream jobs? | Negative tests, vendor state reconciliation. |
| K08 | Do SDK updates add endpoints or metadata? | Dependency/egress version diffs. |
| K09 | Are session replays or sensitive screen captures active? | Masking configs, synthetic replay tests. |
| K10 | Can vendor-stored data be deleted/rectified in scope? | DSR and retention processes. |

### 16.1. An “Analytics Off” Toggle Is Not Enough

A UI toggle showing OFF fails if SDK caches, early initialization, or missing gates keep firing events. Run **network tests before and after state shifts**.

### 16.2. Never Dismiss All Telemetry as Non-Personal

IPs, device IDs, or event sequences can identify individuals depending on context. Assess against real facts and applicable law.

## 17. Group L — Infrastructure and Technical Support Vendors

| ID | Question | Evidence |
| --- | --- | --- |
| L01 | Can the vendor read contents or solely operate infrastructure? | IAM/access maps, contracts, tests. |
| L02 | Does remote support reach production? | JIT/PAM procedures and session scopes. |
| L03 | Do real customer data sit in staging or support environments? | Environment inventories and tests. |
| L04 | Do logs/APM capture request bodies, tokens, emails, files? | Redaction/config/trace tests. |
| L05 | Where do CDNs/caches/proxies hold copies? | Dataflows/TTLs and permissions. |
| L06 | Are bulk exports or snapshot permissions controlled? | API roles, special conditions, audits. |
| L07 | Can backup restores resurrect deleted/revoked data or access? | Restore runbooks, state reconciliation tests. |
| L08 | Are tenants and resource accesses isolated? | Negative tests, config scopes. |
| L09 | On termination, do tokens/sessions expire properly? | Offboarding checklists and revocation tests. |
| L10 | Can operations recover without granting blanket profile-read access? | Runbooks separating infra rights from data reads. |

## 18. Evidence: How Strong and How Fresh?

Not all evidence holds equal weight.

| Evidence Level | Example | Meaning / Limits |
| --- | --- | --- |
| **Unverified assertion** | “We take privacy very seriously.” | Insufficient to verify concrete controls. |
| **Descriptive documentation** | Retention policy or architecture docs. | Shows claimed design; check scope/effective date. |
| **Effective contracts/terms** | Purpose, subprocessor, return/delete clauses. | Defines obligations; does not prove system behavior. |
| **Configuration evidence** | Setting disabling prompt training. | Helpful if tied to exact account/tier/product/version. |
| **Integration testing** | Trace proving payloads hold only allowed fields. | Proves one branch and point in time; test multiple states. |
| **Independent evidence** | Scoped audit report for a defined period. | Strengthens assurance; never covers all laws/purposes. |
| **Continuous operational evidence** | Drift alerts, offboarding outcomes, IR drills. | Shows ongoing effectiveness; still re-verify on changes. |

### 18.1. Attributes to Store per Evidence Item

- `evidence_id`: identifier.
- `artifact_type`: contract, policy, test, config screenshot, report.
- `scope`: vendor, product, tenant, environment, purpose.
- `effective_at` and verification date.
- `owner` and reviewer.
- `result`, limits, and open exceptions.
- `restricted_location_ref`: permissioned storage link.
- `revalidation_trigger`: events invalidating the evidence.

### 18.2. Example of Divergence Between Promises and Reality

Vendor states “we do not collect emails.” Multi-branch API testing reveals a proxy injected a header carrying emails. **The checklist row must reflect the test outcome**, open a remediation item, and block out-of-scope flows—never mark passed on vendor promises.

### 18.3. New Evidence Does Not Erase History

When a vendor fixes an issue, log a new test run and finding closure. Never rewrite past records from “excess field observed” to “no issue ever existed”; preserve history for audits.

## 19. Blocking Gates and Remediation Priority

### 19.1. Two Distinct Decision Layers

**Layer 1 — Requirements non-negotiable by scoring:** mandatory legal bases/conditions, data scope, party roles/recipients, required contracts, statutory rights/transfer obligations, and unapproved risks exceeding authority.

**Layer 2 — Mitigable operational risks:** verbose logs, token TTLs, masking tweaks, export controls, unclear docs, or monitoring gaps. These may require pre-launch fixes or conditional approval under **proper authority and risk appetite**, though not every flaw may be deferred.

### 19.2. Illustrative Finding Levels

| Level | Description | Example | Reference Handling |
| --- | --- | --- | --- |
| **Blocking / unresolved requirement** | Essential condition unproven or scope unpermitted. | Unknown if vendor reuses data privately; sensitive flow missing mandatory review. | **Keep real data disabled** until resolved or decided by authority. |
| **High** | Major impact or broken key control. | SDK logs learner submissions out of scope. | Block affected scope; fix and test pre-deploy. |
| **Medium** | Manageable risk with clear owner and deadline. | Monitoring report lacks detail while minimal data and core controls pass. | Remediate per risk; conditional approval where fit. |
| **Low** | Minor defect, limited impact in reviewed context. | Inventory metadata wording inconsistent despite verified flow. | Track and clean up. |
| **Not applicable with justification** | Substantively unrelated. | Zero AI models used, so training questions do not apply. | Record rationale; revisit if features change. |

**This tiering is a governance example, not a substitute for legal standards, duties, or thresholds.**

### 19.3. Never “Offset” Legal Duties

If a mandatory legal condition fails, **10 bonus points** from TLS, MFA, and uptime cannot compensate. Strong security is a safeguard, not permission to process arbitrary data.

### 19.4. Make Decision Outcomes Explicit

- `rejected`: unsuitable or ineligible.
- `redesign_required`: must reduce data or change architecture.
- `pilot_synthetic_only`: test strictly with synthetic data or verified non-personal scope.
- `conditional_hold`: no real data until conditions pass verification.
- `approved_limited_scope`: live **strictly within scope and version**, with conditions.
- `suspended`: halted due to changes or incidents.
- `renewal_review`: requires re-assessment prior to continuing.

Avoid generic “approved” statuses lacking explicit data, purposes, timeframes, and recipients.

## 20. Scoring Risk to Prioritize, Not to Legitimize

Some organizations apply **likelihood × impact** matrices, noting:

- Scores vary by **subject group, data, purpose, and recipient**.
- Missing evidence never equals low risk.
- Rare yet high-impact harms must not be diluted by averages.
- Legal sensitivity and mandatory conditions cannot reduce purely to numbers.
- Residual risk matters only once **real controls are deployed and tested**.

### 20.1. Illustrative Matrix (Optional)

| Likelihood / Impact | Low | Medium | High |
| --- | --- | --- | --- |
| Low | Routine workflow review | Proportionate controls | Deep impact review needed |
| Medium | Proportionate controls | Prioritize remediation | Enhanced controls needed |
| High | Prioritize remediation | Enhanced controls needed | Typically halt/redesign until authorized decision |

Note: this table **is not an approval calculator**. Resolve mandatory conditions **first**, then use matrices to prioritize residual operational risks.

### 20.2. Unclear Status Never Counts as “Pass”

If subprocessors handling prompts are unknown, never pick `N/A` or “low” to boost scores. Mark `needs_clarification`, assign an owner, and decide whether to **block real data or disable that feature**.

## 21. Sample YAML Managing Checklists and Conclusions

The sample below is for **training**, intentionally lacking production approval.

~~~yaml
vendor_review_id: VENDOR-CHECK-DEMO-010
vendor_ref: proposed-learning-ai-vendor
service_ref: course-recommendation-api
review_version: draft-1
review_status: open
business_owner: learning-product
technical_owner: learning-engineering
privacy_owner: privacy-review
service_scope:
  purposes:
    - optional-course-recommendation
  environments:
    - sandbox
  recipient_scope: proposed-service-endpoint
  data_categories:
    - selected_learning_topics
  excluded_categories:
    - email
    - phone
    - full_learning_history
    - raw_assessment_answers
    - unrelated_third_party_content
risk:
  tier: needs_assessment
  impact_assessment_ref: pending_if_required
  blocking_requirements:
    - lawful_basis_and_conditions
    - recipient_and_role_confirmed
    - field_allowlist_verified
    - relevant_contract_reviewed
items:
  - item_id: A03
    question: Is each data field linked to an approved purpose?
    applicability: applicable
    status: pending_evidence
    owner: privacy-review
    evidence_refs: []
    remediation: complete_field_to_purpose_mapping
    gate: no_personal_data
  - item_id: B10
    question: Does serialization reject fields outside allowlist?
    applicability: applicable
    status: pending_evidence
    owner: learning-engineering
    evidence_refs: []
    remediation: run_negative_payload_tests
    gate: no_personal_data
  - item_id: E01
    question: Are subprocessors identified for this service?
    applicability: applicable
    status: needs_clarification
    owner: vendor-management
    evidence_refs: []
    remediation: request_current_service_specific_list
    gate: no_personal_data
  - item_id: H06
    question: Can relevant rights requests be handled?
    applicability: applicable
    status: pending_evidence
    owner: privacy-review
    evidence_refs: []
    remediation: verify_dsar_and_deletion_workflow
    gate: no_personal_data
approval:
  decision: conditional_hold
  authorized_approver_ref: null
  decision_scope_ref: null
  effective_until: null
  conditions_verified: false
change_triggers:
  - purpose_changed
  - new_data_category
  - service_or_sdk_version_changed
  - new_subprocessor_or_location
  - new_ai_training_or_logging_use
  - rights_or_retention_handling_changed
example_only: true
~~~

### 21.1. Never Treat `pending` as Default Production Permission

Every `pending` or `needs_clarification` item marks **unfinished work**, never spots to auto-fill “yes.” Only accountable roles backed by valid evidence may conclude them.

### 21.2. Separate Vendor Decisions from Use-Case Decisions

A vendor may be **approved for auth emails** yet unapproved for **behavioral analytics or AI**. Lock records by **vendor + service + purpose + data scope + environment + version**, not vendor name alone.

## 22. Sample JSON for a Finding and Remediation

~~~json
{
  "finding_id": "FINDING-DEMO-010",
  "vendor_review_ref": "VENDOR-CHECK-DEMO-010",
  "item_id": "B10",
  "finding_type": "unexpected_field_in_egress",
  "observed_scope": "synthetic-test-only",
  "severity": "high_for_proposed_scope",
  "expected_fields": ["selected_learning_topics"],
  "observed_unexpected_fields": ["demo_email_field"],
  "example_data_only": true,
  "blocking_effect": "no_production_personal_data",
  "owner": "learning-engineering",
  "remediation": "Use strict field allowlist and retest all request branches",
  "evidence_ref": "TEST-TRACE-DEMO-010",
  "status": "open",
  "closure_verified_at": null
}
~~~

**Never place real emails or files in findings** when field names, synthetic data, and protected traces suffice. Severity reflects the **proposed scope's risk**, not a universal rule for all contexts.

## 23. Pseudocode for a Checklist-Driven Release Gate

“100% boxes passed” alone is not enough to launch. Systems can verify that required steps **were checked in proper scope**, yet cannot replace legal adjudication.

~~~typescript
type ChecklistStatus =
  | "not_started"
  | "pending_evidence"
  | "needs_clarification"
  | "met_verified"
  | "partially_met"
  | "not_met"
  | "not_applicable_documented"
  | "retest_required";

type ReviewItem = {
  id: string;
  status: ChecklistStatus;
  mustPassBeforePersonalData: boolean;
  evidenceVerified: boolean;
  applicable: boolean;
  nonApplicabilityJustified: boolean;
};

type ReleaseDecision =
  | { effect: "block"; reasons: string[] }
  | { effect: "review"; reasons: string[] }
  | { effect: "eligible_for_authorized_decision" };

function evaluateVendorGate(input: {
  items: ReviewItem[];
  approvedScopeMatchesRuntime: boolean;
  legalAndPrivacyConditionsConfirmed: boolean;
  currentVendorAndContractValidated: boolean;
  dataFlowTestsPass: boolean;
  remediationHasOpenBlockingFindings: boolean;
  responsibleApproverAvailable: boolean;
}): ReleaseDecision {
  // Checks only record completeness and technical states.
  // Never infer statutory compliance from checkboxes or average scores.
  const blockers: string[] = [];
  if (!input.approvedScopeMatchesRuntime) blockers.push("scope_mismatch");
  if (!input.legalAndPrivacyConditionsConfirmed) blockers.push("conditions_missing");
  if (!input.currentVendorAndContractValidated) blockers.push("vendor_not_validated");
  if (!input.dataFlowTestsPass) blockers.push("data_flow_test_failed");
  if (input.remediationHasOpenBlockingFindings) blockers.push("open_blocking_findings");

  for (const item of input.items) {
    if (!item.mustPassBeforePersonalData) continue;
    if (!item.applicable) {
      if (!item.nonApplicabilityJustified) blockers.push(item.id + "_na_unjustified");
      continue;
    }
    if (item.status !== "met_verified" || !item.evidenceVerified) {
      blockers.push(item.id + "_not_verified");
    }
  }

  if (blockers.length > 0) return { effect: "block", reasons: blockers };
  if (!input.responsibleApproverAvailable) {
    return { effect: "review", reasons: ["authorized_decision_pending"] };
  }
  return { effect: "eligible_for_authorized_decision" };
}
~~~

### 23.1. Meaning of the Final Output

`eligible_for_authorized_decision` **is not** an automatic command opening egress. An authorized decision-maker must still sign off on **exact scope, purpose, environment, timing, and conditions**. Backends must still enforce trusted access/egress policies at send time.

### 23.2. Never Trust Client-Supplied States

Frontends must never pass `legalApproved=true` or `vendorCleared=true` to bypass checks. Pull those flags from **authorized, versioned, authenticated governance stores**.

### 23.3. Blocking Need Not Halt the Whole Product

If only **AI essay grading** fails checks, block that flow while **login and normal learning** continue if independent and compliant. Avoid fixing one privacy gap by wiping unrelated data or shutting down eligible services.

## 24. Cross-Team Screening and Approval Workflow

~~~mermaid
flowchart TD
    A["Product proposes vendor and use case"] --> B["Define purpose, roles, and lower-data options"]
    B --> C["Data map and select applicable checklist"]
    C --> D["Privacy/Legal review bases, rights, notices"]
    D --> E["Vendor/Contract review: roles, subprocessors, transfers"]
    E --> F["Security/Engineering review: IAM, logs, egress, retention"]
    F --> G{"Unresolved blocking conditions?"}
    G -- "Yes" --> H["Redesign, request evidence, or reject"]
    H --> B
    G -- "No" --> I["Controlled pilot; prefer synthetic data"]
    I --> J["Runtime tests: payloads, SDK, tenants, rights, errors"]
    J --> K{"Evidence and flows match scope?"}
    K -- "No" --> L["Open finding, remediate, and retest"]
    L --> J
    K -- "Yes" --> M["Authorized approver decision"]
    M --> N{"Scope and conditions approved?"}
    N -- "No" --> O["Keep real data disabled"]
    N -- "Yes" --> P["Enable bounded scope, monitor, and re-review on triggers"]
    P --> Q["Renew / modify / terminate with evidence"]
~~~

### 24.1. Who Holds Responsibility?

SDK writers do not self-approve legal bases. Legal teams do not personally verify live network payloads. Procurement does not independently audit embedding deletion. Maintain **clear role allocation and combined evidence** rather than dumping everything on one team.

## 25. RACI for Vendor Assessments

RACI is a governance model: **R** executes, **A** holds accountability within scope, **C** consulted, **I** informed. Actual legal roles still follow applicable law and org structure.

| Activity | Product | Data/Engineering | Privacy/Legal | Security/Vendor | QA/Compliance |
| --- | --- | --- | --- | --- | --- |
| Describe need, purpose, alternatives | **A/R** | C | C | I | I |
| Inventory fields/dataflows and minimize | C | **A/R** | C | C | C |
| Analyze bases, roles, notices, rights | C | C | **A/R** specialist | C | I |
| Vet vendor, subprocessors, contracts | C | C | C | **A/R** within scope | C |
| Screen PIA/DPIA when needed | R states purpose | R states flows | **A** specialist coordination per model | C | C |
| Build adapter/SDK/tenant/purpose gates | C | **A/R** | C | C | C |
| Test payloads, SDKs, logs, rights, exports | I | **R** | C | R controls | **A** test coordination |
| Assess findings and remediation | **A** business impact | R technical fixes | C conditions | C | R tracking |
| Release decision | **A** or delegated owner | C | C | C | R recording |
| Monitor changes/periodic reviews | C | R technical | C | **A/R** vendor changes | R verification |
| Vendor-related incidents | A or incident owner | R fixes | R duties | R coordination | R evidence |
| Offboarding | **A** program owner | R halt flows | C | R recipient checks | R verification |

**Never turn a DPO's signature into “the DPO bears all accountability.”** Roles, authority, independence, and responsibilities must match applicable law and models.

## 26. Querying Vendors Without Sending Excess Data

### 26.1. Ask Questions by Use Case

Instead of generic “Are you GDPR compliant?” sheets, describe the **service and intended data**, then ask explicitly about:

- Exact data categories received in requests and telemetry.
- Purposes the vendor actually processes for.
- Logs, copies, storage locations, and subprocessors.
- Rights to use data for proprietary purposes.
- Capabilities to stop, delete, rectify, and support rights.
- Contracts, processing regions, and changes.
- Verifiable technical evidence.

### 26.2. Claims Needing Substantiation

Statements like “no payload storage” prompt follow-ups: **on which endpoints, for how long, are anti-abuse logs kept, backups present, deletable, and what test or evidence confirms it?**

### 26.3. Never Send Real User Files So Vendors Can “Self-Check”

Questionnaires and tickets must use **schemas, synthetic samples, or appropriately minimized files**. If real personal data are ever needed to debug, treat that as a **separate sharing activity** requiring assessment and controls.

### 26.4. When a Vendor Cannot Answer

“We do not disclose subprocessors or storage locations” creates an **unassessable risk** for the proposed scope. Outcomes include narrowing data, switching services, demanding extra safeguards, or declining deployment—never marking passed.

## 27. Linking Technical Tests to Checklist Rows

A checklist is credible only when operational claims are **verified against live system scenarios** (preferring synthetic data).

| Criterion | Test | Expected Result |
| --- | --- | --- |
| B02: no silent out-of-scope capture | Open web/mobile prior to enabling feature. | Zero data requests outside assessed conditions. |
| B10: field allowlist | Add `demo_email` to source object. | Serializer omits out-of-allowlist field. |
| B08: tenant scope | Pass ID from another tenant. | Backend blocks prior to vendor call. |
| D04: purpose-scoped choice | Disable feature, replay request, run stale job. | Affected flow stops per conditions. |
| D05/H06: rights/deletion | Submit data request with test account. | Traces across source, vendor, outputs, and scoped outcomes. |
| E05/E06: processing locations | Check configs, egress, support/log/backup docs. | Zero unassessed out-of-scope routes. |
| G03: tenant isolation | Cross-tenant retrieval/API tests. | Zero cross-tenant content leaks. |
| G04: support permissions | Unauthorized account attempts access. | Denied with proper audit log. |
| H02: log minimization | Trigger error with test email in synthetic payload. | Logs omit unnecessary content. |
| H09: offboarding | Revoke token and call old endpoint. | Zero out-of-scope access remains. |
| J03/J04: prompts & training | Inspect env-exact terms/configs and vendor replies. | Condition-aligned state recorded. |
| J05: retrieval | Synthetic vector data from two tenants. | Only authorized tenant context enters model. |
| K07: SDK disabled | Toggle state and monitor network. | Choice-dependent flows stop when conditions end. |
| I05: kill switch | Disable egress and test queues/retries. | Zero further sends past stop point. |

### 27.1. Never Rely on UI Tests Alone

An “OFF” UI button does not prove network requests stopped. HTTP 403 does not prove data **weren't logged or enqueued pre-check**. Inspect **the full pipeline**.

### 27.2. Never Test “Whether It Leaks” Using Real Data

Synthetic data replicate risky structures and fields without exposing real profiles. If a special test requires real personal data, establish **purpose, basis, scope, environment, and safeguards** upfront.

## 28. Production Release Checklist

This section serves as a **release gate** after specialist checklists and tests finish.

### 28.1. Gating Checklist

- [ ] Purpose and necessary data defined with accountable owner.
- [ ] Mandatory legal and privacy conditions verified in scope.
- [ ] Actual roles of sender, vendor, and sub-recipients assessed.
- [ ] Contracts/DPAs/data-transfer terms reviewed and active where needed.
- [ ] Zero unresolved vendor proprietary data uses in deployment scope.
- [ ] Key fields, files, metadata, logs, outputs, and retention identified.
- [ ] Recipients, environments, and purposes match live requests.
- [ ] Tenant, resource, purpose, and action authorization tested.
- [ ] Notices/choices/subject rights enforceable under applicable law.
- [ ] Capability to halt, revoke, handle temp data, and coordinate vendor.
- [ ] Scope-blocking findings fixed and verified, or excluded from scope.
- [ ] Authorized owner issued **explicit scope- and version-bound decision**.
- [ ] Decision explicitly inapplicable to new data/purposes outside scope.

### 28.2. Post-Release Accountability

A release gate cannot maintain itself forever. Assign an **integration owner, review cadence, change alerts, incident workflows, and offboarding plans**.

## 29. When Must Vendors Be Re-Assessed?

### 29.1. Data and Feature Triggers

- Adding data categories, especially free text, children's data, or high-sensitivity categories.
- Expanding user counts, tenants, markets, or environments.
- Shifting purpose from service delivery to marketing, profiling, or impactful decisions.
- Shifting from aggregates to granular individual records.
- Generating individual-linked embeddings or inferred labels.
- Expanding admin, export, permanent access, or remote support permissions.

### 29.2. Vendor Triggers

- Changing terms, roles, receiving legal entities, or proprietary reuse rights.
- Adding subprocessors or storage/backup/support regions.
- Changing models, APIs, SDKs, tracking libraries, or default configs.
- Incidents or unresolved findings.
- Contract expiry, renewal, or vendor replacement.
- Changing deletion, access, or monitoring capabilities.

### 29.3. Subject and Legal Triggers

- Subject population shifts to employees, children, or new groups.
- Redesigning rights/choices or needing to stop a flow.
- Relevant statutory or contractual changes.
- Impact assessments surfacing new risks.

**Periodic review frequency** should reflect risk and obligations rather than imposing one fixed month count on every vendor.

## 30. Change Monitoring and Response Workflow

### 30.1. From Vendor Notice to Technical Decision

~~~mermaid
flowchart TD
    A["Vendor notifies change or system detects drift"] --> B["Identify affected use cases, data scope, and versions"]
    B --> C{"Changes purpose, data, recipients, locations, or rights?"}
    C -- "Unclear" --> D["Request evidence; bound risky activity"]
    D --> B
    C -- "Yes" --> E["Assess privacy/legal, contracts, and impact if needed"]
    C -- "No" --> F["Compatibility tests and scope check"]
    E --> G{"Eligible to continue under current conditions?"}
    G -- "No" --> H["Halt/narrow/switch vendor and handle data"]
    G -- "Yes" --> F
    F --> I{"Tests and findings passed?"}
    I -- "No" --> J["Remediation, retest, stop decision"]
    J --> F
    I -- "Yes" --> K["Update records; authorized approval"]
    K --> L["Monitor operations and review cadence"]
~~~

### 30.2. Egress Drift

If new code calls an unapproved endpoint or emits a new field, raise a **finding and block transmission** as warranted by impact—never merely backfill the data inventory after months in production.

### 30.3. Silent Configuration Changes

Vendors may turn on new telemetry defaults remotely. Monitor **version bumps and config drift**; “we didn't edit code” does not mean dataflows stayed static.

## 31. Vendor Offboarding Needs Its Own Checklist

A “disabled” integration often leaves API keys, CI tokens, job queues, exports, webhooks, and vendor-side copies behind.

### 31.1. Termination Steps

1. Confirm termination decision and service scope.
2. Halt events, new requests, schedulers, syncs, and retries.
3. Revoke credentials, support access, IAM, webhooks, dashboard logins.
4. Check for requests still escaping via alternate paths.
5. Inventory transferred data, copies, logs, backups, outputs, and subprocessors.
6. Execute return/deletion/restriction per applicable law and contract.
7. Obtain scoped confirmations; handle valid retention exceptions properly.
8. Retest access and check residual jobs.
9. Retain minimal evidence under TTL; close records reflecting true outcomes.
10. Feed lessons learned back into checklists.

### 31.2. Verification Questions

- [ ] Old keys/tokens fail out of scope.
- [ ] Confirmed vendor handled primary copies per terms.
- [ ] Logs/backups/subprocessors/embeddings reviewed against reality.
- [ ] Internal copies, CSV exports, and tickets handled.
- [ ] Zero queued jobs or pending webhooks remain.
- [ ] Valid retention exceptions carry bases, owners, and review dates.
- [ ] Closure verified; unaddressed gaps never marked finished.

**Never promise “deleted everywhere” after clearing only local caches or receiving a vague, unscoped email.**

## 32. End-to-End Scenario: Selecting Vendors for a Learning Platform

### 32.1. Context

A training product serves enterprise learners alongside programs for younger learners. The team wants three services:

- **Vendor E:** verification and schedule-reminder emails.
- **Vendor A:** analytics measuring lesson opens and video watch time.
- **Vendor G:** AI recommending courses and generating essay feedback.

All three offer polished API docs. Crucially, **each service carries distinct data, purposes, and risks**—never sign one “general cloud vendor checklist” and treat all three as approved.

### 32.2. Step 1 — Screening Questions

| Question | Vendor E | Vendor A | Vendor G |
| --- | --- | --- | --- |
| Proposed data | Email and notice type; minimal content. | Event IDs, behavior, device/URLs per config. | Study topics, with proposal to send history and submissions. |
| Purpose | Account/schedule notices under conditions. | Measure feature effectiveness; isolate ads if present. | Recommendations and grading; split into two use cases. |
| Collects without user action? | Usually job-driven; inspect flow. | Can fire on app launch. | On call or async by design. |
| Sensitive/third-party data? | Email text may expose info. | Events may carry IDs or sensitive URLs. | Free-form work may hold others/sensitive info. |
| Reuse risks | Marketing/suppression/lists. | Attribution, profiling, linkable data. | Prompt retention, training, embeddings, inferences. |
| Key change vectors | Templates, sending providers, notice purposes. | SDK events and ad features. | Models, subprocessors, outputs, AI purposes. |

### 32.3. Step 2 — Minimize Before Asking Vendors

For **E**, limit payloads to delivery essentials and templates, keeping quiz contents out of subjects.

For **A**, test whether backend aggregate metrics suffice instead of per-screen tracking SDKs; if using an SDK, bound capture timing, purposes, and event allowlists.

For **G**, start strictly with learner-selected topics; **never send full history, submissions, emails, and HR fields by default**. Grading is a separate activity needing review of free-form text, harm, rights, and accuracy.

### 32.4. Step 3 — Vendor E: Use-Case Vetting

Core questions:

- Can service notifications stay isolated from marketing newsletters per conditions?
- Are email bodies logged or only delivery metadata?
- Which sub-vendors handle dispatch, and where?
- How do channel halts, email updates, bounces, and purpose-scoped suppression work?
- How are templates/API keys isolated across tenants?
- How are contact deletions/edits handled per conditions?

**Learning outcome:** a minimal-payload notification scope may be evaluated once verified—**never auto-approve marketing from email-sending authority**.

### 32.5. Step 4 — Vendor A: Discovering Out-of-Scope Tracking

Testing with synthetic accounts shows the SDK fires `device_id` and full URLs on screen load—earlier than Product believed collection began. URLs also contain course IDs linkable to profiles.

**Finding:** dataflow and capture timing conflict with descriptions; review necessity, legal basis/conditions, notices, SDK configs, minimization, and redesign options. Never patch this merely by adding a generic line in the footer.

### 32.6. Step 5 — Vendor G: Checklist Spots Distinct Purposes

The AI team wants to feed the same inputs for:

1. Topic-based course recommendations.
2. Free-form essay grading.
3. Predicting learner dropout risk.
4. Reporting engagement scores to enterprise managers.

**One technical integration carries four processing activities.** Split scope, legal bases/conditions, rights, recipients, and impact assessments. Having evidence for Purpose 1 **never implies Purposes 2–4 are approved**.

### 32.7. Step 6 — Checking Vendor G's Role

Vendor markets “never trains on customer data,” yet documentation notes prompt logs may be retained for monitoring and routed via sub-infrastructure providers.

Clarify **data types, logging purposes, viewers, TTLs, locations, contracts, and deletion rights**. “No training” does not equal “no storage or zero onward recipients.”

### 32.8. Step 7 — Setting Pilot Conditions

A pilot design might enforce:

- Synthetic data and sample topics only.
- Test recommendation quality and unneeded-data blocks.
- Block names, emails, submissions, and full learning history.
- Inspect all requests, responses, telemetry, and error paths.
- Keep inference/ranking and HR reports disabled.
- Gather vendor evidence and resolve open items.

Only once real conditions pass should **personal data processing be considered**, strictly within approved scope.

### 32.9. Step 8 — Sample Decision Matrix

| Integration | Hypothetical Outcome | Conditions |
| --- | --- | --- |
| Vendor E | `approved_limited_scope` for assessed notifications. | Minimal fields, purpose-bound templates, clear rights and retention. |
| Vendor A | `conditional_hold`. | Fix silent capture/URLs/IDs, retest, and vet conditions. |
| Vendor G – synthetic topic recs | `pilot_synthetic_only`. | Zero real profiles; clarify contracts/subprocessors/logs. |
| Vendor G – grading/inferred scores/HR | `redesign_required` or separate review. | Different purposes, data, rights, impacts—insufficient basis. |

This is an **illustrative scenario**, not describing real-world vendors or states.

### 32.10. Step 9 — Three Months Later

Vendor G releases a new model, changes default logging, and adds a subprocessor. Checklists must automatically/procedurally **re-trigger affected items**: J03–J04, E01–E10, H01–H10, contracts, and network tests.

Prior vendor approval **never authorizes scope expansion**.

### 32.11. Step 10 — Termination

When retiring Vendor A:

- Disable SDK/egress, tokens, and pending requests.
- Inspect data warehouse, SDK logs, and vendor copies.
- Handle data and rights per contract/law.
- Ensure legacy mobile versions do not keep initializing the SDK.
- Record evidence and open items.

Offboarding is a **checklist stage**, not merely deleting a code dependency.

## 33. Scenario Test Suite and Expected Outcomes

| Scenario | Correct Outcome to Verify |
| --- | --- |
| Vendor has not clarified onward-use purposes. | Mark unclear; block real data flows. |
| Contract looks complete yet network sends emails. | Log finding, fix data contract, retest. |
| Vendor has many subprocessors yet gave only parent name. | Require service-level list and actual data received. |
| PoC wants to test with real learner assignment files. | Evaluate synthetic option; real data need pre-conditions. |
| SDK initializes prior to relevant notice/choice. | Assess capture timing and reconfigure as needed. |
| Developer adds new AI endpoint independently. | Block sending to unvetted endpoints. |
| User skips optional recommendations yet job still runs. | Fix policy/runtime gate; clean up queued jobs. |
| Vendor attaches new personal analytics labels. | Assess outputs, purposes, rights, and impacts. |
| Vendor adds processing location/subprocessor. | Proportionate re-review before new flow runs. |
| Vendor support role can export whole tenant. | Narrow permissions; check access, logs, export approvals. |
| Vendor cannot delete subject-level outputs where rights apply. | Evaluate statutory duties/feasibility; redesign or decline. |
| Docs say no logs while traces carry personal data. | Flag contradiction, clarify, remediate. |
| API rejects call yet already enqueued payload. | Enforce controls prior to data leaving source. |
| Contract ended while token still valid. | Offboarding incomplete; revoke and test. |
| Backup restore revives old SDK sending events. | Re-apply current configs and conditions. |
| Small cohort aggregate makes identities guessable. | Assess re-identification prior to sharing. |
| User uploads document holding third-party data. | Minimize content; assess source conditions and recipients. |
| Vendor reports incident lacking subprocessor scope. | Open investigation, inspect contracts/lineage, handle real duties. |
| Post-review users expand from learners to employees. | Re-check subject groups and related purposes/conditions. |
| Checklist row marked `N/A` without rationale. | Rejected; require justification and proof. |
| Vendor scores very high yet misses mandatory legal condition. | Block affected scope; never offset with scores. |
| Audit tool logs full prompts as test proof. | Minimize logs/protect records; prefer synthetic data and metadata. |

## 34. Ready-to-Use Consolidated Checklists

### A. Establishing Scope

- [ ] Exact vendor **and specific service**, environment, version, and endpoints identified.
- [ ] Business, technical, privacy, security, and vendor management owners assigned.
- [ ] Purpose, benefits, and lower-data alternatives defined.
- [ ] Integration type and exact data-exit timing classified.
- [ ] Data flows and input/output data inventories documented.
- [ ] Approval scope avoids lumping all use cases/vendor products together.

### B. Legal Bases, Rights, and Transparency

- [ ] Party roles determined from actual operations under applicable law.
- [ ] Purpose-specific legal bases/conditions appropriately vetted.
- [ ] Notices reflect actual recipients, purposes, and collection points where required.
- [ ] Choice/consent (where applicable) never bundled across unrelated activities.
- [ ] Data subject rights handling and vendor coordination established.
- [ ] Children's, employee, third-party, and sensitive data assessed.
- [ ] Need for PIA/DPIA or equivalent reviewed.
- [ ] Zero unassessed proprietary/marketing/training uses.

### C. Data and Technical Flows

- [ ] Field-to-purpose allowlist enforced and excess fields stripped.
- [ ] Tenant, resource, action, volume, and frequency bounds applied.
- [ ] Never trust client-supplied `approved` or `consent` flags.
- [ ] SDK startup, headers, URLs, bodies, telemetry, and error paths tested.
- [ ] Free-form inputs checked for third-party/sensitive data.
- [ ] Real files/submissions excluded from pilots unless needed and vetted.
- [ ] API adapters/egress gates enforce halts and drift detection.
- [ ] Queues, retries, and delayed jobs respect current rights/purpose states.
- [ ] Outputs, embeddings, and inferred data governed.
- [ ] Audit records avoid logging excess sensitive payloads.

### D. Vendor, Contracts, Subprocessors

- [ ] Vendor docs match exact service, tier, and version used.
- [ ] Contracts and relevant terms reviewed within scope.
- [ ] Onward-use and resharing limits explicitly defined.
- [ ] Subprocessor list and change-notice mechanisms reviewed.
- [ ] Storage, processing, support, backup, and remote access locations mapped.
- [ ] Cross-jurisdictional data transfer duties evaluated where needed.
- [ ] Security assurances show clear scope, period, and findings.
- [ ] Incident, subject-rights, and termination duties aligned with roles.
- [ ] Certificates or DPAs never substituted for testing live flows.

### E. Lifecycle and Monitoring

- [ ] Retention set for inputs, logs, caches, backups, outputs, and subprocessors.
- [ ] Deletion/rectification/restriction workflows supported and verified.
- [ ] Support access, tokens, API keys, and service identities checked.
- [ ] Owners assigned to monitor vendor/SDK/config changes.
- [ ] Triggers set for data, purpose, model, region, and subprocessor shifts.
- [ ] Incident playbooks and kill switches established.
- [ ] Offboarding covers jobs, webhooks, accounts, data, and copies.
- [ ] Risk-based periodic reviews scheduled—never indefinite approvals.
- [ ] Unmet findings carry owners, actions, blocking tiers, and evidence.
- [ ] Release decisions state scope, duration, reviewers, versions, and conditions.

### F. Decision Quality

- [ ] Every row records status, evidence, and inspection scope.
- [ ] `N/A` items carry concrete rationale—never used to hide gaps.
- [ ] Average scores never waive mandatory conditions.
- [ ] Technical configurations never assumed to prove legal lawfulness.
- [ ] Willing to select **do not integrate, minimize, synthetic pilot, or pause**.
- [ ] Records free of unnecessary passwords, tokens, or personal profiles.
- [ ] Re-assessment triggers exist when contradictions emerge.
- [ ] Results verified on live scoped dataflows.

## 35. Common Misconceptions

| Misconception | Issue | Fix |
| --- | --- | --- |
| “Big-brand vendor means privacy safe.” | Brand does not prove this use case. | Review exact service, data, rights, recipients. |
| “One certificate passes every item.” | Certificates carry scopes, periods, and limits. | Read scope and test uncovered controls. |
| “Signed DPA lets us send all data.” | Contracts do not replace bases/minimization. | Connect DPA to purpose, data contract, live flow. |
| “Just a PoC, skip privacy.” | May already process real data. | Prefer synthetic data; review pre-send. |
| “All green checkmarks means ready to release.” | Checkmarks may lack proof or mis-align scope. | Condition gates, reviews, runtime tests. |
| “Strong encryption compensates for missing purpose.” | Security does not legalize processing. | Resolve legal/purpose conditions first. |
| “Vendor claims processor, so it must be.” | Roles rest on reality and law. | Assess each activity and proprietary uses. |
| “No AI training means no prompt retention.” | Logs/caches/backups may persist. | Ask per storage activity and recipient. |
| “Servers in one region mean zero transfers.” | Support, backups, logs, subprocessors may cross. | Map end-to-end locations and access. |
| “Names removed means non-personal data.” | IDs, timestamps, or contents re-link. | Assess real contextual identifiability. |
| “SDK turned off in UI collects nothing.” | May run in background or on launch. | Network/telemetry tests. |
| “Approving vendor covers all its products.” | Services and purposes differ. | Approve per scope/version/dataflow. |
| “Annual review replaces change review.” | SDKs/models/terms shift mid-year. | Trigger on material changes. |
| “Deleting API key finishes offboarding.” | Data, other tokens, jobs, backups stay. | Inventory, halt, revoke, verify. |
| “Adding more questions means deeper review.” | May miss substance and evidence. | Prioritize by data, harm, and risk. |
| “Recipient silent means N/A.” | Missing proof is not non-applicability. | Mark pending, bound data, demand clarity. |
| “Vendor grades work, so outputs need no control.” | Inferred data can affect individuals. | Govern outputs, rights, accuracy, retention. |
| “Post-review can validate accidental sends.” | Past actions must be logged and handled. | Incident response and honest remediation. |

## 36. Self-Check Questions

**Question 1.** Why avoid a single “vendor approved” status across all services and purposes?

**Hint:** Each integration differs in data, roles, conditions, recipients, and scope; approvals must bind scope.

**Question 2.** A vendor scores 98% on a checklist yet has not clarified whether prompts feed training. Can high scores justify approval?

**Hint:** No. Blocking/unclear conditions cannot be offset by averages.

**Question 3.** What better evidence backs a claim of “never sends emails”?

**Hint:** Data contracts and synthetic request/network/SDK/log tests across branches—not promises alone.

**Question 4.** When should `not_applicable_documented` be used?

**Hint:** Strictly when the criterion genuinely sits outside scope, with rationale—never in place of missing evidence.

**Question 5.** Why cannot a security certificate finish a privacy review?

**Hint:** Security and privacy have different scopes; certificates do not replace purpose, legal basis, or rights analysis.

**Question 6.** A vendor claims no prompt storage, yet support logs retain request bodies. What should happen?

**Hint:** Record the contradiction, clarify, fix configs/contracts/design, and retest before real data.

**Question 7.** Why can attaching a pseudonymous ID still count as personal data processing?

**Hint:** Mapping tables or auxiliary metadata still allow linking back to individuals.

**Question 8.** Can a vendor use employee data to rank performance merely because analytics was approved?

**Hint:** Never assume; that is a new purpose and impact requiring separate review.

**Question 9.** Why ask vendors about subprocessors and support regions?

**Hint:** Data may be processed or accessed by other parties outside primary storage locations.

**Question 10.** When an SDK sends device IDs on app launch, what fails with a notice at the end of a form?

**Hint:** Data already processed beforehand; inspect timing, conditions, and initialization configs.

**Question 11.** When a learner toggles off an optional feature, is flipping the UI switch sufficient?

**Hint:** Check backend, queues, jobs, vendors, and purpose-scoped states.

**Question 12.** Why must checklists examine AI outputs and embeddings?

**Hint:** Derived results can be personal data impacting decisions and rights.

**Question 13.** A vendor provides emergency support. Can a shared admin account remain permanently open?

**Hint:** Enforce scope, unique identity, expiry, PAM/JIT where appropriate, monitoring, and revocation.

**Question 14.** A deletion request succeeded in the source database. Why isn't vendor work guaranteed done?

**Hint:** Copies, logs, backups, outputs, and subprocessors may persist; duties and exceptions depend on roles/law.

**Question 15.** What distinguishes “sufficient documentation” from “verified”?

**Hint:** Documents state claims/terms; verification confirms live configs and behavior on real flows.

**Question 16.** If a vendor refuses to disclose scoped subprocessors, should you mark N/A?

**Hint:** No. Mark pending/needs clarification, then block or choose another option.

**Question 17.** A release gate passed, then the vendor updates its model and enables new logging. Re-review needed?

**Hint:** Yes, whenever dataflows, purposes, data types, recipients, retention/deletion, or risks shift.

**Question 18.** Why does offboarding span tokens, queues, and data files?

**Hint:** Disabling the main feature neither halts all ongoing sends nor purges legacy copies.

**Question 19.** Which checklist items can never be skipped via scoring?

**Hint:** Mandatory statutory/scope conditions and unresolved blocking risks.

**Question 20.** A form invites uploading photos containing others' info. What must vendor review add?

**Hint:** Indirect-source analysis, authority/rights, minimization, free-form inputs, and recipients.

**Question 21.** Does row count inside an audit report prove a vendor leaks no data?

**Hint:** No. Check scope coverage, dataflows, controls, detection, and evidence limits.

**Question 22.** If one use case fails conditions, can other features still deploy?

**Hint:** Potentially yes if scope separates cleanly and other features meet conditions; avoid extreme blanket blocks or blanket approvals.

## 37. Principles for Keeping Checklists Trustworthy

1. **Bind to services and activities**, never just vendor names.
2. **Ask vital questions first**, especially purposes, data, recipients, rights, and stop controls.
3. **Require evidence per question**, never treating marketing claims as final answers.
4. **Keep unknowns honest**, never inflating completion rates.
5. **Never let scores override mandatory requirements**.
6. **Minimize data first**, then layer transport/storage protections.
7. **Test at enforcement points**, not merely contracts and UIs.
8. **Distrust client-sent flags**; pull decisions from trusted sources.
9. **Evaluate the whole lifecycle**, from capture, send, logs, and outputs to halt/deletion.
10. **Re-assess on change**, even without major vendor announcements.
11. **Post-checks never erase past deviations**; remediate transparently.
12. **Privacy is cross-functional**: authorized roles decide scope; engineers prove execution.

## 38. Conclusion

A **vendor assessment checklist** delivers value when turning “the vendor is secure” into answerable, testable questions: **which service, what purpose, whose data, going where, reused by whom, under what basis/conditions, retained how long, and how are individual rights fulfilled?**

Within **SECURITY_DATA_PROTECTION_PRIVACY**, checklists link **Privacy by Design, purpose limitation, collection minimization, transparency, subject rights, scoped sharing, retention/deletion, and impact assessments** directly to technical decisions. Security reports and DPAs help, yet **never replace checking what APIs/SDKs actually send and how vendors actually process**.

**Before marking “vendor passed,” ask: “Which exact service and use case did we verify, what mandatory conditions stay unclear, what evidence proves real data stay within scope, and who detects, halts, remediates, or re-assesses when conditions change?”**
