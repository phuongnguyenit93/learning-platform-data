# Versioned Evidence Tracking

> **Chapter:** Assessment and Audits  
> **Learning context:** Protecting privacy across the entire personal data lifecycle, from purpose specification, collection minimization, transparent notice, and exercising data subject rights to Privacy by Design, sharing, retention, deletion, and privacy impact assessments.

## 1. Why does privacy auditing require versioned evidence tracking?

An organization may state: "We do not send user data to ad SDKs before users consent." To verify that statement, auditors need to know **which app version**, **which SDK configuration**, **which privacy notice and choice UI version**, **which date**, **which environment**, and **which test results** support the conclusion.

If engineering sends a screenshot today showing tracking disabled, that image does not prove tracking was off during an incident six months ago. Conversely, a passing test suite on an older release does not prove a newer release stays compliant after updating an SDK or tag manager configuration.

**Versioned evidence tracking** is the practice of storing and linking evidence to **target objects, versions, timestamps, scope, and accountable owners** so assessors can reconstruct the basis of a privacy conclusion at any specific point in time.

The key is not hoarding files. The goal is answering:

- **Which control**, against **which requirement**, on **which system and version** does this evidence support?
- When was the evidence created, what time window was observed, and how was it collected?
- Can integrity, provenance, and approvers be verified?
- If policies, SDKs, code, configurations, or vendors changed, within what scope does older evidence remain valid?
- When auditing a past incident, can the **state at that exact moment** be reconstructed without confusing it with the present state?
- Does the evidence itself hold personal data beyond need, requiring retention limits or data subject rights handling?

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish control assertions, evidence artifacts, versions, and assessment outcomes.
2. Design metadata structures tracing evidence across product releases, time, and deployment scopes.
3. Establish workflows for collecting, tagging, integrity-checking, approving, and superseding evidence.
4. Explain why hashes, immutable storage, and audit logs are **supporting layers** that do not self-prove content truthfulness.
5. Determine when evidence expires, needs retesting, or must be retained for historical assessments.
6. Integrate versioning with DPIA/PIAs, consent, retention, deletion, vendors, and Privacy by Design.

## 2. Core concepts and boundaries

| Term | Practical meaning | Example |
|---|---|---|
| **Requirement / criterion** | What must be met under policy, law, contracts, or approved internal decisions. | Do not emit ad data before valid choice where applicable. |
| **Control** | Mechanism enforcing the requirement. | Per-purpose SDK gate plus backend state verification. |
| **Claim / assertion** | Specific statement put forward for verification. | "Release A makes zero ad endpoint calls prior to consent." |
| **Evidence** | Data, documents, or observations supporting or refuting a claim. | E2E test outputs, signed-off configs, scrubbed deploy logs. |
| **Artifact** | Stored referenceable object. | Report file, policy PDF, test JSON output, config snapshot. |
| **Version** | Identity of one state distinguishable from another. | Git commit, build ID, policy v3, vendor SDK 2.4, config revision 41. |
| **Provenance** | Who generated/collected evidence, how, from which systems and data. | Authenticated CI job capturing Playwright results in staging. |
| **Integrity** | Ability to detect unintended content alteration since a point in time. | SHA-256 of artifact bytes verified against a protected reference record. |
| **Effective time** | When a policy/config/control actually took effect in reality. | New retention config took effect at deployment on day X. |
| **Recorded time** | When information entered the evidence repository. | Report uploaded to audit vault on day Y. |
| **Supersede** | Newer artifact becomes current evidence for the same scope after a justified change. | Build 42 test replaces build 41 test for the new release. |
| **Retain for history** | Older evidence kept to prove historical state. | v41 test results kept to investigate an incident while v41 was live. |

**Never conflate three separate things:** evidence exists, evidence is trustworthy, and the control is truly effective. A config screenshot can have clear provenance yet still fail to prove an SDK isn't leaking unexpected traffic. Combine design, configuration, and live observation evidence.

### 2.1. One audit conclusion may require multiple evidence types

Claiming "on-demand data deletion completed" may require: a valid request record, scope decision, database processing states, queue outcomes, processor confirmation proof, and policy-backed backup limits. A single screenshot of a "Deleted" button falls short.

Conversely, evidence need not always hold raw personal data. Prefer **reference IDs, statuses, aggregate counts, synthetic test outputs, and controlled configurations**.

## 3. "Version" spans multiple layers

A common mistake is thinking a Git commit versions everything. In privacy systems, the exact same binary can change behavior via feature flags, remote configs, or vendor policies.

| Versioned layer | Example version ID | What it helps prove |
|---|---|---|
| **Source code** | Git commit SHA | Which code was built, given trusted build links. |
| **Release artifact** | Build ID, container digest, app version | Which artifact actually deployed to serve users. |
| **Runtime configuration** | Config revision, tag container version, feature flag snapshot | Which settings the system truly ran with. |
| **Consent / choice rules** | CMP rule version, purpose catalog version | Which purposes and conditions were enforced. |
| **Transparency text** | Privacy notice version, notice locale | Exact wording shown to users during the period. |
| **Internal policy** | Privacy policy revision, retention schedule version | Internal standard used as the baseline. |
| **Data flows / schemas** | API schema revision, event contract version | Which fields were expected and permitted to share. |
| **SDKs and partners** | SDK version, API version, processor contract revision | Which recipients and integration builds were evaluated. |
| **DPIA / PIA** | Assessment revision, decision ID | Which risks, mitigations, and approvals applied. |
| **Test outputs** | Run ID, test suite commit, fixture version | Which pass/fail outcomes support or refute the claim. |
| **Audit evidence** | Evidence ID + revision, checksum | Exact exported/collected file submitted and whether altered. |

