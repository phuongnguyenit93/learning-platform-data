# Service Change Monitoring

**Chapter:** Processors and Third Parties  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose specification and collection minimization to transparency, rights execution, Privacy by Design, sharing, retention, data deletion, and privacy impact assessment.

An email service for LearnHub initially receives only recipient addresses and templates to send account verification messages. A few months later, the vendor updates its SDK: beyond email, the new SDK transmits device IDs, IPs, active course titles, and behavioral events. Simultaneously, the vendor adds a subcontractor handling logs in another country. Engineering sees mail delivery working fine with unchanged SLAs, so they upgrade on schedule.

**The service still runs fine, yet how personal data flow through the processor has changed.** The question is not only “does the API still respond?” but also “who now receives data, for what purpose, which data types, where, for how long, forwarded to whom, and can individuals still exercise their rights?”

**Service change monitoring** in processor and third-party governance is a continuous workflow to **detect → log → classify → assess → decide → deploy safely → verify in practice → monitor and close changes**. It applies far beyond initial contract signing. A vendor approved last year may no longer satisfy the same conditions when purposes, subcontractors, APIs, retention, infrastructure, access rights, or AI technologies change.

> **Scope and Legal Note:** Terms such as *controller*, *processor*, *subprocessor*, *recipient*, *third party*, *transfer*, *DPIA*, and change notice/approval duties carry specific meanings depending on applicable law, contracts, and **activity-based actual roles**. This lesson provides a practical risk-governance framework; it does not assert every change needs subject consent, all subprocessors are prohibited, or one universal notice period applies everywhere. Where mandatory legal rules apply, follow statutory requirements rather than internal illustrative examples.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why **one-time vendor approval** is insufficient to protect personal data across the service lifecycle.
2. Establish a **service and data-flow baseline** to detect what diverged from approved scope.
3. Distinguish **routine operational changes, privacy-impacting changes, changes needing legal review, emergency changes, and unauthorized changes**.
4. Track **subprocessors, processing locations, recipients, data categories, purposes, retention, rights, security, AI, SDKs/APIs, and service termination**.
5. Connect **vendor notices, contracts, audits, network telemetry, dependency manifests, release pipelines, and execution evidence**.
6. Design an **impact assessment, conditional approval, release blocking, deployment, and post-deployment verification** workflow with clear owners.
7. Build a **service change register**, change request templates, data contracts, and test criteria.
8. Handle cases where **vendors change without notice**, apply emergency security patches, or process data out of purpose.
9. Analyze LearnHub B2B/B2C scenarios, individual rights, AI data, and multi-party sharing flows.
10. Explain **the limits of relying solely on contract paperwork** and measure real-world monitoring effectiveness.

## 2. Why Monitor Services After Approval Day?

Vendor selection checks a point-in-time snapshot: services, contracts, purposes, storage regions, safeguards, and subprocessors **at one moment**. Technology services, however, evolve continuously.

| Change | Initially | After Change | Risks to Examine |
| --- | --- | --- | --- |
| Analytics SDK | Sends a few aggregated events. | Sends device IDs, raw URLs, granular timestamps. | Over-collection, out-of-purpose tracking, inaccurate notice. |
| Email delivery | Sends emails strictly per template. | Enables open/click tracking analytics. | New behavioral purpose and data. |
| Hosting | Processes in assessed region. | Adds storage region or new remote support. | Data transfer conditions and new viewers. |
| Subcontractors | Approved list. | Adds partner for log handling or support. | New recipient, contract, instructions, and rights. |
| AI provider | Processes per specific tier config. | Adds prompt retention or model improvement reuse. | Unexpected storage, out-of-purpose training. |
| Export API | Reports completion only. | Also returns Support notes and AI scores. | Wrong-recipient exposure / lack of minimization. |
| Retention | Purges temp copies on schedule. | Extends log and backup retention. | Data persist longer than expected. |
| Access policy | Per-ticket support. | Enables broad vendor admin access. | Excess permissions, multi-subject exposure risk. |

**Without changing the vendor's name**, a service can become a **different processing activity**. Conversely, a patch release fixing bugs without touching personal data can follow a lightweight, evidence-backed path rather than a full review cycle.

## 3. Distinguish “Service Change,” “Data Processing Change,” and “Incident”

| Concept | Focus | Example | Workflow Triggered |
| --- | --- | --- | --- |
| **Service change** | Altering features, infra, versions, configs, or vendor. | SDK v3 → v4, endpoint migration. | Change management and service testing. |
| **Processing change** | Altering data, purposes, recipients, processing means, retention, or rights. | Adding IP, AI analytics, subprocessors. | Relevant privacy/legal/data-flow review. |
| **Contractual change** | Altering commitments or terms between parties. | Notice windows, rights assistance, processing terms. | Legal/procurement/owner review. |
| **Security change** | Altering controls or security risks. | Dropping component encryption, changing IAM, altering log settings. | Security assessment and testing. |
| **Incident** | Unwanted or suspected event impacting data protection. | Discovering vendor sent profiles to an out-of-scope endpoint. | Incident response and statutory duty assessment. |

One event can **span multiple categories**: a vendor SDK upgrade (service change) routing data to a new subprocessor (processing/contractual change) that already ran out of scope may require **incident assessment**—not merely “rolling back the config.”

**Do not automatically label every change a violation.** What matters is a workflow to determine **what actually happened**, why, which data were affected, and whether continuing is permitted.

## 4. Baseline: You Must Know the Approved State

You cannot tell whether “something material changed” without a **current baseline**. Record baselines **by processing activity**, not merely by SaaS product name.

### Minimum Baseline

| Information Group | What to Record | Hypothetical Example |
| --- | --- | --- |
| **Service/contract** | Name, Owner, contract ID, term, version. | Email delivery provider v2. |
| **Processing activity/purpose** | Feature, purpose, reuse limits. | Send account/enrolled-course notifications. |
| **Data subjects** | Who is affected? | B2C learners, B2B program learners. |
| **Data fields/categories** | Field names, data types, sensitivity. | Target email, template, course deadline. |
| **Data origin** | Source system, trust level, transformation path. | Notification Service. |
| **Recipients & legal roles** | Primary, secondary recipients, roles per activity. | Assessed vendor and subprocessors. |
| **Locations/transfers** | Processing/storage locations, regions, remote access if relevant. | Vetted infrastructure region. |
| **Access/security** | Service principal, scope, transit/storage protection, audit. | Notification-send-only API key. |
| **Retention/deletion** | Live data, logs, queues, backups, termination rules. | Per approved schedule and contract. |
| **Rights/incidents** | Deletion/rectification/access support, contacts, breach notice. | Privacy contact and escalation. |
| **Evidence** | Docs, tests, DPA/assessments, policies, verification dates. | Change record and payload schema. |

**Baselines must rest on evidenced facts.** A contract clause saying “collects no extra data” is inadequate if the SDK is live-transmitting extra IPs, URLs, or device identifiers.

## 5. Changes That Are Small in Code Yet Large in Privacy

Pull request line count never reflects impact on data subjects.

### Group 1 — Data Changes

- Collecting new identifiers, location, access timestamps, behavioral telemetry.
- Adding **inferred data, AI scores**, embeddings, or learner labels.
- Joining data from new sources: CRM, HR, tickets, payments, third-party systems.
- Changing identity resolution: email matching, account linking, cross-tenant joins.
- Shifting from aggregates to **raw per-user events**.

### Group 2 — Purpose and Usage Changes

- Repurposing security logs to measure staff productivity.
- Feeding support ticket text into model training.
- Shifting from assigned-course reminders to marketing targeting.
- Enabling automated decision-making or sharing inferred scores with managers.

### Group 3 — Recipient and Location Changes

- Vendor engaging additional subprocessors.
- Adding storage, remote support, processing routes, or backup systems.
- Integrating new partners or allowing vendor proprietary data use.
- Expanding admin access, vendor support teams, or report recipients.

### Group 4 — Lifecycle and Safeguard Changes

- Extending log retention, altering deletion logic, lengthening backups.
- Weakening encryption, changing key custody, or shifting log ownership.
- Altering rectification/erasure/subject-rights workflows.
- Changing transport, authentication, auditing, or export mechanisms.

**Groups often overlap.** One SDK release can simultaneously add fields, a new recipient, and longer retention.

## 6. Classify Impact by Reality, Not “Minor Release” Labels

A vendor calling an update a *patch*, *minor*, or *backward compatible* release describes only a **technical compatibility angle**. For privacy, examine **what changed in personal data processing**.

| Illustrative Tier | Example Conditions | Handling Direction |
| --- | --- | --- |
| **A — No data processing change** | UI/resource fix; payloads/recipients/retention/roles evidenced unchanged. | Normal engineering flow; brief decision log and regression tests. |
| **B — Bounded-scope change** | Endpoint switch with data types, regions, recipients, and purposes confirmed unchanged. | Owner + Tech/Privacy check scope per risk matrix; verify contracts. |
| **C — Privacy-relevant change** | Adds events, fields, subprocessors, storage regions, retention, or permissions. | Data/Privacy/Security/Legal review before enabling. |
| **D — High impact / unclear conditions** | Sensitive data, AI evaluating individuals, B2B/B2C mixing, broad access, unverified transfers. | Block enabling until deep review and mandatory conditions pass. |
| **E — Active out-of-scope processing / suspected incident** | New flow already running unreviewed; data sent to wrong recipient. | Isolate/contain per workflow; incident review alongside change review. |

