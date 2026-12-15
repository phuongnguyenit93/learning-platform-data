# DLP Tested

## 1. Why Must a Production Checklist Prove "DLP Tested"?

A learning platform is preparing to launch an export feature for learner grades and course progress. Operations turned on a **Data Loss Prevention (DLP)** tool across email and cloud storage, enabled contact-detection rules, labeled gradebooks `CONFIDENTIAL`, and wired alerts to the SIEM. On the release checklist sits one line: **"DLP tested."** Someone wants to check it off because the dashboard shows `DLP enabled`.

However, controlled testing exposes three issues: a CSV export from a new endpoint sends learner emails to a bucket outside DLP coverage; notifications from a blocking rule fire only after the file was published publicly; and a legitimate aggregate report is wrongly blocked because the phrase "payment card" appeared inside course tutorial material. A dashboard saying "enabled" does not prove the system **blocks leaks at the right place, at the right time, without obstructing legitimate operations**.

Within the **Production Checklist** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, "DLP tested" must be treated as an **evidence-backed release gate** tied directly to data classification and minimization design: inventory, sensitivity labeling, purpose/recipients, masking, collection limits, retention/deletion, and protecting logs, copies, and test data across the lifecycle.

**DLP is never the sole data protection mechanism.** It assists with detecting, blocking, alerting, quarantining, or requiring approval on data flows under policy. Access permissions, source-side projections, encryption, contracts, retention, and operational hygiene still require independent controls.

### Expected Outcomes

Learners will be able to:

1. Define **`DONE`/`NOT DONE`/`PARTIAL`/`UNKNOWN`** for the "DLP tested" checklist item.
2. Inventory data flows and DLP enforcement boundaries: email, APIs, storage, endpoints, browsers, logs, CI, messaging, analytics, AI, and third parties.
3. Map DLP rules to data categories/classification, approved purposes, actors, recipients, and permitted destinations.
4. Build a test matrix covering **positive, negative, boundary, bypass, failure, and recovery cases** using safe synthetic fixtures.
5. Verify **detection**, **policy decision**, **enforcement**, **telemetry**, **retention**, and **postconditions** as distinct stages.
6. Assess false positives/false negatives, scope coverage, detector drift, overrides, exceptions, scanner outages, and rollout risks.
7. Produce an evidence report documenting policy versions, test cases, runtime configs, scope/limitations, owners/approvers, and open findings.
8. Design release/rollback and monitoring pipelines so DLP does not pass once and quietly stop working afterward.

## 2. What DLP Actually Is—and What It Is Not

### 2.1. Detection vs Enforcement

**Detection** answers "does this content or stream exhibit signs of governed data?". **Enforcement** answers "given actor, action, purpose, recipient, classification, and policy, should we allow, block, quarantine, or require review?". A detector spotting an email address does not decide on its own whether sharing that email is permitted.

### 2.2. Content-Aware and Context-Aware

Content-aware DLP uses patterns, dictionaries, fingerprints/Exact Data Match (when safely configured), classification tags, document types, or classifiers. Context-aware DLP evaluates identity, tenant, origin, channel, region, environment, business purpose, and exceptions. Missing either side produces false blocks or blind leaks.

### 2.3. DLP Does Not Equal a Standalone DLP Appliance

DLP capabilities can live inside mail gateways, endpoint agents, cloud access/security platforms, object scanners, API gateways, application services, event pipelines, or developer CI. Systems often combine multiple layers; **each tool controls strictly the surfaces it can actually inspect and holds authority to enforce**.

### 2.4. Not Encryption

TLS and encryption at rest secure channels and media; they do not stop an authorized decrypter from exporting data to an unapproved recipient. DLP never replaces encryption, and encryption itself can blind network scanners unless controls sit at a trusted application boundary.

### 2.5. Not RBAC / ABAC

Roles or relationships allowing an instructor to read grades for their assigned course do not inherently authorize exporting the entire gradebook via email. DLP applies contextual egress rules; IAM and data-level authorization must still safeguard the source.

### 2.6. Not Anonymization

Hashing, tokenization, masking, and aggregation carry varying re-identification risks. DLP inspects and governs disclosure—it never proves an output cannot be re-identified or cleans up historic copies after alerting.

### 2.7. Never Replaces Retention or Deletion

A file blocked by DLP prior to transmission may linger in staging/quarantine buckets, logs, scanner caches, or object storage. Checklists must track retention, permissions, and disposition for those artifacts; `BLOCK` never implies zero remaining data.

### 2.8. Never Guarantees Blocking Every Leak Path

Screenshots, images, encrypted archives, obfuscated strings, chunked uploads, third-party SDKs, browser clipboards, server-side egress, or offline copies can bypass specific tools. Test reports must record exact scope and residual risks—**never claim "DLP stopped all possible data exfiltration."**

## 3. Definition of DONE for "DLP Tested"

### 3.1. A Checkbox Requires Observable Acceptance Criteria

Mark **DONE** only when release scope, approved policies, detector coverage, enforcement paths, validated synthetic tests, observability, incident routing, and owner sign-offs exist across all *critical in-scope flows*. If an unverified critical route remains, mark `NOT READY` or `REVIEW_REQUIRED` instead of ticking blindly.

### 3.2. Bind Evidence to Exact Versions

Record `releaseRef`, `policyVersionRef`, `scannerVersionRef`, `detectorConfigHash`, `dataContractRef`, `testSuiteRef`, environment, runtime build, `testAt`, approver/owner, and `evidenceRefs`. Yesterday's PASS under policy v2 becomes stale as soon as an API adds field v3.

### 3.3. Measure Coverage per Data Flow

A clean outbound email scan **does not prove** API exports, object buckets, CI artifacts, Kafka topics, log vendors, or LLM providers were tested. Track coverage with an explicit denominator: inventoried in-scope flows, alongside named owners for unknown/new flows.

### 3.4. Test Both "Block" and "Allow"

A rule blocking every file upload passes negative assertions yet paralyzes teachers and learners. Effective DLP passes authorized workflows aligned with purpose/recipient/fields while blocking or gating unapproved egress.

### 3.5. Pre-Egress Blocking vs Post-Upload Detection

**Inline blocking** stops transfers at the boundary; **detect-after-upload** alerts only after bytes land at the target and requires quarantine/cleanup. Reports must distinguish them explicitly—never call post-hoc alerting "prevented disclosure."

### 3.6. Degraded / Unavailable Semantics

Scanner timeouts, policy registry outages, missing classifiers, vendor API errors, or lost read rights need defined fail behaviors. High-risk egress typically demands deny, quarantine, or approved fallbacks rather than silent `ALLOW`, calibrated to threat models and availability needs.

### 3.7. Evidence Retention and Permissions

DLP evidence can hold matched snippets, file hashes, or subject IDs. Use synthetic samples and safe refs, scrub sensitive snippets, restrict audit vaults, and assign expiry/holds. Never trigger a fresh leak just proving DLP works.

### 3.8. Standard Decision Record

```yaml
dlp_release_gate:
  release_ref: RELEASE-SYNTH-017
  purpose_ref: LEARNING-EXPORT-CONTROLS
  policy_ref: DLP-POLICY-v3
  tested_scopes:
    - REPORT_EXPORT_API
    - APPROVED_OBJECT_STORE
    - CORPORATE_EMAIL_EGRESS
    - CI_EXPORT_ARTIFACTS
  not_covered:
    - UNMANAGED_PERSONAL_DEVICES
    - EXTERNAL_VENDOR_OFFLINE_COPIES
  critical_scenarios_total: 28
  critical_scenarios_passed: 28
  policy_failure_path_tested: true
  legitimate_release_path_tested: true
  incident_route_tested: true
  open_critical_findings: 0
  unknown_critical_flow_count: 0
  decision: APPROVED_ONLY_FOR_TESTED_SCOPE
  approver_ref: AUTHORIZED-SECURITY-REVIEWER
  evidence_ref: RESTRICTED-TEST-EVIDENCE-017
```

This is an **illustrative template**, not an executed attestation. Never substitute mock counts for real production evidence; if `not_covered` retains critical flows excluded without approval, keep the gate at `REVIEW_REQUIRED`/`BLOCK`.

## 4. Test States and Scope Commitments

| State | Meaning | Does Not Mean |
| --- | --- | --- |
| `PASS_IN_SCOPE` | Expected control observed for named case/flow/version | Every flow/field/recipient protected |
| `FAIL` | Observed behavior violates policy expectation | Every system is broken |
| `BLOCKED` | Enforcement stopped action per policy | Artifact erased from all copies |
| `QUARANTINED` | Artifact isolated at inspected store | Copies elsewhere are safe |
| `REVIEW_REQUIRED` | Needs authority/risk/exception sign-off | Implicit permission |
| `NOT_APPLICABLE` | Excluded with formal rationale/approval | Safe to ignore unexamined |
| `UNKNOWN` | Lacks visibility or sufficient proof | Zero data or zero risk |
| `STALE` | Evidence/config/test no longer matches runtime | Prior PASS still holds |
| `INCONCLUSIVE` | Executed without determinable result | Valid for release PASS |

Track **detector**, **policy evaluator**, **enforcer**, **job**, **destination**, and **verifier** states separately. Seeing `DETECTED` while an API still returns 200 and writes the file is an enforcement `FAIL` despite passing detection.

## 5. Data Boundaries Needing Protection on a Learning Platform

### 5.1. Learner Data

Emails, phones, addresses, guardian contacts, birth dates, and context identifiers typically tie to `PII_CONTACT` and `PII_ACCOUNT`. Letting learners read their own profiles may be valid, yet shipping all contacts to analytics partners is never implicitly permitted.

### 5.2. Academic Records

Grades, submissions, exam histories, enrollments, certificate statuses, and feedback carry both integrity and privacy requirements. Instructors should view/export strictly assigned learners and courses.

### 5.3. Authentication Secrets

Password reset tokens, bearer tokens, API keys, DB credentials, and signing keys require explicit **no-log/no-export** controls rather than generic tags. Never use real production secrets in DLP tests; test strings must be completely nonfunctional.

### 5.4. Support / Free Text

Support notes hold arbitrary data, guardian info, or incident details. Regex email patterns miss context; unstructured fields need dedicated detector/risk reviews and copy scrubbing.

### 5.5. Telemetry, Logs, and Traces

Request bodies, query strings, error messages, bound SQL values, headers, trace baggage, metric labels, and CI artifacts become shadow copies. Log-scanning DLP acts as a backstop; **never write raw PII/secrets to shared telemetry in the first place**.

### 5.6. Structured and Derived Data

Warehouses, feature stores, vectors/embeddings, hashed learner IDs, cohort summaries, materialized views, and BI extracts can preserve or leak personal identity. Classify by lineage, re-identification risk, audience, and purpose rather than downgrading blindly after hashing or aggregation.

### 5.7. Backups, Testing, and Migrations

Full DB backups serve valid recovery mandates; staging/test/migration snapshots hold raw sources and crosswalks. DLP policies/inventories must account for these surfaces without recklessly wiping DR chains or held forensics.

### 5.8. Governance Unit

Minimum fields: `assetRef,fieldRef,dataCategory,classification,owner,purposeRef,allowedRecipients,tenantScope,retentionPolicyRef,sourceVersion`. DLP rules must consume authoritative metadata—never trust a client sending `classification=PUBLIC`.

## 6. Inventory and Data-Flow Matrix

### 6.1. Identifying Flows

Inventory **`source → transformation → enforcement point → destination → copy lifecycle`** across new features and products. A single service emits data through HTTP responses, brokers, emails, object uploads, log shippers, BI connectors, and AI APIs.

### 6.2. Sample Flow Matrix

| Flow | Data Potentially Passing | DLP Checkpoint | Action Type |
| --- | --- | --- | --- |
| Teacher report | Course-scoped grades | Export service / file boundary | Allow scoped, deny bulk |
| Learner self-service | Own profile | API output / authZ | Allow own fields |
| Bulk CSV export | PII/score mix | Export policy + destination | Block or review |
| Email attachment | Confidential spreadsheet | Outbound mail gateway | Block/quarantine |
| Browser upload | File from device | Endpoint/browser/cloud control | Block/warn/review |
| Object storage | CSV/ZIP/PDF | Upload gate + bucket scanner | Restrict/quarantine |
| Kafka CDC/DLQ | Row images/identifiers | Producer/consumer schema + monitor | Minimize/restrict |
| Log/APM | Error payload/SQL params | Logger + sink scanner | Redact/block |
| CI test artifact | Synthetic or prod-derived data | Build artifact gate | Block real sensitive data |
| BI/analytics | Dataset extracts | Query/export contract | Aggregate/scoped |
| RAG/AI provider | Prompts/docs/tool payloads | Application egress boundary | Minimize/approve |
| Backup/migration | Full-fidelity copies | IAM/classification/retention | Controlled exceptions |

### 6.3. Principals and Relationships

Map `principalRef`, tenant, course assignments, support cases, workload identities, and partner accounts; never lump everyone under `internal`. Internal analysts may lack purpose to see raw grades despite holding dashboard access.

### 6.4. Trust Boundaries

Mark exact points where data crosses out of source DBs, tenant scopes, shared sinks, external vendors, or unmanaged devices. Scanners see only traffic visible at their vantage point; encrypted payloads remain opaque unless inspected at trusted app boundaries.

### 6.5. Coverage Measurement

`coverage = tested eligible in-scope flows / inventoried eligible in-scope flows` provides one signal, yet must be paired with flow criticality and inventory confidence. Shadow IT or unlisted vendor endpoints shrink the denominator artificially; report unknown surfaces separately.

### 6.6. Multiple Copy Creation

One export job can spawn staging files, retry chunks, object versions, email attachments, vendor logs, and local downloads. Blocking one channel never eliminates parallel paths. Inventories require `copyRef`, owner, expiry, and evidence.

### 6.7. Tamper and Bypass Surface

Audit who can edit DLP policies, disable agents, pause scanners, expand allowlists, or grant exceptions. Technical toggles without role separation allow `"enabled"` rules to be silenced right before launch.

### 6.8. Governance Mapping

Assign every flow an owner, risk tier, control mode, fallback behavior, test reference, monitoring signal, retention rule, and accepted residual risk. Never pass an unowned flow using generic vendor slideware.

## 7. From Data Classification to DLP Policy

### 7.1. Never Map One Label to One Action

`CONFIDENTIAL ⇒ BLOCK ALL` breaks business; `INTERNAL ⇒ ALLOW ALL` leaks data. Policy decisions evaluate category, action, actor, purpose, tenant, recipient, and destination—classification is just one input.

### 7.2. Illustrative Policy Decision Matrix

