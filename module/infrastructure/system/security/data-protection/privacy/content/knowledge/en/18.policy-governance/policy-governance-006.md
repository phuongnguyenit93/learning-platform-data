# Policy Version Management

## 1. Learning Objectives

After this lesson, you can:

1. Explain why **policy version management** is an essential part of privacy governance, not merely editing a text page.
2. Distinguish **internal policies, public privacy notices, consent wording, technical rules, retention schedules, vendor documents, and evidence records** so each artifact is versioned appropriately.
3. Design a lifecycle of **propose → assess → approve → publish → deploy → verify → monitor → supersede/archive** for every change.
4. Distinguish **version number, approval date, publication date, effective date, time the user saw the content, and enforced policy version**.
5. Build mechanisms to retain **non-overwritten history, notice/consent evidence where applicable, regional/language variants, and point-in-time historical lookup**.
6. Synchronize changes in **purposes, access rights, recipients, retention, deletion, processing restriction, and AI data use** across real processes and systems.
7. Test releases, emergency changes, rollbacks, backward compatibility, and detect **policy drift**: when documents say one thing while systems do another.
8. Assign responsibilities across product, privacy/legal, DPO, security, data governance, engineering, vendor management, and leadership under **Privacy by Design**.

> **Core Idea:** A privacy policy has operational value only when the organization knows **which version was approved, when it takes effect, whom and which activities it covers, how it was published, which systems enforce it, and what evidence proves it**. “Updated the policy webpage” does not mean data processing changed.

**Legal Note:** This lesson focuses on system design and governance. Rules on notice content, processing basis, consent, subject rights, deadlines, evidence retention, or change notifications **vary across legal systems and contexts**. Some examples cite GDPR to illustrate concepts; do not assume every GDPR requirement applies identically in Vietnam. Organizations must review active legislation by jurisdiction, processing role, sector, and data category before locking rules.

## 2. What Is “Policy Version Management” Really?

**Policy version management** is the process of controlling the creation, modification, approval, effective timing, applicability scope, publication, deployment, archiving, and traceability of **rules and commitments governing data processing**.

It must simultaneously answer:

- **Which policy?** Public notice, internal procedure, or technical rule?
- **What changed?** Purpose, data types, recipients, retention, rights, choices, or accountability?
- **Which version?** Clear ID and history without overwriting prior versions.
- **Effective from when and for whom?** By user type, legal region, product, channel, data type, and time.
- **Who assessed/approved it?** Traceable accountability.
- **How were affected individuals informed?** Appropriate evidence where required by law.
- **Which systems enforce which version?** SDKs, APIs, data pipelines, AI, retention, partners.
- **If errors occur, how do we respond?** Halt release, rollback, remediate, notify, and verify.

### 2.1. A Typical Example

A learning platform collects progress to show lessons to complete. The product team wants to also use progress for **AI-based dropout risk scoring**.

Merely adding “we may analyze data to improve services” to the privacy page and enabling the AI pipeline fails to prove:

1. The new purpose was assessed for necessity and legal conditions.
2. Input data, predicted outputs, retention, and recipients were defined.
3. Learners received appropriate disclosures.
4. Choice or consent, if needed, operates under applicable conditions.
5. Restriction/rectification/deletion rights reach derived data.
6. The pipeline enables only when conditions for **that exact purpose** are met.

**Good versioning** ties policy changes to product changes and evidence; it never uses fresh wording to retroactively legitimize past activities or unready purposes.

## 3. Types of “Policies” That Must Be Distinguished

The word *policy* is often overloaded for distinct artifacts. They relate, yet **must not be swapped or versioned as one monolithic file**.

| Document / Rule Type | Audience / Users | Change Example | Evidence to Link |
| --- | --- | --- | --- |
| **Privacy notice** | Data subjects | Adding info on recipient categories or purposes | Published artifact, scope, display/notification timing |
| **Internal data protection policy** | Staff/departments | Requiring assessment before sharing with vendors | Approved version, communication, training |
| **Processing purpose register** | Product, privacy, systems | Adding an assessed analytics purpose | Basis/condition review and owner |
| **Consent/choice policy** | Product, consent service | Changing per-purpose choices | Displayed wording, choice state, event evidence |
| **Purpose-scoped access policy** | IAM, API, data/ML | Instructors read only assigned class progress | Policy code, tests, deploy, audit |
| **Retention/deletion schedule** | Data governance, engineering | Shortening analytics event retention | Data inventory, jobs, purge confirmations |
| **Subject rights SOP** | Support/privacy teams | Adding processing-restriction workflow | SOP, training, tickets, downstream confirmations |
| **Incident response runbook** | Security/legal/privacy | Updating contacts and escalation criteria | Drills, runbook version |
| **Vendor terms / DPA** | Procurement, legal, partners | Adding subprocessors or purposes | Effective contract, change notices, data flow |
| **DPIA/PIA and assessment records** | Risk governance | Re-assessing after AI integration | Assessment record, risks, decisions, safeguards |
| **Record of processing activities** | Governance/compliance | Adding data source or storage location | Data map, owners, change history |

**Key point:** Changing a **privacy notice** does not automatically change **consent**, update **retention jobs**, or fix **a vendor’s permissions**. Each artifact needs links and separate accountable owners.

## 4. Internal Policies and Public Notices Are Not Identical

### 4.1. Internal Policies

Internal policies establish **organizational rules and accountability**. For example:

- Every new purpose must have an owner and processing condition assessment.
- Access to sensitive data must be restricted by task assignment.
- Never paste production data into unassessed AI tools.
- Vendors must be verified for deletion-request capability.
- Expired data must be deleted/de-identified per approved schedule.

Rolling out internal policies may require staff training or read-receipt acknowledgments per corporate rules, yet **employee sign-off does not replace system enforcement**.

### 4.2. Public Privacy Notices

Public notices describe to individuals **how their data is processed** at the detail and format required by applicable law. They must reflect reality; never use broad phrasing just to create a pretext for new processing rights.

### 4.3. Consent Wording Is a Distinct Artifact

When processing relies on consent, **the consent prompt wording**, purpose, choices, timestamp, and proof of the individual’s action form separate history requiring dedicated management.

Clicking “Agree” to version A **does not automatically imply consenting** to a new purpose appearing in version B. Conversely, **every typo fix or layout tweak** does not automatically require re-collecting consent. Evaluate substantive changes, legal conditions, and choice scope.

## 5. Why Is Version Management a Substantive Governance Requirement?

### 5.1. Reconstructing Commitments at a Point in Time

When someone asks “On the day I signed up, what did the company disclose about using learning scores?”, the organization must retrieve **the exact notice and choice text from that moment**, not merely today’s webpage.

### 5.2. Preventing Drift Between Documents and Software

If a new policy states “do not share device IDs with analytics SDKs,” yet the library still transmits them, the system suffers **policy drift**. Version control identifies shifting expectations, while live flow testing catches discrepancies.

### 5.3. Avoiding Silent Updates That Alter Individual Rights

Changing a paragraph on purposes or recipients can materially affect expectations and rights. Assess disclosures, choices, or extra procedures **before expanding processing**, within applicable legal bounds.

### 5.4. Strengthening Incident Response and Audits

During an incident, responders must know:

- Which rules were effective.
- Which version live configs ran.
- Who approved the change and when it deployed.
- Which users/data flows were affected.
- Whether features can be disabled or safe configs restored.

### 5.5. Ensuring Deletion and Retention Have History

If a retention schedule shifts from one duration to another, know **which data falls under the new rule**, how legacy data is handled, and which other obligations remain active. Editing a table cell in a document does not purge already-stored overdue records.

## 6. Core Vocabulary: More Than Just “v1” and “v2”