**This is an illustrative internal classification, not a statutory risk tier.** Never file a change under “A” merely because a vendor claimed “no customer impact”; require appropriate verification data.

### Key Boundaries

- **Change impact** differs from **processing eligibility**: even at low operational risk, mandatory statutory conditions still apply.
- **No new PII** does not guarantee no change: shifting **recipient, purpose, or retention** for existing data can still be material.
- **No new client events** does not prove the vendor changed nothing: backend processing or subprocessors may change invisibly to clients.

## 7. Change Detection Sources: Never Depend on One Notification Channel

| Signal Source | Good at Detecting | Known Limitations |
| --- | --- | --- |
| **Official vendor notices** | Subprocessors, terms, regions, policies, rollout dates. | May arrive late, lack detail, or hit unmonitored inboxes. |
| **Release notes/changelogs** | SDK/API changes, features, defaults, breaking changes. | Often omit data flows or legal roles. |
| **Dependency lockfiles/SBOMs** | SDK version bumps, libraries, transitive packages. | Do not show which fields go to whom. |
| **Network/payload inspection** | Actual fields/endpoints/recipients from apps or services. | Cannot see all vendor backend processing. |
| **Cloud configs/regions** | Regions, IAM, logging, buckets, exports. | Do not prove contracts or legal conditions. |
| **Contract/DPA change feeds** | Terms, obligations, retention, subprocessor lists. | New docs do not prove production configs match. |
| **Procurement/vendor inventory** | Supplier switches or new service engagements. | Misses shadow SaaS or corporate card purchases. |
| **Privacy request/incident feedback** | Deletion blocks, rights gaps, retention, misdeliveries. | Usually surfaces only after impact occurs. |
| **Data catalog/lineage** | Producers/consumers, schemas, new copies. | Depends on metadata and telemetry quality. |
| **Customer-facing notices** | Updated disclosures, purposes, published terms. | Text can drift from live processing without checks. |

**Official channels and technical checks complement each other.** Packet capture cannot replace vendor subprocessor notices, and a “fully compliant” email cannot replace testing live SDK payloads.

## 8. Assign Owners and Change Notice Intake

A common failure occurs when vendor emails go to a contract signer who switched departments while engineers bump SDKs unaware of where data flow.

### Roles to Connect

- **Business/Service Owner:** confirms whether the service remains needed, purposes, and business impact.
- **Data Owner:** accountable for data scope, necessity, and recipients under organizational governance.
- **Engineering/Integration Owner:** knows versions, flows, SDKs/APIs, and technical change points.
- **Security:** evaluates permissions, security controls, and response readiness.
- **Privacy/Legal:** reviews legal roles, purposes, notices, sharing conditions, transfers, and PIA/DPIA.
- **Procurement/Vendor Manager:** manages contracts, suppliers, and vendor/subprocessor notices.
- **Operations/Support:** monitors incidents and impact on users/rights.
- **Authorized Approver:** decides enablement, suspension, or replacement within approval scope.

### Designing Notice Intake

1. Use **shared team queues** with backup owners instead of single personal emails.
2. Track **vendor channels**: portals, email, webhooks, release feeds, subprocessor pages, contract notices.
3. Bind notices to **service IDs and processing activity IDs**, not merely brand names.
4. Open a **ticket/change record** with receipt date, proposed effective date, change category, and owner.
5. Where data are insufficient, send **clarification requests** rather than closing as “received.”
6. Alert when **effective dates approach with mandatory blockers open**.
7. Check whether the **vendor deployed ahead of schedule**, not just the notice date.

**Reading an email is not approving a change.** Each step requires its own status and accountable person.

## 9. Lifecycle Diagram of a Processor Change

~~~mermaid
flowchart TD
    A["Vendor notice / SDK diff / scan / audit / incident"] --> B["Create change record; link service + activity baseline"]
    B --> C["Compare data types, purposes, recipients, locations, rights, retention"]
    C --> D{"Already active out of scope or suspected incident?"}
    D -->|"Yes"| E["Containment + Security/Privacy incident review"]
    D -->|"No"| F{"Affects personal data processing?"}
    F -->|"No, evidenced"| G["Log low-impact decision + technical tests"]
    F -->|"Yes or unclear"| H["Data/Privacy/Legal/Security risk-based review"]
    H --> I{"Conditions and controls met?"}
    I -->|"Not yet"| J["Block activation / gather facts / redesign or switch vendor"]
    I -->|"Yes"| K["Approve with scope; update contract + data flow"]
    K --> L["Deploy per change/release plan"]
    G --> L
    L --> M["Reconcile payloads/recipients/regions/retention and rights"]
    M --> N{"Matches new baseline?"}
    N -->|"No"| E
    N -->|"Yes"| O["Close change, archive evidence, continue monitoring"]
    J --> H
    E --> P["Remediate and re-assess before continuing"]
~~~

The crux is **separating “unknown” from “safe.”** If subprocessor, retention, or data-usage facts are missing, never mark PASS simply because the vendor hasn't replied.

## 10. Tracking Subprocessors: A Dynamic List, Not a Static Annex

In legal frameworks using the concept, a **subprocessor** is an entity engaged by a processor to process data on the controller's behalf within the processing chain. Each entity's role must be verified by **activity and law**, never guessed from the label “subcontractor.”

### Fields to Track for a New Subprocessor

| Field | Why It Matters |
| --- | --- |
| Legal entity/function | Identifies actual recipient and performed service. |
| Task and purpose | Does the new party handle email routing, logs, support, or AI training? |
| Data categories | Personal or sensitive data, employee or children's data? |
| Processing/access locations | Alters storage places or statutory transfer risks? |
| Retention/backups | How long new copies persist; deletion supported? |
| Onward subprocessors | Multi-tier chain and further subcontracting rights? |
| Security/rights | Required controls, breach risks, incident contacts? |
| Effective date | When data actually begin traversing the new party? |
| Notice/approval/objection mechanism | What duties do contracts and laws impose? |
| Replacement/exit plan | Valid options if conditions are unmet? |

### Legal Overstatements to Avoid

Some legal regimes/contracts **impose specific conditions when engaging subprocessors**, yet never state “every subprocessor change requires every data subject's signed consent” or “post-deployment notice always suffices.” **Approval or objection rights, deadlines, and consequences depend on actual contracts and laws**; the party entitled to notice may be the upstream organization rather than learners directly.

## 11. Changes in Processing, Storage, and Remote Access Locations

A vendor can spin up new infrastructure without changing API URLs. Verify:

- **Primary data region** and failover/backup regions.
- **Log/telemetry processing regions**, which may differ from primary storage.
- Which fields **remote support subcontractors** can access.
- Whether **failover/disaster recovery** shifts data across borders.
- Where **cache, queue, observability, and AI inference** copies live.
- **Cross-border transfer conditions** under applicable law.
- Actual safeguards, recipients, and matching contract clauses.

**Never equate “data stored in region X” with “nobody outside X can access them.”** Remote support, log pipelines, or subcontractors can create contexts requiring assessment. Conversely, never label every cross-border packet a transfer under identical rules; legal leads must inspect exact definitions and facts.

## 12. Purpose Changes and AI Data Usage

This change group is easily overlooked if monitoring checks only **API compatibility**.

### Mandatory Questions Before Enabling an AI Feature

1. Which data enter **prompts, context, retrieval, embeddings, or training datasets**?
2. Can the provider use inputs/outputs to **improve models or for proprietary purposes**?
3. Do **human reviewers** or subcontractors view content?
4. How long are records/embeddings kept, backed up, and how deleted?
5. Do outputs carry identifiers or create **inferences on learner capability/behavior**?
6. Are data used for a **purpose different** from initial collection?
7. Do **legal bases, transparency, choices, and individual rights** change under law?
8. Are output recipients learners themselves, Support, or **enterprise managers/HR**?
9. If models/AI providers change, are **lineage, consistency, reliability, and rectification** affected?
10. Is a **risk assessment / PIA / DPIA** required prior to deployment?

**Example:** shifting from “remind learners to finish lessons” to “predict dropout risk and send scores to HR” is a major shift in **purpose, derived data, recipients, and potential harm**, even if the vendor only added one JSON field.

## 13. Retention, Backup, and Deletion Changes

Retention rarely surfaces in API signatures yet governs **how long data survive** and remain exposed.

