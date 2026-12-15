# Separating Production and Non-Production Data

> **Chapter:** Internal Data Use  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle: purpose specification, collection minimization, transparency, and data subject rights; applying Privacy by Design, managing sharing, retention, deletion, and privacy impact assessments.  
> **Audience:** Backend/Frontend, QA, Data Engineering, SRE, Security, Product, Privacy/Legal, Data Governance, ML Engineers, and infrastructure administrators.  
> **Practical Deliverables:** A production/non-production separation architecture with data controls, test-data generation standards, an exception workflow when real data is needed, an environment-isolation test suite, and a data-leakage response runbook.

> **Legal note:** This is a technical–governance lesson, not legal advice. Using personal data for testing, analytics, support, or software development remains a processing activity requiring defined purpose, valid conditions, boundaries, and accountability under applicable law. Do not treat “internal to the company,” “encrypted,” or “for testing only” as an automatic basis to copy real data. Illustrative timeframes, thresholds, and identifiers in this lesson are not universal legal obligations.

## 1. The Problem: A Production Copy Can Create a New Risk Environment

A company operates an online learning application. The production database stores emails, learning progress, login history, and support requests. To test a new search feature, an engineer proposes:

> “Copy the real database to staging. Change the admin password and rename the host and that's enough; the data only runs internally.”

The proposal sounds fast and effective, yet raises serious questions:

- Does staging have the same level of access control, encryption, logging, backups, intrusion detection, and permissions as production?
- Can a developer who has permissions in staging—but is not allowed to view learner profiles in production—suddenly read them?
- Can test emails/SMS/webhooks send notifications to real users?
- How long is the snapshot kept, and does it sit on personal laptops or inside CI artifacts?
- Will records already deleted from production return after staging restores an old copy?
- Does using the data for testing fall under the assessed purposes and processing conditions?

Separating **applications** without separating **data, permissions, networks, secrets, transmission paths, and lifecycles** means the organization has not truly separated environments.

**Separating production and non-production data** is the set of principles, architectures, and governance measures ensuring environments that do not serve real end users do not passively receive, access, use, or redistribute production personal data. Every cross-boundary flow must be known, purposeful, approved when required, and verifiable.

### After This Lesson, You Can

1. Distinguish data, systems, environments, and production/non-production access types.
2. Analyze leakage paths across snapshots, database clones, logs, CI/CD, SDKs, warehouses, AI, and technical support.
3. Choose synthetic data, fixtures, mocks, or transformed/reduced-identifiability datasets for specific testing needs.
4. Design isolation for accounts, networks, IAM, secrets, storage, telemetry, and egress paths.
5. Build a bounded exception workflow when real data is genuinely required, with approvals, TTLs, and evidence.
6. Test, monitor, restore, and delete copies in alignment with subject rights and retention.

## 2. What Are Production and Non-Production?

### 2.1. Production Is Not Just a Server Labeled Prod

**Production** is any system or flow processing real data to deliver actual business operations, including APIs, databases, queues, backups, logging, analytics, and connected services. Real user data can live in a component not named “production,” so environment labels do not determine data nature.

**Non-production** covers environments not intended to directly operate live services for end users, such as:

| Environment | Purpose | Common data risks |
| --- | --- | --- |
| Local development | Coding, debugging, trying features | Export files on laptops, git, terminal history, debug logs |
| CI/test runner | Unit/integration tests, builds, scans | Test fixtures containing PII, artifacts, build caches, and secrets |
| Development shared | Branch integration, API testing | Live services called by mistake, broad dev accounts |
| QA/test | Business testing, regression, manual tests | Real profile copies, screenshots, QA staff data |
| Staging/pre-production | Testing near-production releases | Real DB snapshots, live vendor connections, live callbacks |
| UAT | Business users accepting features | Test reports containing customer or employee data |
| Demo/sales | Feature walkthroughs, conferences | Using real customer data on public screens |
| Integration sandbox | Testing vendor/partner connections | Sending personal data to third-party sandbox accounts |
| DR exercise/lab | Recovery drills | Production backups moved to less-controlled infrastructure |
| Data science/ML experiment | Exploration, trial training | Notebooks, feature extracts, and model artifacts holding real data |

**An environment holding real personal data must be evaluated as a personal data processing activity**, regardless of whether it is named dev, staging, sandbox, or notebook. Environment separation is not a database renaming trick.

### 2.2. Distinguishing Data from Environment

| State | Environment | Data | Interpretation |
| --- | --- | --- | --- |
| A | Production | Real data | Primary operational flow; still requires protection and purpose limits |
| B | Non-production | Synthetic data unlinked to real people | Preferred option for most testing |
| C | Non-production | Transformed data still linked to real people | Still requires evaluation and protection as corresponding personal data |
| D | Non-production | Raw production data | High-risk exception, never the default configuration |
| E | Production | Test data | Also risks side effects on real users or analytics |

Case E shows the reverse direction matters too: fake data injected into production can trigger real transactions, send emails, or corrupt real analytics. Isolation rules should be **bidirectional**, not only blocking production→dev copies.

## 3. Why Is This a Privacy by Design Issue?

A production clone creates **a new processing purpose and a new set of storage locations**, even if the goal is only “testing software.” Data collected to deliver courses is not implicitly permitted to be spread across test environments, notebooks, demos, or vendor accounts.

### Six Related Principles

1. **Purpose limitation:** State clearly what must be tested and why corresponding data is needed.
2. **Minimization:** Use only needed fields, volume, precision, and duration; prefer unlinked to real people.
3. **Protection by design and default:** Non-production holds no production data by default; cross-boundary flows must be opened intentionally.
4. **Security and integrity:** IAM, network, encryption, audit, secrets, and rollback capability proportionate to risk.
5. **Storage limitation:** Fixtures, snapshots, exports, and artifacts have distinct lifecycles; never leave indefinitely.
6. **Rights and accountability:** Ability to locate where real data went, fulfill related requests, and prove deletion/retention per applicable conditions.

A staging environment with production-grade security **still does not automatically legitimize** using real data: necessity, conditions, and minimal data must be established first. Conversely, synthetic data still needs security and quality controls so it does not harm production during runs.

## 4. Default Principle: Do Not Copy Real User Data for Testing

**Safe starting point:** Only put synthetic data or fixtures designed for testing into non-production. If production data must be used in an exceptional case, prove **why synthetic/mock/aggregated data cannot suffice**, assess risks, limit scope, and obtain approval per workflow.

### Data Source Decision Matrix

| Need | Preferred option | When to consider alternatives? |
| --- | --- | --- |
| Unit tests checking validation | Artificial fixtures, boundary inputs | Rarely needs real people's data |
| API integration tests | Mock users/tenants and external service stubs | When vendor behavior cannot be simulated, still use sandbox + fake data |
| UI E2E tests | Synthetic accounts, fake journeys | Rare real-data issues needing controlled investigation |
| Load/performance tests | Synthetic datasets preserving appropriate distributions | Need assessed statistical characteristics to simulate load, not personal records |
| Migration rehearsal | Synthetic data matching schema and edge cases | When real distribution is needed, prefer aggregate characteristics or reviewed transformed datasets |
| Debugging a single-profile bug | Reproduce from minimal de-identified sample | If unreproducible, use restricted real-data access workflow |
| Customer demos | Self-created demo seeds | Never use another customer's profile or production demo |
| ML prototyping | Synthetic/aggregate/proxy datasets per goal | Real data for research needs separate purpose, conditions, and environment review |
| Backup drills | Fake copies/snapshots without PII when sufficient | Production restores with real data must be controlled as a separate activity |

**There is no single simple “anonymization” transform for all data.** Assess re-identification risks from rare values, relationships, auxiliary data, timestamps, locations, and uniqueness.

## 5. Threat Model When Separating Production and Non-Production

Good design defends against both malicious intent and internal mistakes.

| Scenario | Data path/risk | Potential consequence |
| --- | --- | --- |
| Developer downloads production dump | Database → laptop → personal cloud drive | Data exposure, missing retention, hard to revoke |
| CI job reads prod environment variables | Secrets → runner → logs/artifacts | Credential exposure, accidental connection/action on production |
| Staging calls live SMS gateway | Synthetic/test events → production vendor | Disturbing real users, unexpected external messages |
| Cloned DB with unmasked emails | Production → staging → email job | Sending test emails to real users |
| “Hashed” sample still linkable | Dump → non-prod → analyst | Re-identification via auxiliary data or mapping keys |
| Logging during tests | Real payload → error logs/observability | Unintended copies, overly broad access |
| Sandbox SDK collects device info | Browser test → analytics vendor | Out-of-scope sharing of tester device/account data |
| Backup restore | Prod snapshot → lab → processing job | Resurrecting deleted records, running stale pipelines |
| Production data in models | Feature extract → notebook → model artifact | Memorization/disclosure via models or checkpoints |
| Dev environment shares IAM | Dev credential → prod resources | Boundary crossing, deleting/editing/reading real data |
| Test artifacts lack TTL | Reports → object store → long-term | Over-retention, hard to trace origin |
| SRE acts on wrong cluster | Migration/DELETE command in wrong context | Impacting live production |

### Threat Models Must Include People and Purpose

Do not ask only “who attacks the system?” Also ask: **which staff can see real data, why do they need it, where are copies stored, which vendors receive it, how long does it stay, and can users exercise related rights?**

### Severity Analysis

Evaluate data categories (sensitive, children, location, financial), scale, linkability, access rights, storage locations, recipients, revocability, and verifiability. Never score risk solely by dump file megabytes: a single row containing sensitive info can cause major harm.

## 6. Isolation Boundaries to Design Together