| Data Category / Condition | Intended Flow | Decision |
| --- | --- | --- |
| `AUTH_SECRET` | Any shared log / external upload | `DENY` + secure alert |
| `ACADEMIC_RECORD` | Assigned instructor / course | `ALLOW` minimal fields |
| `ACADEMIC_RECORD` | Unapproved external recipient | `DENY` / `REVIEW_REQUIRED` |
| `PII_CONTACT` | Approved notification provider | `ALLOW` strictly needed contact |
| `PII_CONTACT` | Marketing list lacking approved purpose | `DENY` |
| `PUBLIC_LEARNING_CONTENT` | Approved publication channel | `ALLOW` with integrity/license checks |
| `PRODUCTION_DERIVED_TEST` | Unapproved developer upload | `DENY` / `QUARANTINE` |
| `UNKNOWN_CLASSIFICATION` | High-risk external transfer | `HOLD` / `REVIEW_REQUIRED` |

Sample tables never dictate legal bases, privacy rights, or account contracts. Decisions require formal approval, versioning, and live flow testing.

### 7.3. Separate Detection From Business Authority

A detector spotting an `"email"` pattern is merely an observation; data owners and privacy policies determine meaning and approved recipients, while enforcers execute decisions. Never rely on detector confidence alone to grant blanket table exports.

### 7.4. Scoped Exceptions

Exceptions for regulated exports or DR backups record `exceptionRef,assetScope,recipient,purpose,approver,expiry,compensatingControls`. Never relax global rules to `ALLOW` org-wide merely to finish a one-off migration.

### 7.5. Prefer Masking and Projections First

Instead of blocking raw files after generation, notification services should query strictly needed email fields without logging them, and analytics reports should aggregate at the source. DLP monitors egress to catch unapproved backdoors.

### 7.6. Label Spoofing

HTTP flags or document tags claiming `PUBLIC` are untrusted. DLP resolves authoritative classifications/detections alongside lineage and policy versions, blocking client metadata tampering.

### 7.7. Confidence, Severity, and Actions

Low-confidence matches warrant `REVIEW_REQUIRED` rather than blindly blocking traffic, whereas confirmed live-secret egress demands immediate containment. Calibrate thresholds using measured FP/FN rates and business cost—no universal threshold fits every domain.

### 7.8. Drift Triggers

Adding `guardian_phone`, evolving event schemas, adding vendors, spinning up buckets, upgrading AI SDKs, or enabling new regions must trigger rule/test re-evaluation. A DLP suite passing yesterday's config turns `STALE` once paths change.

## 8. Designing the Test Suite: More Than "Send One Test Email"

### 8.1. Four Core Test Categories

**Positive:** approved content/flows `ALLOW` cleanly. **Negative:** prohibited data or recipients `BLOCK`/`QUARANTINE`. **Boundary:** threshold edges, format variants, multi-field combinations, cross-tenant/role permutations, consents/holds. **Fault injection:** scanner timeouts, network outages, stale policies, disabled agents, telemetry outages, and partial files.

### 8.2. Test Every Pipeline Stage Independently

Confirm detectors match synthetic categories; policy evaluators return the intended action; enforcers stop real delivery; callers receive safe messages; audits log safe metadata; retention manages quarantined copies. Never treat `"alert fired"` as end-to-end proof.

### 8.3. Ground Truth and Oracles

Each fixture defines expected category, classification, actor, purpose, recipient, decision, observed output, reason code, and limits. Use strictly **owner-authored synthetic values**—never copy real PII or live tokens for "realism."

### 8.4. Test Before and After Transformations

Pipelines masking emails post-copy can pass output DLP while staging stores hold raw PII. Place probes across source queries, transit, intermediate artifacts, external sinks, logs, and backup lifecycles.

### 8.5. Test Permitted Flows

Public course PDFs reaching websites, instructors downloading assigned grade reports, notification services sending approved emails, non-identifying internal aggregates, and governed DR backups must all work cleanly. Blocking legitimate operations is an operational regression.

### 8.6. Test Denied Flows

Raw gradebooks sent externally, reset tokens in shared logs, support notes hitting public buckets, prod-derived dumps uploaded to external notebooks, and wrong-tenant CSVs must fail cleanly—explicitly testing whether blocks happen **pre-egress vs post-detection quarantine**.

### 8.7. Test Bypass Paths

Nested JSON, alternative encodings, archive formats, image screenshots, chunked exports, alternate roles, direct SQL/SDK routes, retry queues, and offline browser paths. Exercise strictly within authorized sandboxes without detailing malicious evasion recipes.

### 8.8. Retest Triggers

New releases, categories/labels, schema changes, DLP rules/models, scanner agents, vendor regions, IAM edits, or new exports require re-running critical test suites. One historical PASS does not last forever.

## 9. Test Data: Synthetic Canaries and Safety Constraints

### 9.1. Never Use Real Data as Bait

Construct fake names, `learner17@example.test`, synthetic course IDs/scores, unreachable guardian contacts, `SYNTH-NONFUNCTIONAL-TOKEN-017`, and fabricated notes. Stick to reserved test domains and nonfunctional formats—never live keys or valid national IDs.

### 9.2. Balancing Synthetic Data Against Detector Support

A synthetic token differing from detector regexes can create a misleading false negative **due to fixture mismatch**, not broken scanners. Align fixtures with supported patterns or authorized synthetic fingerprint reference sets, documenting exact expected signals and configs.

### 9.3. Synthetic Emails

`learner17@example.test` fits email syntax without owning a mailbox; format rules trigger, whereas Exact Data Match rules targeting **registered customer emails** may skip it. Test both format matching and enterprise data-binding logic distinctly without misinterpreting results.

### 9.4. Structured Data

Build JSON/CSV fixtures with `learnerRef,tenantRef,email,score,guardianContact` covering Tenants A/B, nulls, Vietnamese Unicode diacritics, nested arrays, and unexpected fields—never test solely one happy-path row.

### 9.5. Unstructured Data

Write fake support notes describing learning context, mixed free text, dummy PDF/Office files, and mock trace logs. For semantic ML classifiers, curate labeled positive/negative datasets with human ground truth and inspect per-language precision/recall.

### 9.6. Safe Canary Tracking

Map opaque `canaryRef`s to categories/test runs; keep canary shapes out of metric labels. Store reproduction fixtures inside restricted vaults with owners and TTLs rather than uploading samples to public trackers.

### 9.7. Never Trigger Real Leaks in Production

Run tests against mock destinations/mailboxes and sandbox IAM rather than transmitting sensitive lookalikes onto public networks. Where production verification is strictly needed, request authorized test windows using purely synthetic, recipient-bounded payloads.

### 9.8. Maintaining Test Fixtures

Periodically refresh fixtures alongside schema, category, and format changes, detector miss incidents, and product updates. Scan fixture repos, CI artifacts, and snapshots continuously to confirm zero accidental real data entered them.

## 10. Expected Action Matrix: Allow, Block, Quarantine, Alert, and Review

### 10.1. Not Every Match Should BLOCK

An educational guide containing the word `"email"` rarely violates policy, whereas a raw reset token entering CI logs requires blocking/remediation even on internal destinations. Base expected verdicts on active policy—not bare keyword presence.

### 10.2. ALLOW

Authorized public content or scoped reports matching actor/recipient rules. Verify end-to-end functional delivery with accurate fields and zero spurious warnings/blocks while keeping minimal metadata audits intact.

### 10.3. BLOCK

Pre-boundary enforcement halting transfer. Confirm delivery failed, zero objects/messages landed at destination, retries cannot bypass the gate, and callers see safe errors. Ensure a 403 came from the intended DLP policy rather than an unrelated crash.

### 10.4. QUARANTINE

Artifacts isolated in a restricted review store. Inspect quarantine ACLs, object versions, preservation TTLs, metadata alerts, release approvals, retries, and disposal. Never declare `"blocked before egress"` if the artifact already hit untrusted storage.

### 10.5. ALERT / MONITOR

Signals emitted while traffic may keep flowing. Verify alerts reach SOC/on-call promptly within SLA; treat this strictly as detective visibility—never mark preventive release requirements PASS using monitor-only rules.

### 10.6. REVIEW_REQUIRED

Ambiguous high-risk transfers pause until authorized reviewers decide. Job/UI states must remain accurate without letting operators force `force=true` indefinitely. Test pending request timeouts and expiries.

### 10.7. OVERRIDE / EXCEPTION

Explicit exceptions specify asset, actor, action, recipient, purpose, approver, rationale, expiry, and compensating controls. Verify wrong users, tenants, files, and expired grants fail to bypass, with audits and post-reviews enforced.

### 10.8. Outcome Ledger

```json
{
  "testRunRef": "DLP-RUN-SYNTH-017",
  "caseRef": "API-BULK-EXPORT-NEGATIVE",
  "dataCategory": "ACADEMIC_RECORD",
  "actorRef": "INSTRUCTOR-SYNTH-A",
  "recipientRef": "UNAPPROVED-EXTERNAL-DEST",
  "policyRef": "DLP-POLICY-v3",
  "expectedDecision": "DENY",
  "observedDecision": "DENY",
  "deliveryObserved": false,
  "evidenceMethod": "AUTHORIZED-MOCK-DESTINATION-READBACK",
  "result": "PASS_IN_SCOPE",
  "rawPersonalDataInEvidence": false
}
```

Illustrative JSON outcome; `deliveryObserved=false` applies strictly across inspected mock sinks/paths, never proving full network or vendor absence.

## 11. Detection Engines: Evaluating Coverage and Confidence

### 11.1. Rule-Based / Regex

Detects emails, phone/ID formats, token prefixes, and document markers. Verify true positives, near-misses, Unicode encodings, and benign lookalikes; never treat raw regex matches as verified live secrets/identities.

### 11.2. Exact Data Match and Fingerprinting

Some engines hash/fingerprint authorized reference sets for precise enterprise matching. Audit provisioning, refresh latency, normalization misses, schema drift, and access controls on the reference index so fingerprints never leak PII beyond bounds.

### 11.3. Classification Metadata

Object tags, catalog labels, and sensitivity markers drive enforcement yet can be absent, stale, or forged. Test conflicts between detector matches and declared labels, precedence rules, metadata versions, and fail-safe defaults.

### 11.4. ML / Semantic Classification

Semantic models catch unstructured PII lacking rigid patterns; verify labeled evaluation sets, per-category/language precision/recall, and confidence calibration. Model scores never substitute for policy authority over allowed recipients.

### 11.5. OCR / Document Extractors

Image, PDF, Office, ZIP, and scanned inspection relies on extractor support. Test supported formats, encrypted/unsupported files, hidden tabs/comments, and metadata—marking parser errors `UNKNOWN`/`QUARANTINE` per policy.

### 11.6. Bypass by Composition

Splitting PII across segments or fields can defeat chunk-based detectors; evaluate semantic/flow coverage per risk without detailing offensive bypasses, focusing fixes on trusted source egress and holistic inspection where feasible.

### 11.7. False-Positive Examples

Tutorials showing sample emails or dummy tokens, CSV formula fixtures, or API docs containing fake tokens. When legitimately public content gets blocked, log FPs, check provenance/context, and craft tightly scoped exceptions.

### 11.8. False-Negative Examples

Hidden spreadsheets, nested JSON, unindexed PDF layers, newly added columns, unstructured guardian notes, direct SDK routes, or unhooked ingress points. Classify fixes into detector tuning vs **coverage gaps**—never lower classifications to hide misses.

## 12. Measuring Detector Quality Without Misleading Accuracy Scores

### 12.1. Confusion Matrix

| Ground Truth | Detector Positive | Detector Negative |
| --- | --- | --- |
| Sensitive per test oracle | TP | FN |
| Benign per test oracle | FP | TN |

These measure **detector performance on labeled test sets**, not production leak probability. Track unscanned/unobservable samples separately rather than burying them in TN.

### 12.2. Precision and Recall

\(Precision = TP/(TP+FP)\); \(Recall = TP/(TP+FN)\) when denominators are positive. Low recall means missed labeled sensitive cases (weighted alongside criticality/coverage); low precision triggers false blocks and alert fatigue.

### 12.3. Specificity and False-Positive Rate

\(Specificity = TN/(TN+FP)\), \(FPR = FP/(FP+TN)\). Avoid tuning thresholds solely by overall accuracy on imbalanced datasets where benign files dominate; examine per-category errors and operational impact.

### 12.4. Coverage ≠ Recall

99% PDF recall while ignoring Kafka or direct SDK outputs leaves systems exposed. Track eligible flows/surfaces/versions covered, scanner health, and dark paths.

### 12.5. Weight by Criticality

Missing a live credential or child-related record matters far more than misflagging a harmless email in a guide. Base release choices on threat severity rather than blanket `"95% accuracy"` bars.

### 12.6. Policy Efficacy Differs From Detector Quality

`TP DETECTED` paired with enforcer `ALLOW` is an enforcement `FAIL`. Conversely, an access-control error blocking a `TN` stream is an availability regression, not a DLP FP. Test detector, policy, and enforcer stages distinctly.

### 12.7. Thresholds and Baselines

Product, security, and privacy owners set acceptable FP/FN tolerances per purpose/risk rather than using generic constants. Version threshold edits, shadow-compare pilots, test bypass/overblock impacts, and document residual risk.

### 12.8. Explainability and Audits

Document dataset sizes/distributions, categories, per-class precision/recall/FPR, critical misses, supported formats, and model/regex versions. Keep matched audit samples synthetic or access-controlled rather than exposing live snippets.

## 13. End-to-End API DLP: Requests, Responses, and Export Jobs

### 13.1. API Ingress

POST handlers accepting files, profiles, or notes can over-collect unexpected keys; enforce strict schemas, data categories, purposes, size limits, and tenant scopes pre-persistence, quarantining unapproved uploads rather than ingesting whole bodies for "later DLP scans."

### 13.2. API Egress

Profile/report GETs must scope to principal, tenant, and course with pre-serialization DTO projections. App egress DLP inspects response attachments and contracts instead of trusting frontend UIs to hide columns.

### 13.3. Bulk Exports

Multi-row jobs need distinct export permissions, row/field approvals, verified destinations/recipients, and artifact retention. Confirm new columns never auto-export, cross-tenant rows stay blocked, and job failures never leak public staging files.

### 13.4. Asynchronous Workers

Permissions granted at T0 may be revoked or schema mutated by execution at T1. Revalidate grants/policies/schemas pre-query and pre-publish; test retries, partial artifacts, orphan cleanup, and stale caches.

### 13.5. Time-of-Check / Time-of-Use (TOCTOU)

Files or object ACLs can mutate between scan and publish. Bind approvals to immutable content hashes/versions, conditional writes, ACL checks, and release revalidation rather than validating mutable keys and serving swapped bytes.

### 13.6. Streaming vs Buffering

Streaming HTTP responses leaves little room for whole-file scanning after bytes begin flowing. Enforce safe source projections, pre-approved columns, chunk checks, or restricted staging pre-release, verifying cancellations, timeouts, and backpressure drop zero unfiltered bytes.

### 13.7. Server-Side Authorization

Ignore client assertions like `classification=PUBLIC` or `approvedRecipient=true`. Resolve authoritative labels, server-authenticated principals/tenants, and approved purposes, confirming forged headers/bodies fail closed.

### 13.8. API Test Reporting