| Change Point | Impact to Examine | Evidence to Request |
| --- | --- | --- |
| Vendor extends raw event TTL. | Behavioral data survive past needed purpose. | Updated policy, config, effective date. |
| Logs forwarded to secondary system. | Creates uninventoried copies. | Flows, access, retention, deletion rights. |
| Backup policy changes. | Deleted data risk resurrecting on restore. | TTL/restore policy and post-restore replay controls. |
| Queue/DLQ retries altered. | Error payloads held too long. | Permissions, TTL, purge, DLQ monitoring. |
| Deletion/rectification response changed. | DSARs may falsely report complete. | API/workflow and completion evidence. |
| Service end / migration. | Data linger on legacy systems. | Exit plan, exports, deletion/restriction confirmations. |

**Never promise “everywhere, instant” deletion when valid exceptions or scheduled backup lifecycles apply.** Be transparent about scopes, timelines, and storage conditions—while never using backups as an excuse to hold active data indefinitely.

## 14. Security and IAM Changes at Vendors

Security shifts affect privacy even when zero fields are added.

### Signals to Watch

- Granting/revoking admin roles, vendor support roles, and **remote access mechanisms**.
- Changes to MFA, sessions, API keys, scopes, or shared credentials.
- Changes in encryption, key management, secret rotation, or infra isolation.
- Changes to logs/audits, SIEM, observability, and viewer scope.
- Changes to file protections, signed links, exports, and public buckets.
- Changes to incident notification workflows, coordination SLAs, or emergency contacts.
- Changes in subcontractor operations and audit controls.

For example, email delivery keeps running smoothly while the vendor grants **read-only access across all customer profiles** to a new support team. This changes access and recipient exposure—evaluate **need-to-know and data risk** rather than dismissing it because “read-only cannot edit.”

## 15. SDKs/APIs and Default Settings: Catching Changes at Integration Points

Upgrading a library can **alter actual transmitted data** even when API responses stay identical.

### Change Patterns to Inspect

| Component | Change Pattern | Potential Privacy Impact |
| --- | --- | --- |
| Analytics SDK | Enables auto-capture for screen views, clicks, or device data. | Out-of-purpose behavioral collection. |
| API request | Adds metadata headers, IPs, user agents, external account IDs. | Expands disclosed fields. |
| API response | Returns extra raw identifiers or AI scores. | Receivers see more than needed scope. |
| Webhooks | Adds events with new subject identifiers. | Downstream recipients get unexpected data. |
| Retry/logging | Logs full payloads into dead-letter queues or observability. | Creates copies lacking proper retention/access. |
| Default settings | Flips `share_usage_for_improvement` from off to on. | Vendor reuses data for new purposes. |
| Export/import | Shifts from aggregates to per-user records. | Re-identification and out-of-scope sharing risk. |
| Authentication | Switches scoped JWTs to shared API keys. | Broad permissions, untraceable actors. |
| Cache/cookies | Adds persistent identifiers or client storage. | Tracking, retention, and transparency affected. |

### Pre-Upgrade Regression Tests

1. Record **before/after versions**, configs, and relevant release notes.
2. Run **synthetic test suites**, including B2C/B2B learners and accounts declining optional activities where relevant.
3. Inspect **request payloads, headers, endpoints, and responses** against allowlists.
4. Check whether events changed **recipients, firing timing, sensitive fields**, or URLs containing IDs.
5. Test errors, retries, DLQs, logs, and **choice withdrawal** where consent applies.
6. Reconcile against vendor notices on **subprocessors, regions, and retention**.
7. If material changes occur, update data flows, notices, contracts, and risk assessments **prior to release** as required.
8. Post-deploy, monitor **drift**: new endpoints/fields, permission errors, unexpected transfers.

**Never dump real user profiles into uncontrolled packet-inspection tools just to hunt PII.** Use synthetic/mock data, properly permissioned environments, and bounded logs.

## 16. Contracts/DPAs: Track Change Rights and Notice Duties Too

Data processing agreements (**DPAs** in relevant contexts) and service contracts often specify purposes, instructions, safeguards, subprocessors, rights assistance, incidents, and termination terms. Exact clauses depend on law, relationship type, and negotiation.

### Operational Terms to Extract into Tracking Systems

| Clause Group | Operational Questions |
| --- | --- |
| **Scope and purpose** | For which activities may the vendor use data? Are proprietary uses banned? |
| **Service changes** | When features/paths shift, who notifies whom and via which channel? |
| **Subprocessors** | What are approval, notice, objection, and liability rules under law/contract? |
| **Region changes** | Is prior assessment or advance notice required? |
| **Safeguards** | When controls weaken/change, are review, evidence, or audit rights triggered? |
| **Duration/retention** | Can retention and deletion be altered unilaterally? |
| **Subject rights** | How does the vendor help locate, rectify, erase, export, or restrict? |
| **Incidents** | Who notifies whom, when, with what data; coordination process? |
| **Audits/evidence** | Inspection rights, assessment reports, remediation tracking? |
| **Termination/migration** | Data export/return, deletion confirmation, transition windows? |

**Never invent a “standard 30-day notice period” for all contracts.** Actual deadlines depend on agreed terms and statutory duties; urgent changes may demand faster action based on risk or deployment timing.

### Legal Evidence vs. Technical Evidence

- **Legal evidence:** effective contracts, annexes, notices, role assessments, approval decisions.
- **Technical evidence:** configs, test payloads, SDK versions, endpoints/regions, access grants, log schemas, deletion outcomes.
- **Operational evidence:** accountable owners, vendor response times, rollout plans, incident records, post-fix statuses.

No single evidence group replaces the others: **contracts do not prove SDKs comply**, and **network tests do not prove statutory processing grounds**.

## 17. Notice, Response, and Objection Mechanisms

For certain changes, contracts or laws require **notification, a review window, objection, or approval**. Governance workflows must match actual terms rather than guesswork.

### Useful Tracking States

1. `NOTICE_RECEIVED` — notice arrived; **not yet assessed**.
2. `FACTS_REQUESTED` — vendor asked for descriptions, flows, fields, recipients, locations, or dates.
3. `REVIEW_IN_PROGRESS` — Data, Security, Privacy/Legal, and stakeholders reviewing.
4. `CONDITIONAL_APPROVAL` — permitted once specific prerequisites finish pre-activation.
5. `APPROVED` — approved strictly within stated **scope/version**.
6. `OBJECTED` — formally objected per applicable mechanism; resolution needed.
7. `BLOCKED` — withheld due to missing conditions or unacceptable risk.
8. `DEPLOYED_PENDING_VERIFICATION` — deployed; runtime payloads/regions/permissions still awaiting proof.
9. `VERIFIED_CLOSED` — reconciled in practice and evidence archived.
10. `UNAUTHORIZED_CHANGE_ESCALATED` — unapproved live change discovered; potential incident.

**Never treat “objection sent” as confirming the vendor halted processing.** Verify outcomes under contract, live configs, and effective dates.

### When Vendors Give Advance Notice Without Sufficient Detail

“We are enhancing our observability platform” fails to answer **which data go out, where, who views them, for what purpose, retention, and what changes from baseline**. Open a clarification request and triage by risk. Where mandatory facts remain missing, do not enable the new flow.

## 18. Change Approvals Must Bind Scope—Never Blanket-Approve a Vendor

A company-wide “Vendor X — APPROVED” status easily gets misread as permission for **all future features, data, and subcontractors**. Good approvals bind **service, activity, version, data categories, recipients, conditions, and timeframe**.

### Illustrative Table

| Request | Eligible Within Scope | Out of Scope Needing Fresh Review |
| --- | --- | --- |
| Send confirmation email. | Target email, approved template, needed delivery state. | Detailed click tracking and marketing behavioral profiling. |
| Host Learning DB. | Storing active-activity data in vetted region/contract. | Copies for AI training or broadened access. |
| B2B completion reports. | Assigned-course status per tenant/program. | B2C courses, private tickets, or AI scores sent to HR. |
| Chat support tool. | Tickets sent per support workflow. | Unvetted model improvement reuse of ticket text. |
| Anti-fraud service. | Fields strictly needed against abuse per vetted activity. | Behavioral data cross-sold or employee profiling. |

**An active approval whose scope is exceeded does not validate the new behavior.** Set **change triggers** forcing review whenever fields, purposes, recipients, or infrastructure shift.

## 19. Changes Already Active Before Detection

A vendor may flip a remote feature flag or update default policies before LearnHub sees any notice. Never write retroactive `APPROVED` entries just to clean up metrics.

### Practical Response Workflow

1. **Verify facts**: what changed, since when, which data traversed, and which config applies.
2. **Isolate impact where feasible**: disable features, block endpoints, scope tokens, pause events per authority.
3. **Preserve needed evidence**: network diffs, schemas, configs, notice timestamps, vendor replies.
4. **Coordinate Security/Privacy/Legal**: check for out-of-condition processing, unauthorized disclosure, incidents, or specific duties.
5. **Analyze subjects/recipients/downstream**: B2C, B2B, employees, children, or heightened-protection data.
6. **Remediate**: adjust configs, require vendor copy handling, change flows or vendors as needed.
7. **Re-evaluate continuation**: keep or drop the feature on full merits, never merely because “it already ran for a month.”
8. **Post-mortem**: tighten drift detection, contracts, release gates, and notice intake.