| Term | Meaning | Common Mistake |
| --- | --- | --- |
| **Policy ID** | Stable identifier for a policy/rule group | Using mutable filenames as unique IDs |
| **Revision** | Edits during drafting or post-release | Equating every revision with the effective version |
| **Version** | Identified snapshot with frozen content | Overwriting v1 content while keeping the v1 label |
| **Draft** | In progress, not effective | Using drafts to govern production |
| **Review / approved** | Under assessment / approved | Assuming approval means published and deployed |
| **Published** | Made public to relevant audience | Publishing before systems enforce, or vice versa |
| **Effective** | Moment rules take effect per assessment | Treating file edit date as effective date |
| **Retired / superseded** | Replaced within corresponding scope | Deleting old versions, breaking historical reconstruction |
| **Archived** | Controlled historical storage | Treating archived copies as active policy |
| **Applicable scope** | Regions, products, subjects, purposes, data covered | Assuming one global version fits everywhere |
| **Enforced version** | Version actively executed by systems | Assuming website version number equals service version |
| **Evidence / attestation** | Proof of notice, choice, approval, or verification | A “notified” checkbox lacking timestamp and wording |

### 6.1. A Policy Can Be “Approved” Yet Not “Effective”

Example:
- Dec 1: legal and privacy approve `3.0`.
- Dec 3: notice of the upcoming version is published to relevant users.
- Dec 10: qualifying changes take effect in systems per the approved effective milestone.
- Dec 3–10: systems must know **exactly which rules continue applying**, never just pick the highest number.

Never assume `latest_version` equals `effective_version` across all cases.

### 6.2. A Superseded Version Retains Historical Value

Do not delete old notices simply because they left the main page. Past versions may be needed to explain **what individuals were informed at the time an activity occurred**, within appropriate evidence purposes and retention limits.

## 7. Policy Package Model and Dependencies

Instead of managing one giant file, construct a functional **policy package**.

```mermaid
flowchart TD
    A["Policy package release"] --> B["Privacy notice"]
    A --> C["Purpose registry & processing basis"]
    A --> D["Consent / choice rules"]
    A --> E["Retention & deletion schedule"]
    A --> F["Access-control rules"]
    A --> G["Vendor / subprocessor mapping"]
    A --> H["Rights handling SOP"]
    C --> I["Pipeline / API / AI deployment"]
    D --> I
    E --> I
    F --> I
    G --> I
    B --> J["Publication / individual disclosures"]
    I --> K["Testing & execution evidence"]
    J --> K
```

A **policy package release** is a governance concept to **lock related versions together** for a change. It does not force every document to bump version numbers simultaneously.

For example, package `PRIVACY-RELEASE-2026-12-A` may reference:
- Privacy notice: `4.1`.
- Purpose registry: `8`.
- Consent copy: `2.3`.
- Retention policy: `5.0`.
- Vendor registry: `12`.
- Access policy: `7.2`.

If only a display typo in the privacy notice is fixed, technical policies need not re-release. Still, **dependencies must be evaluated and recorded**.

## 8. Version Management Lifecycle From Proposal to Archive

```mermaid
flowchart TD
    A["Trigger: law, product, data, vendor, incident"] --> B["Create proposal and draft"]
    B --> C["Classify change and map data flow"]
    C --> D["Assess rights, purpose, impact, legal conditions"]
    D --> E{"Need edits or more assessment?"}
    E -- "Yes" --> B
    E -- "No" --> F["Specialist review & authorized approval"]
    F --> G["Freeze content and version"]
    G --> H["Plan publication, effective date, and rollout"]
    H --> I["Pre-prod testing & notify where applicable"]
    I --> J["Synchronized release of text + systems"]
    J --> K["Reconcile, monitor drift, and subject rights"]
    K --> L{"Errors or material shift?"}
    L -- "Yes" --> M["Halt flow / fix or controlled rollback"]
    M --> C
    L -- "No" --> N["Archive history, schedule review"]
    N --> A
```

### 8.1. Every Gate Needs Exit Criteria

- **Draft:** author, rationale, scope, change comparison.
- **Review:** input from accountable functions, especially for sensitive data or new purposes.
- **Approved:** authorized decision; content frozen against silent edits.
- **Ready:** tests passed, effective schedule, notice plan, rollback plan where appropriate.
- **Released:** publication proof, operational config, activated scope.
- **Verified:** live operational reconciliation, not just “deploy succeeded.”
- **Archived:** historical copy and queryable metadata retained for appropriate duration.

### 8.2. Prevent One-Sided Releases

If text is published while technical systems remain unready, use **gating/degraded modes** so claims are never false. If systems turn on before conditions pass, halt the flow immediately and assess resulting impact.

## 9. Which Changes Require a New Version?

Not only legal amendments. Events typically entering the workflow include:

1. New, altered, or retired **processing purposes**.
2. Added/removed **data categories** or collection sources, including derived data.
3. Introducing **AI, profiling, or automated decision-making**.
4. Adding recipients or altering vendor reuse rights.
5. Moving data to different storage/access regions or subprocessors.
6. Changing **retention periods**, deletion, or archiving workflows.
7. Changing **subject rights, contact channels, or execution processes**.
8. Modifying **consent/choice** mechanisms, wording, or scope.
9. Revising clauses protecting **children, sensitive data**, or vulnerable groups.
10. Discovering current text misdescribes actual processing.
11. Regulatory changes under applicable law or orders from authorities.
12. Incidents exposing gaps requiring policy and control updates.
13. **Language, formatting, or accessibility** edits not altering meaning.
14. Changing **contact points, legal entities, or service names**.

**Not all changes require the same notification method or re-consent.** Impact and legal conditions must be assessed case by case.

## 10. Classifying Change Severity by Substance

Four **internal governance** tiers can be used, without treating them as rigid statutory categories:

| Tier | Example | Handling Path |
| --- | --- | --- |
| **Editorial** | Spelling, links, readability without changing substance | Peer review, save diff, verify translations |
| **Clarification** | Clarifying existing recipients, more accurate processing description | Check whether material disclosures changed |
| **Operational** | Changing rights contact, internal workflow, adding controls | Check affected systems and accountabilities |
| **Material** | New purpose, new data category, vendor reuse, longer retention, impactful AI | Deep review; may need notices/consent/procedures before execution |

### 10.1. Do Not Judge “Material” by Diff Size

A short edit like “may use learning scores for ad targeting” carries far greater impact than rewriting ten paragraphs for clarity.

**Comparisons must weigh processing behavior and impact on individuals**, not text length or numbering schemes.

### 10.2. Wording Changes May Signal Past Uncontrolled Processing

If checks reveal an SDK has long been collecting location unnoticed in disclosures, never simply tag it “clarification” and move on. Assess **historical activity, impact scope, obligations, and remediation**, potentially including privacy incident response.

## 11. Change Impact Assessment Process

A **change request** should answer:

- **Rationale:** legal mandate, feature, bug, or UX improvement?
- **Before/after:** concrete description of current vs. planned processing.
- **Scope:** products, cohorts, regions, datasets, channels, and timeframe.
- **Purpose:** is the change compatible with the original purpose?
- **Necessity:** can collection be avoided or data/recipients reduced?
- **Processing conditions:** legal basis, consent if applicable, exceptions, and rights.
- **Transparency:** what notices change and how must users receive them?
- **Systems:** APIs, SDKs, warehouses, ML, caches, queues, search, backups, vendors.
- **Retention:** which schedule governs new and historical data?
- **Risk:** direct/indirect impact on individuals; is PIA/DPIA needed?
- **Execution:** policy code, migrations, tests, owners, rollback/kill switch.
- **Evidence:** which events/approvals/verifications must be stored?

### 11.1. Impact Mapping Matrix