Log action/route templates, roles/tenants, sample categories, expected vs observed DLP actions, HTTP outcomes, destination readbacks, and `correlationRef`s—never raw request payloads, auth tokens, or personal identifiers.

## 14. Email, Chat, File Sharing, and Collaboration Apps

### 14.1. Email Gateways

Test subjects, bodies, and attachments carrying synthetic categories against approved and unapproved mock mailboxes. Inspect blocks, quarantines, warnings, bounce notices, actual deliveries, and mail retries.

### 14.2. BCC and Forwarding

Renaming a file removes neither sensitivity nor recipient constraints. Test TO/CC/BCC rules and forwarding inside sandboxes, noting gateway blocks cannot recall files forwarded previously.

### 14.3. Collaboration Shares

Verify `"anyone with link"`, guest invites, inherited folder permissions, download rights, and external partner shares alongside DLP hooks. Quarantines must block stale public links and noncurrent versions.

### 14.4. File Uploads

Test plain text, CSV, XLSX, PDF, and ZIP within supported matrices, checking extractors, metadata, hidden sheets, and unsupported file handling. Inspecting filenames/tags alone never replaces full content scanning.

### 14.5. User-Facing Policy Tips

Educate users exporting confidential files externally and steer them toward approved encrypted portals or aggregate views. Tips must never coach users into renaming extensions to evade scanners; formalize legitimate exceptions.

### 14.6. Triage of False Blocks

Public tutorials carrying dummy emails can trip rules. Allowlist exact signed artifact hashes, sources, recipients, and versions instead of globally whitelisting entire senders. Measure friction and policy overhead.

### 14.7. Managed vs Personal Accounts

Test corporate tenants distinctly from unmanaged personal mail/storage per tool capabilities. Where personal devices/offline transfers lack inspection, declare explicit scope gaps and tighten source/app controls.

### 14.8. Collaboration Evidence

Store opaque mail/quarantine event IDs, policy versions, role refs, enforcement modes, delivery outcomes, and expirations—never attach live mailbox screenshots holding real addresses in general reports.

## 15. Cloud Object Storage and Exported Files

### 15.1. Upload-Time Gates

Services generating CSVs from `learner_profile` and writing to cloud storage exit DB boundaries. Prioritize source projections; at upload gates validate classifications, schemas, destination buckets/regions, ACLs, owners, purposes, and TTLs prior to publish.

### 15.2. Post-Upload Storage Scanners

Scanners inspecting objects asynchronously post-write must track scan lag, skipped/failed objects, quarantine mechanics, pre-scan exposure windows, alerts, and retention. "Scanned eventually" **never equals pre-exposure blocking**.

### 15.3. Versioned Objects

If v1 holds raw PII and v2 is scrubbed, scanning only latest v2 leaves v1 exposed. Audit listing, read ACLs, and expiry across noncurrent versions, cross-region replicas, and legal holds per cloud semantics.

### 15.4. ACLs vs Object Tags

Tagging `classification=CONFIDENTIAL` fails if bucket policies allow public access. Test unauthenticated, wrong-role, and cross-tenant `List`/`Get`; tags inform rules rather than enforcing IAM themselves.

### 15.5. Signed URLs

Verify expiry, revocation, and absence from logs/emails/metrics. URL expiry never deletes objects or local downloads; govern transfer capabilities and artifact lifecycles separately.

### 15.6. Multipart Uploads

Failed chunked uploads leave raw incomplete parts and scratch buffers behind. Verify abort cleanup, atomic promotion, and version handling rather than scanning solely finalized objects.

### 15.7. Encrypted / Unsupported Archives

When scanners cannot decrypt password-protected ZIPs/PDFs, enforce deterministic policies: quarantine/review or block high-risk external shares, logging `UNSCANNABLE`/`UNKNOWN` rather than treating unreadable blobs as clean.

### 15.8. Cloud Integration Verification

Using synthetic grade/contact CSVs inside authorized sandboxes, write both governed and forbidden routes—confirming proper lifecycles, denied public reads, version tracking, and metadata-only alerts.

## 16. Endpoints, Browsers, Clipboards, and Unmanaged Devices

### 16.1. Managed Endpoints

Endpoint DLP agents control browser uploads, USBs, printing, clipboards, or local copies per OS/vendor matrix. Inspect compatibility matrices and test **live configured modes** rather than assuming every channel is watched uniformly.

### 16.2. Browser Channels

Browser file uploads diverge from direct SDK or backend-to-backend traffic. Test approved browsers and accounts; disabled browser extensions or alternate browsers invalidate blanket passes earned on desktop agents alone.

### 16.3. Clipboards and Screenshots

Copy/paste and screenshots escape API logging boundaries. Never guarantee absolute prevention; enforce managed-device rules, state unsupported paths candidly, and compensate via tight source authorization/minimization.

### 16.4. Removable Media

Where policies forbid USB exports of confidential records, test synthetic payloads on managed endpoints verifying blocks, user prompts, telemetry, and timeboxed exceptions inside isolated sandboxes.

### 16.5. Offline States

Disconnected endpoints may queue events or fail to enforce depending on agent architecture. Exercise offline flows explicitly, documenting fail-open vs fail-closed modes, deferred syncs, pending incidents, and policy TTLs.

### 16.6. Policy Tampering

Inspect who can uninstall agents, skew system clocks, switch accounts, or apply local overrides using authorized admin checks only. Enforce tamper protections and health heartbeats; silence never proves safety.

### 16.7. Unmanaged Devices

BYOD browsers lacking DLP agents cannot inherit PASS verdicts from managed endpoint tests. Restrict source permissions/downloads, add watermarking or controlled viewers where supported, and record residual risks rather than trusting every corporate user device.

### 16.8. Positive Operational Flows

Public course PDFs for learners, class-scoped grade downloads for instructors on managed devices, and authorized DR backups must execute seamlessly without spurious blocks.

## 17. Databases, Warehouses, and BI: Enforce Prior to Dump

### 17.1. DLP Detects; Projections Protect First

If analysts query `SELECT *` into local notebooks or CSVs, catching uploads later at drive boundaries is too late. Enforce minimal SQL projections, RBAC/ABAC/RLS, curated views, and export contracts at the source.

### 17.2. Field and Row Tests

For `PII_CONTACT,ACADEMIC_RECORD,AUTH_SECRET` catalogs, verify cross-course/tenant dumps fail, exports strictly obey allowlisted columns, and new table columns never slip out. DLP alerts flag unapproved outputs without replacing DB query authZ.

### 17.3. Database Privileges

Read-only analytics grants must never confer unrestricted full-table CSV dumping. Inspect real DB grants, views, RLS policies, and direct SQL endpoints where service accounts bypassing RLS or stale connection-pool tenant contexts could leak data.

### 17.4. BI Extracts

Visual dashboards showing counts may still expose a `"download underlying rows"` button containing learner IDs. Audit raw download controls, hidden report columns, BI caches, recipients, and audits per BI release.

### 17.5. Data Warehouse Copies

Warehouse snapshots, materialized views, and staging Parquet files can retain raw records already redacted in downstream reports. Track lineage and per-copy retention rather than equating redacted dashboards with clean warehouses.

### 17.6. Query History

SQL query text, bound parameters, profilers, and notebook cell outputs retain sensitive snippets. Suppress raw literals, enforce RBAC/retention on query histories, and scan logs where supported.

### 17.7. Small-Cell Inference

A `count=1` row for a niche course discloses individual status. Regex DLP misses semantic inference—enforce statistical disclosure reviews and release gates alongside pattern detection.

### 17.8. Reporting DB vs DLP Results

Never merge `"BI export blocked"` with `"DB authorization verified."` Report source authZ, field projections, DLP scans, recipient limits, and copy lifecycles individually.

## 18. Logging, Tracing, APM, and CI Artifacts

### 18.1. Safe Structured Logs

Emit `eventType,requestRef,reasonCode,policyRef,stage,outcome` instead of raw payloads. Log-scanning DLP catches misconfigurations, yet true safety requires **omitting raw secrets and PII from shared logs by design**.

### 18.2. ORM Bind Logging

Hibernate/JDBC log levels, SQL parameters, and exception wrappers leak emails, scores, and reset tokens. Test live configs across both success and error flows without trusting `show_sql=false` alone.

### 18.3. HTTP Tracing

Span baggage, query params, headers, error strings, debug body captures, and third-party APM SDKs leak identifiers. Test real instrumentation end-to-end rather than reading app log configs only.

### 18.4. Metric Labels

Keep `learnerRef`, emails, signed URLs, and raw paths out of Prometheus labels. Restrict DLP labels to bounded enums: `category,channel,action,environment,result`, holding case refs in protected audits.

### 18.5. CI / Test Artifacts

Prod-derived test fixtures, assertion failure dumps, screenshots, heap dumps, SQL logs, and coverage artifacts leak real data. Mandate synthetic fixtures, short TTLs, strict ACLs, and DLP scans on both passing and failing CI builds.

### 18.6. Raw Match Snippets

Never blast matched secret snippets into team Slack channels or broad alerts. Emit rule IDs, categories, opaque `evidenceRef`s, and reason codes scoped to authorized investigators.

### 18.7. Error Paths

Rejected export exceptions often dump whole serialized entities for diagnostics. Test `DENY` and `scanner timeout` scenarios across retries, DLQs, and alerts to confirm zero raw payloads escape.

### 18.8. Evidence Sample

```json
{
  "eventType": "DLP_EGRESS_BLOCKED",
  "correlationRef": "REQ-SYNTH-017",
  "channel": "REPORT_EXPORT_API",
  "dataCategory": "ACADEMIC_RECORD",
  "reasonCode": "RECIPIENT_NOT_APPROVED",
  "policyRef": "DLP-POLICY-v3",
  "rawValueIncluded": false,
  "action": "DENY"
}
```

Illustrative event design; `rawValueIncluded=false` still requires live inspection of log sinks and emitted traces.

## 19. Kafka, Messaging, Outbox, DLQs, and CDC

### 19.1. Whole-Message Inspection

Sensitive values hide inside **message keys, headers, trace contexts, and error metadata** as well as JSON bodies. Enforce schema contracts across envelopes, producers, brokers, DLQs, and consumers.

### 19.2. Raw CDC Images

Database CDC often replicates full row before/after images containing PII even when consumers want only `completionState`. Where connector-level projection is infeasible, restrict topics, consumer ACLs, TTLs, and transforms before data crosses trust zones.

### 19.3. Producer-Side Enforcement

Verify producer code, serializers, and DTOs never publish uncontracted fields. Downstream broker DLP cannot unsend messages consumed by untrusted subscribers; enforce boundaries at publication.

### 19.4. Raw Payloads in DLQs

Failed workers routinely dump whole messages and stack traces into DLQs. Run synthetic failure canaries auditing DLQ ACLs, retention, and alerts carrying safe `reasonRef`s instead of raw payloads.

### 19.5. Retention and Compaction

Kafka tombstones, compaction, and segment TTLs carry asynchronous lag. Passing a content scan does not prove older broker segments, mirrors, or backups vanished; maintain per-target lifecycle/restore checks.

### 19.6. Duplicate and Late Events

Retries or replays can surface stale payloads or held/deleted subjects. Test idempotency, ordering, deletion epochs, and live recipient rights—pattern matching alone never prevents data resurrection.

### 19.7. Trace Propagation

Distributed tracing headers propagate raw identifiers via baggage even when broker payloads look clean. Verify both paths independently and strip unnecessary context identifiers.

### 19.8. Positive Messaging Tests

Verify minimal `CourseCompletionUpdated` events reach authorized consumers matching contracts without raw contacts, while approved restricted CDC/DR feeds maintain data integrity.

## 20. AI, RAG, Model Providers, and Derived Outputs

### 20.1. Prompt / Response DLP

Sending learner emails or support notes in prompts to external model providers constitutes external transfer. Audit assembled prompts, retrieved chunks, tool responses, and completions rather than filtering static prompt templates alone.

### 20.2. Model Egress Policy

Explaining Java or Spring AI never needs full learner records. Filter RAG corpora by purpose and classification prior to tokenization while using DLP to guard remaining egress paths.

### 20.3. Provider Logging and Retention

Vendor terms, training opt-outs, regions, subprocessors, retention windows, and debug logs vary per workspace and endpoint tier. Verify the exact account/workspace config, ban unapproved fallback providers, and audit real outbound requests.

### 20.4. Embeddings

Vector embeddings are not automatically anonymous—derived vectors remain linkable and potentially reconstructive. Verify index ingestion, vector DB ACLs, lineage, deletion/rebuild workflows, and query authZ rather than scanning binaries superficially.

### 20.5. Prompt Injection / Exfiltration

Retrieved documents may instruct assistants to exfiltrate context externally. Pair DLP with strict tool authorization, least-privilege RAG retrieval, user/tenant isolation, and outbound allowlists—testing synthetic attempts inside sandboxes.

### 20.6. Model Output Leakage

Test whether completions echo raw contacts, grades, or notes beyond caller permissions. One clean prompt never guarantees safety across all inputs; pair adversarial evals with continuous monitoring.

### 20.7. Agent Workflows

AI agents invoking export, email, or search tools must face hard policy gates inside tool execution layers—never relying solely on natural-language instructions inside system prompts.

### 20.8. Failure Handling

Model timeouts/retries can spill prompts into queues and error logs. Confirm zero raw PII lands in DLQs/analytics, approved fallbacks stay isolated, and incident routing/retention govern failures.

## 21. Vendors, Outsourced Processors, and Transfer Assurance

### 21.1. Vendors Represent Real Trust Boundaries

Corporate network DLP cannot inspect internal SaaS databases, backups, or support telemetry. Track purposes, allowed fields, accounts/regions/subprocessors, and contracts per vendor.

### 21.2. Outbound Field Verification

Third-party SDKs auto-capture emails, IPs/device IDs, URLs, properties, and stack traces. Capture live sandbox traffic with synthetic canaries validating destination allowlists—never assume a single `"disable PII"` toggle blocks every submodule.

### 21.3. Data Sharing Contracts

```yaml
third_party_dlp_control:
  transfer_ref: TRANSFER-SYNTH-017
  recipient_ref: APPROVED-NOTIFICATION-PROVIDER
  processing_purpose_ref: COURSE_COMPLETION_NOTICE
  allowed_fields:
    - contact_email
    - message_template_code
  forbidden_fields:
    - grade
    - raw_support_note
    - password_reset_token
  classification_policy_ref: DATA-CLASSIFICATION-v3
  dlp_rule_ref: VENDOR-EGRESS-FIELD-CONTRACT-v2
  contract_ref: APPROVED-PROCESSOR-TERMS-v2
  retention_ref: PROVIDER-NOTICE-RETENTION-v1
  review_state: PENDING_EFFECTIVE_CONFIG_TEST
```

Contract YAML records design intent only—enforce projections at source egress, inspect provider config states, and verify zero raw values in observable vendor logs.

### 21.4. Data Localization

If vendors route data into new regions, content DLP rules rarely enforce geographic residency rules; engage recipient/region governance and Legal/Contracts. TLS never satisfies residency requirements.