### Do Not Confuse Incidents with Acceptable Changes

Some cases require breach reporting/remediation as incidents; some are governance misses fixable through change workflows; others are lawful activities where baseline documentation lagged. **Decide using evidence and applicable law**, never hiding behind “service update” labels to skip investigation.

## 20. Emergency Changes to Protect Services

Critical vendor security patches may need rapid deployment to curb harm. Change governance needs an **emergency path** without turning into a permanent loophole.

### Principles

- Weigh **urgency and delay risk** against change-driven data risk.
- Perform minimum key checks: **does this add recipients, fields, regions, or purposes?**
- Bound activation scope and temporary permissions; prepare rollbacks where suitable.
- Log rationale, actors, decisions, and authorized approvers.
- When urgent threats block full pre-review, **conduct post-implementation review per defined SLA**, never auto-declaring “approved in all respects.”
- Never use emergency paths to bypass **non-waivable statutory requirements**.
- Address learner and downstream impacts promptly if misrouted data occur.

**“Emergency” does not allow collecting arbitrary data.** A cryptographic library patch should not simultaneously turn on out-of-purpose behavioral analytics when controllable alternatives exist.

## 21. Changes Across Supply Chains: Continuous Data-Flow Mapping

Even a simple email service spans components: API gateway, queues, dispatch engines, analytics, logs, support, and backups. When one piece shifts, data can reach a **new recipient**.

~~~mermaid
flowchart LR
    A["LearnHub Notification Service"] --> B["Primary email processor"]
    B --> C["Delivery infrastructure"]
    B --> D["Log and observability subprocessors"]
    B --> E["Support access and troubleshooting"]
    D --> F["Regional processing/storage"]
    B --> G["Bounce and unsubscribe events"]
    G --> A
    C --> H["Learners"]
    F --> I["Retention/rights workflow"]
    E --> I
~~~

### Each Link Requires Metadata

- **What data:** emails, templates, events, IPs, timestamps, sensitive fields if any.
- **What purpose:** mail delivery, error diagnostics, or behavioral analytics?
- **Who receives:** legal entity, function, tier in processor chain?
- **Processing/access locations:** region and remote support permissions.
- **Retention:** originals, logs, queues, backups, derived data.
- **Rights and duties:** who handles rectification/deletion, subject rights, incidents.
- **Version:** diff from which baseline and approval status.
- **Evidence:** tests, DPA/contracts, notices, configs, post-checks.

**Never draw just one box labeled Vendor X.** When a service alters its processor chain, trace **which exact data paths changed** and their impact on individuals and recipients.

## 22. Enforcing Privacy by Design in Release Pipelines

**Goal:** an SDK/API upgrade or config edit triggers proportionate review **before reaching production**, without relying on managers' memory.

### Stage-by-Stage Controls

| Stage | Potential Controls | Evidence |
| --- | --- | --- |
| **Design/change request** | Declare data/recipient/purpose/region/retention diff. | Change record linked to baseline. |
| **Dependency review** | Detect new SDKs/versions, release notes, added permissions. | Lockfile diff, dependency report. |
| **Build/test** | Payload contract tests, event allowlists, tenant scope, negative tests. | CI results, schema diffs. |
| **Security/privacy review** | Check legal conditions, vendors/subprocessors, user harm. | Scoped decision, open items. |
| **Pre-release gate** | Block flows missing mandatory conditions; feature flags where fit. | Gate decision and Owner. |
| **Canary/deploy** | Check live endpoints, payloads, configs, and regions. | Data-minimized telemetry, config snapshot. |
| **Post-release** | Compare live data flows, drift detection, rights, and retention. | Reconciliation and closed ticket. |
| **Rollback/offboarding** | Stop sending data and clean up copies/permissions as needed. | Rollback state and downstream confirmation. |

### Do Not Trigger Solely on the Keyword “Vendor”

A PR might merely flip `auto_track: false` to `true` or enable a remote feature flag. No new vendor name appears, yet **collected data and purposes change**. Combine **service-linked inventories** with config controls and data contracts.

## 23. Data Subject Rights When Vendors Change

Governance leads must ensure adding processors or switching services **does not break rights execution** under applicable law.

### Scenarios

- New vendor buffers data in queues lacking per-subject deletion APIs.
- New AI service builds learner-linked embeddings unaware of source rectification workflows.
- Platform switches email subprocessors and fails to sync marketing opt-out restrictions.
- CRM migration drops consent provenance and withdrawal records.
- Terminated vendor retains copies inside backups or support sandboxes.
- B2B dashboards serve cached old-vendor data showing uncorrected progress.

### Verification Questions

1. Can we **locate** an individual's data everywhere required?
2. Can **rectification/erasure/restriction/access** execute within law and contract scope?
3. Where valid retention exceptions apply, is **restricted data isolated** from routine processing?
4. Are **derived data or AI outputs** identified and handled in rights workflows when relevant?
5. Do logs/receipts confirm execution without storing unneeded raw profiles?
6. After migration or vendor swap, were **rights workflows tested end-to-end**?

**“Vendor supports DSAR” in a brochure is insufficient.** Test APIs/workflows, latency, errors, pending states, and reconciliation.

## 24. Contract Changes, Vendor Switches, and Service Retirement

Retiring a vendor is also a **data-impacting service change**. Risks lie in both the **new service** and **residual data at the old service**.

### Lifecycle Exit/Migration Checklist

1. Identify data needed for **service continuity** versus data unneeded to migrate.
2. Verify **bases/purposes and the new recipient**—do not blindly migrate all history.
3. Verify export formats, IDs, tenant links, provenance, and **prevent merging wrong accounts**.
4. Protect transit, service account permissions, and credentials during parallel runs.
5. Reconcile migration: completeness, accuracy, sensitive data, AI outputs, and retention.
6. Update **notices/agreements/roles** as needed prior to live switch.
7. Run end-to-end tests: **login, B2B reporting, deletion/rectification rights, incident support**.
8. Revoke old vendor API keys, service tokens, webhooks, export URLs, and support access.
9. Handle **logs, backups, DLQs, and copies at the old vendor** per valid obligations/exceptions.
10. Reconcile evidence of stopped flows and data handling—never claim full deletion from one ticket.

**Never treat “stopped paying invoices” as proof data vanished.** Equally, never destroy evidence or legally required records arbitrarily; enforce proper conditions and procedures.

## 25. Sample YAML Baseline Record for a Monitored Service

This template illustrates a **service registry + processing baseline**; `PENDING` tags must be resolved via workflow and hold no automatic approval.

~~~yaml
service_id: LEARNHUB_EMAIL_DELIVERY
service_name: SECURITY_DATA_PROTECTION_PRIVACY
operational_vendor: example_delivery_provider
governance_status: BASELINE_REQUIRES_CONTEXT_REVIEW
owners:
  business: notification_product_owner
  technical: notification_engineering_owner
  data: learning_data_owner
  privacy: privacy_review_queue
  security: security_review_queue
processing_activities:
  - id: ACCOUNT_SERVICE_MESSAGES
    purpose: deliver_service_notifications_to_verified_recipients
    subjects: [registered_learners]
    allowed_fields:
      - destination_reference
      - template_id
      - service_event_reference
      - due_date_if_needed
    excluded_fields:
      - support_free_text
      - detailed_exam_answers
      - ai_dropout_risk_score
      - raw_device_location
    privacy_legal_review: PENDING_APPLICABLE_LAW_REVIEW
recipient_chain:
  primary_role_assessment: PENDING
  subprocessor_register_ref: VENDOR_SUBPROCESSOR_REGISTER
  processing_locations_ref: APPROVED_LOCATIONS_TO_BE_CONFIRMED
technology:
  sdk_version: v2
  api_schema_version: notification_payload_v1
  config_ref: notification_policy_v1
  new_field_default: DENY_UNTIL_REVIEWED
security:
  service_principal_ref: NOTIFICATION_SENDER
  privilege_scope: send_approved_notification
  audit_raw_payloads: false
lifecycle:
  retention_policy_ref: PENDING_APPROVAL
  deletion_and_rights_workflow: PRIVACY_REQUESTS
  offboarding_plan_ref: PENDING
change_monitoring:
  notification_route: vendor_change_team_queue
  release_feed: tracked_by_integration_owner
  dependency_source: lockfile_and_release_diff
  runtime_payload_check: field_and_endpoint_allowlist
  mandatory_review_on:
    - new_recipient_or_subprocessor
    - new_data_category
    - new_processing_purpose
    - new_processing_location
    - retention_or_deletion_change
    - ai_or_profiling_usage
    - security_access_change
    - transfer_or_contract_change
release_gate: BLOCK_WHEN_REQUIRED_CONDITIONS_OPEN
~~~

### How to Read This Properly