| Boundary | Production | Non-production | Signs of incomplete separation |
| --- | --- | --- | --- |
| **Cloud accounts/tenant projects** | Prod owners, policies, and permissions | Separate accounts/projects per risk level | Dev admin manages prod too with one credential |
| **Identity/IAM** | Production roles/service identities | Separate identities and scopes, JIT if needed | Dev role has `SELECT` on prod tables |
| **Network and egress** | Routes for primary flows | Rules block unneeded prod targets by default | Staging calls prod DB or sends real SMS |
| **Storage and databases** | Prod stores and snapshots | Separate synthetic stores, keys, and lifecycles | Cloned prod DB sits in staging |
| **Secrets/keys** | KMS/secrets/prod identities | Test secrets unusable in production | Same vendor API token for both |
| **CI/CD** | Gated prod deploy pipelines and rights | Separate non-prod runners, artifacts, permissions | Dev runner can read prod credentials |
| **Observability** | Controlled real-data logs | Test logs, no raw prod log imports | Prod logs copied into QA dashboards |
| **External parties** | Production vendor accounts/endpoints | Sandbox accounts, fake recipients, or sinks | Tests hit vendor's production endpoint |
| **Backup/DR** | Prod data and retention | Lab restores evaluated separately | Prod snapshots open to all testers |
| **Workstations** | Prod access via controlled tools | Local mock data | Prod dumps sitting in staff Downloads folders |

**Logical isolation can fit some architectures**, provided you prove access limits, configuration, permissions, verifiability, and misconfiguration blast radius. For high-risk data, explicit separation of accounts/projects, identities, keys, networks, and storage usually makes boundaries easier to control.

## 7. Reference Architecture Diagram

~~~mermaid
flowchart LR
    subgraph PROD["Production boundary"]
      PA["Production API"] --> PDB[("Production DB")]
      PA --> PQ["Production events"]
      PDB --> PB[("Protected backup")]
    end
    subgraph CONTROL["Approved data preparation"]
      R["Purpose + privacy review"]
      S["Synthetic generator /<br/>approved transformation"]
      V["Privacy & utility validation"]
      R --> S --> V
    end
    subgraph NONPROD["Non-production boundary"]
      QA["Dev / QA / Staging"] --> NDB[("Test dataset")]
      QA --> STUB["Stub / vendor sandbox"]
      QA --> NLOG["Test-only logging"]
    end
    PDB -.->|"Approved exceptions only,<br/>minimal data, controlled"| S
    V -->|"Dataset with lineage + TTL"| NDB
    QA -.->|"No default prod access"| PA
~~~

### Meaning of the Diagram

- Standard test data comes from **synthetic generators or fixtures**, not production.
- If a production-derived data preparation flow exists, it is a **separate pipeline with scope, conditions, approvers, and export controls**.
- Data transformation must happen **before data leaves the trusted zone**; never copy raw dumps to staging and run field-stripping scripts afterward.
- Post-transformation, evaluate linking/re-identification risk and testing utility.
- Non-production holds no default credentials or routes to production.
- A vendor sandbox is also a **data recipient**; do not assume every sandbox is safe for real data.

## 8. Test Data Approaches: Choosing by Need and Risk

### 8.1. Artificial Fixtures

Handcrafted records: fake learners, fake classes, fake orders, edge cases like Unicode strings or multiple time zones. Great for unit tests, API logic, permissions, and regression. Easy to control, though may miss complex distributions.

### 8.2. Synthetic Data

Data generated via rules, models, or controlled generators **without directly using real records**. For example, one million synthetic learning events with valid time, class, and status structures. If a generator is trained on real personal data, **memorization or disclosure risk must still be evaluated**; the “synthetic” label alone does not prove anonymity.

### 8.3. Masking

Replacing values like email, phone, and name with fake values. Two frequently missed requirements:

1. All related columns, tables, files, logs, and foreign keys must be processed, not only the `users` table.
2. Check whether records remain linkable via combinations of birth date, area code, activity history, location, timestamps, or rare IDs.

**Masking does not automatically equal anonymization.** A dataset with names masked while retaining full location trails can still identify individuals.

### 8.4. Tokenization and Pseudonymization

Replacing IDs with tokens or pseudonymous values can preserve cross-table joins for testing. If a mapping table, key, or linking means remains, the data generally still needs governance as personal data. **Do not store mapping tables in staging alongside tokenized data** unless needed.

### 8.5. Aggregation and Statistics

Replacing person-level data with aggregated counts, time distributions, or group breakdowns. Suitable for performance, dashboard, or algorithm tests not needing real records. Check small groups and reverse-inference from auxiliary data.

### 8.6. Subsetting

Taking fewer rows **does not make data anonymous**. Taking 100 random real profiles still yields 100 personal profiles requiring appropriate purpose, conditions, and protection. Subsetting only reduces impact volume, not individual risk.

### Quick Comparison Table

| Method | Testing value | Risks to remember |
| --- | --- | --- |
| Fake fixtures | Great for logic, authorization, edge cases | May miss real distributions if poorly designed |
| Independent synthetic | Great for volume, schemas, scenarios | Generator might mimic real data too closely; still needs QA |
| Production-trained synthetic | Can preserve statistical properties | Memorization/reconstruction risk, real-source purpose |
| Masking | Can preserve schema relationships | Quasi-identifiers and raw copies may persist |
| Tokenization | Preserves table joins | Tokens/mapping keys can re-identify |
| Aggregation | Great for summary analytics | Small groups and auxiliary data can disclose |
| Real subset | Near-real data | Still personal data, even in small counts |

## 9. Generating High-Quality Synthetic Data Without Exposing Real Data

A good test suite does more than generate “Nguyen Van A” and demo emails. It simulates **relationships and edge cases** affecting business logic while avoiding real people's information.

### Example: An Online Learning System

| Characteristic | How to generate fake data |
| --- | --- |
| Multiple classes | Generate classes and enrollments with consistent foreign keys |
| Progress | Simulate `not_started`/`in_progress`/`completed` states |
| Multi-device users | Fake device IDs linked properly to test accounts |
| Unicode answers | Accented Vietnamese strings, emojis, multi-byte characters |
| Dates/times | Test UTC, time zones, midnight rollovers |
| Subject rights | Include fake subjects' access/erasure/rectification cases |
| Tenant partitioning | Create identical record IDs across tenants to test isolation |
| Multi-subject data | A ticket involving fake buyer, recipient, and staff |
| Races/duplicates | Generate out-of-order events, duplicate messages, stale states |
| Retention | Simulate “expired,” “not yet due,” and “under valid hold” records |

### Rules for Fake Identifiers

- Use clearly test-only namespaces, like `tenant-demo`, `user-demo-001`, non-overlapping with production IDs.
- For emails, use domains reserved for examples/testing per policy and ensure no emails emit to the live Internet.
- For phone numbers, do not pick arbitrary numbers that could belong to real people; use fake identifiers or sandbox sinks that place no real calls/SMS.
- For addresses, IDs, photos, or audio, avoid scraping real profiles from the Internet and calling them “demo data.”
- If mock payloads resemble personal data, control outputs and recipients so tests never transmit externally.

**Fake data still requires interaction controls:** Sending a “fake order” through a live payment/shipping gateway can trigger real transactions or side effects even when the payload holds no real data.

## 10. Testing Needs and Matching Data Strategies

| Test type | What to prove | Data design |
| --- | --- | --- |
| Unit | Functions work with normal/boundary inputs | Independent fixtures, no prod needed |
| Contract/API | Schema, authorization, errors | Synthetic payloads and test tokens |
| Integration | Cross-service flows | Key-linked synthetic datasets; stubs/vendor sandboxes |
| E2E | User journeys | Test accounts/orders and notification sinks |
| UAT | Business stakeholders confirm functionality | Realistic fake scenarios, no customer profiles |
| Performance | Latency, volume, hotspots | Synthetic matching verified distributions |
| Migration | Compatibility, transforms, integrity | Synthetic dataset with complex cases and checksum checks |
| Authorization | Wrong-tenant/IDOR, privileges | Multiple fake users/tenants, varying permissions |
| Consent | DENIED/GRANTED/WITHDRAWN, versioning | Fake states, duplicates, and out-of-order |
| DSAR | Access/rectify/erase across places | Fake subjects with simulated data lineage and copies |
| Retention | Auto-delete/retain on schedule | Fake records with simulated clocks/conditions |
| Disaster recovery | Restore, integrity, no data resurrection | Test snapshots; prod use requires separate exception |
| Analytics/ML | Scale, distribution, quality | Aggregates/synthetic, model risk review |

### Do Not Let “Near-Production” Become “Use Production Data”

Testing near-production **architecture and behavior** can be achieved with identical schemas, service versions, equivalent technical configs, and representative synthetic data. Being “production-like” in infrastructure **does not require** copying real users' identities, phone numbers, and personal histories.

## 11. Classifying and Mapping Data Crossing Boundaries

An environment-separation policy needs to know **which sources hold real people's data** and which paths could carry it into test spaces.

### 11.1. Minimum Required Inventory

| Governance field | Example | Who confirms |
| --- | --- | --- |
| `data_source_ref` | Learner DB or assignment object store | Data Owner/Engineering |
| `environment` | prod, staging, dev, qa, sandbox | Platform/SRE |
| `data_categories` | Email, progress, audio, tokens | Data Owner/Privacy |
| `subject_groups` | Learners, guardians, instructors | Product/Privacy |
| `purpose` | Service operations or assessed testing | Product/Privacy |
| `upstream / downstream` | API → queue → warehouse → notebook | Data Engineering |
| `access_roles` | Support, admin, CI worker, tester | Security/IAM |
| `external_recipients` | Email/AI/analytics vendors | Vendor Management/Privacy |
| `permitted_test_data` | Fixtures, synthetic, approved transformed sets | QA/Data |
| `transfer_exception_ref` | Exception record if any | Privacy/Approver |
| `retention / deletion` | Duration, conditions, and technical mechanism | Data Owner/Privacy/SRE |
| `evidence` | Tests, audits, access logs, deletion records | Security/QA/Ops |