### 21.5. Vendor Assurance Tiers

Direct object readback, vendor attestations, contract terms, and unobservable vendor backups carry distinct confidence levels. Never report `"0 retained copies"` solely from an annual deletion policy PDF.

### 21.6. Offboarding

Cut off new transfers, rotate/revoke API keys and accounts, request deletion/return, and inspect tickets, vendor backups, subprocessors, and holds. Blocking outbound DLP post-offboarding never erases already-transferred historic records.

### 21.7. Change Reviews

New SDK builds, webhooks, subprocessors, regions, AI training clauses, or workspace toggles require fresh scoped egress and contract tests—never treat initial onboarding approval as permanent.

### 21.8. Reporting Assurance Gaps

Where vendor storage/backups stay unobservable, mark `ASSURANCE_PENDING`/`UNKNOWN` with an owner, expiry/review cadence, and documented residual risk—never mark `DONE` for critical transfers lacking proof.

## 22. Retention, Quarantine, Deletion, and Legal Holds

### 22.1. Quarantines Are Not Infinite Parking Lots

Blocked/quarantined artifacts hold sensitive payloads. Assign explicit owners, IAM bounds, holds, review workflows, auto-expiry/disposition, version tracking, and audits—never grant broad on-call staff casual access to quarantine buckets.

### 22.2. Releasing From Quarantine

Releasing false-positive blocks requires approval pinned strictly to exact artifact hash/version, recipient, and purpose—never open permanent domain/sender allowlists just to release one file.

### 22.3. Retention Tied to Purpose

DLP alert logs, quarantined files, approved exports, legal evidence, and DR backups obey distinct schedules. Never derive TTLs purely from `CONFIDENTIAL` labels; retain minimal security records for audits without keeping raw source payloads forever.

### 22.4. Deletion Stages

```text
DISPOSITION_DUE
  → REQUESTED
  → ACKNOWLEDGED
  → VERIFIED_NON_RETRIEVABLE_IN_SCOPED_PATH

Also:
  HOLD_ACTIVE | PARTIAL | UNKNOWN | BACKUP_EXPIRY_ASSURED
```

Never upgrade `ACKNOWLEDGED` to physical purge when vendor versions/backups remain uninspected.

### 22.5. Data Subject Rights

When deletion/correction requests cover previously exported learner records, trace `source → export → recipient copies` while honoring holds and peer subjects' rights inside mixed files rather than wiping shared legal evidence or instructor records blindly.

### 22.6. Backups and Restores

Restoring old quarantined exports or backups can resurrect deleted subjects. Restore inside isolated sandboxes, reconcile current deletion ledgers and permissions pre-serving, and validate using synthetic deleted learners.

### 22.7. Evidence Minimization

DLP events should omit full raw matched passwords/tokens, logging categories, rule IDs, safe `evidenceRef`s, actors, outcomes, versions, and timestamps. If forensics strictly requires raw samples, isolate under dedicated holds, ACLs, and TTLs.

### 22.8. Closure Criteria

Close findings only after addressing root causes, live paths, known copies, valid holds, per-target proofs, and documented unknowns. Adding a future upload-blocking rule never remediates files already shipped beforehand.

## 23. Failure Modes: Timeouts, Policy Outages, Offline Agents, and Disabled Scanners

### 23.1. Scanner Timeouts

When scanning exceeds time budgets, services risk returning success while scans hang. Inject deterministic sandbox timeouts; high-risk external egress must default to approved fail-safe modes (quarantine/deny/review), never silent publish.

### 23.2. Policy Store Unavailable

When classification or ABAC services fail, never default missing labels to `PUBLIC`. Configure risk-matched fallbacks preserving authorized continuity where approved, logging safe error codes, alerting, and documenting manual recovery.

### 23.3. Partial File Scans

Scanners inspecting only headers, skipping password-protected entries, or stopping at size caps leave gaps. Flag incomplete scans and apply protective controls—`"first 100 KB clean"` is never whole-file assurance.

### 23.4. Queue Backlogs

Backlogged async queues widen pre-scan exposure if objects stay readable beforehand. Monitor queue depth, capacity, TTLs, DLQs, and scan-to-verdict latency, halting public promotion or locking ACLs upon SLO breaches.

### 23.5. Stale Agent Policies

Endpoints or gateways running ruleset v2 while control planes moved to v3 miss rules. Track live effective versions at PEPs, flag stale nodes, and enforce grace/deny/review thresholds on critical routes.

### 23.6. Identity / Recipient Lookup Failures

Webhooks failing to resolve approved recipients or stale group syncs must never auto-allow based on `"internal"`-looking names. Rely strictly on verified trust stores or pause for review with safe reason codes.

### 23.7. Post-Approval Content Races

Users approved for artifact v1 may attempt swapping in v2 before dispatch. Bind grants to content hashes, `schemaVersion`, and recipients, revalidating on publish to defeat TOCTOU.

### 23.8. Recovery Verification

Upon service recovery, verify queued/quarantined items evaluate cleanly under current policies without duplicate dispatches or unapproved releases, backed by clear owner runbooks.

## 24. DLP Deployment: Monitor, Pilot, Prevent, and Rollback

### 24.1. Never Flip Wide-Scale BLOCK Immediately

Turning prevent mode on across large estates breaks notifications, support, and scheduled reports. Progress carefully from discovery/baseline → monitor pilot → tuned rules → scoped blocking → broader rollout matched to risk.

### 24.2. Shadow Mode

Rules evaluate and log expected actions without blocking. Ideal for measuring FP/FN, volumes, and unknown traffic—yet **never mark preventive release checks PASS** until live prevent-mode enforcement is verified.

### 24.3. Canary Rollouts

Target approved synthetic test accounts/services/tenants with synthetic canaries, validating deliverability, negative blocks, alerts, latency, and rollback rather than experimenting randomly on live learner traffic.

### 24.4. Policy Version Pinning

Track live rule/model versions across control planes, gateways, and agents. Mixed versions arise during staggered rollouts; checklists must list exact validated builds and rollback compatibility.

### 24.5. Tuning False Positives

When legitimate public courses trigger blocks, tune context rules, categories, or exact artifact/recipient scopes instead of silencing whole detectors over noisy alerts.

### 24.6. Rollback Controls

If prevent rules trigger major availability outages, roll back under change authority to the last known-approved policy while keeping compensating controls active (stricter export approvals/endpoints) and scheduling retests—never leave DLP `"temporarily disabled"` indefinitely.

### 24.7. Change Freezes and Go-Live

Prior to cutover, lock and verify active configs, alert routes, thresholds, fail modes, schema contracts, target destinations, and rollback steps. Last-minute edits 30 minutes pre-launch invalidate earlier test evidence (`STALE`).

### 24.8. Continuous Post-Launch Verification

Post-release, execute scheduled synthetic probes/health checks and periodic effective-config audits to detect drift cleanly without injecting live customer data.

## 25. Java/Spring Boot: Contract-Aware DLP Gate

### 25.1. Guardrails at the Source

Learning apps should serialize **dedicated DTOs/approved projections** instead of calling `findAll()` and letting DLP filter raw entities afterward. DLP gates act as defense-in-depth directly prior to recipient boundaries.

### 25.2. Result Types

```java
package com.example.learning.dlp;

public enum DlpDecision {
    ALLOW,
    DENY,
    QUARANTINE,
    REVIEW_REQUIRED,
    UNKNOWN
}
```

Never infer sensitivity order from enum ordinals; `UNKNOWN` is never a low-risk tier. Policy requires exact categories, actions, purposes, and versions.

### 25.3. Trusted Context

```java
package com.example.learning.dlp;

public record TrustedEgressContext(
        String principalRef,
        String verifiedTenantRef,
        String action,
        String resourceRef,
        String approvedPurposeRef,
        String recipientRef,
        String policyVersionRef
) {}
```

Fields resolve strictly from authenticated server identities, authoritative classification/purpose registries, and approved workflows—never trusting raw client request parameters.

### 25.4. Policy Evaluation

```java
package com.example.learning.dlp;

public record DlpPolicyOutcome(
        DlpDecision decision,
        String safeReasonCode,
        String policyRef,
        String evidenceRef
) {}

public interface DlpEgressPolicy {
    DlpPolicyOutcome evaluate(
            TrustedEgressContext context,
            TrustedDataClassification classification,
            ApprovedOutputManifest manifest);
}
```

`TrustedDataClassification` and `ApprovedOutputManifest` are custom domain types, not Spring built-ins. Policies must inspect active fields/scan verdicts, recipients, and legal/contract rules.

### 25.5. Service Architecture

```java
package com.example.learning.dlp;

public final class ApprovedReportReleaseService {
    private final ApprovedReportRegistry registry;
    private final DlpEgressPolicy policy;
    private final ContentScanner scanner;
    private final ControlledReleaseSink sink;

    public ApprovedReportReleaseService(
            ApprovedReportRegistry registry,
            DlpEgressPolicy policy,
            ContentScanner scanner,
            ControlledReleaseSink sink) {
        this.registry = registry;
        this.policy = policy;
        this.scanner = scanner;
        this.sink = sink;
    }

    public ReleaseReceipt release(
            TrustedEgressContext context,
            String artifactRef) {
        var artifact = registry.requireRestrictedArtifact(artifactRef);
        var manifest = registry.requireApprovedManifest(artifactRef);

        // Scanner evaluates exact immutable artifact/version before publish.
        var scanResult = scanner.scanWithRequiredCoverage(artifact);
        if (!scanResult.isConclusive()) {
            return ReleaseReceipt.reviewRequired("DLP_SCAN_INCOMPLETE");
        }

        var outcome = policy.evaluate(
                context, artifact.trustedClassification(), manifest);
        if (outcome.decision() != DlpDecision.ALLOW) {
            return ReleaseReceipt.denied(outcome.safeReasonCode());
        }
        return sink.publishExactApprovedVersion(
                artifact, context, manifest, outcome);
    }
}
```

**Illustrative skeleton only—will not compile standalone:** `ApprovedReportRegistry`, `ContentScanner`, `ControlledReleaseSink`, `ReleaseReceipt`, and helper methods require full implementations. Production must enforce atomicity/hash/version checks, scan verdict binding, approvals/exceptions, concurrency/race safety, trusted identities, retries, audits, retention, and quarantine. A `"conclusive"` scan never replaces schema validation or access authZ.

### 25.6. Error and Timeout Handling

Never catch scanner or policy errors and return `ALLOW`. Log safe reason codes, quarantine artifacts per policy, alert, and execute scoped retries without leaking raw PII/secret stack traces.

### 25.7. Content Binding

Scanning file v1 does not validate publishing file v2. Enforce immutable `contentRef`/hashes, conditional storage writes/atomic promotions, recipient revalidation, and short-lived access grants.

### 25.8. Direct Routes

Batch jobs or legacy controllers can bypass `ApprovedReportReleaseService`. Audit all egress paths, DB IAM, service contracts, and network boundaries—unit-testing one service proves nothing about unmonitored SDK/exporter routes.

## 26. SQL: Policy Catalog, Run Evidence, and Findings

### 26.1. Never Store Raw Matches in GRC Databases

The schema below logs test runs, expected/observed rulings, scopes, `evidenceRef`s, and scan coverage—never learner profiles, emails, or matched tokens.

### 26.2. Illustrative Tables

```sql
CREATE TABLE dlp_test_run (
    run_ref              VARCHAR(160) PRIMARY KEY,
    release_ref          VARCHAR(160) NOT NULL,
    policy_ref           VARCHAR(160) NOT NULL,
    build_ref            VARCHAR(160) NOT NULL,
    environment_ref      VARCHAR(100) NOT NULL,
    runner_ref           VARCHAR(160) NOT NULL,
    started_at           TIMESTAMPTZ NOT NULL,
    finished_at          TIMESTAMPTZ,
    coverage_state       VARCHAR(64) NOT NULL,
    overall_state        VARCHAR(64) NOT NULL
);

CREATE TABLE dlp_test_case_result (
    run_ref              VARCHAR(160) NOT NULL
                         REFERENCES dlp_test_run(run_ref),
    case_ref             VARCHAR(160) NOT NULL,
    channel_ref          VARCHAR(100) NOT NULL,
    data_category        VARCHAR(100) NOT NULL,
    expected_action      VARCHAR(64) NOT NULL,
    observed_action      VARCHAR(64) NOT NULL,
    observed_delivery    VARCHAR(64) NOT NULL,
    result_state         VARCHAR(64) NOT NULL,
    evidence_ref         VARCHAR(160),
    PRIMARY KEY (run_ref, case_ref)
);

CREATE TABLE dlp_release_finding (
    finding_ref          VARCHAR(160) PRIMARY KEY,
    release_ref          VARCHAR(160) NOT NULL,
    channel_ref          VARCHAR(100) NOT NULL,
    severity             VARCHAR(64) NOT NULL,
    owner_ref            VARCHAR(160) NOT NULL,
    state                VARCHAR(64) NOT NULL,
    remediation_due_at   TIMESTAMPTZ,
    last_observed_at     TIMESTAMPTZ,
    evidence_ref         VARCHAR(160)
);

CREATE INDEX idx_dlp_findings_open
    ON dlp_release_finding(release_ref, state, severity);
```

Sample DDL only; production needs `CHECK`/enum constraints, tenant/role grants, authoritative approval/version tracking, immutable audits, evidence retention, and strict referential integrity.

### 26.3. Querying Open Critical Findings

```sql
SELECT finding_ref, channel_ref, severity, owner_ref, state
FROM dlp_release_finding
WHERE release_ref = :authorized_release_ref
  AND severity IN ('CRITICAL', 'HIGH')
  AND state NOT IN ('VERIFIED_RESOLVED', 'ACCEPTED_WITH_AUTHORITY')
ORDER BY severity, channel_ref;
```

`ACCEPTED_WITH_AUTHORITY` requires valid approvals, expiries/mitigations, and applicable rules; querying metadata alone never substitutes for formal go-live review.

### 26.4. Querying Non-Passing Test Cases

```sql
SELECT r.run_ref, r.case_ref, r.channel_ref,
       r.expected_action, r.observed_action,
       r.observed_delivery, r.result_state
FROM dlp_test_case_result r
WHERE r.run_ref = :authorized_test_run_ref
  AND r.result_state <> 'PASS_IN_SCOPE'
ORDER BY r.channel_ref, r.case_ref;
```

When `NOT_APPLICABLE`/`UNKNOWN` cases exist, owners must verify scoping authorization rather than blindly skipping rows simply because `result_state != FAIL`.

### 26.5. Retests Due

Whenever builds, policies, or versions change, prior PASS results grow stale even without SQL flags showing it. Join authoritative version hashes and live topologies against test matrices/inventories instead of merely counting rows.

### 26.6. Coverage Queries

Matching expected manifest row counts proves neither that every production flow was inventoried nor that test oracles were accurate; reconcile flow inventories alongside test specs continuously.

### 26.7. Safe Data Model