- `service_id` identifies the **service in the inventory**, not specific processing activities.
- `sdk_version` and `api_schema_version` detect drift, yet vendors can change **backends** without changing either.
- `new_field_default` expresses **deny-by-default**, which must be enforced in request serializers and event pipelines.
- `processing_locations_ref`, `retention_policy_ref`, and `PENDING` require concrete decisions, not proof of approval.
- `release_gate` works only when hooked into actual conditions and tests, not as static YAML text.

## 26. Sample JSON for a Change Request

Notices/changes can be normalized into structured records linked to source documents and evidence.

~~~json
{
  "change_ref": "VCH-2026-018",
  "service_id": "LEARNHUB_EMAIL_DELIVERY",
  "source": "VENDOR_NOTICE_AND_SDK_DIFF",
  "detected_at": "2026-11-30T03:00:00Z",
  "proposed_effective_at": "2026-12-10T00:00:00Z",
  "before_version": "v2",
  "after_version": "v3",
  "change_categories": [
    "NEW_TELEMETRY_FIELDS",
    "NEW_SUBPROCESSOR"
  ],
  "changed_fields": [
    "device_identifier",
    "raw_page_url"
  ],
  "recipient_diff": [
    "new_observability_subprocessor"
  ],
  "processing_location_review": "PENDING",
  "purpose_review": "PENDING",
  "privacy_legal_review": "PENDING",
  "risk_triage": "PRIVACY_RELEVANT",
  "decision": "BLOCK_PENDING_REVIEW",
  "technical_owner": "notification_engineering_owner",
  "evidence_refs": [
    "CHANGE_NOTICE_REFERENCE",
    "PAYLOAD_DIFF_REFERENCE"
  ]
}
~~~

Values are **hypothetical**, not real vendor data. Timestamps are illustrative only. This record **contains no personal payloads**; detailed evidence requires appropriate permissions and retention.

### Why Track Before–After State?

Recording only “upgraded to SDK v3” hides whether the new version altered **collection and disclosure conditions** versus the approved build. Structured diffs separate **minor code patches** from **material processing shifts**.

## 27. Change Gate Pseudocode: Conditional Decisions

~~~text
function evaluateVendorServiceChange(serviceId, change):
    baseline = approvedServiceBaseline(serviceId)
    if baseline is null:
        return BLOCK("MISSING_APPROVED_BASELINE")

    diff = comparePrivacyRelevantDimensions(
        before=baseline,
        after=change.proposedServiceState,
        dimensions=[
            "data_categories",
            "processing_purposes",
            "recipient_chain",
            "subprocessors",
            "processing_locations",
            "access_roles",
            "security_controls",
            "retention",
            "rights_support",
            "ai_usage",
            "contractual_obligations"
        ]
    )

    if change.detectedAlreadyActiveOutsideApproval:
        openIncidentAssessment(change, diff)
        applyAppropriateContainment(serviceId, change)
        return BLOCK("UNREVIEWED_ACTIVE_CHANGE")

    if diff.hasUnknownRequiredFacts:
        requestFactsFromVendor(diff.missingFacts)
        return BLOCK("INSUFFICIENT_INFORMATION")

    if diff.isNonProcessingChangeWithEvidence:
        return ALLOW_WITH_VALIDATION("NO_PRIVACY_MATERIAL_DIFF")

    risk = performContextualRiskReview(diff)
    if risk.requiresLegalPrivacyAssessment:
        if not legalPrivacyConditionsConfirmed(change):
            return BLOCK("LEGAL_PRIVACY_REVIEW_OPEN")

    if risk.requiresSecurityReview and not securityControlsVerified(change):
        return BLOCK("SECURITY_CONTROLS_OPEN")

    if risk.requiresRightsOrRetentionUpdate:
        if not downstreamRightsAndRetentionTested(change):
            return BLOCK("LIFECYCLE_CONTROLS_OPEN")

    if not actualPayloadAndRecipientTestsPass(change):
        return BLOCK("DATA_FLOW_DIFF_TEST_FAILED")

    recordScopedDecision(
        serviceId=serviceId,
        changeRef=change.ref,
        approvedVersion=change.targetVersion,
        reviewedDataFlows=diff,
        evidenceRefs=change.evidenceRefs,
        decision="APPROVED_FOR_SCOPED_RELEASE"
    )
    return ALLOW_WITH_POST_DEPLOY_VERIFICATION()
~~~

**This pseudocode models decision logic, not legal logic or production code.** Real systems must implement **authorized approvers, race-condition handling, feature flags, rollbacks, dependency graphs, multi-tenant tests, emergency paths, and audit-log protection**. In practice, many changes cannot be auto-approved by code; `ALLOW` applies only once authorized human/governance conditions are met.

## 28. Post-Deployment Verification: Checking What Actually Changed

A release approved on paper can still **be misconfigured at runtime**. Post-checks must inspect observable evidence.

| Check | Signal to Verify | What Must Not Be Assumed |
| --- | --- | --- |
| **Data payload** | Transmitted fields/IDs match allowlist. | Having a schema file guarantees the wire matches. |
| **Endpoint/recipient** | Zero unapproved destinations/hosts appear. | One primary domain means zero backend subprocessors. |
| **SDK/config version** | Deployed versions and feature flags match approved change. | Matching version means processing stayed unchanged. |
| **Tenant/program scope** | B2B/B2C data stay isolated. | Correct UI rendering suffices. |
| **Retention** | Queues/logs/objects/backups match required config/conditions. | Calling a delete API cleared every layer. |
| **Rights workflow** | Access/rectification/deletion/restriction run end-to-end where touched. | Vendor brochure claiming rights support suffices. |
| **Security/IAM** | Service accounts hold exact scope; old tokens/roles cleared. | Read-only is always harmless. |
| **Incident/rollback** | Flows can isolate or halt if drift appears. | App code rollback deletes already-sent vendor data. |

### Post-Release Monitoring Cannot Be One-Off

Vendors can flip **remote feature flags** or swap subprocessors post-deploy. Maintain **risk-based continuous monitoring**: release feeds, permission/region checks, periodic inventory reconciliation, payload drift alerts, and user rights telemetry.

## 29. Assess Impact on Individuals, Not Just SLAs

A service change can **keep uptime flat** while increasing privacy harm to learners. Assess risk from the **data subject's perspective**, not solely service KPIs.

### Hypothetical Harm Matrix

| Change | Potential Harm | Risk-Reduction Questions |
| --- | --- | --- |
| Adding granular behavioral tracking. | Over-tracking, unexpected profiling. | Can fields be dropped or aggregated? |
| Changing log subprocessor carrying IPs. | More recipients/access paths, higher identification risk. | Are raw logs needed vs. correlation IDs; who reads and TTL? |
| Including AI scores in B2B reports. | Mislabeling harming training/employment prospects. | Legal basis, necessity, recipients, use limits, rectification? |
| Using email and learning history for ads. | Out-of-purpose use violating expectations. | Distinct purpose/basis, statutory notice/choice? |
| Matching accounts solely by email. | Merging B2C/B2B data; misdelivering reports. | Reliable identity mapping, scoping, rollback? |
| Extending vendor retention. | Amplifies breach impact and obstructs rights. | Can TTL shorten, old copies purge, deletion test? |
| Changing vendor support workflow. | New staff viewing sensitive tickets needlessly. | Ticket scoping, JIT, audits, subprocessor controls? |
| Moving data region. | Alters transfer conditions, access, backups, and rights. | Law/contract permissibility, safeguards, user notices? |

### When Deeper Privacy/PIA/DPIA Review Triggers

Signals include heightened-protection categories under law, children if present, significant profiling/inference, employment contexts, large-scale monitoring, linking identifying sources, sharing with parties holding power over individuals, new recipients/legal bases, or transfers under different conditions.

**PIA** is a general privacy impact assessment; **DPIA** is a conditional statutory concept/duty in certain regimes. Never declare “no DPIA needed” solely because the vendor holds a security certificate or the change was one commit.

## 30. Distinguishing Party Roles When Services Change

In legal regimes using **controller/processor** concepts, status depends on **who actually determines purposes and means of processing**.

### One Vendor Can Shift Roles by Activity

| Hypothetical Activity | Verification Needed | Why the Change Matters |
| --- | --- | --- |
| Sending mail strictly under LearnHub instructions. | Does vendor act on instructions under proper terms? | Governs subprocessor rights/limits and contracts. |
| Vendor uses logs for its own security systems. | Who decides purposes/means, from which sources, under what conditions? | May be a separate activity/role needing separate review. |
| Vendor sells behavioral analytics to other clients. | Independent vendor purpose? What sharing conditions apply? | Cannot cite the mail-delivery contract to allow selling/sharing. |
| B2B admin receives training reports. | What is the enterprise's legal role for reports? | Shapes notices, legal bases, rights, and recipients. |
| New subsidiary operates infrastructure. | Did legal entity/recipient/contract chain change? | Triggers subprocessor/transfer review. |

A company **does not become a processor merely by offering an API**, nor is every recipient a **“third party” under every legal definition**. When roles are unclear, mark `PENDING_ROLE_ASSESSMENT` and escalate to authorized leads rather than trusting vendor marketing terms.