For example, `app 5.2` may run analytics SDK `3.1` in week one, then receive a remote config changing capture modes in week two. Week one's tests **do not automatically cover** behavior after a config change affecting data paths.

### 3.1. Distinguishing artifact revisions from business-content versions

An audit artifact might be re-exported to fix formatting **without re-running tests**, or retested on a new config under the same filename. Track separately:

- `evidence_revision`: version of the evidence artifact/record itself.
- `control_version` and `policy_version`: version of the content or compliance baseline.
- `system_build`, `runtime_config_version`, `vendor_version`: evaluated system state.
- `test_run_id`, `captured_at`: collection or test execution instance.

Never rely on filenames like `final.pdf`, `final-v2.pdf`, or file modification dates as a sole versioning scheme.

## 4. What should be versioned in a privacy audit program?

| Evidence category | Examples | Mandatory or useful version links |
|---|---|---|
| **Notice and transparency** | Privacy policy; banner text; device permission prompts | Notice version, language, effective date, UI/build. |
| **Consent and choice** | CMP configs, purpose choices, decline and withdrawal tests | Purpose list, CMP rules, app/config build, timestamp. |
| **Data minimization** | Data inventories, schemas, network payload tests | Schema version, vendor API/SDK version, allowed-field contract. |
| **Authorization and access** | IAM policies, role matrices, multi-role test outputs | Permission policy, app version, environment/tenant, test date. |
| **Encryption and key protection** | TLS configs, KMS policies, key rotation evidence | Policy/config version, resource scope, verification time. |
| **Retention / deletion** | Retention schedules, TTL jobs, end-to-end deletion tests | Retention schedule, job version, store configs, copy types. |
| **Data subject rights** | DSAR workflows, turnaround times, deletion/edit checks | Workflow revision, API/version, request types, active policies. |
| **DPIA / PIA** | Assessments, mitigations, sign-off decisions | Assessment revision, purposes, features, approvers, risk register. |
| **Processors and sharing** | Contracts/DPAs, data diagrams, subprocessor lists | Vendor revision, contract, processing regions, API schema, effective date. |
| **Incident response** | Incident reports, timelines, fix verifications | Incident version, discovery time, build/config at incident, remediation proof. |
| **Training and oversight** | Training completion, operational checks, access audits | Curriculum version, procedure, scope of involved teams. |

This is a **suggested catalog**, not a universal statutory checklist. Scope must stem from real requirements and risks; additional records may need verification by industry and country.

### 4.1. "Config snapshots" must include environment

A tag manager config with ads disabled in staging proves nothing about production. When capturing evidence, specify `environment=production` vs. `staging`, tenant, region, enabled feature flags, extraction source, and how you confirmed the system actually runs that revision.

## 5. Data model for evidence management

Strong evidence stores separate **queryable metadata records** from **protected artifact contents**. Organizations may use repos, GRC platforms, object stores, document managers, or combinations, provided relationships stay consistent.

### 5.1. Key entities

```mermaid
erDiagram
    REQUIREMENT ||--o{ CONTROL : "enforced_by"
    CONTROL ||--o{ CLAIM : "evaluated_via"
    CLAIM ||--o{ EVIDENCE_LINK : "has_evidence"
    EVIDENCE ||--o{ EVIDENCE_LINK : "referenced_by"
    EVIDENCE ||--o{ EVIDENCE_REVISION : "has_revision"
    SYSTEM_RELEASE ||--o{ EVIDENCE_LINK : "applies_to"
    AUDIT_ASSESSMENT ||--o{ EVIDENCE_LINK : "uses"
    EVIDENCE {
        string evidence_id PK
        string title
        string classification
        string owner
    }
    EVIDENCE_REVISION {
        string revision_id PK
        string evidence_id FK
        string sha256
        string artifact_uri
        datetime captured_at
    }
    EVIDENCE_LINK {
        string evidence_id FK
        string claim_id FK
        string release_id FK
        string applicable_scope
    }
```

This diagram is conceptual. One artifact can support multiple claims, yet each link must state applicable scope and proof limits. Assessment records or audit conclusions must never silently mutate when new artifacts arrive: maintain separate versioning/review controls.

### 5.2. Recommended metadata set

| Field | Function | Watchpoints |
|---|---|---|
| `evidence_id` | Stable identifier for an evidence group | Never changes across revisions; avoid PII in IDs. |
| `revision_id` | Immutable identifier for one upload/capture | Can be a UUID or system-assigned ID. |
| `claim_id` and `control_id` | Links to requirement or control | Answers what the evidence supports. |
| `artifact_ref` | Pointer to artifact content | Use controlled paths; never attach public links to sensitive files. |
| `content_hash` and `hash_algorithm` | Detects content alteration | Reference digests must be stored separately; hashes do not prove truth. |
| `source_system` / `collector` | Origin and collection method | Separates manual screenshots from automated exports. |
| `captured_at` | Capture/observation timestamp | Use UTC and normalize timezones; sync system clocks. |
| `valid_from` / `valid_to` | Effective validity window proven | Never infer this window solely from upload dates. |
| `recorded_at` | Timestamp entered into evidence store | Reconstructs "what did the organization know then?" |
| `environment` / `tenant_scope` | Environment and scope | Staging tests never default to proving production. |
| `release_id` / `commit` | System version | Tie to deployed build, not merely source commits. |
| `config_version` / `vendor_version` | Configuration and partner | Vital when behavior shifts without code deploys. |
| `policy_version` / `purpose_version` | Baseline/purpose scope | Blocks reusing evidence for new out-of-scope purposes. |
| `result` / `limitations` | Pass, fail, inconclusive; evidence bounds | Must state what was not verified. |
| `reviewed_by` / `reviewed_at` | Reviewer and approval timestamp | Separate collectors from approvers when appropriate. |
| `status` | Active, superseded, invalidated, or unreviewed | Never erase history on status transitions. |
| `retention_rule` / `access_class` | Lifecycle and protection level | Metadata itself may be sensitive or reference personal data. |