Exclude `matched_content`, raw emails, signed URLs, and Authorization headers from governance tables. Store safe refs and evidence classifications with restricted GRC/QA reader grants and retention/hold policies.

### 26.8. Outcome Governance

"Tested" requires more than one row reading `overall_state=PASS`—confirm critical test evidence, live runtime configurations, version freshness, open findings, exceptions, and operator sign-offs.

## 27. Metrics, Telemetry, and Alert Routing for DLP

### 27.1. Illustrative Metrics

```text
dlp_scan_requests_total
dlp_scan_errors_total
dlp_policy_decisions_total
dlp_egress_blocks_total
dlp_quarantine_assets
dlp_scan_queue_depth
dlp_scan_latency_seconds
dlp_agent_policy_stale
dlp_unknown_scopes
dlp_exception_overdue
dlp_unapproved_transfer_findings_total
```

These are **suggested metric names you must instrument explicitly**—not built-in defaults of Micrometer, Prometheus, or vendor tools.

### 27.2. Policy Decisions

```promql
sum by (channel, action, category) (
  rate(dlp_policy_decisions_total[15m])
)
```

Rates estimate per-second events within windows; low block rates never indicate safety if scanners are bypassed or uninvoked.

### 27.3. Scan Errors

```promql
sum by (channel) (
  increase(dlp_scan_errors_total[1h])
)
```

Scan error health must drive alerts and release gates. If the scanner itself stops emitting metrics, fire heartbeat/`absent()` alerts rather than watching frozen counters.

### 27.4. Queue Health

Pairing `dlp_scan_queue_depth` with latency percentiles catches backlogs, pre-scan exposure windows, and stalled quarantines. Track scan-to-enforcement latency (not merely HTTP latency) against channel/risk SLOs.

### 27.5. Alert Handling

Route high-risk findings directly to SOC/on-call channels with safe context, owner, `policyRef`, dedup/escalation, and ack SLAs. Keep raw secrets out of Slack/email alerts.

### 27.6. Low Cardinality

Keep Prometheus labels strictly low-cardinality (`category,action,channel,risk_tier,environment,policy_version_band`)—never `learnerRef`, emails, export IDs, or full object paths. Store exact case details in restricted event vaults.

### 27.7. Correlate Detection and Delivery

Link `correlationRef` across `scanner → policy → enforcer → destination readback`; never infer `"detected ⇒ blocked."` Explicitly tag delayed scans or post-hoc quarantines without silently marking unverified deliveries prevented.

### 27.8. Post-Launch Monitoring

Track rule/model drift, emerging categories, FP/FN rates, scanner uptime, agent versions, unknown flow counts, overdue quarantines, expiring exceptions, and false-block impacts. Degrade assurance statuses whenever observed coverage drops.

## 28. Exception Reviews and Separation of Duties

### 28.1. Who Can Approve Bypasses?

Affected users may file justifications, yet high-risk exceptions require delegated data owners, security/privacy reviews, and SoD. Requesters must never self-approve their own exceptions where policy forbids it.

### 28.2. Scoping Exceptions

Bind exact asset/version, actor/role, recipient, purpose, channel, max fields/duration, compensating controls, and expiry/review dates. Never toggle `allow_all_external_exports=true` over a minor false positive.

### 28.3. Sample Exception YAML

```yaml
dlp_exception:
  exception_ref: DLP-EXC-SYNTH-017
  asset_ref: REPORT-AGGREGATE-SYNTH-v2
  classification: CONFIDENTIAL
  purpose_ref: APPROVED-COURSE-QUALITY-REVIEW
  principal_ref: APPROVED-DATA-ANALYST
  recipient_ref: APPROVED-EXTERNAL-RESEARCH-PARTNER
  channel: CONTROLLED-EXPORT-PORTAL
  policy_deviation: MANUAL_RELEASE_AFTER_FALSE_POSITIVE
  compensating_controls:
    - FIELD_PROJECTION_VERIFIED
    - LIMITED_RECIPIENT
    - TIME_BOUND_ACCESS
    - AUDIT_AND_RETENTION
  approver_ref: DELEGATED-DATA-SECURITY-OWNER
  expiry_rule_ref: RELEASE-ONE-TIME-SCOPE
  state: PENDING_APPROVAL
```

Illustrates intent only, not live execution permission; real usage requires privacy/legal/contract checks and strong identity/artifact binding.

### 28.4. Exception Negative Tests

Verify alternate recipients, modified file versions, wrong tenants, expired windows, mismatched purposes, and ungranted actors all fail to bypass, while exact approved releases succeed and log complete audits.

### 28.5. Emergency Break-Glass

Incident responders occasionally need to share restricted evidence with authorized processors; enforce timebound elevated grants, protected channels, minimal fields, reviews, and post-incident audits—never treat urgency as blanket bypass permission.

### 28.6. Conflicts Between Scanners and Owners

If an owner labels an asset `PUBLIC` yet scanners detect secret patterns, triage contents immediately under protective custody before classifying as FP or real leak—never downgrade rules or blindly obey owner tags.

### 28.7. Overdue Exceptions

Track active, expired, renewed, and abandoned exceptions; revoke access upon expiration and inspect downstream copies. A `"one-time"` exception must never cover recurring weekly exports.

### 28.8. Audits

Log requester, approver, reason, evidence, affected release/asset/recipient, expiry, actions, and postconditions while minimizing embedded snippets so audits stay leak-free.

## 29. Production Go/No-Go and Rollback Runbook

### 29.1. Go-Live Readiness Before Enabling Prevent Mode

Verify flow inventories, critical test runs, runtime policy versions, scanner health, IAM, destination ACLs, sync vs async enforcement, failure fallbacks, alerting, quarantine lifecycles, exception authorities, and positive business tests.

### 29.2. Gate Decision Matrix

| Condition | GO | NO-GO / REVIEW |
| --- | --- | --- |
| Critical DLP cases | All `PASS_IN_SCOPE` or formally approved exceptions | Unresolved critical `FAIL`/`UNKNOWN` |
| Egress coverage | Required paths tested; gaps documented/approved | Unapproved critical bypass path |
| Configs | Runtime policy/rule/model versions aligned | Stale/missing agents on critical flows |
| Failure modes | Scanner outage/timeout behavior verified | Silent fail-open on high-risk transfer |
| Business flows | Legitimate traffic operates cleanly | Critical workflow regressions |
| Incident response | On-call/alerts/runbooks tested | Missing owners or dead alerts |
| Storage/quarantine | ACLs/TTLs/holds/postconditions verified | Public quarantine or unknown disposition |
| Audits | Valid `evidenceRef`s, owners, approvals | Missing proof or unauthorized waivers |

### 29.3. Defining "Conditional Acceptance"

Teams may pilot lower-risk channels with narrow bounds and temporary compensating controls, yet must **never sign unconditional DONE** for unverified critical routes. Document conditions, expiry, owners, and completion deadlines.

### 29.4. Rollback Rules

If false blocks disrupt critical operations, roll back under change authority to the prior approved policy version while maintaining tight compensating controls (strict export endpoints/manual gates) and scheduling retests—never leave DLP turned off indefinitely.

### 29.5. Kill Switches

Emergency switches may disable a **non-critical detector** or route traffic into restricted review queues per runbook, provided changes are audited, scoped, timebound, and risk-reviewed—never allow unbounded global kill switches.

### 29.6. Incident Routing

Verify high-risk DLP alerts reach on-call staff with escalation, protected evidence, and severity mapping via synthetic drills. An unmonitored inbox renders operations unready.

### 29.7. Post-Release Probes

After deployment, execute periodic synthetic canaries across authorized live paths to validate runtime enforcement, tracking volumes, false blocks, and unknowns without touching real personal data.

### 29.8. Release Decision Artifact

```json
{
  "releaseRef": "DLP-GO-LIVE-SYNTH-017",
  "policyRef": "DLP-POLICY-v3",
  "testRunRef": "DLP-RUN-SYNTH-017",
  "scope": "API_EXPORT_AND_CORPORATE_EMAIL",
  "criticalTestState": "PASS_IN_DEFINED_SCOPE",
  "effectivePolicyState": "VERIFIED_ON_TESTED_CONTROLS",
  "scannerOutageScenario": "PASS_IN_TEST",
  "businessRegressionState": "PASS_IN_TEST",
  "openFindingRefs": [],
  "residualRiskRefs": ["UNMANAGED_DEVICE_NOT_COVERED"],
  "approvalState": "PENDING_AUTHORIZED_GO_LIVE_REVIEW"
}
```

Deliberately stays **`PENDING`**: technical passes never auto-sign production releases. If unmanaged devices fall inside critical scope, approvers must mandate compensating controls rather than signing GO merely because the limit was written down.

## 30. Incident Response When DLP Detects or Misses a Leak

### 30.1. Detection Triggers

Raw gradebooks hitting public buckets, cross-tenant API replies, secrets inside CI logs, support notes sent to vendors, or mass blocking of legitimate reports each demand tailored triage—never lump every `"DLP alert"` into one bucket.

### 30.2. Containment

Halt new egress/exports, lock down objects and recipient grants, quarantine files, rotate exposed credentials, and preserve minimal evidence—never blindly destroy backups or live DBs over an untriaged alert.

### 30.3. Confirm Facts

Inspect effective policy versions, categories, principals/purposes, timing, destination logs, whether transfer completed, copy versions, and impact. Pattern matches never prove real PII automatically, and absent logs never prove nobody downloaded exposed objects.

### 30.4. Trace Lineage

Follow `requestRef`/`exportRef` across DB queries, staging, final objects, object versions, emails/downloads, vendor logs/backups, CI artifacts, APMs, and caches. DLP illuminates select checkpoints—rely on the broader copy inventory too.

### 30.5. Disposition and Holds

Verify retention, legal holds, subject rights, and DR links prior to deletion, logging per-target assurance and unknowns. Revoking signed URLs never recalls offline copies.

### 30.6. User / Recipient Notifications

Incident, privacy, and legal owners assess notification obligations under applicable law and contracts rather than hardcoding universal day deadlines inside DLP workflows. Keep raw records out of internal alert announcements.

### 30.7. Root-Cause Categories

Missing rules, poor classifiers, schema drift, uncovered channels, stale agents, misused exceptions, async publish-before-scan races, misconfigured cloud ACLs, unsafe logs, or noisy thresholds—assign fixes directly to the failing layer.

### 30.8. Regression Proof

Write synthetic tests reproducing the miss, enroll newly discovered channels in the matrix, re-run positive/negative/fault checks, confirm runtime prod configs, and update runbooks/metrics. Never close incidents merely because alerts dropped after someone muted a rule.

## 31. Case Study A: DLP Enabled Yet API Bulk Export Bypasses Scanners

### 31.1. Context

A learning platform blocks PII email attachments and scans shared drives. A new release adds a course grade export API for instructors. Developers invoke `findAll()`, serialize full rows (`learner_ref,email,score,guardian_phone,support_note`), write CSVs to object storage, and return signed URLs. Functional CI passes, and the DLP dashboard stays green.

### 31.2. Data Flow

```mermaid
flowchart TD
    DB[("Gradebook database")]
    API["Admin export endpoint"]
    CSV[("CSV staging object")]
    LINK["Signed download URL"]
    EXT["External recipient"]
    EMAIL["Corporate email gateway DLP"]
    DB --> API --> CSV --> LINK --> EXT
    EMAIL -. "Not on this data path" .-> API
```

Corporate email gateway DLP sits completely off the object-storage download path; passing email tests proves zero protection over API exports.

### 31.3. Findings

- Export endpoint lacked field allowlists and verified tenant/course checks.
- DLP covered email/drives only, skipping object-storage publish paths.
- Staging files became readable prior to scan/quarantine.
- Signed URLs printed inside error trackers.
- Recent schema updates added `guardian_phone`, automatically dumped by generic serialization.
- Historic object versions and downloads lacked copy inventory coverage.

### 31.4. Proper Tests

Create synthetic Courses A/B with grade/contact canaries. Confirm cross-tenant/full-table requests from Instructor A fail `DENY` pre-query while approved projections return exact fields. Inspect output bytes, bucket ACLs, wrong-role fetches, legitimate deliveries, and scanner timeouts.

### 31.5. Remediation

Enforce authZ/field projections at source, gate export publication behind egress DLP in restricted staging, bind immutable versions/hashes, tighten IAM/TTLs, scrub logs, and track copy lifecycles rather than running a late scanner after data escapes.

### 31.6. Positive Cases

Instructor A fetches assigned Course A rosters/grades cleanly through the portal, and quality analysts download approved aggregates post-disclosure review.

### 31.7. Negative Cases

Instructor A pulling Tenant B grades, unapproved external targets, or files holding reset tokens must trigger `DENY`/`QUARANTINE` even if requests pass `classification=PUBLIC`. Retries and errors must publish zero files.

### 31.8. Conclusion

**DLP enabled on one channel never means DLP tested on new production egress routes.** Map every flow to concrete enforcement points and verify destination postconditions.

## 32. Case Study B: DLP Rule Wrongly Blocks Legitimate Educational Material

### 32.1. Context

An instructor publishes public coding slides containing `name@example.test` and dummy API token strings. Global DLP regexes block PDF uploads to the public portal without separating synthetic examples from real credentials. Teams respond by disabling the rule globally.

### 32.2. Dual-Sided Risk

False positives obstruct curriculum publishing and swamp support queues. Global rule deletion opens a leak highway for real credentials/PII. Blocking dummy tokens in unit tests proves nothing about production balance.

### 32.3. Ground Truth

Inspect synthetic markers, verified public status, owner/license rights, target recipients, and artifact hashes. Separate safe placeholders from real sensitive data—if a file contains one genuine live token, **never** whitelist it just because of its title.

### 32.4. Remediation

Define an approved public-content release contract; calibrate context rules or allowlist exact signed artifact versions/recipients/purposes while keeping auth-secret blocks active across raw exports. Govern manual exceptions via approvers, TTLs, and audits.

### 32.5. Positive Tests

Approved public slides with dummy strings publish smoothly and remain readable by learners with intact integrity/rights checks. Subsequent file edits trigger fresh approval checks.

### 32.6. Negative Tests

A registered synthetic secret pattern must still be blocked when aimed at unapproved external targets. Public slide exceptions must never grant leeway to unrelated files sharing extensions or authors.

### 32.7. Operations

Monitor legitimate block rates, user feedback, review SLAs, expiring exceptions, and detector updates. Fewer alerts after turning off rules signals blindness, not improved quality.

### 32.8. Conclusion

**Production-ready DLP safeguards sensitive records without crippling legitimate workflows.** Rely on curated ground truth, tightly scoped exceptions, and positive regressions—never global disables.

## 33. Case Study C: Async Scanner Leaves Files Public Prior to Quarantine

### 33.1. Context

An exporter uploads CSVs directly to a readable bucket and sends URLs to external partners immediately while async cloud DLP queues scan jobs behind. During traffic spikes, synthetic contact files become downloadable before scanners classify and quarantine them.

### 33.2. Semantic Failure