### Express “Remote Access” as Concrete Facts

Instead of writing “vendor has access,” record: who is the principal, over which channel, reading/writing which fields, from where, for how long, approved by whom, and whether data copy to other systems. Concrete facts support both legal and technical reviews.

## 31. RACI: Who Owns Decisions When Vendors Change?

**RACI** below is a reference model; R = executes, A = accountable owner internally, C = consulted, I = informed. It does not alter statutory controller/processor status or DPO mandates where law applies.

| Task | Business/Service Owner | Engineering | Vendor Mgmt/Procurement | Privacy/Legal | Security/Ops | Data Owner |
| --- | --- | --- | --- | --- | --- | --- |
| Maintain baseline and service owner. | **A** | R technical | R vendor | C | C | R data flows |
| Receive vendor/subprocessor notices. | I | C | **A/R** | C | C | I |
| Detect SDK/API/config data drift. | C | **A/R** | I | C | R/C | C |
| Classify data and recipient impact. | **R** purpose | R payloads | C | C | C | **A/R** data |
| Review contracts, bases, roles, transfers. | C | C | C/R contracts | **A/R** specialist | C | C |
| Assess security/IAM/incident readiness. | C | R | C | C | **A/R** | C |
| Propose approve/substitute/defer feature. | **A/R** product decision in authority | R execution | C | C for mandatory conditions | C | C |
| Block deploy while conditions open. | **A** product readiness | **R** gate | I | C or blocking authority per process | R/C | C |
| Post-check payloads/recipients/retention/rights. | C | **R** technical | R vendor confirmation | C | R safeguards | **A** data |
| Investigate out-of-scope changes/incidents. | C | R isolate/fix | R vendor contact | C/A duties when assigned | **A/R** coordination | C |
| Offboard/migrate and handle copies. | **A** service | R migration | R contract/exit | C | R revocation | R reconciliation |

**A manager's approval never legalizes unlawful processing.** Large changes may split into smaller decisions, each with a clear owner and mandatory Legal/Privacy/Security gates.

## 32. LearnHub Case Study: Mail SDK Changes Subprocessor and Adds Telemetry

### 32.1. Hypothetical Context

LearnHub uses `MailRelay-X` (illustrative name, not a vendor recommendation) to send course reminders. Approved baseline:

- **Purpose:** deliver notifications for accounts and assigned courses.
- **Data:** destination reference, template ID, course code, and due date when needed.
- **Do not send:** Support tickets, quiz scores, AI scores, B2C course histories to B2B admins, or raw behavioral events.
- **Recipients:** mail delivery service and vetted processing chain.
- **Permissions:** service account sends notifications only; cannot read full learner tables.
- **Retention:** per assessed policy/contract.
- **Individual rights:** per-activity request handling and choice states where needed.

Vendor announces: next month it will **add a log-processing entity in another region**. SDK v3 release notes mention “diagnostic enrichment”; engineers observe new requests carrying `device_identifier`, `raw_page_url`, and `course_title`. Product wants to enable email-open analytics to measure campaign effectiveness.

### 32.2. Baseline Comparison

| Dimension | Baseline v2 | Proposed/Observed v3 | Decision Required |
| --- | --- | --- | --- |
| Purpose | Service notifications. | Delivery + open-tracking analytics. | Is this a new purpose / optional activity? |
| Data fields | Destination, template, due date. | Adds device ID, raw URL, course title. | Necessary? Do URLs carry PII or sensitive course info? |
| Recipients | Vetted mail delivery chain. | Adds log subprocessor. | Roles, contracts, rights, and notice? |
| Locations | Assessed region. | Different log region. | Transfer/remote access/retention re-review? |
| Security | Send-only service token. | Check whether SDK expands scopes. | New permissions and raw payloads in logs? |
| Retention | Per current baseline. | Vendor omitted log TTL. | **Info BLOCKER** until conditions confirmed. |
| Rights | Tested workflow. | New logs/telemetry and partner. | Do delete/rectify/restrict reach all nodes? |
| Release | SDK v2 + config. | v3, new feature. | Do not auto-upgrade based on “minor” semver. |

### 32.3. Initial Classification and Decision

This is **not A — no processing change**. There are **processing diffs** across fields, potentially new purposes, subprocessors, and regions. Because log retention and telemetry use terms are missing, the right decision is `BLOCK_PENDING_REVIEW` for the new feature/flow while keeping essential mail delivery uninterrupted.

**Do not accuse the vendor of violating law** solely from a changelog. Equally, never auto-approve merely because a prior DPA exists. Verify **actual data, contracts, and conditions**.

### 32.4. What to Ask the Vendor?

1. Which exact fields does “diagnostic enrichment” collect across **SDK, edge, queues, logs, and backups**?
2. Can those fields be **disabled independently**, and are they truly needed for mail delivery?
3. What is the new subprocessor's legal entity, role, and remote support footprint?
4. Which regions do data traverse; what legal/contractual adjustments apply?
5. **How long** are logs/telemetry kept across queues, backups, and legacy builds?
6. Does the vendor **use open-tracking events for proprietary purposes or AI training**?
7. Can personal data in logs or derived stores be located/deleted on valid requests?
8. When does the feature actually activate, and is there a **remote flag**?
9. Do vendor admin/support permissions, subprocessor lists, or assurance reports change?
10. Can v2 continue running or telemetry stay disabled until review finishes?

### 32.5. Implementation Path If Eligible

- **Keep essential service notifications** running on the vetted path without needless disruption.
- If SDK v3 is adopted, **disable auto-capture/enrichment** if possible and inspect network traffic—never rely solely on a UI toggle.
- Update **recipient lists, processing regions, data contracts, contracts, and notices/conditions** as required.
- Separate **open-tracking analytics** from service messaging under appropriate legal mechanisms.
- Never leak `raw_page_url` carrying tokens, learner IDs, or sensitive course details to vendors.
- **Allowlist payloads** server-side rather than passing `fullLearnerProfile` for SDK field picking.
- Test B2C/B2B learners and preference states where relevant.
- Verify post-deploy **recipients and log TTLs** within approved scope.
- Archive evidence and update the baseline to **approved v3**.

### 32.6. If Vendor Already Collected Data Pre-Approval

Never rewrite historical records as “approved.” Execute:

1. Determine timeframe and payloads already transmitted.
2. Disable out-of-scope flows / revoke permissions as appropriate.
3. Preserve evidence in permissioned channels.
4. Engage Security/Privacy/Legal to classify event, harm, and obligations.
5. Require vendor clarification on copies and remediation/deletion/restriction under terms.
6. Retest to prevent remote flags from re-enabling collection.
7. Notify affected individuals/authorities **when law/process requires**—never issue baseless notices.

### 32.7. Key Lesson

**Same vendor and same visible feature do not guarantee the same processing activity.** Release management must ask: *After this change, who receives what additional data, for what purpose, where, for how long, and are learner rights preserved?*

## 33. Sub-Case Study: Switching Storage Vendors and Residual Data

**Hypothetical Scenario:** LearnHub migrates from Storage Vendor A to Storage Vendor B over pricing and SLAs. Infra migrates object stores, verifies file reads, and shuts down old buckets. Procurement closes Contract A. Three months later, a learner requests deletion of documents submitted in an old ticket; copies still sit in Vendor A's scheduled backups.

### Why Is This a Change-Monitoring Problem?

- Migration creates a **new recipient/infrastructure**, not just an endpoint swap.
- Legacy files may hold data beyond the new storage use case.
- Vendor A may still hold **backups/logs/queues** after primary buckets stop.
- DSARs and retention must span **both old and new stores** per law/contract.
- You cannot claim “completely deleted on migration day” lacking sufficient evidence.

### Improvement Plan

| Phase | Actions Required | Evidence |
| --- | --- | --- |
| Pre-migration | Define fields/files, subject groups, new recipient, processing conditions. | Inventory, change request, legal/security review. |
| During migration | Bound job permissions, secure transit, check tenant isolation and data integrity. | Minimized access logs, hash reconciliation. |
| Post-migration | Verify exact files, zero cross-tenant leaks, new rights, and retention. | Tests and copy statuses. |
| Offboarding A | Revoke credentials, delete/restrict per conditions, handle backups. | Vendor confirmation/contractual proof and purge schedule. |
| Rights requests | Check workflows across both B and A's residuals where relevant. | Case logs with accurate status. |

**Lesson learned:** offboarding is a **continuing data-governance phase**, not an automatic endpoint when transactions cease.

## 34. Service Change Test Suite

The tests below are **sample acceptance criteria** for a monitoring system; use synthetic data and appropriate test permissions.