**Distinguish `valid_to` from file deletion date.** Evidence may stop applying to current configs while remaining retained for historical reconstruction within policy limits. Conversely, personal data inside evidence must never stay forever merely because it's labeled "audit."

### 5.3. Sample metadata record

```yaml
evidence_id: EVD-TRACKING-GATE
revision_id: EVD-TRACKING-GATE-R004
title: "Test confirming zero tracking sent prior to choice"
claim_id: CLM-PRIV-018
control_id: CTRL-CONSENT-03
artifact_ref: "protected://privacy-evidence/EVD-TRACKING-GATE/R004"
artifact_type: e2e_test_result
hash_algorithm: SHA-256
content_hash: "sha256-hex-value-generated-by-evidence-service"
source_system: cicd-test-runner
collector_identity: cicd-privacy-tests
test_run_id: RUN-DEMO-20261130-001
captured_at: "2026-11-30T04:10:00Z"
recorded_at: "2026-11-30T04:12:00Z"
valid_from: "2026-11-30T04:10:00Z"
valid_to: null
environment: production_like_staging
tenant_scope: "demo-tenant"
release_id: "app-5.2.0-build-241"
commit_ref: "example-git-commit"
config_version: "cmp-rules-17"
policy_version: "privacy-notice-v4"
vendor_version: "analytics-sdk-3.1"
result: pass
limitations:
  - "Verified only configured endpoints and test conditions"
  - "Does not prove vendor internal data storage locations"
review_status: reviewed
reviewed_by: privacy-reviewer-role
retention_rule: privacy_audit_retention_policy
access_class: internal_restricted
```

All values above **are synthetic**. `hash_algorithm` and `content_hash` must be computed from actual artifact bytes; the placeholder string is not a valid digest. `valid_from` needs real effectiveness backing—never assume a staging test timestamp marks when a control went live in production.

## 6. Two time dimensions: when was it true vs. when was it known?

When auditing past operations, distinguish at least:

1. **Valid time:** From when to when was a rule or configuration actually active in the system?
2. **Recorded / transaction time:** From when did the evidence repository know and store that version?

For example, a config takes effect on day 10 yet isn't discovered and logged until day 12. The record holds `valid_from=10` and `recorded_at=12`, plus proof of day 10. Without splitting the two, a report generated on day 11 might falsely imply evidence existed and was approved then.

### 6.1. Illustrative timeline

```mermaid
timeline
    title Illustrative lifecycle of a tracking control
    2026-11-02 : Release A with CMP v2
               : Test T-01 for A - Pass
    2026-11-10 : New config enables SDK option
               : Scope of T-01 needs reassessment
    2026-11-12 : Change detected and recorded
               : Finding logged for unverified window
    2026-11-13 : Test T-02 for new config - Fail
    2026-11-15 : Remediated, config v4
               : Test T-03 - Pass
    2026-11-30 : Audit queries status per milestone
```

An audit on Nov 30 cannot cite T-03 to claim T-02 or Nov 10–15 was safe. T-03 supports evaluation only after fixes took effect in the right scope. Older outcomes remain valuable to prove **the timeline of incidents, detection, and remediation**.

### 6.2. As-of audits

A crucial audit question:

> "At 2026-11-11 09:00 UTC, which release, configuration, notice, and vendor ran in production, and what evidence actually applied to that state?"

Answering requires reconciling deployment history, configuration history, policy effective dates, vendor versions, and evidence scopes. If data is missing, the right answer is **"unverified"**—never backfill gaps using the newest passing test.

### 6.3. Trustworthy timestamps

Store timestamps in ISO 8601 with offsets or UTC, define `captured_at`, `recorded_at`, and deployment times clearly, and sync clocks across services where feasible. User-entered dates carry far less trust than protected deployment logs; record sources and timestamp verification methods.

## 7. Generating reproducible and traceable evidence

**Strong evidence** carries reproduction instructions, inputs, versions, and outputs. It also states bounds to avoid claiming broader coverage than tests achieved.

### 7.1. Collection workflow

1. **Define the claim:** e.g., "Users declining ads trigger zero backend ad event forwarding."
2. **Define pass/fail criteria:** zero requests to ad-purpose endpoints in test scenarios, including retries/queues within described scope.
3. **Snapshot system state:** builds, configs, policies, SDKs/vendors, tenants, environments, feature flags.
4. **Execute checks:** use synthetic data or appropriate observation; log test IDs, scenarios, timestamps.
5. **Capture artifacts:** test results, scrubbed network summaries, relevant configs, minimal technical logs.
6. **Generate metadata:** evidence ID, revision, scope, versions, hashes, sources, and limitations.
7. **Store securely:** access-controlled vault with integrity checks; avoid public shared folders.
8. **Appropriate independent review:** competent reviewer verifies suitability, scope adequacy, and limits.
9. **Link to claims:** map control versions and audit cycles supported.
10. **Monitor changes:** when builds/configs/vendors/policies shift, assess whether fresh tests and revisions are needed.

### 7.2. Evidence types and limitations