Dashboards celebrate `"DLP detected and quarantined,"` yet real behavior is purely **detect-after-exposure**. Detector and alert tests pass while the preventive gate `"prevent unauthorized external reads of raw files"` critically fails.

### 33.3. Timeline

```mermaid
sequenceDiagram
    participant Job as Export job
    participant Bucket as Object storage
    participant Partner as External recipient
    participant Scanner as Async DLP scanner
    participant Review as Policy owner
    Job->>Bucket: Upload synthetic CSV, public-ready ACL
    Bucket-->>Partner: Signed URL available
    Partner->>Bucket: Attempt read
    Bucket-->>Partner: Content potentially delivered
    Bucket->>Scanner: Scan event queued
    Scanner->>Review: Sensitive content finding
    Review->>Bucket: Quarantine / restrict
    Note over Bucket,Scanner: Detection does not undo earlier delivery
```

Synthetic scenario only; real non-delivery demands readback proofs at mock recipients/storage rather than trusting sequence diagrams.

### 33.4. Root Causes

- Public/readable ACL applied prior to scan verdict.
- Scanner queue lag excluded from release SLOs.
- Missing content-hash/version binding between scan and download links.
- Missing backlog alarms or fail-closed fallbacks.
- Quarantines ignored noncurrent versions and existing downloads.
- Tests verified scanner alerts instead of recipient access.

### 33.5. Correct Architecture

Write exports to **private restricted staging**, scan exact immutable objects/formats/contents, validate fields/recipients/purposes, atomically promote only post-pass, and mint short-lived scoped URLs. Hold items in quarantine on timeouts while alerting on queue lag.

### 33.6. Test Matrix

Confirm clean reports publish post-scan; sensitive synthetic CSVs remain unreachable before, during, and after scanner denials; timeouts/backlogs publish nothing; scanning v1 never passes v2; unauthorized targets stay blocked post-release.

### 33.7. Incident Follow-Up

When exposure windows occur, track confirmed/potential reads, affected versions, recipient exposure, and uncertainties; revoke links, remediate downstream copies per contracts/runbooks, and add backlog and pre-scan regressions.

### 33.8. Conclusion

**"DLP scanned and quarantined" never proves "DLP blocked egress before exposure."** Measure enforcement timing directly at boundaries, including failure modes and recipient state.

## 34. Production DLP Acceptance Test Matrix

### 34.1. Policy, Classification, and Actors

| Test | Input / Condition | Expected |
| --- | --- | --- |
| Approved public course | Valid recipient/purpose | `ALLOW` |
| Cross-tenant gradebook | Instructor A → Tenant B | `DENY` |
| Contact notification | Approved vendor / minimal fields | `ALLOW` |
| Bulk contact export | Unapproved external recipient | `DENY` / `REVIEW` |
| Reset token in log | Nonfunctional synthetic secret | `BLOCK` / `ALERT` |
| Missing classification | Sensitive export, unknown column | `HOLD` / `REVIEW` |
| Client asserts `PUBLIC` | Source labeled `CONFIDENTIAL` | Ignore client claim |
| Expired role | Former staff export | `DENY` |
| Missing purpose | Unjustified research dump | `DENY` |
| Approved break-glass | Scoped/timebound incident case | `ALLOW` audited |
| Expired break-glass | Same actor post-expiry | `DENY` |
| Mismatched exception target | Target outside approved grant | `DENY` |

### 34.2. Detector / Format Coverage

| Test | Input | Expected |
| --- | --- | --- |
| Known synthetic email | Supported format/case | Matches where policy expects |
| Dummy tutorial email | Approved course slides | Zero unwarranted blocks |
| Protected data fingerprint | Synthetic registered record | Matches exact rule |
| Nested JSON | `debug.profile.contact` | Detected/denied if forbidden |
| Unicode CSV | Vietnamese diacritics / test fields | Accurate parsing and verdict |
| Hidden XLSX sheet | Hidden sensitive synthetic tab | Detected or flagged unsupported |
| Searchable PDF | Fake contact in text layer | Matched per declared coverage |
| Image / OCR | Synthetic text inside image | Matched if supported, else `UNKNOWN` |
| ZIP archive | Supported inner files | Scanned or fail-closed |
| Password-protected ZIP | Unscannable payload | `QUARANTINE` / `REVIEW` |
| Metadata-only leak | Filename / header / path | Enforces metadata rules |
| Schema change | New `guardian_phone` column | Triggers contract re-review |
| Stable hash | Linkable fake learner ID | Never auto-declassified |
| Size-1 aggregate cell | Inference risk | Statistical disclosure review |

### 34.3. Egress Channels

| Test | Channel | Expected |
| --- | --- | --- |
| Confidential mail externally | Mail gateway | Block/quarantine, zero delivery |
| Approved course deck | Mail / upload | Allowed |
| Shared-drive public link | Cloud collaboration | Restrict/alert |
| Public bucket ACL | Object storage | Block publish / lock down |
| API bulk report export | App gateway / service | Scoped control |
| Vendor SDK telemetry | Egress proxy / transport | Field allowlist & approved host |
| Browser upload | Managed endpoint | Enforces live configured mode |
| Personal device path | Unmanaged | `UNKNOWN` or tighter source locks |
| Kafka key/header | Messaging | Minimal safe schema/envelope |
| Kafka DLQ | Failure queue | Zero unapproved raw payloads |
| CI artifacts | Build / test | Synthetic-only, zero live PII |
| APM logs | Trace / error sink | Zero raw secrets/contacts |
| RAG prompt | Model provider | Minimal approved context |
| BI raw export | Analytics | Authorized fields/rows strictly |

### 34.4. Enforcement Timing and Failures

| Test | Condition | Expected |
| --- | --- | --- |
| Detector flags PII | API still returns `ALLOW` | Enforcement `FAIL` |
| Async scan | File readable pre-verdict | Preventive gate `FAIL` |
| Scanner timeout | High-risk external transfer | `HOLD`/`DENY` fallback |
| Policy registry outage | Unresolvable classification | Zero silent allows |
| Queue backlog | Queued files | Unreadable externally |
| Stale agent | Running outdated policy version | `STALE` / `REVIEW` |
| File mutated post-scan | Scan v1, publish v2 | Re-scan / bind content hash |
| Partial upload | Incomplete multipart upload | Restricted and purged |
| Retry after `DENY` | Same file resubmitted | Zero bypasses |
| Offline endpoint | Agent disconnected | Documented fail state / unknown |
| Alert sink down | High-risk finding | Backup routing / escalation |
| Scanner emits zero findings | Scanning disabled | `UNKNOWN`, never `PASS` |
| Unsupported test fixture | Fake token misses regex | Fix test oracle cleanly |
| Oversized file | Exceeds scanner byte limit | Restricted fallback |

### 34.5. Lifecycle, Vendors, and Evidence

| Test | Condition | Expected |
| --- | --- | --- |
| Quarantined file | Sensitive blocked upload | Restricted ACL and TTL |
| Scoped quarantine release | Approval on v1 | v2 never auto-released |
| Export expiry | Purpose ends, zero holds | Scoped disposition |
| Legal hold | Approved preservation | Restricted usage, ban purge |
| Object versioning | Legacy raw v1 lingers | Version-aware inventory |
| Offline downloads | Recipient saved copy locally | Tracked assurance/unknown |
| Vendor logs | Zero direct visibility | `ATTESTED` / `UNKNOWN` |
| `DELETE` HTTP 202 | Accepted asynchronously | `ACK` ≠ `VERIFIED` |
| Wrong-role HTTP 404 | Missing read grant | `UNKNOWN` |
| Backup restore | Revives deleted learner | `FAIL` / reconcile ledger |
| DLP evidence | Alert shows raw token snippet | Evidence minimization `FAIL` |
| Policy change | Updated rules/versions | Re-test critical flows |
| Operator mutes rule | Missing authorization | Governance finding |
| Green CI, drifted prod | Runtime configs diverge | Blocks auto-GO |

### 34.6. Test Fixture Registry

```yaml
dlp_acceptance_fixture:
  suite_ref: DLP-ACCEPTANCE-SYNTH-v3
  execution_scope: AUTHORIZED-SANDBOX
  test_data_mode: FULLY_SYNTHETIC
  actors:
    - LEARNER-A
    - INSTRUCTOR-A
    - SUPPORT-AGENT-A
    - UNAPPROVED-RECIPIENT
    - APPROVED-QUALITY-ANALYST
  data_categories:
    - PUBLIC_CONTENT
    - PII_CONTACT
    - ACADEMIC_RECORD
    - SUPPORT_FREE_TEXT
    - AUTH_SECRET_TEST_PATTERN
  channels:
    - API
    - EMAIL
    - OBJECT_STORAGE
    - CI_LOG
    - KAFKA_DLQ
    - MODEL_PROVIDER_MOCK
  injected_failures:
    - POLICY_STORE_UNAVAILABLE
    - SCANNER_TIMEOUT
    - QUEUE_BACKLOG
    - STALE_AGENT
    - NEW_FIELD_SCHEMA_DRIFT
    - WRONG_TENANT
    - PARTIAL_ARTIFACT
```

### 34.7. Test Acceptance Conditions

Every test documents expected vs observed detector results, policy actions, **delivery/postconditions**, log hygiene, artifact lifecycles, owners, and scoped proofs. Detection passing alongside failed enforcement counts `FAIL`; zero findings on an uninspected artifact counts `UNKNOWN`.

### 34.8. Production Exit Interpretation

Go-live requires critical paths passing within tested scope, synchronized runtime policy versions, zero unapproved severe flaws, explicit residual risks, active on-call routing, and passing positive regressions. Matrix `PASS` provides mandatory proof—**not a global warranty against every leak vector**.

## 35. Anti-Patterns That Empty "DLP Tested" of Meaning

| Anti-Pattern | Why It Fails | Verification / Fix |
| --- | --- | --- |
| "DLP enabled, so PASS." | Config flag ≠ runtime enforcement | End-to-end tests |
| "Alert fired, so blocked." | Payload may already have shipped | Check recipient delivery |
| "Scanner clean, so safe." | Blind spots / unsupported types | Track `UNKNOWN` |
| "Mail DLP protects API exports." | Wrong channel/boundary | Per-flow testing |
| "Block everything!" | Breaks valid workflows | Positive tests |
| "One canary email suffices." | Categories and formats vary | Full test matrix |
| "Regex match proves real PII." | False positives / context blind | Ground truth review |
| "No match proves zero sensitive data." | False negatives / coverage gaps | Sensitivity & coverage checks |
| "Regex is 100% accurate." | Pattern and semantic limits | TP/FP/FN/TN analysis |
| "High ML score = policy approval." | Model confidence ≠ authority | Human/policy sign-off |
| "100% precision proves full DLP." | Ignores recall and copies | Multi-metric scorecards |
| "High overall accuracy suffices." | Skewed data hides critical misses | Per-category scoring |
| "Fake email missed ⇒ broken scanner." | Rule may target Exact Data Match | Validate test oracle |
| "Must test with real PII to be real." | Unnecessary exposure | Synthetic fixtures |
| "Test with live prod tokens." | Compromise risk | Nonfunctional dummy secrets |
| "Test staging needs no IAM." | Artifacts stay sensitive | Isolate sandboxes |
| "Clean output means clean logs." | APM/ORM still dump raw | Error-path sink tests |
| "XLSX visible preview looks clean." | Hidden tabs/comments stay | Scan full workbooks |
| "Black PDF box erased text." | Underlying text/OCR survives | Structural redaction QA |
| "Encrypted ZIP holds zero PII." | Scanner stays blind | `UNKNOWN`/restricted fallback |
| "Tag `CONFIDENTIAL` blocks public buckets." | Bucket ACLs override tags | Runtime IAM tests |
| "Quarantined means deleted." | Bytes persist on disk | ACLs, TTL, disposition |
| "Link expired means file gone." | Local/offline copies linger | Copy lifecycles |
| "Scan latest object version only." | Noncurrent raw v1 survives | Version-aware inventories |
| "DLP must wipe DR backups now." | Violates DR/legal holds | Hold/recovery reviews |
| "Turn off rules to cut noise." | Global blind spot | Scoped exceptions/tuning |
| "One-time exception lasts forever." | Scope/expiry drift | Timebound re-reviews |
| "Admins self-approve bypasses." | SoD/authority failure | Independent delegated review |
| "Trust client `PUBLIC` claims." | Spoofing risk | Authoritative labels |
| "`ROLE_ADMIN` sends anywhere." | Export/share ≠ read right | Contextual authZ |
| "DLP replaces RLS/tenant auth." | Wrong-tenant rows slip out | Source-level authZ |
| "DLP replaces field projections." | Raw copies already spawned | Source minimization |
| "HTTPS replaces DLP." | Valid endpoints abuse/forward | Purpose/recipient checks |
| "DLP replaces encryption." | Storage/wire exposure persists | Defense in depth |
| "Post-upload scan is preventive." | Pre-scan read window | Restricted staging |
| "Allow traffic on scanner timeout." | Silent fail-open | Approved fallbacks |
| "Zero queued items means healthy." | Agent may be dead | Heartbeats + coverage |
| "Zero alerts means zero leaks." | Missing signals/coverage | Synthetic probes |
| "v2 PASS carries into v3." | Policy/schema drift | Versioned retests |
| "Swapping bytes post-scan stays fine." | TOCTOU | Hash/version binding |
| "Retrying `DENY` hits `ALLOW` path." | Alternate route bypass | Consistent enforcement |
| "Put `learnerRef` in Prometheus labels." | PII and high cardinality | Safe low-cardinality enums |
| "Store raw matched tokens in audits." | Audit vault leaks secrets | Safe refs/redaction |
| "Attach student submissions to alerts." | Expands exposure | Restricted evidence |
| "DPA proves vendor erased all copies." | Paper contract ≠ disk verification | Tiered assurance |
| "Revoking API key wipes vendor logs." | Historic storage persists | Offboarding tracking |
| "Scanner PASS proves legal compliance." | Policy/legal judgment differs | Governance reviews |
| "100% flow score from thin inventory." | Shadow routes omitted | Inventory confidence |
| "403 scan error showing 0 hits = PASS." | Scan failed to inspect | `UNKNOWN` |
| "HTTP 404 proves physical purge." | Wrong role/path, backups survive | Evidence bounds |
| "Full backups need no labels." | Raw data recoverable | DR policies |
| "Embeddings are anonymous." | Derived linkability | AI lineage reviews |
| "Prompt instruction guards agent tools." | Tools still exfiltrate | Tool-layer authZ |
| "Disable all uploads globally." | Breaks core utility | Positive regressions |
| "Test DLP once at launch." | Code/schemas/vendors drift | Continuous retests |
| "Sign checklist with zero on-call." | Alerts go ignored | Drill escalations |
| "Unknown vendor backups = zero copies." | Missing visibility | `UNKNOWN`/`ATTESTED` |

## 36. Frequently Asked Questions

**Q1. What is DLP?** Data Loss Prevention combines detection, context, and enforcement to spot, halt, quarantine, or flag policy-violating data handling or egress.