### 11.2. Finding Unexpected Copy Sources

- Manual export commands from BI, Admin consoles, and dashboards.
- Backups/snapshots mounted to dev/test or DR labs.
- File-sharing channels, documents, screenshots, and bug-recording videos.
- ETL/ELT pipelines changing destinations or sharing a data lake.
- Notebooks, cell outputs, model checkpoints, and feature caches.
- CI artifacts, build caches, container image layers, and terminal history.
- Observability tools copying raw request bodies into QA environments.
- Third-party SDKs in staging using production API keys/tenants.
- Support logs containing user-submitted files and identity verification docs.

**Data discovery is continuous:** An inventory omitting a dump file created yesterday does not mean that file does not exist.

### 11.3. Tagging Data for Control

Dataset and purpose identifiers aid change management. For example, `DS-LEARNER-PROGRESS` is not just a single table; it can include downstream copies. Whenever someone proposes copying part of progress to a sandbox, assess **the dataset and the fields actually carried**, including tool-added metadata.

## 12. Data Transformation Must Occur Inside the Trusted Zone

Common mistake: “Copy raw production to staging first, then run the masking script.” In between, data has already been duplicated and may be read, logged, backed up, or synced to out-of-purpose vendors.

### Controlled Data Preparation Pipeline

~~~mermaid
flowchart TD
    P["Protected production source"] --> Q["Approved extract scope<br/>purpose + fields + expiry"]
    Q --> T["Transform inside trusted zone<br/>mask/drop/tokenize/synthesize"]
    T --> A["Privacy validation<br/>privacy risk + test utility"]
    A --> G{"Passes gates<br/>and approvals?"}
    G -->|"No"| X["Discard output<br/>and handle errors safely"]
    G -->|"Yes"| B["Minimal export<br/>via controlled channel"]
    B --> N["Non-production isolated store"]
    N --> R["TTL + access review<br/>lineage + destruction"]
~~~

### Specific Checkpoints

1. **Scope before reading:** Select required columns, record subsets, and timeframes; avoid `SELECT *` without an approved reason.
2. **Restricted-privilege identity:** Data-prep jobs run as authenticated workloads, not under personal admin accounts.
3. **Transform before egress:** Strip or transform data within production-authorized zones; do not ship raw dumps to staging for processing.
4. **Data relationships:** Preserve join keys needed for tests without keeping real identity crosswalks in non-prod unless necessary.
5. **Risk review:** Check small groups, rare fields, free text, URLs, timestamps, coordinates, and indirect IDs.
6. **Utility testing:** Verify transforms preserve constraints/schemas, structure, and edge cases needed for testing.
7. **Destination binding:** Export only to approved projects, buckets, DBs, and recipients with scoped identities.
8. **Minimal audit:** Log source ID, scope, transform version, owner, expiry, and outcome without duplicating PII in logs.
9. **Cleanup:** Temporary data in jobs, backups, logs, and staging areas must follow a defined lifecycle.
10. **Changes:** When sensitive fields are added or schemas change, re-review the transform pipeline before exporting.

### Failing Pipelines Must Fail Safely

If a new column appears that the transform does not know how to handle, **do not automatically pass that column through** to staging. Reject the export or block unapproved fields, alert, and require policy/schema updates.

## 13. Dangerous Mistakes in Masking and Pseudo-Anonymization

An algorithm replacing emails and names can miss data in free text, JSON, URLs, images, attachments, or foreign keys.

### 13.1. Inconsistent Transformation Errors

A database has `learners`, `enrollments`, `support_tickets`, and `progress_events`. If `learner_id` is replaced randomly per table, join tests fail. Yet keeping raw production `learner_id` enables re-identification when combined with logs and auxiliary sources.

**Solution:** A test mapping generated/held inside a trusted zone with restricted scope creates consistent tokens across relationships needed for testing. Do not claim data is “completely anonymous” merely because the mapping is hidden.

### 13.2. Free-Text Field Errors

Tickets can contain “My name is..., phone..., address...”. Masking `requester_email` does not strip PII from descriptions, attachments, or HTML bodies. For free text, **synthetic fixtures** are usually safer; if transformation is still needed, assess separately and never treat regex as guaranteed to strip all identifying info.

### 13.3. Uniqueness Errors

Combinations like rare location + login hour + rare course can identify someone even without names. Very small group counts also expose aggregates to disclosure. Assess risk based on who can access the dataset and their auxiliary sources.

### 13.4. Hashing Errors

Unsalted hashes or hashes over small value spaces (like a small set of phone numbers) can be guessed or matched. HMAC with a separately held key can reduce linking risk in some designs, yet **remains a pseudonymization technique in many contexts**, not proof of anonymity.

### 13.5. Masking Values While Keeping Metadata

Image EXIF, URL queries, IPs, user agents, crash reports, message headers, and device IDs can carry identifying data. Test parts that table schemas do not show.

### Transformed Dataset Checklist

- Permitted fields defined prior to extraction.
- All related tables and records reviewed along lineage.
- Free text/attachments/JSON/logs/metadata not overlooked.
- Secret mappings not co-located with test data unless necessary.
- No raw production values remain in outputs per designed tests.
- Re-identification potential and conclusion limits assessed.
- Still high enough quality for the tests it was created for.
- Has an owner, expiry date, deletion path, and reconciliation method.

## 14. Identity and Access: Separate Beyond Environment Names

Non-production environments often have many developer, tester, contractor, and service bot accounts. If the same IAM role or token holds production permissions, technical boundaries collapse easily.

### Illustrative Permission Matrix

| Role | Prod read | Prod write | Non-prod read/write | Notes |
| --- | --- | --- | --- | --- |
| Regular developer | No by default | No | Scoped to dev environment | Debug prod via safe telemetry or special paths |
| QA | No by default | No | Scoped to assigned test projects | No real PII needed to test workflows |
| Dev CI runner | No | No | Build/test resources only | Cannot read prod secrets or dumps |
| Ops data engineer | Per approved tasks | Per approved tasks | Separate environments | Separate identity, logs/audit, periodic reviews |
| Production SRE | JIT per real need | JIT and risk-proportionate approval | Separate rights to avoid mistakes | Break-glass must have guardrails and audits |
| Vendor tester | No | No | Authenticated, restricted sandbox | Never issue prod tokens |
| Special dataset prep job | Approved source subset only | No prod write if design allows | Writes only to approved target dataset | Approval, scope, versioning, and expiry |

**This table cannot be treated as a universal policy for every organization.** The goal is clearly defined roles and scopes without granting the same broad rights across both environments.

### Priority Measures

- Separate identities/workload accounts for production and non-production.
- Least-privilege roles separating read/write/export and destructive actions.
- MFA, SSO, JIT/just-enough-administration for sensitive permissions where appropriate.
- Review permissions for role-transferring staff and offboarded contractors.
- No shared administrator accounts or cross-environment long-lived tokens.
- Prevent developers from self-approving high-risk production copy requests.
- Centralized access logging with appropriate scope/retention, avoiding excess raw PII logs.

### Protect Emergency Paths Too

Operational break-glass access may need to exist, but must limit who, duration, purpose, scope, monitoring, and post-event review. Do not use “emergency” as a routine path to copy user data to laptops.

## 15. Network and Egress: Preventing Unintended Bidirectional Connections

### Risks from Accidental Connections

- A staging script hits the production database hostname due to a fallback configuration.
- A dev service has a network route to prod and over-privileged credentials.
- A sandbox webhook points back to the enterprise's live endpoint.
- Staging sends emails/SMS to real users because it uses the same vendor API key.
- An external API receives test data under the production tenant and mixes both streams.

### Control Layers

| Layer | Recommendation |
| --- | --- |
| Project/VPC/Network | Segmentation, route controls, and need-based access restrictions |
| DNS/config | Environment-verified endpoints, no fallback to prod |
| Firewall/egress | Necessary destinations only, watch for destination drift |
| Workload identity | Services provisioned separately per environment |
| Application gate | API environment binding, tenant/purpose/recipient allowlists |
| Vendor integration | Separate sandbox accounts, test sinks, credentials without prod rights |
| Monitoring | Alerts when non-prod calls production or live services unexpectedly |

### Default Deny Does Not Mean “Disconnect the Entire Internet”

Some environments need to download dependencies, run security scans, or reach external services. Allow **destinations and operations proven necessary**, rather than opening the whole production network for convenience. Measures must cover DNS, proxies, SaaS, service meshes, and cloud permissions—not just IP ranges.

## 16. Secrets, Encryption Keys, and Environment Configuration

### 16.1. Separate Secrets Technically

Production and non-production need separately scoped credentials wherever possible: DBs, object storage, KMS, API tokens, OAuth client secrets, email/SMS providers, webhook signing keys, service-to-service identities, and admin secrets.

**Don't:** Put everything in one config file and toggle `ENV=staging`. A single env-var mistake or log dump can expose production keys.

**Do:** Use a secret manager/vault with separate identities and policies; CI runners must not read production secrets unless part of an authorized, gated prod deploy pipeline.

### 16.2. Encryption Keys

Do not use one key capable of decrypting both production and staging if architecture permits separation. Transformed datasets or backups holding real data still require strict key management. Never treat “encrypted in staging” as default justification to move real data there.

### 16.3. Configuration Separation

| Config | Warning |
| --- | --- |
| DATABASE_URL | May accidentally point to production |
| STORAGE_BUCKET | Test bucket may point to the same real store |
| EMAIL_API_KEY | May send real emails during test runs |
| TELEMETRY_TOKEN | Dev data may enter prod workspace or vice versa |
| CALLBACK_BASE_URL | Target webhook may receive real data or trigger real actions |
| AI_PROVIDER_KEY | Test requests may be stored in live account/project |
| KMS_KEY_ID | Prod token may decrypt real data store |
| FEATURE_FLAGS | May turn on jobs/SDKs collecting outside conditions |