| Test ID | Scenario | Expected Result |
| --- | --- | --- |
| **SC-01** | SDK fixes internal bug; payloads/recipients unchanged. | Evidenced decision logged with matching tests; no endless review. |
| **SC-02** | SDK begins sending `device_identifier`. | Schema/payload diff detected; review triggered. |
| **SC-03** | SDK auto-enables new analytics event. | Blocked/assessed for purpose, choice, and flow prior to enabling. |
| **SC-04** | Vendor adds subprocessor. | Notice, roles, data, locations, and assessment processed per contract/law. |
| **SC-05** | New subprocessor notified without data scope. | Marked lacking facts; never auto-approved. |
| **SC-06** | Vendor shifts log storage region. | Transfer/location review and baseline updated as needed. |
| **SC-07** | Primary region unchanged yet support accesses remotely elsewhere. | Remote access paths assessed rather than skipped. |
| **SC-08** | Vendor extends log retention. | Assess necessity, notices/contracts/rights; never continue blindly. |
| **SC-09** | Messages land in DLQ without TTL. | New copy lifecycle detected; owner/rights/deletion assigned. |
| **SC-10** | Vendor enables prompt use for AI improvement. | Purpose/recipient and data/legal conditions reviewed. |
| **SC-11** | New model output attaches learner ID. | Derived data, harms, and rights evaluated. |
| **SC-12** | API returns extra support notes hidden in UI. | Field allowlist test blocks excess disclosure. |
| **SC-13** | SDK upgrade merges B2C/B2B by email. | Identity/tenant tests catch scope violation. |
| **SC-14** | Vendor token upgraded from `send` to `read_all`. | Least privilege/security review blocks excess scope. |
| **SC-15** | Vendor notice sent to departed employee's email. | Group routing/backup owner catches and intakes it. |
| **SC-16** | Notice arrives after effective date. | Escalate unreviewed active change; assess impact. |
| **SC-17** | Release note claims “no impact” with zero payload proof. | Rejected as sole proof for risky changes. |
| **SC-18** | Subprocessor objection sent per contract; vendor silent. | Do not assume “objected” equals “stopped”; track status. |
| **SC-19** | Critical security patch needed immediately. | Emergency path enforces scope, decision, post-review, legal rules. |
| **SC-20** | Feature flag toggled post-deploy without PR. | Runtime drift detection and release review trigger. |
| **SC-21** | CI allows new SDK despite missing change record. | Gate detects service link and enforces review decision. |
| **SC-22** | Vendor updates retention while contract stays unchanged. | Discrepancy flagged; review/legal escalation triggered. |
| **SC-23** | Source deletes record yet vendor retains raw events. | Downstream DSAR test catches gap; prevents false completion. |
| **SC-24** | Migration export strips leading zeros from `learner_ref`. | Data integrity check blocks mis-linking subjects. |
| **SC-25** | Old vendor retains active API keys at termination. | Offboarding revokes/closes access paths. |
| **SC-26** | Old vendor retains backups under valid exception. | Status recorded accurately; reuse blocked; purge tracked. |
| **SC-27** | B2B client gets extra AI scores after reporting change. | Recipient/purpose risk review runs pre-activation. |
| **SC-28** | Sensitive data appear in logs post-upgrade. | Log minimization test catches; containment applied if needed. |
| **SC-29** | Vendor changes incident notification workflow. | Contacts/escalation and contracts reviewed and tested. |
| **SC-30** | Post-deploy evidence mismatches approved baseline. | Never closed VERIFIED; isolate/fix and review. |

### At Least Three Testing Layers

- **Static/contract:** versions, configs, notices, requests, schemas, and contracts.
- **Dynamic/runtime:** endpoints, payloads, recipients, IAM, regions, caches, DLQs, per-tenant access.
- **Lifecycle:** retention, deletion, rectification, subject rights, migration, and retirement.

**A PASS on an API test does not prove the vendor lacks backend changes.** Combine vendor commitments/evidence, notice workflows, and proportionate verification.

## 35. Meaningful Monitoring Metrics

KPIs must surface **ungoverned or unverified changes**, never incentivizing teams to hide findings to keep ticket counts low.

| Metric | Purpose | Caution in Interpretation |
| --- | --- | --- |
| % services with current baseline and Owner. | Exposes inventory blind spots. | A full catalog does not prove compliant runtime. |
| Unclassified notices pending past effective date. | Prioritizes reviews and vendor follow-ups. | Never impose arbitrary deadlines lacking real agreement. |
| % SDK/API changes with payload diff tests. | Measures technical enforcement. | Packet capture cannot see backend subprocessors. |
| Out-of-allowlist field/endpoint/recipient drifts. | Surfaces out-of-scope flows. | One sensitive field can outweigh many minor fields. |
| Unassessed subprocessors/regions count. | Oversees processing chain. | More vendors alone does not dictate high risk. |
| % change approvals carrying scope/version. | Prevents “approved forever.” | Signatures do not replace statutory conditions. |
| Changes deployed prior to review. | Highlights governance gaps. | Distinguish authorized emergency changes. |
| Overdue or missing post-deploy verifications. | Prevents paper-approved runtime drift. | Never auto-close tickets when vendors stay silent. |
| Vendor-pending rights requests. | Tracks downstream responsiveness. | Separate valid retention exceptions and true status. |
| % offboarded services with revocation/data evidence. | Curbs lingering copies. | Stopping billing is not deletion proof. |
| New AI/purpose changes completing impact review. | Controls emerging individual harms. | Reviewing does not mean approving all data. |
| Incidents tied to service changes. | Surfaces change-induced leaks/misuse. | Zero reported incidents does not prove zero occurred. |

**Never optimize for “0 privacy-relevant changes”**: zero may mean nobody detects or reports changes. Aim for **transparency, accurate triage, sound decisions, and verifiability**.

## 36. Anti-Patterns to Avoid

1. **“Vendor approved once, so all versions are valid.”** Approvals must bind activity, scope, data, and conditions.
2. **“Minor releases never affect privacy.”** Semver reveals nothing about recipients or purposes.
3. **“SLA didn't change, so skip review.”** Data and retention can shift while uptime holds steady.
4. **“No new PII means no processing change.”** Recipients, purposes, locations, or retention can still change.
5. **“Vendor email confirming compliance suffices.”** Check actual conditions and live payloads.
6. **“Having a DPA finishes it.”** Verify runtime compliance and updates.
7. **“Every subprocessor needs consent from every learner.”** Duties depend on law and contracts; avoid sweeping claims.
8. **“Objection sent means vendor stopped.”** Confirm contractual consequences and live status.
9. **“Watching domain changes catches all processors.”** Vendors swap backends invisibly to clients.
10. **“Same primary region means no other transfers.”** Logs, support, and backups may sit elsewhere.
11. **“Remote support doesn't process data because it stores no copies.”** Viewing/accessing data still requires assessment.
12. **“SDK only needs email, yet arbitrary auto-capture is fine.”** Enforce allowlists and purposes.
13. **“Accidental analytics can be approved afterward.”** Handle live unauthorized changes per workflow.
14. **“Turning off the SDK deletes sent data.”** Vendors/caches/logs may retain copies.
15. **“New AI feature with same schema is harmless.”** Usage, purpose, outputs, and recipients may shift.
16. **“AI scores are just technical metadata.”** Individual-linked inferences can cause harm.
17. **“Every change needs a huge committee.”** Tier by risk with fast tracks for true non-processing edits.
18. **“Emergency patches waive all obligations.”** Require authority, scope, evidence, post-review, and mandatory rules.
19. **“No outbound log means vendor processes nothing.”** Backend flows or missing logs may exist.
20. **“Signing a new contract means the old vendor deleted data.”** Reconcile copies and permissions.
21. **“Stopping payments proves deletion.”** Not evidence.
22. **“No Owner, so let engineering decide alone.”** Involve purpose/data owners plus legal/security where fit.
23. **“One-time privacy notice stays valid forever.”** Update when flows/purposes change under statutory conditions.
24. **“Test only before deploy.”** Remote flags and subprocessors shift afterward.
25. **“Test with real data for accuracy.”** Prefer synthetic data, minimization, and test permissions.
26. **“One `APPROVED` change record covers all regions, tenants, versions.”** Bind explicit scope.
27. **“No learner complaints means zero harm.”** Affected individuals often cannot see backend sharing.
28. **“Security and privacy are the same task.”** Security supports yet never replaces purpose/notice/rights.
29. **“Processor and third party are identical words.”** Status depends on activity and law.
30. **“Vendor deletion promises in brochures suffice.”** Require executable workflows and scoped evidence.

## 37. Quick Q&A by Scenario

**Q: If a vendor swaps its logo, UI label, or fixes CSS, is Privacy review mandatory?**

Not by default. Where evidence shows zero effect on **data, purposes, recipients, locations, security, retention, or rights**, route through a lightweight technical track. Keep minimal records explaining why deep review wasn't needed.

**Q: Vendor announces adding a subprocessor, and the service owner ignores it. Can we treat that as automatic approval?**

Never assume. Check **notice, approval/objection mechanics, and effective rules** in contracts/law alongside timing and actual conditions. If mandatory facts are missing, do not treat requirements as met; escalate to authorized contacts.

**Q: The new subprocessor holds a security certificate. Can we skip review?**