| Changed Component | Typical Required Outputs |
| --- | --- |
| Privacy notice | Updated text, translations, applicability scope |
| Consent | Per-purpose choices, evidence, handling prior records |
| Purpose registry | Purpose ID, description, basis ref, owner |
| API/access policy | Operation/record/field permissions, deny tests |
| SDK | Init conditions, payload allowlist, traffic checks |
| Analytics/AI | Training/inference purpose, sources, derived outputs |
| Vendor | Data scope, processing location, subprocessors, terms |
| Retention | Retention/deletion schedule, migration, backups |
| DSAR/rights | Intake, execution, and response covering new data |
| Incident response | Issue classification, monitoring, escalation path |

Never close a change request with a bare “privacy reviewed” tick lacking **actual updated artifacts**.

## 12. Version Numbers Are Identifiers, Not Legal Conclusions

### 12.1. Versioning Schemes

Teams may use:
- `2026.12` by release train.
- `4.2.1` for three tiers of change.
- `privacy-notice-2026-12-10-en` for language variants.
- `POLICY-ACCESS-v18` for technical rules.
- Commit hashes or immutable artifact IDs to pinpoint exact content.

No single universal versioning scheme is mandated for all privacy policies.

### 12.2. Borrowing Semantic Versioning With Limits

Conventions may map:
- **Major:** significant scope/purpose changes.
- **Minor:** adding processes/conditions not altering fundamentals.
- **Patch:** non-substantive wording edits.

Still, **major/minor/patch does not dictate whether notice, re-consent, or DPIA is required**. That depends on substantive change and legal conditions. A `4.2.1` release may still affect rights if initially misclassified.

### 12.3. Same Version Number With Different Content Is a Severe Error

Never edit live `v3.0` content while keeping the label `v3.0`. It destroys the ability to answer “which version did the user see?” and invalidates hashes and approval evidence.

When corrections are needed, issue a **new revision/erratum ID** linked to the prior artifact.

## 13. Policy Timestamps: At Least Four Distinct Milestones

A robust governance system can track:

| Timestamp | Meaning |
| --- | --- |
| `created_at` | Draft created |
| `approved_at` | Content/scope approved |
| `published_at` | Published to specified channel |
| `effective_from` | Rules take effect for defined scope |
| `effective_to` | Expiry or supersession time, if any |
| `deployed_at` | Systems begin running policy/config version |
| `verified_at` | Related systems verified operating properly |
| `viewed_at` | Individual recorded opening/viewing if evidenced |
| `notified_at` | Notice sent/delivered via channel |
| `acknowledged_at` | Individual acknowledged receipt/reading if supported |
| `consent_action_at` | Individual granted/withdrew consent if applicable |
| `recorded_at` | Event persisted in evidence store |

### 13.1. Never Equate “Sent” With “Read”

`notified_at` proves delivery attempt on a channel, **not** that recipients read, understood, or consented. Nor does `acknowledged_at` automatically equal **valid consent for a new purpose**.

### 13.2. Two Time Dimensions in Records

A technique called **bitemporal modeling** separates:
- **Valid/effective time:** when rules apply to activities.
- **Transaction/record time:** when systems learned or recorded the change.

For instance, on Dec 12 you discover a config has been wrong since Dec 10. Never secretly rewrite history to “fixed since Dec 10.” Record **discovery, fix, new effective time, and past events** so investigations stay truthful.

### 13.3. Timestamp Engineering Hygiene

- Use explicit timezone timestamps, e.g., UTC ISO 8601.
- Effective timestamps **must come from authoritative servers**, never browser clocks.
- Define clean interval semantics, e.g., `[effective_from, effective_to)`.
- Manage supersession states so two conflicting policies are never concurrently active for the same scope.
- Test across user timezones, delayed batch jobs, and out-of-order events.

## 14. Applicability Scope: Multiple Valid Versions May Coexist

Policies can differ by **country/jurisdiction, product, subject group, purpose, legal entity, or channel**.

Examples:
- Notice for learners in Region A.
- Supplemental disclosures for children’s data.
- Internal procedures for staff.
- New version effective Dec 10 for one purpose while another activity continues under unchanged rules.

### 14.1. Define Explicit Scope, Not Just “Global”

A scope object might specify:

```yaml
scope:
  product: learning_platform
  audience: learners
  jurisdiction_profile: reviewed_profile_A
  processing_purpose: optional_course_analytics
  language: vi
  channel: web_app
```

This example illustrates structure only, not specific legal obligations of Region A.

### 14.2. Resolving Overlapping Scopes

When a user matches multiple scopes, establish **precedence rules grounded in legal and business authority**. Never default to “highest version wins” or pick the least restrictive rule.

### 14.3. Changing Regions or Legal Entities

When expanding to a new country, never copy the old notice, swap the country name, and assume identical rules. Assess applicable statutes, roles, subject rights, and product enforcement.

## 15. Multilingual Version Management

### 15.1. “Same Meaning” Matters More Than Matching Numbers

Vietnamese, English, and other language texts may share **one logical policy version**, yet translations must faithfully reflect:
- Purposes.
- Data categories.
- Recipients.
- Rights and choices.
- Retention periods/criteria.
- Contact channels.
- Plain comprehension for the target audience.

Never publish an English version introducing new AI purposes while Vietnamese users still see old wording and yet are subjected to the unnotified processing.

### 15.2. Logical Version vs. Locale Artifact

Track separately:
- `logical_policy_version`: assessed source content.
- `locale_artifact_version`: specific translation artifact.
- `translation_status`: draft/reviewed/approved.
- `content_hash`: integrity digest of that language text.
- `effective_scope`: impacted users/channels.
- `canonical_reference`: authoritative base for comparison.

### 15.3. Never Ship Unreviewed Machine Translations for Material Changes

Mistranslating “may” as “will,” “if” as “always,” or “optional” as “mandatory” can distort user rights. Changes affecting bases, rights, and choices require appropriate **linguistic and legal review** prior to publication.

## 16. Do New Policies Apply Retroactively?

### 16.1. Avoid Assuming “Updating Notice Today Legalizes Yesterday”

If a vendor processed data for an unassessed purpose last month, adding that purpose to the notice today **does not retroactively validate past processing**.

Instead:
1. Identify past activity, affected subjects, and data scope.
2. Assess legal conditions and actual obligations at processing time.
3. Stop or adjust ongoing non-compliant flows.
4. Evaluate notifications/remediation/incidents or subject rights where needed.
5. Record change history without rewriting past facts.

### 16.2. Historical Data Is Not Automatically Usable for New Purposes

Policy changes may apply to previously collected data **only when supported by proper basis and processing conditions**. Neither “always allowed” nor “never allowed” holds universally from collection date alone. Assess purpose, compatibility, transparency, choice, data type, and statutory limits.

### 16.3. Retention Changes Also Affect Historical Data

If retention shortens, assess **existing records exceeding the new criterion** and how to delete/de-identify them within scope.

If retention lengthens, never automatically keep all historical records solely because a new effective date arrived. Evaluate purpose, necessity, disclosure duties, conditions, and ongoing rights.

## 17. Notifying Users of Policy Changes

### 17.1. First Understand What the Change Means to Individuals

Not every edit requires identical notice; this depends on law, context, and substantive impact. Assess:
- Will users be surprised or materially affected?
- Are new purposes, recipients, or data types added?
- Do rights or ways to exercise them change?
- Is user action needed, such as choice/consent if legally required?
- When must info arrive for choices to be meaningful?
- Which channels reliably reach affected users?

### 17.2. Layered Notification Model

Consider:
1. **Short summary:** key changes, reasons, and effective date.
2. **Link to full version:** with version ID, update date, and scope.
3. **Per-purpose breakdown:** data, processing, recipients, retention, and rights.
4. **Choice controls:** enabling specific choices where needed.
5. **Support channel:** Q&A and rights requests.