Validate configs automatically before deploy, monitor secret drift, and actively test that non-prod credentials **cannot** operate on production.

## 17. CI/CD and IaC: Isolation Must Be Reproducible

### 17.1. CI Runners Are Not Trusted by Default

CI/CD often executes code from many branches, contributors, and dependencies. If runners hold prod DB credentials or production dumps as fixtures, a dependency flaw or test script can expose data.

### 17.2. Controls to Apply

1. Tier runners by trust level; pull-request jobs cannot read prod secrets.
2. Production deploys have separate permissions and approvals, never sharing dev tokens.
3. Test data generators build synthetic fixtures rather than pulling prod records automatically.
4. Build artifacts, logs, caches, and test reports have lifecycles/TTLs and contain no real PII.
5. Container images, code repos, docs, and notebooks contain no dumps or config secrets.
6. IaC guardrails prevent public buckets, unneeded network paths, and overly broad rights.
7. Automated tests verify non-prod credentials are rejected by prod.
8. Pipelines use sandbox endpoints, never calling production payment/email/SMS by default.
9. When running production migrations, isolate pipelines with clear gates and permissions; test on synthetic first.
10. Review config changes, versions, and post-release drift detection paths.

### 17.3. Git and Artifacts Are Data Storage Environments

A CSV file of customer profiles accidentally committed to a repo can persist in Git history, forks, caches, or clones. Deleting the file from the working tree **does not revoke every copy**. When discovered, trigger incident assessment and appropriate remediation rather than just reverting a commit.

### Principle-Level Policy-as-Code Example

~~~yaml
environment_class: "non-production"
default_dataset_policy: "synthetic_only"
required_isolation:
  separate_workload_identity: true
  deny_production_secrets: true
  deny_default_production_db_route: true
  vendor_sandbox_credentials: true
  no_public_test_data_storage: true
  audit_dataset_exports: true
  protect_ci_artifacts: true
exceptions:
  real_data_transfer: "requires_approved_process"
  automatic_expiry_and_cleanup: true
release_checks:
  fail_if_production_endpoint_in_test_config: true
  fail_if_unapproved_data_fixture_detected: true
  verify_cross_environment_permissions: true
~~~

This is a requirements template, **not a config to paste directly into a specific IaC tool**. Implement via platform-appropriate infrastructure guardrails and tests.

## 18. Logging and Observability: An Easily Overlooked Leak Path

Observability tools often receive more metadata than developers intend: URLs, IPs, request bodies, stack traces, session IDs, user IDs, and values of failing fields.

### Four Scenarios

**A. Copying production logs to dev:** Logs holding real user data are imported into a system readable by many testers.

**B. Sharing telemetry workspaces:** Prod and dev events mix, letting analysts see out-of-scope data or putting real info into demo dashboards.

**C. Exception logging:** On validation failure, middleware serializes the full body, including excess data never stored in the main database.

**D. Debug session recording:** Session replay or screenshot tools capture staging while a tester is using a production account with real data.

### Handling

- Separate telemetry projects/workspaces/tenants and ingest tokens by environment.
- Limit recording payloads, URL queries, cookies, headers, form fields, and attachments.
- Protect and restrict telemetry read access as a personal data source.
- Do not copy raw logs to reproduce bugs when redacted events, correlation IDs, or synthetic reproduction work.
- Automatically test with fake canary strings to detect PII logged in error paths.
- Maintain corresponding retention, access reviews, security monitoring, and deletion workflows.

**Important:** A hashed value in logs can still be a linkable identifier, especially when used consistently across services. Do not automatically call all audit metadata anonymous.

## 19. Vendor Integrations and External Sandboxes

A vendor may provide a sandbox for developers to test APIs, yet that **does not mean real data may be put into it**. A vendor sandbox is a recipient with permissions, purposes, storage regions, retention, subprocessors, and incident procedures that must be understood.

### 19.1. Distinguishing Endpoints and Accounts

| Component | Production | Sandbox/Test |
| --- | --- | --- |
| API credentials | Credentials and scopes for live service | Dedicated test credentials |
| Tenant/account | Operational account holding real data | Test tenant created per policy |
| Recipients | Real business recipients | Test sinks, inboxes, or stubs sending nothing externally |
| Dataset | Fields for approved purposes only | Synthetic/test records |
| Webhooks | Callbacks processing real events | Isolated callbacks, never writing to prod |
| Billing/side effects | May trigger payments/shipments | Test mode must prove zero real side effects |
| Logs | Limited production metadata | Test logs free of production payloads |

### 19.2. Five Questions Before Enabling a Sandbox

1. For what purposes does the vendor use sandbox data; is it stored for training/analytics?
2. Does test data automatically transfer to vendor production or share stores/logs?
3. Are there subprocessors, remote support, or other processing locations?
4. Could it cause real side effects such as SMS, email, payments, or shipments?
5. Is there a deletion API and mechanism to terminate the sandbox project?

**Testing payment APIs:** Use only official vendor test cards/transactions in a designated sandbox; never use real user or corporate payment cards to “test a small transaction” without a separate valid workflow.

### 19.3. When Misconfiguration Points to a Live Endpoint

Block new traffic, revoke misused credentials if needed, identify which requests reached the vendor and which datasets/subjects were affected, assess obligations, and remediate per incident process. Never just fix the URL and pretend data was never sent.

## 20. Debugging Production Bugs Without Dumping Production to Personal Machines

A rare bug occurs only on one specific record; engineering wants to export that profile to a laptop to reproduce it easily. Before doing so, ask: **have lower-data options been tried?**

### Diagnostic Priority Order

1. Use telemetry/error state with minimal metadata and correlation IDs.
2. Reproduce on synthetic data based on **the error structure**, without taking real personal contents.
3. Use fixtures simulating edge cases: unusual characters, missing values, overly long strings, abnormal table relationships.
4. Run diagnostics inside production with narrow permissions and queries, without creating unneeded exports.
5. Use authorized support tools such as read-only views, masked viewers, or an in-place verification job.
6. If still insufficient, open an **exception workflow** with evidence of need, conditions, scope, and a deletion plan.

### Example: Unicode Name Parsing Bug

You do not need 100,000 real names to debug combining characters. Build Unicode fixtures with accented strings, combining marks, emojis, and whitespace. Test parsing, normalization, sorting, and length limits on synthetic data.

### Example: A Record with Abnormal Relationships

If a bug stems from a learner belonging to multiple courses while holding a cancelled enrollment, recreate **the relationship graph** on `user-demo` instead of copying real email, IP, and full history. If source inspection is required to identify the relationship pattern, in-place access by authorized staff for the needed duration is typically lower risk than exporting.

### Do Not Take Arbitrary Screenshots

A production screenshot showing names, addresses, grades, health records, or third-party tickets is still a copy of personal data. When filing issues, use fake/appropriately redacted content and check metadata/attachments. Do not upload screenshots to unreviewed external issue trackers.

## 21. Data Engineering, BI, and ML Experiments

Analytical workspaces tend toward flexibility: an analyst can export CSVs, attach notebooks, build experimental dashboards, or share models. **Self-service data does not mean freedom to replicate personal data.**

### 21.1. Data Warehouses Are Not Free-For-All Staging

If a warehouse holds production data, it falls within live processing scope and requires matching purpose, permission, and retention controls. Creating a `dev` schema inside the same warehouse **does not isolate data** if analysts can query prod tables and save copies into the new schema.

### 21.2. Notebooks and Artifacts

Check:

- Mounted datasets, access tokens, and where the notebook runs.
- Whether cell outputs print sample rows containing PII.
- Auto-saves, checkpoints, notebook history, and git sync.
- Whether feature stores or vector databases retain linkable identifiers.
- Data used in embeddings, prompts, and evaluation outputs.
- Whether model artifacts risk memorizing or disclosing source data.
- Whether MLOps pipelines push artifacts to unapproved registries or vendors.

### 21.3. Synthetic Models Are Not Automatically Anonymous

A synthetic data generator trained on real profiles can leak training examples, especially rare outliers or overfitted models. Evaluate privacy risk, record similarity, and inference or extraction risks within scope, alongside the source-data processing purpose. Never treat the synthetic label as an anonymity certificate.

### 21.4. Safer Analytics Data Architecture

For requests merely testing dashboards:

**Production analytics → reviewed aggregates/characteristics → synthetic generator → test dashboard**.

There is no need to supply person-level event tables to every analyst or test BI environment. When real research genuinely requires personal data, evaluate it as a **separate activity** with appropriate permissions, conditions, infrastructure, and retention—do not call it “non-prod so lighter rules apply.”

## 22. Subject Rights, Retention, and Data in Test Environments

A major failure occurs when a user requests profile erasure, production executes it, yet real-data copies persist in staging. Data held outside primary systems is easily overlooked because the organization treats it merely as “test data.”

### 22.1. Fulfilling Rights Must Account for Real Copies

If a non-production copy **still contains personal data linked to subjects**, include it in the data map and appropriate rights workflows: locate, assess, apply erasure/rectification/restriction or exceptions under law and purpose.

| Non-prod data type | How to govern? |
| --- | --- |
| Independent synthetic, unlinked to real people | Do not treat as real-person records just due to format; still enforce lifecycle and security |
| Self-built fixtures with test emails | Protect sending channels and prevent real side effects |
| Prod pseudonyms still linkable | Treat risks and obligations as potentially person-related data |
| Masked snapshots with quasi-identifiers | Do not assume anonymous; inspect and manage scope |
| Temporarily approved raw prod dumps | Maintain lineage/owner/TTL, enforce rights and scoped deletion |
| Logs holding real data | Treat as personal data source with dedicated retention and access |