| Type | What it proves relatively well | Limitations to declare |
|---|---|---|
| **Unit tests** | Allowlists, field stripping, function-level auth logic | Do not prove live SDKs won't auto-send extra metadata. |
| **Integration / E2E tests** | Behavior from UI/API to targets in tested cases | Do not cover every edge case or vendor-side copies. |
| **Scrubbed network captures** | Actual endpoints, timing, payload fields in observed session | Do not prove data wasn't sent at other times. |
| **Exported & verified configs** | Intended settings at a specific revision | Uncertain if active on every node/tenant without runtime proof. |
| **Controlled deploy logs** | Which build/config deployed where and when | Do not self-prove privacy controls work. |
| **DPAs / contracts & annexes** | Agreed commitments and liabilities | Do not prove vendors always execute accurately. |
| **Vendor confirmations** | External info on retention, deletion, processing regions | Evaluate scope, credibility, effective dates, verifiability. |
| **DSAR handling reports** | Orchestration workflows and request statuses over time | Verify copy scope and completion at recipients. |
| **DPIA / PIA revisions** | Impact decisions, risks, and set conditions | Do not substitute for evidence of live deployed safeguards. |

**No single artifact type proves every claim.** Typically you need an evidence triangle: **rules/decisions**, **live deployment**, and **verification results**.

## 8. Integrity: hashes, immutable storage, and signatures

### 8.1. What do cryptographic hashes protect?

A cryptographic hash (e.g., SHA-256) of a file's **raw bytes** detects content alteration if paired with a trusted reference digest.

```text
evidence artifact bytes
        |
        v
    SHA-256
        |
        v
 recorded digest --- compare ---> recomputed digest
        |
        +-- Match: file bytes unchanged under this check
        +-- Mismatch: investigate alteration, wrong file, or corruption
```

Hashes **do not prove**:

- Original content was truthful, complete, or reviewed.
- Data was collected at the timestamp claimed in metadata.
- The listed creator actually authored it.
- An admin with access to both file and digest store didn't alter both.
- The artifact lacks personal data needing restriction/deletion.

Hashing is **an integrity layer**, not a certificate of privacy compliance.

### 8.2. Versioned storage and tamper resistance

Depending on risk, employ object versioning, restricted edit/delete ACLs, policy-backed immutable storage, immutable backups, digital signatures, trusted timestamps, and audit trails. Mechanisms must be configured, tested, and governed with proper key/access controls.

**Never promise "tamper-proof" just because a bucket enables versioning.** High-privilege users can delete versions, alter metadata, or swap pointers absent extra safeguards. Understand storage limits and threat models.

### 8.3. Fixing errors via new revisions

If a test report holds miscalculated numbers, good practice is:

1. Mark the old revision `superseded` or `invalidated` with clear rationale.
2. Create a new revision carrying corrected content, hash, and separate approver.
3. Link the new revision to the old revision and affected audit conclusions.
4. Keep change history per policy, unless deletion or restriction mandates removing the old artifact.

Never silently overwrite `R001` while still calling it `R001`. That destroys reconstruction of "which version the auditor saw."

## 9. Provenance and chain of custody

**Provenance** answers who created an artifact and how. **Chain of custody** or transfer logs answer who received, accessed, copied, or moved artifacts across critical stages.

### 9.1. For CI/CD-collected evidence

Record:

- Repository/project, commit SHA, pipeline ID, and triggering user/service identity.
- Runner image or critical test environment settings.
- Test suite version, fixture version, and test scope.
- Tested build artifact, runtime configs, feature flags, SDK/vendor versions.
- Test start/end times, pass/fail/inconclusive status, skip reasons.
- Result locations, hashes, and audit vault upload records.
- Reviewer and approval status.

A commit SHA falls short if pipelines pull floating plugin versions or mutable remote configs. For high-assurance evidence, pin/freeze critical parameters or declare uncontrolled scope.

### 9.2. For manually collected evidence

Screenshots or staff-downloaded PDFs should include source URL/internal path, timestamp, environment, operator account/role, step description, and confirmation that unneeded personal data was excluded. Manual evidence helps yet often lacks context and reproducibility; pair with machine-readable configs or deploy traces wherever possible.

### 9.3. Never let evidence vaults create new privacy issues

Auditors may touch sensitive data. Never drop screenshots holding medical files, ID numbers, tokens, or children's names into chat channels, tickets, or shared folders. Use **incident IDs, test codes, aggregate counts, scrubbed payloads** and references to dedicated vaults with break-glass access when strictly needed.

## 10. Linking policies, consent, DPIAs, and deployments

Privacy audit programs must tie evidence to decisions establishing **processing purposes and permissions**. Tracking only code commits misses shifts in notices, recipients, or retention limits.

### 10.1. Example consent proof chain

```mermaid
flowchart TD
    A[Notice v4: describes analytics purpose] --> B[CMP purpose catalog v7]
    B --> C[CMP rules / config r17]
    C --> D[Web build 5.2 + SDK 3.1]
    D --> E[Test run T-103]
    E --> F[Evidence EVD-R004]
    F --> G[Claim: zero analytics prior to choice]
    H[Production deployment history] --> G
    I[Privacy review / DPIA revision] --> G
```

**Chain limits:** Staging E2E tests support conclusions for the tested config. Making claims about production requires proof that the exact config deployed, equivalent checks, or appropriate production observations. A `v4` policy document does not prove every user saw it; capture UI, version, language, and scope details.

### 10.2. Linking with DPIA / PIA

A DPIA might specify "precise location never leaves the device during address autocomplete." Supporting evidence includes network tests across supported app builds, SDK configs, local processing architecture, and log-check results. If a new release offloads autocomplete to a vendor, processing changed and **requires reassessment** despite the previously signed DPIA.

### 10.3. Linking with data subject requests

For access/deletion/restriction workflows, evidence must separate:

- Request-handling workflow version.
- API versions and data store catalogs.
- Places holding data at intake time.
- Processing states across internal systems, vendors, and applicable copies.
- Mandatory retention exceptions and approvers.