Never rely universally on a banner saying “we updated our policy; continued use means you agree to everything.” **Continued service use does not automatically satisfy consent conditions across legal regimes.**

### 17.3. Notification Evidence Is Not Consent Evidence

| Event | May Prove | Does Not Prove by Itself |
| --- | --- | --- |
| Publishing policy page | Artifact existed at URL/channel at timestamp | Individual read it |
| Sending email | Notification dispatch attempted | Email was opened or agreed to |
| Displaying banner | UI could render under technical rules | User understood and consented |
| Clicking details | User opened content | User agreed to a new purpose |
| Valid consent action under conditions | Choice for presented scope | All unrelated processing is valid |

**Record the true event type**—never rename `notified` to `consented` for implementation convenience.

## 18. Which Version Does Consent Bind To?

### 18.1. Storing `consent=true` Alone Is Insufficient

For consent-based activities, records often need:
- Associated subject or account.
- **Specific purpose** and choice scope.
- Exact wording/copy shown or immutable reference.
- Version, language, and collection channel.
- Action and timestamp.
- Change/withdrawal state.
- Proportionate evidence source without over-collecting.
- Propagation to downstream systems and vendors.

### 18.2. Example Choice Event

```json
{
  "event_id": "choice-event-20261204-0102",
  "subject_ref": "LEARNER-102",
  "purpose_id": "OPTIONAL_COURSE_ANALYTICS",
  "action": "grant",
  "choice_text_version": "analytics-choice-3.1-vi",
  "privacy_notice_version": "privacy-notice-4.0-vi",
  "ui_channel": "account_privacy_settings",
  "occurred_at": "2026-12-04T08:30:00Z",
  "recorded_at": "2026-12-04T08:30:01Z",
  "correlation_id": "session-ref-0102"
}
```

This example uses mock data. **Never infer valid grant solely from JSON fields**: legal conditions on content, voluntariness, awareness, freedom of choice, and real enforcement still require verification. Avoid packing names, emails, location, or full profiles unnecessarily into choice events.

### 18.3. Does a Policy Change Require Re-Collecting Consent?

The answer depends not on `major` vs. `minor` numbers, but on **purpose nature and applicable conditions**.

- Punctuation, layout, or broken-link fixes leaving scope intact **do not automatically** require re-consenting everyone.
- Adding an **independent optional purpose** relying on consent may require dedicated opt-in before processing.
- Changing usage, recipients, or key characteristics of a purpose may require reassessing **sufficiency of prior consent**.
- Withdrawals must hold effect under applicable law; never auto-re-enable simply because a new notice version launched.

**Document conclusions and rationale on whether re-consent is required** as accountable decisions.

## 19. RACI Matrix for Version Management

RACI: **R – Responsible** (executes), **A – Accountable** (final workflow accountability), **C – Consulted**, **I – Informed**.

This table is a governance example; legal duties of controllers/processors are unaffected by internal RACI assignments.

| Activity | Product | Privacy/Legal | DPO | Engineering/Data | Security | Authorized Leadership |
| --- | --- | --- | --- | --- | --- | --- |
| Propose new purpose | R | C | C | C | C | A |
| Assess legal conditions | C | R | C/oversight | C | I | A per structure |
| Draft/review notice | C | R | C | C | I | A per workflow |
| Build technical policy | C | C | C | R | R/C | A by owner |
| Design consent UX | R | C | C | R | C | A by owner |
| DPIA/PIA when needed | R | R | C/oversight | C | C | A per structure |
| Approve release | R | C | C | C | C | A |
| Deploy and reconcile | I | C | I/oversight | R | R/C | A by owner |
| Notify changes | R | R/C | C | C | I | A per structure |
| Check drift | C | R/C | C/oversight | R | R | A by owner |
| Rollback/response | R | C | C | R | R | A per severity |
| Retain history/evidence | I | R/C | C | R | C | A by owner |

### 19.1. DPO Does Not Become Approver of Every Activity

Where a DPO operates under statutory independence, they advise/monitor and avoid conflicts of interest under applicable rules. **Consulting a DPO never replaces accountable decision-makers** or legalizes unready processing.

### 19.2. Designate One Release Coordinator

Assign a **policy release owner** per change batch accountable for verifying text, systems, notices, vendors, and evidence prior to completion.

## 20. Source of Truth and Policy Repository

### 20.1. Never Use the Live Website as the Sole Archive

If a CMS retains only current text, admins cannot reconstruct what an individual saw on a past date. Maintain a **versioned source of truth** and traceable publishing.

Design elements:
- Version-controlled or document management store with reliable history.
- Immutable policy IDs and versions.
- Approval, scope, and effective metadata.
- Intact PDF/HTML/Markdown artifacts per published version.
- Appropriate hashes or signatures for integrity.
- References to deployed system versions.
- Separation between history read access and policy edit permissions.
- Purpose-aligned retention for governance evidence.

### 20.2. Git Helps, Yet Is Not Enough

Git gives diffs, reviews, commits, and tags. However:
- Commits do not prove **legal authority approved**.
- Tags do not prove text **was published to individuals**.
- Merges do not prove **APIs and SDKs enforced rules**.
- Repos do not supply **per-purpose choice evidence**.
- History-rewriting or branch deletion rights must be locked down.

Pair technical tools with **approval workflows and publication/deployment event logs**.

### 20.3. Separate Content From Metadata

Text can live as immutable artifacts, while metadata tracks:
- Policy identity and version.
- Scope and locale.
- Hash and canonical location.
- Reviewer/approver roles.
- Publication/effective status.
- Links to prior versions and release packages.
- Links to impact assessments and tests.
- Next scheduled review date.

Never embed user personal data into broadly shared policy files when IDs and references suffice.

## 21. Policy Registry Data Model

An **illustrative mock YAML** focused on release management:

```yaml
policy_id: PRIVACY_NOTICE_LEARNERS
logical_version: "4.1"
artifact_id: notice-learners-4.1-vi
artifact_hash: sha256:example-digest-not-a-real-hash
language: vi
scope:
  product: learning_platform
  audience: learners
  jurisdiction_profile: reviewed-profile-A
status: approved_not_effective
created_at: "2026-11-30T08:00:00Z"
approved_at: "2026-12-02T04:00:00Z"
published_at: null
effective_from: "2026-12-10T00:00:00Z"
effective_to: null
supersedes: notice-learners-4.0-vi
change_request_ref: CHG-2026-120
legal_assessment_ref: ASSESS-2026-120
release_package_ref: PRIVACY-RELEASE-2026-12-A
owned_by: privacy_policy_team
required_dependencies:
  - purpose-registry-8
  - consent-copy-3.1-vi
  - retention-schedule-5
  - vendor-registry-12
required_checks:
  - translation_review
  - publication_verified
  - consent_migration_review
  - runtime_policy_verification
  - downstream_vendor_review
```

### 21.1. Key Data Fields

- `artifact_hash` is illustrative; compute from **exact published bytes**.
- `approved_not_effective` means content is approved yet **not active as effective policy**.
- `supersedes` traces prior versions.
- `required_dependencies` lists dependencies to check; it does not prove they are updated.
- `jurisdiction_profile` must point to a governed legal assessment, never a client-supplied code.

### 21.2. Never Mutate Frozen Versions

Once `approved` and especially `published`, content edits must create a **new artifact/version**. If release metadata updates are needed, append history events rather than silently editing content without changing IDs.

## 22. Versioned Policy as Code

### 22.1. Policies Can Drive Software

Rules like “for optional analytics, send only approved events while conditions hold” can be implemented as **policy-as-code**.

Still distinguish:
- **Public text:** explains to individuals.
- **Legal assessment:** establishes conditions and constraints.
- **Config/policy code:** enforces approved bounds.
- **Runtime state:** live consent, restrictions, access rights, or pending deletions.