### 22.2. Never Keep Copies Indefinitely

Retention for a test dataset must tie to **the test purpose and applicable legal/control conditions**. A lifecycle can follow: create → use → lock/close → delete temporary data → inspect related copies → keep minimal audit metadata per policy. Never pick one fixed day-count for every data category and country.

### 22.3. When Production Deleted It, Yet an Old Staging Snapshot Restores

If staging uses personal data from production, backup restores can reintroduce records validly erased. A **restore guard** is needed: verify data state and apply necessary erasure/restriction decisions before allowing environment use—or avoid restoring real data via synthetic design.

### 22.4. Reduce Rights Overhead by Not Copying in the First Place

A huge practical advantage of independent synthetic data is reducing how many places hold real people's data. **Data minimization at dataset creation** is typically cheaper and more reliable than tooling chains hunting down ad-hoc test copies afterward.

## 23. Exception Workflow When Production Data Is Truly Needed

Some cases are hard to reproduce on synthetic data: rare relational anomalies, high-risk migrations, data-quality reproduction, or specific incident investigations. **An exception is not a default right** and must be evaluated before data transfer.

### Nine Controlled Execution Steps

1. **Describe specific purpose:** Which bug/issue, success criteria, and why synthetic cannot handle it?
2. **Evaluate alternatives:** Fixtures, transforms, aggregates, in-place queries, supervised production troubleshooting.
3. **Define minimal data:** Datasets, fields, records, subject groups, timeframe, sensitive data types.
4. **Privacy/Legal review:** Processing conditions, transparency/rights obligations, sector rules, data transfers if any.
5. **Security/Data/Infrastructure review:** Access, environment isolation, masking, keys, channels, egress, logging, secondary risks.
6. **Authorized approval:** Decision-maker within proper scope; separate approver from requester for high-risk cases.
7. **Controlled preparation and transfer:** Transform before egress, temporary identities, destination allowlists, reference IDs, and output checks.
8. **Time limits and monitoring:** Expiry, owner, access monitoring, detection of unlisted copies, suspension triggers.
9. **Deletion/revocation and verification:** Once need ends, destroy temporary copies, artifacts, credentials, reconcile evidence, and close request.

### Minimum Exception Record

| Field | Question |
| --- | --- |
| `exception_id` | Can the decision be traced? |
| `business_justification` | Why is this data needed? |
| `alternatives_attempted` | Were synthetic/fixtures/at-source debugging tried? |
| `source_scope` | Which tables, columns, records, timeframes? |
| `transformation_plan` | Data-reduction, masking, and residual risk? |
| `recipient_environment` | Which project/account/region receives the data? |
| `actor/access` | Who gets access and for how long? |
| `legal_privacy_review` | How were conditions and rights/retention assessed? |
| `security_controls` | Network, IAM, keys, logs, copy restrictions? |
| `approver` | Who has authority to approve within this scope? |
| `created_at / expires_at` | When may use start and when must it end? |
| `deletion_evidence` | Proof of deletion and handling of copies? |
| `residual_risk` | What cannot be eliminated and who is accountable? |

### Insufficient Reasons for Approval

“We need real data because the bug is hard,” “disk encryption is enabled,” “everyone is an internal employee,” or “only for 3 days” **do not substitute** for evaluating purpose, scope, rights, data flow, and protections.

### Exceptions Cannot Legalize Unlawful Acts

An operational risk acceptor has no authority to waive mandatory legal processing conditions. If data is not permitted for that testing purpose, the right move is **not executing the flow** or redesigning, not signing an internal waiver form.

## 24. Production Data Exception Request Template

The following example **uses fake data only** and is neither a legal form nor a real approval.

~~~yaml
exception_id: "EXC-PROD-DATA-DEMO-003"
requester_role: "Data Platform Engineer"
business_owner: "Learning Product"
source_environment: "production"
target_environment: "isolated-test-project"
purpose: "Reproduce join bug between progress and course enrollments"
reason_synthetic_not_sufficient:
  status: "requires_written_evidence"
  alternatives:
    - "synthetic_graph_with_edge_cases"
    - "diagnostic_query_at_source"
data_scope:
  dataset_refs:
    - "DS-COURSE-PROGRESS"
    - "DS-ENROLLMENTS"
  approved_fields: []
  excluded_by_default:
    - "name"
    - "email"
    - "phone"
    - "free_text"
    - "device_identifiers"
  subject_scope: "not_yet_approved"
transform:
  run_inside_trusted_boundary: true
  transformation_version: "pending"
  linkage_risk_assessment: "pending"
access_and_isolation:
  tenant_project: "isolated-test-project"
  time_bound_identity: true
  prohibit_vendor_egress: true
  no_local_laptop_copies: true
  no_raw_pii_in_logs: true
  encrypt_and_audit_access: true
approval:
  privacy_legal: "PENDING"
  security: "PENDING"
  data_owner: "PENDING"
  risk_approver: "PENDING"
effective_at: null
expires_at: null
cleanup:
  delete_dataset_and_intermediate_files: true
  revoke_temporary_access: true
  inspect_backup_and_artifacts: true
  deletion_evidence_ref: "PENDING"
release_gate:
  allow_live_data_transfer: false
~~~

### Interpretation

- **Empty `approved_fields`** means export is not yet authorized, not `SELECT *`.
- **PENDING** is a status requiring resolution, not automatic approval.
- **Null `expires_at`** means no duration is approved yet, not indefinite retention.
- **no_local_laptop_copies** lowers loss risk, but notebook history, artifacts, and cloud services used must still be checked.
- **deletion_evidence_ref** points to authorized evidence without containing the dump itself.

## 25. Pseudocode: Policy-Based Test Data Provisioning Gate

Pseudocode illustrates authorizing and enforcing conditions before exporting a dataset. Real systems need authentication, transactions, change control, auditability, and proper testing.

~~~typescript
type DataRequest = {
  sourceEnvironment: "production" | "non-production";
  targetEnvironment: "non-production";
  datasetId: string;
  fields: string[];
  purposeId: string;
  targetProjectId: string;
  exceptionId?: string;
};

type Decision =
  | { kind: "ALLOW_SYNTHETIC" }
  | { kind: "ALLOW_RESTRICTED"; approvalVersion: number }
  | { kind: "BLOCK"; reason: string };

async function evaluateDataRequest(
  actor: VerifiedWorkloadIdentity,
  request: DataRequest
): Promise<Decision> {
  if (!await isAuthorizedForProject(actor, request.targetProjectId)) {
    return { kind: "BLOCK", reason: "INVALID_TARGET_OR_ACTOR" };
  }

  if (request.sourceEnvironment === "non-production") {
    const classification = await classifyApprovedTestDataset(
      request.datasetId
    );
    if (classification !== "SAFE_SYNTHETIC") {
      return { kind: "BLOCK", reason: "TEST_DATA_UNVERIFIED" };
    }
    return { kind: "ALLOW_SYNTHETIC" };
  }

  // Do not allow transferring production data to non-prod by default.
  if (!request.exceptionId) {
    return { kind: "BLOCK", reason: "PRODUCTION_TRANSFER_NOT_APPROVED" };
  }

  const approval = await loadActiveSignedException(request.exceptionId);
  if (!approval || !approval.covers(request) ||
      !approval.isWithinApprovedWindow()) {
    return { kind: "BLOCK", reason: "EXCEPTION_SCOPE_OR_TTL_INVALID" };
  }

  if (!request.fields.every(
    f => approval.approvedFields.includes(f)
  )) {
    return { kind: "BLOCK", reason: "FIELD_OUTSIDE_APPROVAL" };
  }

  if (!await verifyIsolationAndTransformPolicy(
    actor, request, approval
  )) {
    return { kind: "BLOCK", reason: "CONTROLS_NOT_VERIFIED" };
  }

  return {
    kind: "ALLOW_RESTRICTED",
    approvalVersion: approval.version
  };
}

// After ALLOW_RESTRICTED:
// 1. Minimal source read inside trusted zone.
// 2. Transform and verify BEFORE export.
// 3. Bind approval version to prevent races.
// 4. Use approved identity, recipient, TTL.
// 5. Log metadata/audit; schedule cleanup and verification.
~~~

### What Pseudocode Cannot Guarantee

There is no out-of-the-box solution here for anonymity evaluation, legal bases, exceptions, masking quality checks, network routes, cloud permissions, or race conditions. This gate must be designed alongside **Privacy/Legal, Security, Data Owner, Platform, and QA**. Do not use this snippet to auto-grant permissions outside a controlled environment.

## 26. When Production Data Leaks into Non-Production

Suppose a developer discovers `prod-users.csv` was uploaded to a QA bucket and a temporary link was shared in chat. Merely deleting the file from the bucket is insufficient.

### Ten-Step Response Workflow

1. **Log:** Create an incident/case with discovery time, handler, and unknown scope noted.
2. **Containment:** Prevent further sharing or reading, lock URLs/credentials, and pause related pipelines.
3. **Preserve necessary evidence:** Do not copy the entire file again; use metadata and appropriate permissions.
4. **Identify source and data:** Fields, subjects, sensitivity, grounded volume estimate.
5. **Locate every copy:** CI artifacts, Git history, snapshots, logs, personal laptops, cloud drives, vendors.
6. **Check actual access:** Based on available audit/logs, explicitly state timeframes lacking evidence.
7. **Escalate to Privacy/Legal:** Assess individual rights, harms, and notification/reporting obligations under applicable frameworks.
8. **Remediate and verify:** Delete/revoke/remediate copies per plan; track open items.
9. **Fix root cause:** Isolate roles, pipelines, code reviews, artifact retention, and guardrails.
10. **Reconcile/close:** Record what was verified, limitations, residual risk, and accountable owners.

### Conclusions to Avoid