Avoid placing requester identifiers into general audit files; use access-controlled reference IDs and keep sensitive request contents off broad dashboards.

## 11. When does old evidence become insufficient?

Evidence may be properly collected and intact yet **no longer represent current state**. Establish change-driven currency reviews.

| Change type | Why it impacts evidence | Recommended action |
|---|---|---|
| **Adding SDK / tag / collector** | Introduces new data sources and recipients | Update inventory, DPIA if needed, retest network/consent. |
| **Upgrading SDK version** | Default capture, endpoints, and handling may shift | Diff releases/configs; run scoped regression tests. |
| **Changing CMP / purpose catalog** | Choice UI and tracker firing rules change | Test unchosen, declined, per-group consent, and withdrawal states. |
| **Notice or effective-date changes** | Transparency claims bind to exact UI wording | Archive notice versions and dates; verify UI renders right version. |
| **Adding sensitive data** | Risk tier and control scope increase | Update classification, permissions, logging, and impact assessments. |
| **Remote config edits** | Alters behavior without code deploys | Record config revisions and live effective times; run needed tests. |
| **Adding subprocessors / regions** | Recipients or transfer scope shift | Review terms, obligations, and vendor evidence. |
| **Retention or backup changes** | Live deletion/backup behavior shifts | Test TTLs/deletion/restore and update policies. |
| **Modifying DSAR flows** | Data may be missed or scoped wrongly | Run end-to-end request tests and vendor sync checks. |
| **Incident exposing control gap** | Prior assumptions may be invalidated | Link finding; flag affected evidence/claims for review. |

### 11.1. Useful evidence statuses

| Status | Meaning | Handling |
|---|---|---|
| `draft` | Newly captured, unreviewed | Never use for final audit conclusions. |
| `under_review` | Checking suitability and provenance | Log reviewer; request supplements. |
| `accepted_for_scope` | Accepted for specific scope and versions | Referencable for matching scoped claims. |
| `superseded` | Newer revision covers current state | Keep for history; never use over newer revisions for live checks. |
| `stale_needs_revalidation` | Impacting change occurred or verification cycle expired | Do not treat as current pass; require reassessment. |
| `invalidated` | Evidence flawed or refuted | Document reason; locate and fix dependent conclusions. |
| `retained_for_history` | Kept strictly to prove prior periods | Maintain retention, access limits, and scope. |

**Evidence status is not compliance status.** `accepted_for_scope` means only that an artifact validly supports a described claim, not that the whole system meets every requirement.

### 11.2. Change-driven and time-driven expiration rules

Two rules can coexist:

1. **Event-driven:** when a release/config/vendor/purpose change impacts a claim, immediately flag linked evidence for review.
2. **Time-driven:** for dynamic controls, mandate periodic rechecks per risk and policy even without change tickets.

Never impose a blanket expiration like "all audit evidence lasts 12 months." Cadence depends on control volatility, potential harm, laws, contracts, and monitoring strength.

## 12. Reconstructing "as-of" evidence during incident audits

Suppose an audit asks: "Did the system honor users' ad opt-out choices between Nov 10 and Nov 15?"

A reliable workflow:

1. **Define window and targets:** apps, domains, tenants, user cohorts, markets, features.
2. **Reconcile deployment history:** code builds, tag containers, feature flags, rule engines, and SDK versions per period.
3. **Identify policy/notice/consent scope:** which notices users saw and how each version interpreted choices.
4. **Pull matching evidence per version combo:** test outputs, config snapshots, technical logs, and vendor proof.
5. **Check recorded times and scopes:** was evidence created post-incident? If so, how does it verify the past?
6. **Assess gaps:** which windows lacked tests or trustworthy traces?
7. **State conclusions by certainty:** verified, indicative, unverified; never extrapolate current tests backward.
8. **Recommend actions:** strengthen versioning controls, monitor config changes, review incident duties if breaches occurred.

### 12.1. Example outcome reconciliation

| Fictional window | System state | Available evidence | Appropriate conclusion |
|---|---|---|---|
| Nov 02–09 | App A, CMP v2, SDK 3.0 | T-01 pass, matching deploy history | Substantiated for tested scenarios and scope. |
| Nov 10–12 | Config auto-changed | Manual screenshot only, no E2E test | **Insufficient evidence** to conclude same as prior window. |
| Nov 13–14 | Config logged | T-02 fail, network shows out-of-scope requests | Evidence control failed; investigate and remediate. |
| From Nov 15 | Config v4, SDK 3.1 | T-03 pass, deploy and config match | Substantiated for new period; does not erase prior finding. |

A well-built GRC system supports such queries **without serving only the "latest" record for every period**.

## 13. Governing access and personal data inside evidence

Audit files are not exempt from privacy principles. Evidence can hold URLs with emails, screenshots exposing student profiles, responses holding addresses, or logs containing tokens. Hoarding all of this under "audit trail" creates fresh risk.

### 13.1. Evidence classification

| Class | Typical contents | Control direction |
|---|---|---|
| **Low-sensitivity metadata** | Test IDs, builds, checksums, pass states | Restrict edits; broader auditor read access on need. |
| **Internal config info** | IAM, topologies, endpoints, policies | Role-scoped to avoid exposing attack surfaces. |
| **Evidence with personal IDs** | User IDs, request traces, support tickets | Minimize fields, pseudonymize where fit, restrict access. |
| **Highly sensitive evidence** | Health, biometrics, ID docs, children's info | Prefer avoiding raw capture; if mandatory, isolate vaults, restrict tightly, enforce retention. |
| **Secrets or credentials** | API tokens, passwords, private keys accidentally captured | Exclude from evidence; handle as secret-leak incidents if spotted. |