**Validation code does not create legal basis**, and **public notices do not block technical actions**.

### 22.2. Contract Between Policy Registry and PEP

A data processing request may require:
- Purpose tied to a trusted workflow.
- Effective rule version for the scope.
- Actor/role/data relationship.
- Minimal data and operation.
- Individual’s rights state **at execution time**.
- Recipient and related agreements.
- Retention rules and assessed exceptions.
- Allow/deny/review outcome with reason and scope.

Never let frontends pass `policy_version=4.1` or `purpose=research` and trust it as valid permission.

### 22.3. An Old Policy Cannot Bypass New Rights

A job queued when version A was effective might run after a user withdraws choice or places a restriction. Never use a “pinned old policy” to continue processing that no longer qualifies.

**Version pinning to reconstruct past decisions** differs from **enforcing the latest applicable rights/conditions at execution time**.

## 23. Example Algorithm for Resolving Effective Version

The JavaScript snippet below illustrates **resolving an approved, effective version for a trusted scope**. It neither determines rights nor assesses legal conditions.

```javascript
const policyVersions = [
  {
    id: "analytics-policy-v2",
    version: 2,
    scopeKey: "learning_platform:optional_analytics:profile_A",
    status: "effective",
    effectiveFrom: "2026-11-01T00:00:00Z",
    effectiveTo: "2026-12-10T00:00:00Z"
  },
  {
    id: "analytics-policy-v3",
    version: 3,
    scopeKey: "learning_platform:optional_analytics:profile_A",
    status: "effective",
    effectiveFrom: "2026-12-10T00:00:00Z",
    effectiveTo: null
  }
];

function resolveEffectivePolicy({ scopeKey, at }) {
  const timestamp = Date.parse(at);
  if (!Number.isFinite(timestamp)) {
    return { status: "deny_or_review", reason: "INVALID_TIME" };
  }

  const matches = policyVersions.filter((policy) => {
    const from = Date.parse(policy.effectiveFrom);
    const to = policy.effectiveTo
      ? Date.parse(policy.effectiveTo)
      : Number.POSITIVE_INFINITY;

    return policy.status === "effective" &&
      policy.scopeKey === scopeKey &&
      from <= timestamp &&
      timestamp < to;
  });

  if (matches.length !== 1) {
    // Never auto-pick the highest policy number if scopes overlap.
    return { status: "deny_or_review", reason: "POLICY_AMBIGUOUS" };
  }

  return { status: "resolved", policyId: matches[0].id };
}

resolveEffectivePolicy({
  scopeKey: "learning_platform:optional_analytics:profile_A",
  at: "2026-12-11T08:00:00Z"
});
// { status: "resolved", policyId: "analytics-policy-v3" }
```

### 23.1. Important Limitations

1. `at` must come from **trusted server time** per decision type; never accept arbitrary client timestamps to bypass active policies.
2. This snippet does not evaluate consent, restrictions, legal basis, data fields, recipients, or operations.
3. An internal `effective` status does not prove adequate publication/enforcement.
4. Multi-scope data requires assessed precedence and conflict rules, not naive string concatenation.
5. On overlap or missing matches, the sample returns **deny_or_review** rather than granting access.
6. Real execution must inspect **fresh runtime rights state** where needed even after resolving policy version.
7. This is an **architectural example**; production needs persistence, concurrency, change controls, distribution, and auditing.

## 24. Policy Lifecycle Audit Trail

### 24.1. Recommended Events

| Event | What It Evidences |
| --- | --- |
| `policy_drafted` | Proposal, author, and scope |
| `impact_assessed` | Purpose, data, rights, and risk evaluated |
| `policy_reviewed` | Input from consulted functions |
| `policy_approved` | Authorized approval of content |
| `artifact_frozen` | Content frozen/hashed |
| `policy_published` | Channel/scope and publication timestamp |
| `notification_sent` | Disclosures sent to affected cohorts via channel |
| `runtime_deployed` | Systems adopted relevant config/policy |
| `runtime_verified` | Live execution verified |
| `policy_superseded` | Version replaced within scope |
| `rollback_initiated` | Decision and cause for rollback/adjustment |
| `remediation_completed` | Consequences handled and reconciled after errors |

### 24.2. Minimal Event Sample Avoiding Excess Data

```json
{
  "event_id": "policy-event-20261210-0021",
  "policy_id": "PRIVACY_NOTICE_LEARNERS",
  "artifact_id": "notice-learners-4.1-vi",
  "event_type": "policy_published",
  "scope_ref": "learning-platform-learners-profile-A",
  "channel": "privacy_page",
  "release_ref": "PRIVACY-RELEASE-2026-12-A",
  "actor_role": "authorized_release_operator",
  "recorded_at": "2026-12-10T00:01:00Z",
  "evidence_ref": "controlled-publication-record"
}
```

Mock values. Reference IDs can point to publication proof, verification screenshots, or protected logs. Avoid dumping full personal profiles or access tokens into these events.

### 24.3. Immutability and Edit Permissions

For historical proof records, restrict overwrite rights using append-only events or equivalent audit controls, separating approver and deployer permissions. If metadata errors occur, append a **linked correction event** rather than deleting silently.

**Immutability does not mean infinite retention:** evidence containing personal data still requires a purpose, retention policy, and safeguards.

## 25. Deploying Policies Across Multiple Systems

### 25.1. One Change May Span Many Targets

```mermaid
flowchart LR
    A["Approved release"] --> B["CMS / privacy notice"]
    A --> C["Consent service"]
    A --> D["Purpose registry"]
    A --> E["API / access-control PEP"]
    A --> F["ETL / warehouse / ML"]
    A --> G["Retention / deletion jobs"]
    A --> H["Vendor integration"]
    B --> I["Release reconciliation"]
    C --> I
    D --> I
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J{"All mandatory conditions met?"}
    J -- "Not yet" --> K["Keep sensitive flows in safe state"]
    J -- "Yes" --> L["Confirm scoped release"]
```

If a privacy notice publishes while the consent service and SDK remain unready, **do not enable new processing by default**. Follow an approved orchestration strategy, such as holding feature flags off until prerequisites pass.

### 25.2. Do Not Confuse “Same Version” With “Same Behavior”

Two services both reporting `v3` can still run different configs or behave differently due to caches, env vars, schemas, and stale jobs. Verify **actual behavior and data**.

### 25.3. Change Checks at Processing Points

- API: verify purpose, returned fields, recipients.
- SDK: verify init timing, endpoints, payloads.
- Warehouse: verify jobs, copies, export permissions.
- ML/AI: verify training/inference data, outputs, logs, new purposes.
- Retention: verify run schedules, overdue records, backups/restores.
- Vendors: verify contracts, subprocessors, deletion capability.
- Rights service: verify whether policy changes affect pending requests.

## 26. Policy Versions and Data Subject Rights

### 26.1. Requests Often Require Looking Back in History

For example, a user asks: “Why was data I shared in September used for recommendations in November?”

Rights handlers may need to retrieve:
1. Notice wording and choices at **collection time**.
2. Assessed purpose/basis at **use time**.
3. Policy changes between those dates.
4. Proof of notification, consent, or other mechanisms if applicable.
5. Which recipients received the data.
6. Rectification, deletion, restriction, or objection paths under actual rights conditions.

Sending a link to today’s notice rarely answers historical questions.

### 26.2. New Policies Must Not Erase Active Rights States

An active **restriction of processing** does not expire merely because the system upgrades to a new policy version. Likewise, **consent withdrawal** must never reset or flip to `granted` when renaming a purpose.

Design migrations to carry prior rights states forward to new purposes, and **never auto-permit** when no valid mapping exists.