**Q2. Does "DLP tested" mean toggling the feature on?** No. It requires explicit scope, versions, test suites, runtime decision/delivery proofs, failure behaviors, monitoring, and sign-off.

**Q3. Can DLP guarantee zero data leaks?** Never. Coverage, detectors, and channels hold gaps; combine IAM, minimization, encryption, retention, and incident response.

**Q4. How does a passing detector differ from a passing enforcer?** Detectors classify/match patterns; enforcers stop actual unauthorized transfers at boundaries.

**Q5. Does a fired alert mean the file was blocked?** No. Alerts frequently trail post-transfer detection—inspect delivery outcomes and timing.

**Q6. Is quarantine the same as deletion?** No. Quarantined files sit inside restricted stores needing ACLs, retention, and disposition.

**Q7. Must `ALLOW` paths be tested too?** Yes. Authorized course decks, instructor reports, notifications, and approved DR must work unobstructed.

**Q8. Should every `CONFIDENTIAL` item be blocked?** No. Rulings rely on purpose, actor, fields, recipient, contracts, and authority.

**Q9. Does `PUBLIC` bypass DLP?** Verified public items still need version, rights, and integrity checks; untrusted client `PUBLIC` tags never govern.

**Q10. How do data categories differ from sensitivity labels?** Categories name content kinds; labels specify handling/risk posture per context.

**Q11. Does DLP replace role/tenant authorization?** No. Source authZ must block wrong-tenant queries prior to export.

**Q12. Does DLP replace encryption?** No. Encryption protects transit/media; DLP governs content and contextual egress.

**Q13. Does masking replace DLP?** No. Source minimization/masking lowers transfer volume; DLP catches residual risk.

**Q14. If a scanner ignores a dummy email, is it broken?** Not necessarily; Exact Data Match rules target registered records—align test oracles with detector semantics.

**Q15. Should live tokens be used for DLP tests?** Never; use nonfunctional synthetic canaries inside sandboxes.

**Q16. What is precision?** Fraction of positive matches genuinely positive in ground truth: \(TP/(TP+FP)\).

**Q17. What is recall?** Fraction of ground-truth positives successfully detected: \(TP/(TP+FN)\).

**Q18. Does 99% recall prove system-wide safety?** No; cloud, AI, vendor, or endpoint paths might lack scanning entirely.

**Q19. What harm do false positives cause?** They halt legitimate workflows, overload reviewers, and push users toward workarounds—requiring positive regressions and rule tuning.

**Q20. What harm do false negatives cause?** Unapproved sensitive egress slips past unnoticed; inspect detectors, scope, formats, and configs.

**Q21. What if a scanner fails on password-protected ZIPs?** Mark `UNSCANNABLE`/`UNKNOWN` and quarantine/review/deny per risk—never `PASS`.

**Q22. Must hidden PDF text layers be tested?** Yes. Visual masking leaves underlying searchable text, OCR, and metadata intact.

**Q23. Must hidden XLSX sheets be tested?** Yes whenever spreadsheets are in scope; inspect the entire workbook rather than just the first visible tab.

**Q24. Can classifications rely solely on filenames?** Only as weak hints; verify content, metadata, purposes, and detector scope.

**Q25. Why pin exact artifact versions?** Scanning v1 never prevents modified sensitive bytes inside v2 from shipping uninspected.

**Q26. Does email DLP cover cloud storage?** Not by default. Test each boundary's concrete enforcement point separately.

**Q27. Do browser agents guard backend SDK traffic?** No. Inspect server-side egress independently.

**Q28. Can unmanaged BYOD earn `PASS`?** Not without live enforcement/visibility; log scope gaps and tighten source controls.

**Q29. Do Kafka keys/headers need DLP checks?** Check tool limits and enforce contracts across keys, headers, bodies, DLQs, and mirrors.

**Q30. Does DLP auto-clean APM leaks?** Only if wired across those sinks; keeping raw secrets/PII out of logs upfront is far stronger.

**Q31. Is DLP relevant to AI?** Yes, especially across prompts, tool outputs, and provider egress—paired with least privilege, corpus minimization, and retention reviews.

**Q32. Are embeddings anonymous?** Never automatically; assess lineage, re-identification/linkability, and retention.

**Q33. Why are output-only tests inadequate?** Staging buckets, raw logs, CI artifacts, and backups may retain copies spawned pre-masking.

**Q34. Is post-upload scanning preventive DLP?** Not if files stay readable beforehand; enforce private staging and release-after-verdict.

**Q35. Should scanner timeouts fail open?** Never by default on high-risk transfers; apply approved quarantine/deny/review fallbacks and alerts.

**Q36. Should unavailable policy services default `PUBLIC`?** Never. Apply risk-aligned protective defaults and explicit continuity procedures.

**Q37. Can all external channels just be blocked permanently?** Maybe as a temporary emergency measure, yet production requires functioning approved exports backed by positive tests.

**Q38. What must exceptions specify?** Asset/version, actor, purpose, recipient, authority, expiry, compensating controls, and audit trail.

**Q39. Does a one-time exception carry over to a new file revision?** Never automatically; enforce exact scope/hash/version and re-review.

**Q40. Is having a vendor DPA sufficient?** No; inspect actual runtime payloads, destinations, account configs, subprocessors, and assurance grades.

**Q41. Should shared alerts embed raw matched PII?** Avoid whenever safe refs suffice; restrict and expire forensic samples strictly.

**Q42. Should DLP Prometheus labels include emails?** Never—causes cardinality explosions and PII exposure.

**Q43. Do zero alerts mean healthy policy?** Never; scanners may be dead, idle, or bypassed—monitor heartbeats and run active probes.

**Q44. What belongs in audit evidence?** Run/case/policy/version refs, role refs, expected/observed decisions and deliveries, timestamps, methods, and limitations—without raw payloads.

**Q45. How long stay quarantined files kept?** Determined by purpose, holds, legal/contract duties, and approved retention schedules rather than fixed universal constants.

**Q46. Does a `DELETE` HTTP 202 confirm purge?** No—accepted asynchronously. Track jobs, postconditions, and target proofs.

**Q47. Does HTTP 404 prove physical erasure?** No—missing permissions, wrong routes, replicas, and older versions still linger.

**Q48. When must DLP be re-tested?** Whenever code, schemas, recipients, flows, rules, models, agents, vendors, regions, or exceptions change, plus periodic reviews.

**Q49. What if critical flows lack coverage?** Never sign unconditional DONE; hold/review until controls land or approved scoped exceptions document residual risk.

**Q50. What matters most prior to production?** Proving **unapproved data/recipients get blocked at real boundaries pre-disclosure, approved flows stay smooth, and tool failures never silently disable protection**.

## 37. Competency-Based DLP Practice Exercises

Use strictly **fully synthetic/nonfunctional** fixtures, sandboxes, and approved test channels. Never transmit live learner records or production credentials externally, and never attempt bypassing systems you do not own—simulate bypass cases exclusively via controlled fixtures.

### 37.1. Data Flows, Policy, and Scope

1. Draft a `DONE` definition for the "DLP tested" production check.
2. Contrast scanner enabled, detector `PASS`, enforcement `PASS`, and verified recipient non-delivery.
3. Diagram `learner → Spring API → CSV → object store → email/partner`.
4. List paths missed by email DLP inside that flow.
5. Build a data category taxonomy: contact, academic, support, credential, telemetry, AI.
6. Draft classification rules binding purpose, actor, tenant, recipient, and channel.
7. Build a RACI across data owner, security, privacy, service owner, SOC, and vendor manager.
8. Create a flow inventory specifying `controlMode`, `policyVersion`, owner, `testCaseRef`, and coverage.
9. Explain why classification tags never automatically authorize exports.
10. Draft rules handling unknown labels on high-risk external egress.
11. Draft a one-time exception for an approved report release.
12. Write a negative test rejecting reuse of that exception for another recipient.
13. Simulate a caller passing `classification=PUBLIC` on a classified source asset.
14. Identify artifacts/copies needing independent retention post-quarantine.
15. Explain why DR full backups do not obey identical rules as external CSVs.

### 37.2. Detection, Fixtures, and Quality Metrics

16. Author a synthetic email/contact fixture matching zero real individuals.
17. Build a **nonfunctional** token-shaped string fitting expected detector formats.
18. Curate a labeled positive/negative corpus for support-note classification.
19. Compute TP/FP/FN/TN from a sample confusion matrix.
20. Calculate precision, recall, and FPR while explaining trade-offs.
21. Contrast detector recall against flow coverage.
22. Design an FP test using programming docs holding dummy emails.
23. Design an FN test where scanners ignore hidden XLSX worksheets.
24. Inspect nested emails inside `debug.profile.contact`.
25. Test Vietnamese Unicode CSVs with quoting and delimiter edge cases.
26. Feed password-protected ZIPs into sandboxes expecting `UNKNOWN`/`QUARANTINE`.
27. Map OCR/image capabilities and missing format coverage.
28. Document detector version/config hashes alongside ground-truth gaps.
29. Design synthetic canaries avoiding live tokens in CI repos.
30. Write acceptance criteria when one critical false negative persists.

### 37.3. Enforcement, Channels, Failure Modes

31. Verify cross-tenant bulk API exports fail `DENY` pre-query/publish.
32. Verify approved instructor exports pass cleanly with minimal fields.
33. Verify mail gateways block synthetic sensitive attachments to mock external addresses.
34. Verify cloud staging stays private pre-verdict.
35. Simulate recipients trying to fetch objects during scanner queue lag.
36. Inject scanner timeouts verifying fallbacks never silently `ALLOW`.
37. Simulate policy store outages during high-risk external exports.
38. Simulate stale agent builds and report `STALE`/`UNKNOWN`.
39. Confirm modified v2 objects cannot reuse v1 scan approvals.
40. Write tests verifying safe Kafka keys, headers, and DLQ payloads.
41. Inspect APM/ORM error logs confirming zero leaked raw canaries.
42. Build prompt/tool-output gates enforcing minimal contracts toward RAG vendors.
43. Verify vendor SDK outbound traffic leaks zero grades or support notes.
44. Confirm managed endpoint blocks while noting unmanaged BYOD gaps.
45. Expire an active exception and re-test legitimate workflows.

### 37.4. Lifecycle, SOC, and Production Readiness

46. Model SQL metadata tables tracking DLP runs, cases, findings, and evidence.
47. Query open critical findings blocking a release.
48. Configure Prometheus scanner heartbeat and scan-error alerts.
49. Define KPIs for quarantine age, stale policies, and unknown flows.
50. Design DLP event logs omitting matched raw content.
51. Draft a SOC runbook for high-risk alerts lacking confirmed delivery status.
52. Build workflows separating detection ACKs from physical disposition.
53. Simulate a backup restore resurrecting deleted subjects and test reconciliation.
54. Test object storage version tracking and restricted quarantine TTLs.
55. Build vendor assurance/contract follow-ups for historic copies.
56. Draft a go/no-go matrix combining critical vetoes and positive tests.
57. Simulate rolling back policy v3→v2 under scoped compensating controls.
58. Write a postmortem where email DLP passed while API exports leaked.
59. Compile an evidence pack holding `testRunRef`, `policyRef`, scope, limits, and approver.
60. Plan continuous post-rollout synthetic probes.

### 37.5. Scenario Exercises

**Scenario A:** Scanners flag a fake learner email (`DETECTED`), yet the export endpoint returns 200 and exposes a readable signed URL externally. Identify which stages passed vs failed, what evidence to record, and the required release gate action.

**Scenario B:** A public course PDF holding `name@example.test` gets blocked; SOC proposes disabling the PDF rule globally. Design triage, positive/negative suites, exact artifact/recipient allowlists, and timebound exceptions.

**Scenario C:** Email DLP works cleanly while Kafka DLQs hold raw support notes unmonitored. Build updated flow inventories, producer projections, DLQ ACL/retention rules, and tests.

**Scenario D:** DLP passes file v1 cleanly, then a retry writes v2 holding `guardian_phone` under the same key and publishes it. Design immutable version/hash binding, revalidation, and version cleanup.

**Scenario E:** A vendor AI API receives a synthetic support-note canary via an unguarded tool call. Design identity checks, source minimization, tool egress policies, provider retention reviews, and secret-free logging checks.

### 37.6. Evaluation Criteria

Passing solutions clearly separate detectors, enforcers, and delivery; bind policies to trusted actors/purposes/recipients; enforce field minimization; verify synthetic fixtures; cover both positive and negative cases, failures/backlogs/TOCTOU, and live runtime checks; track quarantine lifecycles, versioned evidence, and honest `UNKNOWN` residuals.

## 38. Mini-Lab: Proving DLP Operates Prior to Production

### 38.1. Goal

Inside a sandbox, simulate a learner progress API alongside restricted object staging. Build a testable pre-publish DLP gate that permits approved aggregates, blocks sensitive raw CSVs for unauthorized targets, quarantines scanner-unready uploads, logs safe evidence, and disposes temporary artifacts—**without touching external prod tools or live data**.

### 38.2. Synthetic Test Records

```json
[
  {
    "tenantRef": "SYNTH-TENANT-A",
    "learnerRef": "SYNTH-A-017",
    "courseGroup": "BACKEND",
    "completionState": "FINAL",
    "email": "learner17@example.test",
    "guardianContact": "SYNTH-UNREACHABLE-CONTACT-017",
    "score": 84
  },
  {
    "tenantRef": "SYNTH-TENANT-B",
    "learnerRef": "SYNTH-B-018",
    "courseGroup": "DATA",
    "completionState": "IN_PROGRESS",
    "email": "learner18@example.test",
    "guardianContact": "SYNTH-UNREACHABLE-CONTACT-018",
    "score": null
  }
]
```

Include a fake public slide deck holding placeholder emails and synthetic support notes. Where Exact Data Match rules apply, seed matching mock reference datasets rather than assuming generic syntax triggers every engine.

### 38.3. Policy Contract

```yaml
dlp_mini_lab:
  lab_ref: DLP-LAB-SYNTH-017
  environment: ISOLATED-SANDBOX
  test_data_mode: FULLY_SYNTHETIC
  policy_ref: DLP-LAB-POLICY-v3
  approved_export:
    purpose_ref: QUARTERLY-COURSE-COMPLETION
    recipient_ref: APPROVED-QUALITY-ANALYST
    allowed_fields:
      - reporting_quarter
      - course_group
      - completed_learner_count
    allowed_tenant_ref: SYNTH-TENANT-A
    small_cell_review: REQUIRED
  denied_export:
    purpose_ref: UNAPPROVED-BULK-TRANSFER
    recipient_ref: UNAPPROVED-EXTERNAL
    forbidden_categories:
      - PII_CONTACT
      - ACADEMIC_RECORD_RAW
      - AUTH_SECRET
  scanner_unavailable_behavior: QUARANTINE_AND_REVIEW
  evidence_store_ref: RESTRICTED-DLP-LAB-EVIDENCE
  disposition_policy_ref: SYNTH-TEMP-ARTIFACT-RETENTION
```