### 13.2. Redaction must be verifiable

Drawing black boxes on images can leave data inside metadata, PDF layers, copyable text, or attached originals. Choose proper redaction tools and **verify outputs** per file format. Never leave raw originals easily accessible in the same shared folder.

For test outputs, a cleaner approach is **generating clean reports at the source** using test IDs, data categories, and aggregates rather than capturing raw payloads and redacting afterward.

### 13.3. Retention and subject rights for evidence

Evidence may need retention for accountability, legal/contractual duties, or incident handling. Still, enforce:

- Specific purpose and retention period per evidence class.
- Access controls and export/copy auditing.
- Workflows for valid access, rectification, deletion/restriction requests, weighing evidence-preservation duties.
- Scheduled deletion across revisions, exports, backups, and processor stores per rules.
- Retaining minimal metadata/acknowledgments when originals must be validly deleted or scrubbed.

**Never assume "audit evidence must be kept forever."** Where immutability clashes with valid deletion requests, review designs upfront with fitting retention rules and lower-data evidence formats. Never switch on indefinite immutability over raw-PII buckets out of convenience.

## 14. Automated evidence collection and change control

Automated collection cuts manual error yet risks over-collection, missing context, or false reporting if pipelines are unreliable.

### 14.1. Suggested flow

```mermaid
flowchart TD
    A[Code, config, policy, or vendor change] --> B[Analyze affected claims/controls]
    B --> C[Run corresponding tests]
    C --> D[Emit scrubbed artifact]
    D --> E[Compute hash + record provenance]
    E --> F[Store protected revision]
    F --> G[Reviewer checks scope and outcome]
    G --> H{Sufficient evidence?}
    H -->|Yes| I[Accept for specific scope and versions]
    H -->|No| J[Finding / request supplements]
    I --> K[Link audit cycle and history]
    J --> C
```

### 14.2. Practical guardrails

- Block pipelines from overwriting bytes of accepted evidence; always mint new revisions.
- Grant evidence writers tightly scoped write-only privileges.
- Keep CI/CD tokens and real customer data out of artifacts and logs.
- Validate metadata schemas, timestamp formats, version IDs, and deploy history links.
- Emit `inconclusive` when tests skip, time out, or hit mismatched environments; never default to pass.
- Verify signatures or source identities when ingesting vendor/CI artifacts.
- Detect missing evidence or config windows lacking coverage.
- Bind audit decisions to exact reviewed revisions, never a mutable `latest` URL.

## 15. Code example: generating manifests and verifying integrity

The TypeScript snippet below hashes a test artifact's bytes and builds a versioned, provenance-tagged manifest. This example is **non-executable lesson illustration** and does not represent a complete compliant evidence vault.

```ts
import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";

type EvidenceManifest = {
  evidenceId: string;
  revisionId: string;
  claimId: string;
  releaseId: string;
  configVersion: string;
  capturedAt: string;
  collectedAt: string;
  hashAlgorithm: "SHA-256";
  contentSha256: string;
  source: string;
  environment: string;
  result: "pass" | "fail" | "inconclusive";
  limitations: string[];
};

function sha256(bytes: Uint8Array): string {
  return createHash("sha256").update(bytes).digest("hex");
}

async function buildManifest(
  filePath: string,
  metadata: Omit<EvidenceManifest, "hashAlgorithm" | "contentSha256">
): Promise<EvidenceManifest> {
  const bytes = await readFile(filePath);
  return {
    ...metadata,
    hashAlgorithm: "SHA-256",
    contentSha256: sha256(bytes)
  };
}

async function verifyArtifact(
  filePath: string,
  manifest: EvidenceManifest
): Promise<boolean> {
  const current = await readFile(filePath);
  return sha256(current) === manifest.contentSha256;
}

// In live systems: store manifests and artifacts under restricted access,
// with audit trails, source authentication, and versioning.
// Never blindly trust metadata supplied by arbitrary clients.
```

### 15.1. Why code alone is not enough

- `readFile()` checks only current bytes; it verifies neither creator nor creation time.
- Anyone able to edit both artifact and manifest can keep hashes matching.
- `capturedAt` requires a trusted clock and can differ from `collectedAt`.
- Manifests must bind to real releases/configs/claims, never accepting unverified client strings.
- Concurrency controls, retention rules, edit histories, and access scoping are still required.

For higher assurance, add key-managed signatures, trusted timestamps, or cross-checks against independent deploy logs as needed; every mechanism also needs its own risk testing.

### 15.2. Example change-detection check

```ts
import { strict as assert } from "node:assert";
import { createHash } from "node:crypto";

function digest(value: string): string {
  return createHash("sha256").update(value, "utf8").digest("hex");
}

const original = "test_id=CONSENT-01;result=pass;config=r17";
const altered = "test_id=CONSENT-01;result=pass;config=r18";

assert.notEqual(digest(original), digest(altered));
```

This is a **conceptual integrity check**, not a test proving consent works. A forged test report claiming pass can still carry a valid SHA-256 digest; always separate **byte correctness** from **content truthfulness and assessment scope**.

## 16. Detecting evidence gaps and handling findings

Audit programs should inspect not only existing evidence, but also **time windows, versions, or purposes lacking matching evidence**.

### 16.1. Example "coverage matrix"