### 26.3. Deletion Flows Must Account for Historical Data

If a new version shortens retention, rights/deletion teams must identify previously created in-scope data and handle prior copies per relevant conditions.

## 27. Retention Policies: Where Versioning Gets Hard

### 27.1. Changing Rules Does Not Automatically Purge Data

Suppose version A kept analytics events up to one criterion; version B shortens retention significantly. Places to check:
- Events in operational databases.
- Data warehouses and individual-level summary tables.
- Analyst export files.
- Caches and search indexes.
- Logs, backups, and snapshots.
- Vendors and subprocessors.
- Feature stores and derived data.

### 27.2. Migrations Must Separate Old and New Data

A thorough change request states:
- Which datasets fall under the new schedule.
- Whether other retention bases/conditions apply.
- Which historical data must be deleted/de-identified.
- Special handling and restrictions for copies.
- Reconciliation milestones and owner duties.
- Behavior when restoring old backups.

### 27.3. Shorter Retention Does Not Mandate Purging All Records

Some data must remain under other obligations or valid disputes. Separate **data categories, purposes, scope, and retention conditions** instead of running blanket delete jobs simply because a day count changed.

### 27.4. “New Schedule” Must Match Live Execution

Approving `retention-policy-v5` while cron `delete-old-analytics` still runs v4 parameters is classic policy drift. Test jobs on mock data, check affected record counts/types, and prepare failure handling.

## 28. Vendors and Contracts When Policies Change

### 28.1. External Parties Do Not Know Internal Releases Automatically

When purposes, retention, halt mechanisms, or rights change, external recipients may need aligned updates per roles and obligations.

Example: an SMS vendor holds an earlier export file. A new policy requires checking live preferences, yet the vendor still mails the old list. **A new notice will not stop the campaign** without update/reconciliation mechanisms.

### 28.2. Track Contract/Clause Versions

Track:
- DPA or sharing agreement versions.
- Reuse limits, subprocessors, and storage locations.
- Retention/deletion and proof methods.
- Subprocessor change notice timelines/channels.
- Subject rights support responsibilities.
- Incident reporting and notification per applicable regimes.
- Termination, return/deletion mechanics.
- Matching service configuration versions.

**Never update contracts without checking runtime**, or change APIs without checking vendor rights.

### 28.3. Vendor-Side Changes Are Also Triggers

If an SDK or AI API adds training uses, longer logs, or new subprocessors, **the organization’s policy records may need reassessment** even if internal code did not change.

## 29. Rollback: What Can Be Reverted and What Cannot?

### 29.1. Distinguish Document Rollback From Processing Rollback

Policy text can be superseded by a corrective version. Yet **data already sent to recipients** or decisions already executed cannot be “undone” by reverting a file.

Separate:
- **Content rollback:** restore appropriate text or publish a corrective version with a new ID.
- **Config rollback:** disable feature flags, policy code, or SDKs.
- **Consequence remediation:** identify processed data, recipients, affected people, rights, and obligations.
- **Evidence:** record exact timestamps and decisions without erasing faulty-version history.

### 29.2. Never Overwrite an Old Version to “Go Back”

If `v4` is flawed, never overwrite v4’s content with v3 while still calling it v4. Issue a **corrective/rollback release with its own ID** pointing to a known artifact, with timestamps and scope.

### 29.3. Emergency Policy Actions

Organizations sometimes must **block high-risk processing immediately** while documentation awaits formal approval. Workflows may allow authorized emergency protection followed by full review/correction. Never use “emergency” to **expand data processing** or bypass mandatory conditions.

### 29.4. Post-Rollback Verification

- Did the feature actually stop?
- Are SDKs still sending data or buffering queues?
- Which vendors already received data?
- Are rights actions, notifications, investigations, or statutory notices needed?
- Do dependent policies rely on the rolled-back version?
- Are clients serving cached versions or stale links?
- Does a record explain what happened and remediation steps?

## 30. Policy Drift: Detecting and Fixing Mismatches

**Policy drift** is the divergence between **approved/published rules** and **actual processing behavior**.

### 30.1. Common Drift Examples

| Commitment or Rule | Deviating Behavior | Check |
| --- | --- | --- |
| “Send only aggregated events” | SDK transmits individual-level IDs | Traffic and payload tests |
| “Withdrawing consent stops analytics” | Stale events keep flowing through queues | Consumer tests and audits |
| “Retain per v5 schedule” | Purge job still runs v4 parameters | Runtime config and purge metrics |
| “Instructors view only own class” | Export API returns all fields | Access/authorization tests |
| “Do not use tickets for training” | Vendor enabled training reuse | Vendor configs, contracts, audits |
| “Share only with Partner A” | Subprocessor B was added | Recipient register and monitoring |
| “Deleted per subject right” | Warehouse still uses active copy | Data lineage and reconciliation |
| “Policy v4.1 is effective” | Mobile app displays v3.8 | Version checks across channels/regions |

### 30.2. Automated Detection and Human Checks

Combine:
- Comparing runtime versions against release manifests.
- Testing API/SDK contracts and field allowlists.
- Monitoring schema, URL, and endpoint changes.
- Running tests across varied consent/restriction states.
- Checking translations and effective dates across channels.
- Tracking vendor updates on retention/subprocessors.
- Auditing samples of key decisions and fulfilled rights requests.

Still, automated tools cannot judge **whether a purpose is legally sound or impacts individuals fairly**; specialist review remains required.

## 31. Release Testing Matrix

| Case | What to Test | Expected Outcome |
| --- | --- | --- |
| Unapproved draft | API/CMS receives draft ID | Never activates as effective policy |
| Approved but not published/effective | Attempt processing under new purpose | Permission blocked until conditions pass |
| Two overlapping active scopes | Resolver sees conflict | Block/route to review; never auto-pick latest |
| Missing approved translation | User selects that locale | Never show wrong text or silently swap versions |
| Old consent vs. new purpose | User granted version A | Never auto-infer grant for purpose B |
| Withdraw consent after job queued | Consumer runs later | Enforce fresh rights state at execution point |
| Active processing restriction | New policy release | Never clear existing restrictions automatically |
| API export exceeds fields | New rule blocks extra PII | Returns scoped fields or denies |
| SDK adds new field | Upgrade sends expanded payload | Detected/blocked before transmission if unapproved |
| Warehouse runs old retention | Batch job post-release | Drift flagged; never declare complete |
| Mobile offline shows stale notice | Client misses update | Approved sync or processing-cap strategy enforced |
| Vendor yet to confirm change | Dependency incomplete | Dependent sensitive flows remain off |
| Restore from backup | Registry/consent rolls back | Re-sync rights state before resuming processing |
| Config rollback | Feature disabled | Stops new sends; logs and assesses prior data |
| Historical lookup | Query past-date content | Returns exact artifact and evidenced timestamps |

### 31.1. Content Tests vs. Behavioral Tests

An HTML snapshot test does not prove an API stopped processing. A policy unit test returning “deny” does not prove warehouse copies vanished. Coordinate:
- Content and translation review.
- Live flow tests with synthetic data.
- Access and rights-state tests.
- Vendor integration and sync tests.
- Reconciliation of derived data.
- Verification of effective schedules, notices, and evidence.

## 32. Practical Scenario 1: Adding a Behavioral Analytics SDK

### 32.1. Context

The platform has notice `v2.4` describing progress display and study reminders. Product wants an engagement SDK to “improve experience.” By default, the SDK sends **device ID, pages viewed, and session time** to a vendor.

### 32.2. Why Might This Be a Material Change?

- Adds a **new recipient/data flow**.
- Introduces **behavioral tracking** and user linkability.
- Must determine whether analytics is distinct from core service operations.
- May trigger choice/consent conditions under applicable law.
- May introduce separate **subprocessors and retention**.
- Dispatched events may be hard to erase unless designed upfront.
- If minors use the app, impacts and rules may be stricter.