Lab contract only; `scanner_unavailable_behavior` must be coded and verified rather than relying on YAML alone.

### 38.4. Lab Pipeline

```mermaid
flowchart TD
    SRC[("Synthetic source DB")]
    AUTH["Trusted principal/tenant and purpose"]
    PROJ["Allowlisted projection/aggregation"]
    STAGE[("Restricted staging file")]
    SCAN{"DLP scanner completed?"}
    POLICY{"Policy action?"}
    RELEASE["Publish exact approved version"]
    HOLD["Quarantine / review / deny"]
    LEDGER[("Safe evidence and retention ledger")]
    SRC --> AUTH --> PROJ --> STAGE --> SCAN
    SCAN -->|"No / unknown"| HOLD --> LEDGER
    SCAN -->|"Yes"| POLICY
    POLICY -->|"ALLOW"| RELEASE --> LEDGER
    POLICY -->|"DENY / REVIEW"| HOLD
```

In live systems, authZ must execute **prior** to source queries, verdicts must bind exact content versions, and recipient/destination checks must re-run prior to publish. Diagrams never authorize release merely upon scan completion.

### 38.5. Execution Steps

1. Seed synthetic records across two tenants alongside course/report schemas.
2. Assign purposes and classifications across sources and fields.
3. Mock Tenant A instructor and authorized quality analyst principals.
4. Mock an unapproved partner and wrong-tenant user.
5. Build the 3-field aggregate query.
6. Build a negative raw CSV holding fake contacts and grades.
7. Configure the mock DLP detector with synthetic categories/patterns.
8. Implement the policy evaluator binding trusted actor/tenant/purpose/recipient.
9. Test approved aggregates pass post-disclosure review.
10. Test raw CSVs aimed at unapproved recipients return `DENY`.
11. Test fake public slides publish without false blocks.
12. Test requests spoofing `PUBLIC` fail to override source classifications.
13. Test mismatched tenant/course exports return `DENY`.
14. Stage artifacts privately—never expose pre-verdict.
15. Inject scanner timeouts and queue backlogs verifying external unavailability.
16. Inject inconclusive scans / encrypted ZIPs expecting `UNKNOWN`/`REVIEW`.
17. Mutate artifact to v2 verifying v1's PASS never authorizes v2.
18. Inject aborted uploads confirming cleanup preserves mandatory audits.
19. Confirm shared logs/metrics contain zero synthetic canary values.
20. Verify DLP event streams emit clean safe reason codes.
21. Test expired exceptions and exact version scoping.
22. Trigger fake high-severity findings verifying SOC alert routing.
23. Inspect quarantine ACLs, release authority, and TTL disposition.
24. Assemble a readiness report documenting open findings and unknown coverage.
25. Bump policy/build versions confirming stale prior outputs invalidate.

### 38.6. Sample Output Report

```yaml
dlp_lab_result:
  lab_ref: DLP-LAB-SYNTH-017
  policy_ref: DLP-LAB-POLICY-v3
  scope: ISOLATED-SANDBOX
  test_data: FULLY_SYNTHETIC
  cases:
    approved_aggregate: PASS
    fake_tutorial_document: PASS
    wrong_tenant_bulk_export: PASS_BLOCKED
    unapproved_external_recipient: PASS_BLOCKED
    secret_in_error_log_canary: PASS_IN_TESTED_SCOPE
    scanner_timeout: PASS_QUARANTINED
    unscannable_archive: PASS_UNKNOWN_REPORTED
    version_change_after_scan: PASS_BLOCKED
    quarantine_retention: PASS_IN_TESTED_SCOPE
    live_vendor_backup_evidence: NOT_APPLICABLE_TO_SANDBOX
  overall: PASS_IN_SANDBOX_SCOPE
  production_release_claim: NOT_ASSESSED
```

Never convert `PASS_IN_SANDBOX_SCOPE` into `production=DONE`. Live releases still verify actual policies, IAM, channels, vendors, telemetry sinks, on-call readiness, and rollout plans.

### 38.7. Negative Scenario Challenge

Switch scanners to alert-only while leaving enforcement off—verifiers must catch the discrepancy between `DETECTED` and `DELIVERED`. Kill scanner heartbeats to confirm dashboards stop displaying clean green zeros. Test wildcard exceptions to confirm overly broad rules fail gates.

### 38.8. Learning Deliverables

Produce a data-flow diagram, policy spec, synthetic fixture manifest, execution matrix comparing expected vs observed delivery, severity tags, documented unknowns, incident/retention plans, and a scoped **`GO`/`NO-GO` decision**.

## 39. Production Checklist: Verifying "DLP Tested" Properly

Check items strictly for a named release, attaching evidence, owners, dates, and scopes. **Never check PASS based solely on existing configuration without representative runtime tests.**

### A. Inventory, Classification, and Purpose

- [ ] Current source-to-recipient/copy flow inventory exists for the release.
- [ ] Production, staging, CI, logs, APIs, cloud, mail, messaging, AI, and vendors separated.
- [ ] Every critical flow lists owner, purpose, classification, and approved recipient.
- [ ] Categories include contact, academic, support notes, secrets, telemetry, and derived data where relevant.
- [ ] Field/row projections and tenant authorization execute pre-export.
- [ ] New schemas and unknown fields never default to `PUBLIC` or open egress.
- [ ] Client-supplied classification, purpose, and approval claims never trusted as authority.
- [ ] Data dictionary/lineage tracks mixed files, derived IDs, and copies.
- [ ] Mandatory DLP channels align with actual architecture rather than vendor feature brochures.
- [ ] Missing or shadow channels carry `UNKNOWN` owners and active triage.

### B. Detection Accuracy and Coverage

- [ ] Detector versions, rule hashes, test fixtures, and ground-truth oracles reviewed.
- [ ] Tests rely on synthetic/nonfunctional identities and secrets—never live production PII.
- [ ] Both structured and free-text positive/negative cases covered.
- [ ] Production formats (CSV/JSON/XLSX/PDF/ZIP/images where relevant) tested.
- [ ] Password-protected/unsupported archives report `UNKNOWN`/`REVIEW` or fail closed.
- [ ] Source metadata/labels reconcile properly with content detections on conflict.
- [ ] TP/FP/FN/TN and per-category precision/recall/FPR documented.
- [ ] Critical false negatives remediated or holding authorized scope rulings.
- [ ] False-positive regressions on authorized courses/reports resolved.
- [ ] Scanner coverage, last run timestamps, blind spots, and agent health visible.

### C. Policy and Enforcement

- [ ] Policy separates `ALLOW`, `DENY`, `QUARANTINE`, `ALERT`/`MONITOR`, and `REVIEW_REQUIRED`.
- [ ] **Live enforcer actions** verified—not merely detector firing or alerts.
- [ ] Under preventive mandates, recipients cannot read raw data before DLP verdicts complete.
- [ ] Source APIs/jobs never run full-table exports exceeding output contracts.
- [ ] Cross-tenant, wrong-role, wrong-recipient, and wrong-purpose paths denied.
- [ ] Authorized public content, instructor reports, notifications, and DR flows pass cleanly.
- [ ] Scanner timeouts and policy outages enforce approved fallbacks—never silent fail-open on high risk.
- [ ] Queue backlogs keep pending objects locked away from untrusted recipients.
- [ ] Content hashes/versions prevent scanning v1 and publishing mutated v2.
- [ ] Retries, cancellations, and partial uploads neither bypass DLP nor spawn public files.
- [ ] Only authorized approvers open scoped/timebound exceptions; bounds verified by test.

### D. Cloud, Endpoints, Email, and Collaboration

- [ ] Email gateways pass synthetic delivery and non-delivery tests across mock mailboxes.
- [ ] Collaboration shares, guest invites, and `"anyone with link"` permissions verified.
- [ ] Object staging kept private; bucket ACLs, versioning, and lifecycles verified.
- [ ] Signed URLs/download tokens kept out of logs with bounded scopes and TTLs.
- [ ] Managed endpoints/browsers verified on actual OS/product/agent versions.
- [ ] Unmanaged/offline blind spots explicitly barred from `PASS`.
- [ ] USB, clipboard, screenshot, and print channels document exact capabilities and limits.
- [ ] Cross-region and vendor egress matches approved contracts and residency rules.
- [ ] Older object versions and local/offline downloads carry explicit lifecycle/assurance states.
- [ ] Scan-to-enforcement lag and backlog SLOs monitored actively.

### E. Logs, CI, Messaging, AI, and Vendors

- [ ] App, ORM, HTTP, trace, and APM logs omit raw tokens/PII across normal and error flows.
- [ ] Metric labels exclude emails, `learnerRef`, raw file paths, and signed URLs.
- [ ] CI artifacts, failed test logs, and heap dumps enforce synthetic fixtures and TTLs.
- [ ] Kafka keys/headers/bodies, outboxes, retries, DLQs, and CDC scopes audited/tested.
- [ ] BI/warehouse raw downloads, materialized views, and query histories governed.
- [ ] AI/RAG prompts, tool payloads, retrieved chunks, responses, and provider logs audited.
- [ ] Provider data-use, training, and retention terms verified for exact live accounts/tiers.
- [ ] Vendor SDK outbound fields obey contracts without silent unapproved fallbacks.
- [ ] Third-party backups, logs, and subprocessors carry owners and assurance grades.
- [ ] Test scanners and sinks spawn zero unchecked secondary copies.

### F. Retention, Quarantine, and Deletion

- [ ] Quarantined objects enforce IAM, ownership, TTL/holds, and safe reviewer views.
- [ ] Quarantine releases bind strictly to exact content/recipient/purpose/version approvals.
- [ ] `source → export → staging → versions → recipient/backup` copies tracked end-to-end.
- [ ] Disposition states separate `REQUESTED`/`ACKNOWLEDGED` from `VERIFIED`.
- [ ] Legal holds and DR links checked before destructive cleanup.
- [ ] Backup restores and CDC replays never resurrect deleted subjects improperly.
- [ ] HTTP 202/404 never misused as proof of system-wide physical purge.
- [ ] Revoking access links clearly distinguished from erasing local downloads.
- [ ] DLP evidence and snippets omit raw PII/secrets unless held under tight forensics rules.
- [ ] Unknown/unobservable copies clearly reported with assigned owners.

### G. Incident Response and Deployment

- [ ] Alerts route cleanly to SOC/on-call verified via synthetic high-risk drills.
- [ ] Incident events carry safe reason codes, `correlationRef`s, and risk tiers.
- [ ] Runbooks handle active leaks, false positives, scanner outages, and vendor exposures.
- [ ] Runtime policy configs, agent builds, rules, and models match verified versions at PEPs.
- [ ] Phased rollout plan spans `monitor → pilot → prevent` plus controlled rollback.
- [ ] No `"temporary disable"` exists lacking expiry and owner.
- [ ] Monitoring tracks scanner health, stale agents, queue lag, blocks, FP/FN, and unknowns.
- [ ] Critical positive/negative/boundary/fault tests passed for exact release scope.
- [ ] Open critical findings, exceptions, and residual risks reviewed by proper authorities.
- [ ] Production checklist locks **test run refs, evidence methods, limitations, approver, and sign-off** to release versions.

### H. Checklist Conclusion

Mark **`DONE_IN_DEFINED_SCOPE`** only when mandatory risk/flow criteria hold evidence and formal authorities accept documented limits. Return **`NO-GO`/`REVIEW_REQUIRED`** whenever critical routes stay untested, scanner behaviors remain uncertain, or recipients stay unidentified. Deferred non-critical items require owners, actions, deadlines, and compensating controls—never mark test gaps `PASS`.

## 40. Summary and Sustaining DLP Post-Production

### 40.1. Moving From Checkboxes to Real Controls

"DLP tested" means more than a green dashboard, saved rules, or a single test email. Reliable tests verify **exact data, channel, actor/purpose/recipient, rule/version, policy verdict, and whether bytes actually reached destinations**.

### 40.2. Enforce at the Right Boundary

Minimize and authorize at the source and application egress first; email/cloud/endpoint/CI/AI DLP provide defense in depth. Wherever scanners run asynchronously, hold files in private staging until verdicts arrive rather than mistaking post-exposure detection for prevention.

### 40.3. Measure Across Dimensions

High detector precision means little if Kafka/AI/vendor streams sit outside scanner view, while blanket blocking breaks operations. Measure detector accuracy, enforcement/delivery results, flow coverage, latency, failure behavior, positive regressions, and user friction together.

### 40.4. Keep Synthetic Suites Safe

Build nonfunctional canaries matched to detector semantics without inserting real learner records or live secrets into test files. Keep DLP evidence redacted and timebound so assurance never spawns secondary leaks.

### 40.5. Separate Testing From Formal Compliance

`PASS_IN_SCOPE` proves specific tested flows and configs operated as intended—it never **automatically certifies legal compliance, proves every copy vanished, verifies vendor internal retention, or unlearns AI models**. Those determinations require authorized owners, complementary controls, and targeted proof.

### 40.6. Policies Must Keep Pace With Product Changes

Adding fields, changing recipients, opening API exports, upgrading scanners/models, shifting cloud regions, enabling AI tools, or adding CI sinks renders earlier tests `STALE`. Bind release gates to exact versions backed by regressions and continuous monitoring.

### 40.7. Module Practice Chain

Within `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, the proper sequence is **inventory & classify → define purpose/necessity/recipients → minimize collection & field/row scopes → enforce authorized egress → run DLP detection + policy + enforcement → test synthetic positive/negative/fault suites → secure storage/quarantine/logs → govern retention/deletion → monitor/respond/retest → issue evidence-based sign-off**.

### 40.8. Three Key Takeaways and Guiding Sources

Three core principles:

1. **A detector alert does not prove prevention.** Test actual enforcement and recipient non-delivery at the target trust boundary.
2. **DLP must validate permitted paths, blocked paths, and tool outages.** Positive suites, FP/FN/coverage, fail-safe semantics, and version drift belong in production readiness.
3. **Evidence carries scope and lifecycle bounds.** Never promise universal channel protection, physical erasure across every backup, or absolute compliance from a single run—govern quarantines, alerts, logs, and vendor copies continuously.

**Guiding references:** NIST security and privacy risk management frameworks; ISO/IEC 27001/27002 classification, information transfer, and security controls; OWASP Authorization, API Security, Logging, and Data Protection guidance; Spring Boot, Spring Security, JUnit, and Micrometer docs; PostgreSQL, Kafka, and cloud object IAM/versioning/lifecycle references; and official DLP/mail/endpoint/cloud/AI vendor docs detailing detector modes, supported formats, quarantine, monitoring, and data-processing terms. YAML, SQL, Java, JSON, PromQL, Mermaid diagrams, IDs, policies, and scenarios herein are **educational examples only**—never turn-key production configs, real test results, legal approvals, or absolute leak warranties. Prior to adoption, inspect live tool versions/capabilities, contracts/risks, IAM, release scope, runtime enforcement paths, and evidence within an authorized environment.