| Control | Verified build / config | Environment | Evidence | Status |
|---|---|---|---|---|
| Block ads pre-consent | App 5.1 / CMP r15 | Staging + deploy check | EVD-01-R03 | Accepted for defined scope |
| Block ads pre-consent | App 5.2 / CMP r17 | Staging | EVD-01-R04 | Accepted for staging; insufficient production proof |
| Block ads pre-consent | App 5.2 / CMP r18 | Production | None | **Coverage gap** |
| Vendor data deletion | API v2 / DPA rev7 | Sandbox | EVD-DSAR-R02 | Needs vendor assurance supplement |
| Retention job | Job v11 / config v8 | Production | EVD-RET-R06 | Stale after TTL config change |

Missing evidence does not self-prove control failure; yet **never mark it verified**. When spotting gaps, prioritize by data, risk, scope, and obligations, then gather fresh evidence or run suitable verification.

### 16.2. Findings and remediation actions

A strong finding states:

1. Affected claim/control and requirement.
2. Unproven or failed versions and timeframes.
3. Supporting evidence and its limitations.
4. Risk to users, especially regarding sensitive data or children.
5. Owner, action, closure criteria, and retest schedule.
6. When to escalate to privacy/security/legal or assess data incidents.

**Closing a ticket does not close a finding.** Require test proof or remediation verification on the target version and environment.

## 17. Roles and responsibilities

| Role | Responsibilities |
|---|---|
| **Control owner** | Defines claims and pass criteria, ensures deployment, reviews on changes. |
| **Engineering / QA** | Writes tests, captures versioned artifacts, logs environments, limits, and reproduction steps. |
| **Security** | Audits integrity/provenance, access controls, logging, and evidence-store misuse risks. |
| **Privacy / DPO or data protection lead** | Evaluates claim suitability, processing scope, human risks, transparency, and subject rights. |
| **Legal / compliance** | Determines obligations, evidence retention/transfer timelines, and statutory proof standards. |
| **Policy owner** | Updates versions/effective dates of notices, retention, purposes, and workflows. |
| **Partners / vendors** | Supplies evidence on configs, regions, retention, deletion, and changes per agreements. |
| **Auditors / reviewers** | Evaluates credibility, evidence scope, gaps, and linkage to conclusions. |
| **Authorized approvers** | Approves measures/assessments within mandate, handles residual risks, requests fixes. |

### 17.1. Segregation of duties

For high-risk controls, avoid letting one individual write the test, edit the artifact, mark "pass," and approve conclusions without independent review trails. The goal is not bureaucracy, but ensuring **clear accountability across collectors, approvers, and consumers of evidence**.

## 18. Testing a versioned evidence tracking system

The evidence vault itself needs testing. Add these scenarios to GRC platform tests or internal audit procedures.

| ID | Scenario | Expected outcome |
|---|---|---|
| EV-01 | Record an artifact initially | Creates Evidence ID, revision, source, timestamp, hash, scope, and ACLs. |
| EV-02 | Upload new bytes under same Evidence ID | Creates new revision without overwriting prior revision. |
| EV-03 | Modify one byte of stored artifact post-capture | Integrity check detects hash mismatch. |
| EV-04 | Edit metadata with insufficient permissions | Denied; appropriate audit event logged. |
| EV-05 | Reviewer invalidates a revision | Preserves old revision history, invalidation rationale, and affected claims. |
| EV-06 | Control-impacting release/config changes | Linked evidence flagged for reassessment, never auto-carried as pass. |
| EV-07 | As-of query before a config change | Returns versions and evidence matching that timestamp, not just latest. |
| EV-08 | Staging test attached to production claim | System warns or requires matching production proof. |
| EV-09 | Test skipped or timed out | Outcome recorded inconclusive/failed per criteria, never auto-passed. |
| EV-10 | Capture contains synthetic email/token | Redaction/allowlist pipeline blocks out-of-scope data from reports. |
| EV-11 | Evidence reaches retention expiry | Follows deletion/restriction rules and valid holds, logging outcome. |
| EV-12 | User requests deletion of data inside evidence | Routes to privacy/legal workflow; identifies originals, copies, and valid exceptions. |
| EV-13 | Vendor / SDK changes | Links vendor version and flags stale evidence. |
| EV-14 | Backup restoration | Preserves revision history and avoids re-exposing restricted files. |
| EV-15 | Reviewer opens old evidence post-fix | UI displays superseded/invalidated status with rationale. |
| EV-16 | Audit report cites evidence | Fixed reference to reviewed revision, never mutable `latest` URLs. |

### 18.1. Measuring evidence tracking quality

Useful internal metrics:

- Percentage of critical claims with at least one **version-matched, scope-matched, reviewed** evidence item.
- Number of production time windows or environments with verification gaps.
- Latency from an impacting change to evidence reassessment.
- Percentage of evidence missing source, timestamp, build, or config metadata.
- Count of hash mismatches or unretrievable revisions.
- Incidents of out-of-purpose personal data/secrets inside evidence.
- Percentage of findings closed with post-fix verified evidence.

Avoid invasive surveillance analytics on auditors solely to compute KPIs. Prefer aggregate metadata and essential access logs under proper permissions and retention.

## 19. Practical scenario: SDK changed while audit stayed "passing"

A medical booking app uses an analytics SDK and a consent manager. Early in the month, tests on app `4.8` confirmed zero analytics events fired before consent. Evidence was a screenshot of a test report saying "PASS," omitting SDK version, environment, and CMP rules.

On day 10, developers upgraded the SDK and toggled a remote config to measure app performance. On day 13, users reported requests firing to the analytics domain prior to consent. On day 15, developers disabled the new config and re-ran passing tests. At month-end, the audit dashboard showed only **the latest status: PASS**.

**Tasks:**

1. Identify at least six missing metadata/version items in the early-month evidence.
2. Explain why month-end "PASS" does not prove the entire month passed.
3. Sketch the evidence chain needed to evaluate before, during, and after the change.
4. Propose metadata, revision statuses, and appropriate findings.
5. Describe how to protect patient data if network captures or reports inadvertently hold sensitive URLs/profiles.