### 32.3. Versioning Plan

| Component | Action |
| --- | --- |
| Privacy notice | Assess adding purpose, data types, and recipients; create new artifact |
| Purpose registry | Create/update assessed `OPTIONAL_ANALYTICS` purpose |
| Consent/choice | Evaluate need for dedicated control; version wording if applied |
| SDK | Block init until conditions pass; enforce event allowlist |
| Vendor | Assess contract, reuse, logs, subprocessors, deletion rights |
| Retention | Set necessary periods across events/logs/vendor |
| Rights | Support choice updates and rights requests |
| Release | Open feature only after verifying configs, wording, and conditions |

### 32.4. An Error Scenario

CMS shows notice `v3.0` published Dec 5, while the app shipped the SDK on Dec 4. Never edit `published_at` to Dec 4 to hide the mistake. **Record true timestamps**, isolate early transmissions, evaluate obligations, remediate, and prevent recurrence.

**Lesson:** Version management governs **timing and scope of enforcement**, not just wording history.

## 33. Practical Scenario 2: Using Support Data to Train AI

### 33.1. Context

The organization stores support tickets to resolve learner issues. The current notice describes support purposes. A team wants to send old tickets to an external AI API to **train a summarization and complaint-triage model**.

### 33.2. Questions Before Editing the Notice

1. Is this a **new purpose** or assessed compatible under specific conditions?
2. Do tickets contain **children’s, third-party, health, or family-context** data?
3. Is **full raw text** needed or heavily minimized data?
4. Do model outputs, embeddings, and logs relate to individuals?
5. Does the vendor use data for **shared models/other customers**?
6. Are processing/consent conditions met if applicable?
7. Can access, deletion, restriction, and objection apply to historical and external data?
8. Is a PIA/DPIA or risk assessment required?
9. Does the new notice inform adequately, and is prior notice/choice needed?
10. Which conditions require rejecting or using an internal alternative?

### 33.3. Controlled Release Approach

Reject the workflow “update AI paragraph in notice → send all historical tickets.” Instead:
- Assess purpose and minimize data.
- Coordinate release package across notice, purpose registry, AI API, vendor, and retention.
- Verify choices/rights and conditions for historical records.
- Test with mock data.
- Enable only within approved scope.
- Store conclusions and execution evidence.

**Lesson:** Bumping a version **never grants retroactive permission** to train on data collected for another purpose.

## 34. Practical Scenario 3: Shortening Data Retention

### 34.1. Context

An organization realizes interaction logs for reporting need a shorter retention period. Privacy approves retention `v5`. However, the warehouse, export jobs, and an analytics partner still apply the old schedule.

### 34.2. Managing Multiple Concurrent Versions

- Retention policy `v5` approved.
- Database purge job updated.
- Warehouse pipeline unchanged.
- Vendor has not confirmed historical deletion.
- Backups operate on another lifecycle.
- Notice descriptions of retention require evaluation and updates where applicable.

**Never mark the release “complete”** solely because the primary DB job succeeded.

### 34.3. Handling Process

1. Scope data categories and sources/copies.
2. Confirm retention purposes/conditions and truly applicable exceptions.
3. Plan migration for in-scope historical records.
4. Update jobs and policies at every target.
5. Test on synthetic data, measure affected counts, and test failure modes.
6. Track vendor ACKs or reconciliation evidence.
7. Verify restores do not resurrect out-of-condition data.
8. Align subject rights responses and public descriptions if relevant.

**Lesson:** A new retention policy version matters only when the **actual data lifecycle changes accordingly**.

## 35. Practical Scenario 4: Two Languages, Two Divergent Versions

### 35.1. Context

An app offers notices in Vietnamese and English. English `v4.0` added a new analytics vendor; Vietnamese `v3.6` was left unedited. Vietnamese users still see v3.6 while the backend already streams data to the new integration.

### 35.2. Issues to Examine

- Affected user cohort and **appropriate language of disclosure**.
- Whether new purpose and recipient meet processing conditions.
- How language artifacts must be reviewed and logically synchronized.
- Which versions CMS, mobile apps, web, and emails actually render.
- Actual evidence of publication, disclosure, and choices where applicable.
- Whether to pause flows, remediate, or assess past processing.

### 35.3. Release Rule

If a material change requires Vietnamese disclosures to reach users in scope appropriately, **do not turn on the integration merely because English is ready**. Release gates must verify all required locale artifacts are approved and published prior to activation.

**Lesson:** Multilingual versioning is not copy-pasting the tag `4.0`; verify **meaning, scope, and actual user accessibility**.

## 36. Practical Scenario 5: New Policy vs. Prior Processing Restriction

### 36.1. Context

Learner A disputes Lesson 5’s grade and has an active restriction applied against using that grade for scholarship decisions. A new policy release introduces an upgraded scholarship model with new endpoints and a new data mart.

### 36.2. Version-Change Risk

- Restriction registry still holds the restriction.
- New endpoint checks only access policy version, ignoring the restriction registry.
- Data mart pulls an older grade snapshot predating the request.
- Pipeline automatically recomputes and decides scholarships.

**Failure:** Software version rollout bypassed an **active individual rights state**.

### 36.3. Safeguards

- List preserved rights states in release checklists.
- Test records carrying restrictions/rectifications/withdrawn consent.
- Use data lineage to trace source grades and outputs.
- Prevent new rules from erasing/resetting prior restrictions.
- Assign an owner to evaluate lifting restrictions only under applicable law.
- Reconcile before running new decisions on sensitive data.

**Lesson:** Policy version is one dimension of processing conditions; **individual rights are independent states respected across releases**.

## 37. Policy Version Management Checklist

- [ ] Each policy has an **ID, owner, type, scope, and source of truth**.
- [ ] Public notices, consent wording, internal policies, purposes, access, retention, and vendors are separated.
- [ ] **Immutable artifacts** stored per approved/published version; history never overwritten.
- [ ] Diffs explain **processing behavior** changes, not just wording edits.
- [ ] Impact severity and legal conditions assessed for actual scope.
- [ ] New purposes vetted before enabling processing.
- [ ] Evaluated whether **new notice, choice, or consent** is needed under applicable conditions.
- [ ] Translations reviewed for accurate meaning and user scope.
- [ ] `approved_at`, `published_at`, `effective_from`, `deployed_at`, and `verified_at` tracked separately.
- [ ] Latest version never assumed automatically active everywhere.
- [ ] Version resolution handles region, legal entity, product, language, and subject group.
- [ ] Release packages map to consent/purpose/retention/vendor/access versions.
- [ ] Policy-as-code enforced at PEP without trusting client-supplied purpose fields.
- [ ] Historical data never automatically opened to new purposes.
- [ ] Prior consent never automatically stretched to new purposes.
- [ ] Restrictions/deletions/rectifications and active choices preserved across migrations.
- [ ] APIs, SDKs, warehouses, AI, and retention jobs verified with mock data.
- [ ] Recipients and subprocessors reconciled when sharing scope changes.
- [ ] Copies, backups, restores, and feature stores checked on retention/purpose updates.
- [ ] Notification/consent never claimed from insufficient logs.
- [ ] Audit trail distinguishes draft, approval, publication, deployment, and live effect.
- [ ] Rollback and consequence-remediation procedures exist without rewriting flawed history.
- [ ] Authorized risk decision-maker assigned and DPO consulted where appropriate.
- [ ] Screened for PIA/DPIA or equivalent assessments per applicable criteria.
- [ ] Review schedules and triggers exist for changes in law, vendors, SDKs, AI, or data flows.
- [ ] Sensitive flows remain in safe state when conditions are incomplete.
- [ ] Evidence proves **runtime enforces the applicable version**, not just matching version numbers.
- [ ] Historical records have appropriate retention, security, and access limits.
- [ ] Users have clear access to active version info and rights channels.