No. Certifications represent **part of control evidence**, yet you still must review **purpose, data types, recipients, roles, processing locations, and lifecycle**.

**Q: Only the AI model version changes; API output shape stays identical. Review needed?**

Potentially yes if it shifts **data sources, accuracy, label meaning, learner impact, purposes, recipients, or retention**. If evidenced unchanged across those dimensions, review can be lighter.

**Q: What if the vendor's backend changes where LearnHub cannot inspect directly?**

Use **notices/contracts, audit rights or independent reports where applicable, targeted questions, strict outbound data scoping, and alternatives**. Log unverifiable areas as **uncertainty** rather than assuming zero risk.

**Q: When a vendor extends retention, is updating the catalog retention field enough?**

No. Assess **purpose, statutory/contractual conditions, copies, notices/rights if needed, and verify live configs**. Catalogs must mirror vetted decisions and runtime reality, never replace them.

**Q: Is switching vendors always a “third-party data transfer” under a statutory definition?**

Check **recipients, roles, locations, and applicable law**. Switching vendors triggers data and contract reviews; exact legal terminology cannot be deduced solely from the word “switch.”

## 38. Solved Practice Exercises

### Exercise 1 — SDK Upgrade Claims “No API Changes”

**Scenario:** Release notes state zero API changes, yet network tests reveal `raw_page_url` now transmits.

**Suggested Solution:** Separate API signatures from **live data flows**. Build a change diff, inspect whether URLs carry personal info or tokens, check recipients, purposes, and retention; block unapproved fields and assess before enabling.

### Exercise 2 — New Subprocessor Announced Right Before Effective Date

**Scenario:** Vendor announces adding a log contractor omitting country, fields, or TTL, with an imminent effective date.

**Suggested Solution:** Set `FACTS_REQUESTED`, demand mandatory facts, inspect contractual mechanisms/timelines, and evaluate alternatives or deferring the flow. Never mark `APPROVED` merely because “time ran out.”

### Exercise 3 — Vendor Moves Remote Support Location

**Scenario:** Storage remains in the old region, yet vendor support can view logs from another region.

**Suggested Solution:** Separate **storage location** from **access location**, check permissions/log contents, recipients, duration, transfer laws where applicable, and minimization safeguards.

### Exercise 4 — Email Open-Click Analytics

**Scenario:** Growth wants to enable open tracking at the vendor currently sending course reminders.

**Suggested Solution:** This may introduce a **new behavioral purpose and data category**. Assess legal bases, notices/choices where needed, recipients, minimal data, retention, and keeping service notifications separate.

### Exercise 5 — Vendor Keeps AI Prompts for Training

**Scenario:** Provider changes default terms allowing prompt retention; Support tickets feed into an AI chatbot.

**Suggested Solution:** Re-evaluate purposes, provider roles, sensitive data, retention, subprocessors, rights, and PIA/DPIA where appropriate. Never treat “same API endpoint” as “same processing activity.”

### Exercise 6 — Source Deletes Yet New Log Lacks Deletion API

**Scenario:** An update sends raw events to a vendor log lacking per-subject deletion APIs.

**Suggested Solution:** This is a rights/lifecycle change needing review. Ask about search, deletion/restriction mechanisms, TTLs, valid exceptions, and data reduction; never claim DSAR completion after deleting only at source.

### Exercise 7 — Emergency Security Patch

**Scenario:** Vendor must patch a vulnerability urgently, yet the new version turns on extra telemetry by default.

**Suggested Solution:** Use an authorized emergency path to protect the service, check whether telemetry can be disabled, bound scope, gather evidence, and run post-review. Never use security urgency as a blanket license for unneeded data.

### Exercise 8 — Vendor Approved Last Year

**Scenario:** Product says skip review because the vendor sits as `APPROVED` in procurement.

**Suggested Solution:** Check **approval scope/version, processing activity, fields, subprocessors, regions, purposes, retention**; vendor approval never pre-approves all future changes.

### Exercise 9 — Changing B2B Reporting Systems

**Scenario:** A new reporting service merges B2C and B2B accounts by email to build dashboards.

**Suggested Solution:** High risk of wrong recipients and purposes. Enforce record-level tenant/program authorization, field allowlists, multi-context profile tests, and review legal/sharing conditions.

### Exercise 10 — Retiring a Storage Vendor

**Scenario:** Files migrated to the new service, yet the old vendor retains backup copies temporarily.

**Suggested Solution:** Document status and valid retention grounds, revoke access and block reuse, request confirmation/purge schedule, test DSARs, and never promise “all erased.”

### Exercise 11 — Ownerless Notification

**Scenario:** Vendor emails notices to a departed employee; nobody knows the service is changing.

**Suggested Solution:** Route to group queues with backup owners, bind service registries to notice channels, track deadlines, and escalate. Detect changes independently via dependencies and runtime checks.

### Exercise 12 — Feature Enabled Prior to Review

**Scenario:** A remote feature flag begins sending IPs/device IDs before the change ticket wins approval.

**Suggested Solution:** Never close the ticket via retroactive approval. Isolate as appropriate, preserve evidence, determine data/recipients/timeframe, route to Security/Privacy/Legal for incident/harm/duty evaluation, remediate, and retest.

## 39. Service Change Monitoring Operational Checklist

- [ ] **Inventory:** every vendor/service has an ID, Owner, purpose, and identified processing activities?
- [ ] **Baseline:** data fields, sources, recipients, roles, subprocessors, regions, retention, and rights documented?
- [ ] **Evidence:** baselines rest on contracts, configurations, and live tests—not just marketing docs?
- [ ] **Notifications:** vendor notices, subprocessor lists, and release feeds route to shared queues with backups?
- [ ] **Independent sources:** dependency/SDK diffs, network tests, data catalogs, and runtime drift active?
- [ ] **Change requests:** receipt/effective dates, before–after versions, field and recipient diffs captured?
- [ ] **Classification:** service changes, processing changes, contractual/security changes, and incidents separated?
- [ ] **No auto-downgrade:** patch/minor/no-impact labels never replace factual review?
- [ ] **Data minimization:** every new field has an essential purpose/basis, or is stripped?
- [ ] **Purposes:** AI, analytics, or new advertising uses reviewed separately?
- [ ] **Recipients:** vendors/subprocessors, roles, and onward recipients clarified?
- [ ] **Locations:** storage, logs, backups, remote support, and transfers evaluated where needed?
- [ ] **Contracts/DPAs:** scope, notices, objection/approval rights, security, rights, and exit aligned?
- [ ] **Legal/privacy:** bases, notices, choices, sensitive-data terms, and PIA/DPIA evaluated under law?
- [ ] **Security/IAM:** new permissions, vendor support, secrets/tokens, audits, and incident contacts reviewed?
- [ ] **Lifecycle:** retention, DLQs, logs, backups, and rectification/erasure/restriction rights checked?
- [ ] **B2B/B2C:** identities or reports never cross tenants/programs across API/SDK updates?
- [ ] **AI:** inputs/outputs/models/embeddings, versions, and recipients assessed for reliability and harm?
- [ ] **Release gates:** changes missing mandatory conditions blocked from production?
- [ ] **Emergency paths:** authorized emergency workflow enforces scope, evidence, and post-review?
- [ ] **Approval scope:** approvals bind service/activity/version/data/recipients—never “vendor forever”?
- [ ] **Post-deploy checks:** payloads, endpoints, configs, regions, permissions, TTLs, and DSARs match new baseline?
- [ ] **Remote flags:** non-PR/CI remote changes monitored?
- [ ] **Vendor replies:** unanswered questions never flip to PASS?
- [ ] **Unauthorized changes:** containment, evidence, and incident review playbooks ready?
- [ ] **Offboarding:** legacy copies, backups, service tokens, and vendor access handled?
- [ ] **RACI:** Business/Data Owners, Engineering, Privacy/Legal, Security, Procurement hold clear duties?
- [ ] **Tests:** positive/negative, payload diff, multi-tenant, rights, and rollback/migration tests maintained?
- [ ] **Audits:** change records hold decisions, Owners, evidence, and post-checks without raw PII bloat?
- [ ] **Continuous tracking:** schedules/triggers keep monitoring vendors, subprocessors, and processing post-closure?

## 40. Summary and Key Takeaways

**Service change monitoring** is a **continuous** practice that never ends on vendor selection or DPA signature day. For processors and third parties, material changes are not just new features or versions—they include **any real shift in personal data, purposes, recipients, subprocessor chains, processing locations, permissions, security, retention, or data subject rights execution**.

Follow the chain: **Verified baseline → multi-source detection → data/purpose/recipient/location/retention diff → contextual classification → assessment of mandatory conditions and harms → scoped decision → pre-deploy testing → runtime post-check → updated inventory/contracts/rights → continuous monitoring**.

**Final message:** A service “still running normally” does not guarantee **personal data are still processed as before**. Protecting privacy requires knowing **what changed, who holds authority to decide, where data travel, what harms learners might face, and what evidence proves processing remains within assessed purposes and conditions**.