- “Nobody downloaded it” when access logging was not fully enabled.
- “Deleted” when only one object was deleted while other copies persist.
- “It was encrypted so there's no risk” when keys were also exposed or authorized users read it.
- “It's an internal environment so no investigation needed” when external parties or staff without need had access.

### Coordination

Security handles technical investigation and containment; Platform/Data trace data paths and fix them; Privacy/Legal determines obligations; Business Owner evaluates operations; SRE and Vendor Management track infrastructure/recipients. Formal RACI must state who holds approval authority and who tracks closure.

## 27. Operating Backups and Disaster Recovery Without Blurring Boundaries

**Recovery drills** are valuable for availability, yet restoring production into a lab with broader permissions creates new privacy risks.

### Three Drill Models

| Model | Priority/conditions |
| --- | --- |
| DR using synthetic data | Preferred for many backup/restore and operational tests |
| DR inside production/protected boundary | May be needed for real recovery verification with matching rights and controls |
| DR in non-prod using real copies | Exception requiring scope, purpose, assessment, approval, TTL, and deletion plan |

### Risk-Avoidance Measures

- Do not use production backups as permanent “seed data” for staging.
- When restoring real data, enforce permissions and protections by **data level**, not lab label.
- Restrict outbound traffic so no real notifications or webhooks fire post-restore.
- Control test accounts and secrets present inside snapshots.
- Account for erasure/restriction decisions occurring after the snapshot timestamp.
- Test cleaning snapshots, caches, exports, and screenshots/logs after drills.
- Document verified scope and any technical limitations.

### Critical Recovery Test

Create a test record with an erased/restricted state after the snapshot is taken, run restore in an appropriate environment, and verify that record **is not brought back into active processing contrary to its new state**. For real data, exact rules must be decided per law and system, not just an `isDeleted` flag.

## 28. Case Study A — Order App Staging Sends Real SMS

### Context

An e-commerce marketplace uses staging to test delivery workflows. Developers clone production orders into staging, replace buyer names, yet **forget to transform recipient phone numbers**. Staging shares the same SMS provider account with production. During an E2E run, hundreds of “Your order has been confirmed” messages go out to real recipients.

### 28.1. Root Cause Analysis

| Component | Governance/technical flaw | Consequence |
| --- | --- | --- |
| Data source | Unapproved production clone without field minimization | Real recipient data entered staging |
| Masking | Only replaced names, missed phone field on orders | PII remained linked to real people |
| Credentials | Prod and test shared SMS credentials | Test actions triggered real side effects |
| Egress | Staging not blocked from production endpoint/tenant | Lacked an additional defense layer |
| Observability | No alert on abnormal SMS volume from staging | Late detection |
| Retention | Unclear how long staging snapshots were kept | Risk of recurrence |

### 28.2. Better Design Approach

1. Use synthetic orders with fake buyers/recipients and fake shipping states.
2. Separate vendor credentials, tenants, and endpoints for test environments.
3. Use an SMS sink or stub that sends no real messages.
4. Enforce environment binding at the API gateway and deny egress to prod channels.
5. Add automated tests verifying no real contact values exist in datasets.
6. Ensure if one layer is misconfigured, remaining layers still block side effects.
7. Once an incident occurs, investigate affected recipients, timing, response, and obligations via authorized workflow.

### 28.3. What to Verify

Do not stop at “changed prod password.” Prove staging cannot call the production vendor with its own credentials; contact numbers are unsendable test values; real users receive no messages; test logs do not copy person-linked notification contents; old snapshots are handled appropriately.

### 28.4. Lesson

**A data mistake and a configuration mistake compounded into an incident.** Separation must be multi-layered: data minimization, identity, recipient binding, and egress control.

## 29. Case Study B — Authorization Bug in Multi-Tenant SaaS

### Context

A SaaS platform serves multiple schools. In the database, two schools can use identical internal student IDs because data is partitioned by tenant. QA downloads a production subset to test the export API and keeps original student IDs for easy joins. A QA account holds read rights across all tenants in staging.

### 29.1. Risks

- A subset remains personal data while linkable.
- QA can view profiles beyond need and outside assigned tenants.
- Export APIs may lack tenant binding because test data wasn't designed to catch it.
- Retained internal IDs can link back to production via logs or other documents.
- Staging report exports may contain real learners' data.

### 29.2. Improvement Plan

| Area | Measure |
| --- | --- |
| Test data | Generate `tenant-demo-A/B` with intentionally colliding IDs to test isolation |
| Relationships | Generate fake key-linked data consistently |
| IAM | Scope QA roles; never grant cross-tenant access by default |
| API | Verify principal–tenant–record server-side |
| Export | Field allowlists, data status, and appropriate recipients |
| Logging | Do not log real learner info in responses/errors |
| Testing | Wrong-tenant, IDOR/BOLA, privilege escalation, and enumeration |

### 29.3. Essential Test

Create `learner-demo-1007` in `tenant-A` and `tenant-B`. A user in `tenant-A` calls the endpoint with record ID `1007` specifying `tenant-B`: it must be denied without disclosing `tenant-B`'s info. This tests a severe authorization bug without needing any real data.

### 29.4. Lesson

**Synthetic data can be stronger than real data for security testing**, because it allows constructing intentional adversarial scenarios without exposing users.

## 30. Case Study C — Data Science Clones Learning Progress Data

### Context

The Data team wants to test a model predicting learners at risk of dropping out. They take a snapshot of progress, quiz scores, click history, and support notes, uploading it to a cloud notebook. Engineers claim it is “anonymized” because they hashed `user_id` with SHA-256 and dropped the `email` column. The notebook auto-saves sample rows; model checkpoints save to a vendor-managed registry.

### 30.1. Points to Evaluate

1. Are the input fields genuinely needed for the model-testing goal?
2. Can “SHA-256 of `user_id`” be matched against other sources or guessed?
3. Do support note texts contain phone numbers, family names, health info, or addresses?
4. Are children or subject groups requiring deeper impact assessment involved?
5. What roles, purposes, retention, and processing locations apply to the cloud notebook, registry, and AI service?
6. Can the algorithm be tested on synthetic/aggregated data first?
7. Does the model retain traces of real records and risk disclosure via outputs?
8. If learners exercise related rights, how must features/models/outputs be handled?

### 30.2. Practical Approach

**Design phase:** Use synthetic learner journeys or aggregated data to test feature engineering, schemas, performance, and stability.

**If research needs real data:** Define a **separately assessed processing activity**; restrict datasets, subjects, fields, permissions, environments, vendors, storage, access, audits, and end-of-life plans. Never label real datasets “test” to evade accountability.

**Model validation:** Check memorization/re-identification risks and data-use purposes; never conclude a model checkpoint is anonymous just because names were removed.

### 30.3. Conclusion

Environment separation policies must cover notebooks, warehouses, feature stores, and model registries—not just dev databases. In particular, **data derived from production can still relate to individuals**.

## 31. RACI: Who Is Responsible for Internal Data Use?

RACI prevents every team from assuming another team approved cloning data. **R = Responsible (executes); A = Accountable (final accountability for the task); C = Consulted; I = Informed.** The table below is illustrative; organizations must adapt it to actual authority and law.

| Task | Product/Data Owner | Privacy/Legal | Security | Platform/SRE | Data/Engineering | QA |
| --- | --- | --- | --- | --- | --- | --- |
| Define need, purpose, and minimal data | A/R | C | C | I | C | C |
| Verify conditions for using real data in testing | C | A/R | C | I | C | C |
| Classify data and build data map | A for data needs | C | C | C | R | I |
| Design IAM/network/key boundaries | C | C | A for security reqs | R | R per service | I |
| Build synthetic fixtures and test coverage | C | C | C | C | R | A for test quality |
| Design transform pipeline inside trusted zone | C | C | C/Reviewer | R infrastructure | A/R for pipeline | C |
| Approve exceptions and residual risk | A per business/risk authority | A for legal conditions | C | C | C | I |
| Execute approved data export | I | I | C/Review | R transport | A/R data operations | I |
| Delete test data and revoke access | A for closing need | C | C/Review | R infrastructure | R data | C |
| Detect incidents/prevent misuse | I | C | A/R technical security | R | R | I |
| Decide incident notification/reporting obligations | C | A/R | C evidence | C | C | I |

**Note:** The “Approve exceptions” row involves distinct business and legal responsibilities; in a formal RACI, **separate** the business-need/risk decision from the legal-condition decision so each has one clear A, alongside the final approver per workflow. Risk approval may never be used to waive statutory obligations.

### Four-Eyes Rule

For high-risk real-data exports, requester and approver should not be the same person; implementers should not unilaterally expand scope without a new decision. Approvals can scale by risk, yet must maintain auditability and revocability.

## 32. Phased Rollout Plan for Environment Separation

### Phase 1 — Gain Visibility

Inventory environments, cloud projects, databases, snapshots, data lakes, vendor sandboxes, secrets, IAM roles, logs, and production→non-production paths. Locate where real personal data resides and its owners. Use risk assessment to prioritize rather than trying to fix everything at once.

**Deliverables:** Flow diagrams, dataset/environment inventory, permissions, unidentified copies, and risk register.

### Phase 2 — Stop Unnecessary Duplication Paths

Block automated production cloning, strip prod credentials from dev runners, separate vendor sandboxes, prohibit unscoped exports, and establish clear target policies. Provide synthetic fixtures so developers do not have to copy data themselves.

**Deliverables:** IAM/egress/CI guardrails, standard test data sources, and dataset provisioning workflow.

### Phase 3 — Remediate Existing Copies

Classify legacy copies and evaluate deletion, transformation, or moving to controlled zones; inspect artifacts, Git, logs, laptops, backups, notebooks, cloud drives, and vendors. Do not arbitrarily destroy evidence under valid obligations or key investigation data; coordinate with Privacy/Legal and Security as needed.