## 38. Common Misconceptions

**“Policy versioning just means updating the footer date.”** False. Content, effective dates, scope, approvals, publication, enforcement, and history all require management.

**“Adding a purpose to the privacy notice lets us use historical data.”** False. Must assess purpose, applicable conditions, and constraints on prior data.

**“V3 always supersedes V2.”** Not necessarily. Higher numbers may be drafts, scoped to another region, or not yet effective.

**“Approved means users have been notified.”** False. Internal approval and informing individuals are separate events.

**“Sending an email counts as user consent.”** False. Notification and consent differ in substance and legal conditions.

**“Every policy update requires re-collecting consent.”** No universal rule exists. Weigh change substance and processing basis.

**“Updating the consent version number changes consent state.”** False. Actual choices and scopes must be managed independently.

**“Using Git means compliance is covered.”** Insufficient. Git does not prove publication, choices, runtime behavior, or legal duties.

**“English is updated, so Vietnamese users are informed.”** Not automatic. Ensure proper disclosures across active user languages.

**“Small wording edits cannot be material.”** False. A brief phrase can alter entire purposes or recipients.

**“Rolling back code recalls transferred data.”** False. Transferred data or generated outputs require separate remediation.

**“Jobs queued before the effective date can ignore new rights forever.”** False. Check live rights state at execution time and applicable rules.

**“Changing retention policy auto-deletes old data.”** False. Requires migrations, jobs, backups, and reconciliation.

**“All systems showing the same version behave identically.”** False. Configs, caches, data, and side paths cause drift.

**“All policies must share the exact same version number.”** Unnecessary. Manage dependencies and release packages instead.

**“Retired versions should be deleted from storage.”** Not by default. Historical reconstruction may be needed within valid evidence retention.

**“`published=true` proves users read it.”** False. Distinguish publication, delivery, viewing, acknowledgment, and consent evidence.

**“Policy-as-code replaces privacy/legal teams.”** False. Code enforces defined rules; legal conditions require expert assessment and accountability.

**“DPO reviewed the policy, so the company has no remaining responsibility.”** False. DPO functions do not replace organizational and decision-maker duties.

**“We can overwrite past effective dates to fix records.”** Never. Log discovery and corrective events with an honest timeline.

## 39. Self-Check Questions

1. Distinguish privacy notice, consent text, access policy, and retention schedule. Why should they not be one file?
2. Version `v4` is approved but not yet effective. Which version governs today’s activity?
3. Why is a **version number** insufficient to prove an activity is lawful or notified?
4. List the milestones to separate across approval, publication, effectiveness, deployment, and verification.
5. Why does updating a notice not automatically permit reusing Purpose A data for Purpose B?
6. What information should a change request capture for impact assessment?
7. Can a short sentence edit be a material change? Give an example.
8. A privacy notice has two languages, yet one translation lags. What operational risks arise?
9. Is `consent=true` enough to prove a user agreed to a new analytics purpose?
10. When consent wording changes, what determines whether fresh choice collection is needed?
11. What must a policy registry retain to reconstruct the active version on a past date?
12. Why separate `notified_at` from `consent_action_at`?
13. If an API allows a new purpose while the SDK remains unchecked, should the release be marked “verified”?
14. A new version shortens retention. Which locations beyond the source DB must be checked?
15. If a vendor has not confirmed halting processing after withdrawal, can the request be marked complete?
16. What is “policy drift”? Give an example involving an SDK or deletion job.
17. A batch job was scheduled before the effective date and runs afterward. What must be checked?
18. On rollback, why not simply overwrite v4 content with v3 while keeping the v4 label?
19. A user asks why September data was processed in November. Which historical artifacts are needed?
20. A processing restriction is active; why must a new policy never auto-clear it?
21. Who must participate when changing purposes, adding vendors, or introducing AI?
22. What benefits does Git provide, and what evidence does it lack?
23. Why might effectiveness tracking need both valid and transaction time axes?
24. A policy enters `approved` status; should production adopt it immediately?
25. List minimum test types to prove a new policy version actually executes properly.

**Answer Hints:**

1. Notice informs individuals; consent records prompts/choices; access restricts operations; retention governs keeping/deleting. Each has a separate lifecycle and evidence.
2. Whichever version is active for **that exact scope and timestamp**, not v4 by default.
3. Version is a governance ID; it proves neither basis, conditions, disclosure, nor runtime behavior.
4. `approved_at`, `published_at`, `effective_from`, `deployed_at`, `verified_at`; plus notification/choice timestamps when needed.
5. New purposes carry separate conditions and rights; text does not legitimize ungrounded processing.
6. Before/after, purpose, data, affected subjects, recipients, legal conditions, risks, systems, retention, owner, and evidence.
7. Yes. Adding “learning data may be used for ads” changes scope significantly.
8. Users lack appropriate disclosures, runtime diverges from public claims; flows may require halting and remediation.
9. No; needs purpose scope, wording, timestamp, and action evidence per legal conditions.
10. Substance of purpose, scope shift, and applicable consent conditions; not just major/minor tags.
11. ID, version, intact artifact, scope, timestamps, status, prior link, and publication/effective history.
12. Sending notice does not prove consent; two distinct event types.
13. Not yet; verify all linked components and conditions before claiming verified.
14. Caches, warehouses, exports, logs, backups, vendors, subprocessors, and derived data where present.
15. Never assume completion within reconciliation scope; handle errors/exceptions per conditions.
16. Text/rules mismatching behavior; e.g., SDK sending IDs while notice claims aggregates only.
17. Check effective dates, rights state, and policy at execution time rather than only at enqueue time.
18. Breaks history and evidence; issue a separate corrective/rollback version with clear ID and timestamp.
19. Notices, purposes, consent/choices, access/runtime configs, vendor flows, and assessments at both dates.
20. Subject rights hold independent state; lift only per applicable conditions.
21. Product, privacy/legal, DPO where appropriate, engineering, security, data governance, vendor ops, and approvers.
22. Git gives diffs/reviews/history; does not prove notice, consent, effectiveness, or runtime enforcement.
23. To separate when rules applied from when systems recorded them without rewriting history.
24. Not automatically; requires publication, effective milestone, dependency checks, and other conditions.
25. Content/translations, scope/time, consent/rights, API/SDK/ETL/AI, vendors, retention, rollback, and audits.

## 40. Takeaways

- **Policy version management governs processing changes**, not merely wording tweaks and version numbers.
- **Each policy type has its own scope**: public notices, consent prompts, purposes, access, retention, vendors, and rights workflows. Tie them together with release packages and change records.
- **Approval, publication, effective, deployment, and verification dates are distinct.** The newest version is not always the one governing an individual at a specific moment.
- **Historical artifacts must be reconstructible** without overwriting content, while still protecting and bounding evidence retention.
- **Editing a notice never creates legal basis, consent, or permission to reuse old data for new purposes**; assess legal conditions and actual impacts.
- **Privacy by Design demands keeping text synced with systems**: APIs, SDKs, data pipelines, AI, recipients, retention, backups, and rights execution.
- **Publication does not equal notification; notification does not equal consent; deployment does not equal verification.** Gather fitting evidence per event.
- **Rollbacks do not erase already-transferred data**, so sustain capabilities to halt flows, investigate, remediate, and log truthfully.
- **Policy drift is a call to action**, not just a documentation discrepancy; keep owners, tests, monitoring, and accountability in place.

Summary question: **“If someone asks tomorrow which policy governed their data at a past moment, can we retrieve the exact text, basis and scope, notice/choice evidence if needed, systems that enforced it, and the owners accountable for the change?”**