### Reference solution guide

**(1) Missing metadata:** Build ID and commit; SDK version; CMP purpose/rule version; remote config revision; environment/tenant; test timestamp; test scenario/user state; monitored endpoints; evidence provenance; test limitations; reviewer and artifact hash.

**(2) Time-scoped conclusions:** Pre-change tests support only the prior state. Days 10–15 saw behavioral shifts and unexpected request signals; judge that window using evidence from that window, never backfilling with day 15's pass. Where hourly/daily data is missing, state the unverified gap.

**(3) Version chain:** Link notice/purpose version → CMP rules → app build + SDK + remote config → deploy history → network/test run → evidence revision → audit claim. For days 10–15, cross-check config activation times, observed requests, processing permissions, and fixes.

**(4) Statuses:** Early-month proof may be `accepted_for_scope` if scope can be verified; once remote config changed, flag it needing revalidation for the new state. Day 13's failure should be logged as `fail` evidence, opening a finding/incident check if warranted; day 15's test is a new revision/event for the fixed release. Audits cite pinned revisions, not `latest` links.

**(5) Data safety:** Test with synthetic accounts and data; store only metadata/endpoints and scrubbed payloads. Never upload URLs holding medical info, tokens, or real profile screenshots to tickets. If original captures hold real data, restrict access immediately, follow proper redaction/preservation procedures, and assess incident duties under applicable rules.

## 20. Common pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Using one `latest-evidence` folder for all audits | Prior audit trails get overwritten, blocking reconstruction | Store immutable revisions and pinned references per period/scope. |
| Recording only Git commits | Misses remote configs, tags, SDKs, policies, or tenants | Record the full execution version matrix. |
| Recording only upload dates | Confuses intake time with control effective time | Separate captured, recorded, valid_from/to, and deploy times. |
| Treating SHA-256 as total truthfulness | Hashes prove neither truthful content nor provenance | Combine provenance, independent sources, review, and digest protection. |
| Screenshotting staging and claiming production passes | Wrong scope | Specify environments and pair with production deploy/verification proof. |
| Marking all suites "PASS" despite skipped tests | Creates false assurance | Track fail/inconclusive/blocked states and record coverage. |
| Policy updates while keeping evidence under old policy | Fails to prove users received updated notices and choices | Link notice/purpose versions and re-evaluate. |
| Editing files in place under the same ID | Destroys history of which version reviewers saw | Mint new revisions and record supersede rationale. |
| Labeling old evidence "useless" and purging immediately | Loses ability to investigate prior periods | Manage `retained_for_history` per retention rules unless deletion mandates apply. |
| Hoarding real-data screenshots for "audit reasons" | Creates a new sensitive data store | Capture clean outputs, enforce ACLs, retention, and handle DSARs when applicable. |
| Checking file integrity without testing live flows | Fails to prove privacy controls work | Combine design, runtime, and live tests. |
| Closing findings on code merge | Unclear whether fixes deployed and cured affected tiers | Require deploy proof, regression tests, and scoped reviews. |

## 21. Versioned evidence tracking implementation checklist

- [ ] Defined verifiable requirements, controls, and claims instead of vague "system is secure" statements.
- [ ] Built evidence catalog supporting transparency, consent, minimization, access control, encryption, sharing, retention, deletion, and subject rights.
- [ ] Separated stable Evidence IDs from immutable per-artifact revision IDs.
- [ ] Captured provenance, collector identity/process, timestamps, environments, tenants, scope, and test methods.
- [ ] Bound exact builds/commits, runtime configs, SDKs/vendors, policies/notices, and processing rule versions.
- [ ] Separated effective time, observation time, and repository ingestion time.
- [ ] Enabled as-of queries without defaulting to latest versions for historical windows.
- [ ] Used SHA-256 or suitable integrity checks, protecting reference digests and edit/delete rights.
- [ ] Established risk-appropriate collection and independent review with explicit pass/fail/inconclusive states.
- [ ] Attached explicit limitations and claim/scope bounds to every artifact; avoided extrapolating past tests.
- [ ] Triggered stale/revalidation reviews upon code, config, purpose, SDK, vendor, or retention changes.
- [ ] Preserved superseded/invalidated trails and linked affected conclusions/findings.
- [ ] Enforced retention and access limits on evidence; avoided keeping raw personal data indefinitely.
- [ ] Tested capture/redaction to keep tokens, profile images, children's, health, and private data out of reports.
- [ ] Tested the evidence store itself: version history, hash mismatch, unauthorized access, restores, review states, and as-of queries.
- [ ] Built coverage matrices spotting gaps across periods, versions, and environments.
- [ ] Required remediation proof pinned to target versions and live environments before closing findings.
- [ ] Established coordination across privacy, legal, engineering, security, audit, and vendors.
- [ ] Defined triggers linking DPIA/PIAs, user policies, and data flow diagrams when purposes or systems shift.

## 22. Takeaways

**Versioned evidence tracking is more than putting version numbers on filenames.** It is the capability to prove a privacy requirement was verified **on which system, under which configuration and policy, within which scope and timeframe, using which method and source**. Every record needs provenance, scope, review status, integrity checks, and links to claims/controls. Older evidence may no longer represent new releases yet stays vital for evaluating the past; newer evidence must never erase defects of prior periods. Meanwhile, audit repositories themselves must obey **data minimization, purpose limitation, access control, retention, and deletion**. Embedded into product changes, DPIA/PIAs, testing, and incident workflows, evidence versioning turns Privacy by Design into a **verifiable, accountable engineering practice**, rather than mere paper commitments.