**Deliverables:** Remediation log, handling evidence, revoked permissions, and unverified gaps.

### Phase 4 — Embed into SDLC

Add environments and test data into threat models, architecture reviews, PR templates, release gates, developer onboarding, and vendor due diligence. Periodically test environment isolation and post-restore resurrection prevention.

**Deliverables:** Standards, tests, ownership, monitoring, exception templates, and review schedules.

### Phase 5 — Monitor Drift

Separating once does not guarantee permanence. Changes in cloud accounts, network routes, SDKs, CI, vendors, feature stores, logging code, or access holders can reopen flows. Combine drift detection with event-driven reviews.

**Deliverables:** Owner-assigned risk metrics, actionable alerts, re-testing on changes, and updated records.

### Work Prioritization

Prioritize locations holding sensitive/children's data, broad access or Internet egress, ownerless copies, shared prod/dev credentials, and automated copy pipelines. Do not judge risk solely by how easy or hard a fix is.

## 33. Testing Environment and Data Isolation

A test suite must include **negative tests**: intentionally attempting unauthorized actions to prove they are blocked. Testing only functional happy paths in staging is insufficient.

| ID | Test | Expected result |
| --- | --- | --- |
| ISO-01 | Dev service uses production DB URL | Connection rejected or deployment blocked |
| ISO-02 | PR CI runner requests production secret | Secret inaccessible |
| ISO-03 | Staging calls production SMS vendor | No real SMS sent; route/credential blocked |
| ISO-04 | Test API key used against production tenant | Unauthorized |
| ISO-05 | QA role queries production dataset | Access denied or requires separate authorized JIT path |
| ISO-06 | Test fixture contains fake PII canary values | Detection and blocking of improper storage/routes verified |
| ISO-07 | API receives non-allowlisted fields | Excess fields neither stored nor exported |
| ISO-08 | Schema adds sensitive column lacking transform | Test-data prep pipeline halts safely |
| ISO-09 | Masked dataset contains free text and attachments | Assessed separately; raw text kept out of non-prod |
| ISO-10 | Records hold rare quasi-identifiers | Risk review catches identification hazard |
| ISO-11 | Synthetic generator duplicates real records | Overlap/leakage checked within source scope if applicable |
| ISO-12 | Non-prod exports to unknown endpoint | Blocked by recipient/egress policy |
| ISO-13 | Developer uploads prod dump to CI artifact | Guardrail/alert and handling workflow triggered |
| ISO-14 | Test log records raw request with canary | Redaction and log checks flag violation |
| ISO-15 | Notebook auto-saves sensitive output | Storage, access, and cleanup controls enforced |
| ISO-16 | Tenant-A reads Tenant-B record with same ID | Authorization denies without leaking data |
| ISO-17 | Synthetic email points to external mailbox | Sink/recipient validation blocks unintended send |
| ISO-18 | Prod copy request lacks exception | Data transfer permission denied |
| ISO-19 | Exception expires while job still runs | Job blocked, access revoked |
| ISO-20 | Destination differs from approved project | Export blocked |
| ISO-21 | Post-test, temporary dataset exceeds expiry | Alert/cleanup and evidence recorded |
| ISO-22 | Subject erased then old snapshot restored | Validly erased data is not reactivated |
| ISO-23 | CI cache/image layer retains dump file | Test catches artifact and blocks release |
| ISO-24 | Vendor sandbox enables unintended retention/training | Must be assessed; never use real data by default |
| ISO-25 | Policy service outage during export | Never fail-open to ship data |
| ISO-26 | System mistakes `ENV=test` for prod | Safeguards prevent side effects or prod edits |
| ISO-27 | Test data written to production warehouse | Stream isolated or properly tagged/handled |
| ISO-28 | Departed employee retains test access with PII | Access review/revocation enforced per policy |
| ISO-29 | Post-offboarding, vendor retains webhook/secret | Revoked, disabled, and verified |
| ISO-30 | Demo file shared publicly | Contains no real people's data or out-of-scope secrets |

### Observe at the Actual Point of Side Effect

To test that non-prod cannot reach the production database, checking only application logs is insufficient. Check credentials, network routes, target-resource audits, or equivalent observations. To prove no real emails were sent, inspect the vendor/test sink, not just internal counters.

### Use Safe Test Data

Never intentionally use real personal profiles to prove filters work. Use fake canary values, sample tenants, and test endpoints. For tests touching live systems, build a risk-appropriate plan with owners and blast-radius limits.

## 34. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| “Staging isn't public so copying real data is fine” | Broad rights, backups/logs, and vendors can still see PII | Assess purpose, data, permissions; default synthetic |
| “Changed names and emails so it's anonymous” | Rare fields, text, locations, IDs still link to real people | Review transformations and re-identification risk |
| Hash production ID then keep whole profile | Can be matched, inferred, or guessed | Reduce source, separate keys, test linkability |
| Copy data first, mask later | Raw dump already left boundary | Transform inside trusted zone before export |
| Tests share production API keys | Sends real SMS/emails/transactions | Separate credentials, tenants, endpoints, and sinks |
| Dev role has read access to prod DB | Exceeds job scope, easy leakage | Least-privilege IAM, JIT, and access reviews |
| Shared telemetry workspace | Mixes test/prod, leaks logs out of scope | Separate workspaces, tokens, and retention |
| Store dumps in Git, CI cache, or notebooks | Creates many hard-to-revoke copies | Scanners, artifact policies, synthetic fixtures, incident process |
| Copy production logs to debug | PII leaks to broadly accessed systems | Redacted telemetry, at-source diagnostics |
| Use bare-bones fixtures | Misses boundary and business bugs | Synthetic edge cases, relational data, and negative tests |
| Use prod subset because “only 100 rows” | Still personal data | Assess per field/person and consider synthetic |
| Assume vendor sandboxes are harmless | Data may hit vendor/training/logs | Assess recipients, policies, and test side effects |
| Separate networks only, share secrets | One token accesses both sides | Separate workload identities and keys |
| Block in UI while batch still uses prod data | Secondary paths cross boundary | Enforce at APIs, queues, jobs, and data storage |
| Policy outage allows export | Fail-open on real data | Block/review and safe recovery paths |
| Test snapshots kept indefinitely | Violates storage limits and grows risk surface | TTLs, owners, cleanup verification |
| DSAR searches only primary production | Non-prod copies persist | Real-data inventory, rights, and deletion propagation |
| Restore old data ignoring new rights | Erased data resurrects | Restore guards and regression tests |
| Staging encrypted so skip other controls | Fails to address purpose, boundaries, and permissions | Defense in depth and Privacy by Design |
| Delete one file when leak discovered | Other copies and accesses remain | Incident response with inventory, containment, evidence |
| Policy exists without tests | Isolation unproven in practice | IaC/CI guardrails, negative tests, periodic reviews |

### Signs of Good Design

New developers can generate sufficient test datasets **without requesting production access**. When real incident investigation is needed, a safe authorized channel exists. Pipelines automatically block unscoped exports. Operators know where real data exists, when copies expire, and what remains unverified.

## 35. Guided Practical Exercises

### Exercise A — Redesigning E-Commerce Staging

Staging is seeded with a production snapshot every week. The dataset holds names, addresses, phone numbers, emails, order notes, and recipient IDs. Staging shares the SMS provider account with production.

**Tasks:**

1. Draw data, network, IAM, secrets, and vendor boundaries.
2. Name at least five leakage or side-effect paths.
3. Design synthetic orders preserving buyer/recipient/order relationships.
4. Select measures preventing real SMS sends even if code calls mistakenly.
5. Plan old-snapshot disposal and cleanup evidence.

**Hint:** Separate in multiple layers; do not just replace customer names and call masking sufficient. Egress sinks and separate credentials are critical.

### Exercise B — Debugging a Production Error on a Rare Account

Some learners have special Unicode characters in their names that crash certificate generation. A developer asks to copy 10,000 production profiles to a laptop.

**Tasks:**

1. Show which Unicode fixtures can reproduce it.
2. Define minimal info bounds if source inspection is unavoidable.
3. Explain why copying the entire table is unnecessary.
4. State rules for screenshots/logs/issue trackers.
5. Specify when the exception workflow must be triggered.

**Hint:** Pick combining characters, lengths, and boundary cases; real emails, learning histories, or phone numbers are unneeded.

### Exercise C — Checking Whether Masked Data Is Still Personal

A dataset strips emails/names and hashes `user_id`, yet retains birth dates, postal codes, access histories, and free-text note strings. Data is shared with many testers.

**Tasks:**

1. List quasi-identifiers and fields likely holding PII.
2. Distinguish masking, pseudonymization, and anonymization.
3. Propose synthetic/aggregation alternatives.
4. Design linkability-risk and test-data-quality checks.
5. Identify who has authority to approve remaining use.

**Hint:** Dropping two identifier columns does not guarantee the dataset is unrelated to real people. Re-identification depends on auxiliary sources and who has access.

### Exercise D — CI Pipeline with Production Rights

A self-hosted runner builds and deploys all environments. Production tokens are exposed in shared variables; pull requests from feature branches can run scripts and read those variables.

**Tasks:**

1. Identify trust boundaries among PRs, CI jobs, artifacts, and production.
2. Design workload identities and separate permissions by pipeline tier.
3. Write at least five tests preventing secret exposure/data copying.
4. Propose IaC guardrails and cache/log protections.
5. Outline response steps if a token may have leaked via build logs.

**Hint:** The goal is that PRs lack prod rights even on deliberate access attempts, not merely masking variables in UI logs.

### Exercise E — Data Team Wants to Test a New Model

A team wants to use support profiles and learner progress for a dropout-risk model. They plan to clone data to a cloud notebook, inspect sample rows, and save checkpoints to a vendor registry.

**Tasks:**

1. Separate learning operational purpose from model development purpose.
2. List datasets, sensitive data, third-party data, and recipients.
3. Design a synthetic prototype phase.
4. If real data is needed, describe the review record and controlled environment.
5. Propose model/data leakage tests and artifact deletion plans.

**Hint:** Derived data and checkpoints do not become anonymous automatically; vendor model registries belong on the recipient map.

### Exercise F — Restoring Data to a DR Lab

SRE plans a drill from a two-month-old production backup. Since then, several subjects completed erasure requests and several permissions were revoked. The lab has a separate network but shares IAM.

**Tasks:**

1. Assess data in the snapshot and changed rights decisions.
2. Propose synthetic DR or conditions required if real data is mandatory.
3. Design restore guards, separate credentials, egress restrictions, and cleanup.
4. Write tests against data resurrection and accidental production commands.
5. Divide responsibilities across SRE, Security, Privacy, and Data Owner.

**Hint:** A separate network is insufficient if roles and keys still hold production rights; DR tests must never become staging's permanent real-data feeder.

### Exercise G — Production Dump Pushed to Git

A JSON file containing 200 real records is committed to a private repo, then a PR runs on CI with logs and artifacts. The file is deleted in the next commit.

**Tasks:**

1. Explain why deleting from the working tree does not resolve it.
2. Trace data paths to Git history, forks, caches, runners, and authorized users.
3. Write a containment, investigation, remediation, owner, and evidence plan.
4. Propose prevention via synthetic fixtures, scanners, reviewers, and CI policy.
5. Distinguish verified facts from unverified access unknowns.

**Hint:** Do not assume a private repo means no unauthorized party accessed it; evaluate from evidence, not assumptions.

### Self-Assessment Rubric

Score each criterion: **0 = unable to execute; 1 = can describe; 2 = can describe with owner and verifiable evidence**.

| Criterion | Level 2 when |
| --- | --- |
| Data flow and purpose | Can find all data/secret paths, knows datasets and accountable owners |
| Alternative data | Selects appropriate synthetic/fixture/masking and knows limits |
| Isolation | Has IAM, network, keys, storage, vendor, and CI guardrails |
| Exception governance | Knows conditions, scope, approval, TTL, and cleanup |
| Rights and lifecycle | Covers retention, DSAR, backup/restore, and deletion conditions |
| Testing/operations | Has negative tests, monitoring, incident handling, and evidence |

Self-study target can be **10/12 points** with at least two negative tests observed at actual processing points. This is not legal compliance certification.

## 36. Pre-Opening Review Checklist for Non-Production

### Purpose and Data

- [ ] Each environment has a defined owner, usage objective, and trust level.
- [ ] Inventory lists datasets, flows, storage locations, subject groups, and real-data sources.
- [ ] Synthetic/fixture data is prioritized by default for testing.
- [ ] No unreviewed automated production clones exist.
- [ ] Test-data fields and volumes are bounded to required scenarios.
- [ ] When transforming real data, transforms run before leaving the trusted zone.
- [ ] Masking/tokenization evaluated for linkability risk and not mislabeled anonymous.
- [ ] Files/text/attachments, logs, metadata, images, and feature data reviewed.

### Technical Boundaries

- [ ] Production and non-production have separate permissions/workload identities.
- [ ] Dev/CI cannot read prod credentials or databases by default.
- [ ] Networks, routes, DNS, egress, and destination bindings verified.
- [ ] Storage/backups/test artifacts are non-public with appropriate lifecycles.
- [ ] KMS/secrets/API tokens separated, least-privilege, and rotated.
- [ ] CI/CD has environment gates, protected artifacts, and no real fixtures.
- [ ] Telemetry/logs do not mix prod/test or log excess raw PII.
- [ ] Vendor sandboxes have separate credentials, tenants, and sinks; real side effects blocked.
- [ ] No production data flows automatically into notebooks, Git, model registries, or cloud drives.

### Exception Governance

- [ ] Request and review workflow exists before using production data.
- [ ] Exceptions record purpose, evaluated alternatives, and minimal data.
- [ ] Privacy/Legal verifies conditions, Security checks risks, authorized person approves.
- [ ] Access is temporary, scope-bounded, via approved transfer channels.
- [ ] End date, owner, cleanup, and copy/artifact verification defined.
- [ ] Risky side effects cannot run if a mandatory condition is unmet.

### Lifecycle, Rights, and Testing

- [ ] Retention applies to person-linked test data, logs, snapshots, and exports.
- [ ] If real PII exists in non-prod, data maps/DSARs include those locations.
- [ ] Restores do not resurrect validly erased/restricted data.
- [ ] Negative tests prove wrong tenants, prod credentials, live vendor endpoints, and out-of-scope exports are blocked.
- [ ] Tests use fake canaries, never real user info to test leaks.
- [ ] Alerts and runbooks exist when cross-environment data/secret drift is detected.
- [ ] Test/incident evidence has access controls, retention, and avoids unneeded PII copies.
- [ ] Changes to schemas, pipelines, SDKs, vendors, networks, or IAM trigger re-review.

### Completion Criteria

Someone uninvolved in design can pick any test dataset and trace:

**Test need → data source → synthetic/personal nature → data-reduction measures → approval → storage/access → routes and recipients → isolation tests → retention/deletion → evidence**.

If it is unknown whether data is real, who has access, or where it gets deleted, record **unverified gaps and owners**—never tick “safe” merely because a bucket is labeled staging.

## 37. End-of-Lesson Self-Check Questions

1. Why is staging with HTTPS and database encryption still not automatically permitted to hold production data?
2. How do you distinguish production/non-production environments from real/fake data?
3. Why must boundary separation cover identities, secrets, networks, logs, CI, and vendors?
4. Can a subset of 100 real profiles be considered no longer personal data?
5. How does synthetic data crucially differ from masked production data?
6. Why must a synthetic generator trained on real data still be assessed?
7. Why does hashing user IDs not automatically become anonymization?
8. How can quasi-identifiers create re-identification risk?
9. Why should raw dumps not be copied to staging before running masking?
10. What sensitive data can sit in free text or image attachments outside the schema?
11. Why does near-production testing not require real users' information?
12. What must be checked before staging calls a vendor's sandbox?
13. Through which paths can CI runners expose production secrets?
14. What data should wrong-tenant tests use to remain both valuable and safe?
15. If someone withdraws consent in production, must pending jobs in non-prod be examined?
16. When a DSAR requests erasure, how are linkable test copies managed?
17. How can restoring an old snapshot resurrect erased data?
18. Which conditions and approvals does a real-data exception require?
19. When a dump file is found in Git, why is deleting it in a new commit insufficient?
20. Why can a security incident occur even if data never leaves the organization?
21. Which tests prove staging cannot send real SMS/transactions?
22. Which decisions must RACI separate among Product, Security, Privacy, and Data?
23. What problems can full request-body logging for debugging create?
24. When schemas or SDKs change, which separation tests must re-run?

**Answer guidance:** Environment separation means separating data, permissions, routes, secrets, vendors, and lifecycles. Synthetic/fixtures are preferred because they avoid creating copies of real users. Masking, hashing, or tokens do not automatically erase linkability; transform before egress and assess risk. CI, logs, backups, notebooks, and sandboxes are also processing environments needing controls. Exceptions need purpose, approval, scope, TTL, and cleanup evidence. Test at points of side effects rather than inferring from missing logs. Subject rights and retention must follow real data everywhere, not only the production database.

## 38. References and Application Guidance

1. **GDPR, Regulation (EU) 2016/679**, especially Article 5 on processing principles, Article 25 on data protection by design/default, and Article 32 on security of processing. Official text: [EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).
2. **NIST Privacy Framework**, approach to privacy risk management across collection, use, storage, sharing, and deletion: [NIST Privacy Framework](https://www.nist.gov/privacy-framework).
3. **NIST SP 800-188, De-Identifying Government Datasets**, guidance on de-identification reasoning and dataset publication risk: [NIST Publications](https://csrc.nist.gov/publications/detail/sp/800-188/final).
4. **NIST SP 800-53**, security/privacy control families for access, auditing, separation, and system governance; choose version and controls fitting context: [NIST SP 800-53](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final).
5. **OWASP Cheat Sheet Series**, guidance on access control, secure logging, secrets, and error handling: [OWASP Cheat Sheet Series](https://cheatsheetseries.owasp.org/).
6. **Vietnam — Personal Data Protection Law No. 91/2025/QH15**, alongside effective implementing decrees such as Decree 356/2025/NĐ-CP; when using personal data internally or in test environments, check actual regulations on processing activities, purposes, roles, rights, and other requirements. Lookup: [Government Gazette](https://congbao.chinhphu.vn/), [Government Legal Portal](https://vanban.chinhphu.vn/).

**Reading principle:** Effective laws and regulations establish obligations; NIST/OWASP and internal standards help design controls. Never conclude that a single masking technique or certified cloud configuration suffices for handling all personal data in non-production.

## 39. Remember and Apply

**Separating production and non-production is not just separating servers: it is separating purposes, data, permissions, transmission paths, recipients, and lifecycles.** Default to synthetic data or intentional fixtures, testing in isolated environments. If real data must be used, there must be a justifiable reason, appropriate assessment, minimal scope, proportionate safeguards, authorized approval, time limit, and post-use disposal evidence.

In your next project, pick **an application with production, staging, CI, and at least one vendor**, draw the boundaries and every data path, replace a production clone with a **synthetic dataset featuring five edge cases**, implement **three negative isolation tests**, simulate **a cross-environment data-routing error**, and then write the remediation runbook and test-dataset deletion criteria. When you prove testing flows need no real user access and exceptions are clearly governed, you have turned *Privacy by Design* into a **verifiable internal data-use principle**.
