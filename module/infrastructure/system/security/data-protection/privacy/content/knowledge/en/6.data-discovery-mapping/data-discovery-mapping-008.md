# Data in Development and Testing Environments

A copy of the production database can help reproduce bugs quickly, yet it can also push thousands of customer records onto developer laptops, staging environments, backup stores, or CI system attachments. From that moment on, personal data exists in more places, is accessed by different groups of people, and may no longer obey the same retention, deletion, and monitoring rules as the source system.

Within the **Data Discovery and Mapping** chapter, this lesson focuses on finding, classifying, and controlling data in **development, testing, and non-production environments**. This is part of the **SECURITY_DATA_PROTECTION_PRIVACY** module: protecting privacy across the entire personal data lifecycle, from purpose specification, data minimization, transparency, and data subject rights to *Privacy by Design*, sharing governance, retention, deletion, and impact assessment.

The goal is not to prevent engineering teams from testing. The goal is to **have sufficiently representative data to verify systems while reducing real people and real information brought into development workflows**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why non-production environments can still hold personal data and trigger privacy obligations.
2. Identify locations data can traverse: developer machines, staging, QA, UAT, CI/CD, logs, bug reports, screenshots, test files, backups, and vendors.
3. Map **sources, purposes, data categories, transfer flows, recipients, copies, retention limits, and deletion methods** in dev/test workflows.
4. Distinguish *synthetic*, *masked*, *pseudonymized*, and *anonymized* data.
5. Choose approaches to build useful test datasets, control access permissions, and keep real info out of unauthorized tools.
6. Handle situations where production data has unexpectedly appeared in a development environment.

## 2. Scope: What Are Development and Testing Environments?

**Production** is where the system serves live operations. **Non-production** includes environments for building, verifying, demonstrating, or evaluating features before and after release.

| Environment or storage location | Typical purpose | Typical privacy risks |
| --- | --- | --- |
| Personal developer machine | Coding, bug reproduction, running local services | Copied databases, config files, screenshots, and logs sit on personal devices. |
| Shared development | Early integration testing across components | Broad team access; temporary configs or unreviewed data. |
| QA / test | Functional, regression, and performance testing | Datasets linger across test cycles or enter test reports. |
| Staging / pre-production | Testing production-like configurations | Tendency to copy real data for representativeness. |
| UAT | Business users performing acceptance tests | Non-engineering testers may view unneeded personal data. |
| Ephemeral branch environments (*preview environment*) | Reviewing builds per code change | Creates many short-lived copies forgotten after branch closure. |
| CI/CD runners | Automated testing and deployment | Logs, screenshots, test outputs, caches, and artifacts retain data inside pipelines. |
| Bug trackers, tickets, chat, docs | Analyzing and discussing defects | Payloads, queries, and screenshots with real data get broadly shared. |
| Observability and analytics tools | Capturing logs, traces, crash dumps, session replay | Records HTTP headers, IDs, form contents, or user info. |
| Testing vendors | Device labs, email/SMS sandboxes, AI, QA services | Data leaves direct organizational control; usage terms may differ. |

**Environment names do not determine data classification.** Even if labeled "dev", a table containing learner IDs linkable to real accounts can still be personal data. Even if a vendor calls data "test data", source and identifiability are what require assessment.

### 2.1. Why are non-production environments frequently missed?

- Assets spin up fast and vanish: temporary VMs, containers, preview environments, exports for a single bug.
- Data moves via informal channels: CSV files in chat, screenshots, tickets, or shared folders.
- Viewing permissions in test environments may be broader than production to move faster.
- Test logs and reports are managed by different tools from the primary database.
- Account deletion rules and retention schedules are often built only for production.
- Product owners may not know a developer created a copy for debugging.

This shows that **data discovery** and **data mapping** must include technical workflows, not only user forms or operational databases.

## 3. How Does Personal Data Enter Non-Production?

### 3.1. Copying from production

A common practice is taking a full database dump or subset to reproduce a bug. If it contains information relating to identifiable individuals, the copy typically still must be governed as personal data. Moving to staging does not erase original purpose, accountability, or protection duties.

A copy often includes far more info than the bug actually requires: accounts, behavioral histories, addresses, payment data, free-text feedback, auth logs, or third-party data mentioned in content.

### 3.2. Systems generating new data during testing

Even when the initial test dataset is dummy data, the application may record **IP addresses, tokens, device fingerprints, account IDs, access timestamps, or session data** of testing staff. This newly created info can relate to real people conducting tests.

For instance, dummy account `student-demo-01` has dummy learning data, yet login logs link to a real employee's laptop and SSO account. In that case the log dataset still needs review as data potentially relating to individuals.

### 3.3. Data flowing through auxiliary tools

Test screenshots, visual diff outputs, coverage reports, `HAR` files, crash dumps, query recordings, and CI artifacts can carry private information. Final storage is sometimes a ticketing system, artifact store, or vendor monitoring platform rather than the test database.

### 3.4. Mixing real and dummy environment integrations

A test environment may use dummy accounts yet connect to live email, SMS, analytics, or customer support services. Consequently, test data can be sent to real people, create new profiles at vendors, or emit events into production systems.

**Distinguish two risk directions:** real data pulled into test environments, and test data pushed out to live systems/people. Integration controls must examine both directions.

## 4. Data Discovery: What Exactly Needs Finding?

*Data discovery* in a privacy context is the process of locating data sources, identifying information types relating to people, establishing accountable owners, and mapping where data is copied or accessed.

### 4.1. Asset- and flow-based inventory

A useful inventory needs to answer:

| Field to record | Question | Illustrative example |
| --- | --- | --- |
| Asset | In which system or file does data live? | `qa-learning` DB, CI artifact store, fixture bundle in repository. |
| Environment | Production, dev, QA, staging, UAT, or preview? | Shared QA. |
| Source | Where did the data originate? | Synthetically generated, imported from prod, manual entry, partner-supplied. |
| Purpose | Why is data needed here? | Test lesson-resume logic. |
| Data subjects | Whom does data relate to? | Learners, test staff, individuals mentioned in feedback. |
| Type and sensitivity | Identifiers, behavior, sensitive data, or inferences? | Account IDs and learning history. |
| Processing method | Synthetic, masked, pseudonymized, aggregated, or raw? | Dataset freshly generated by test rules. |
| Accessors | Which groups have access and for which tasks? | QA and two engineers assigned to the bug. |
| Transfer flows | Where does data go and who receives it? | QA → logs → CI artifact store. |
| Retention | From which event does duration start and when does it end? | Upon test cycle completion per approved policy. |
| Deletion / anonymization | Who executes and which scope is verified? | Drop temp DB, log objects, artifacts, and related caches. |
| Contacts | Who holds business and technical accountability? | Product owner, QA lead, ops team. |

Writing "no PII" without stating inspection basis, source, and linkability is usually insufficient. Personal data can hide in generic columns like `payload`, `comment`, `metadata`, `headers`, or `raw_event`.

### 4.2. How to find overlooked sources

Within authorized scope, inventory teams can combine:

1. **Interview workflow operators:** ask how they reproduce bugs, export reports, share files, and provision environments.
2. **Review configs and architecture:** identify databases, buckets, caches, pipelines, log systems, webhooks, and external tools.
3. **Inspect data structures:** tables, field names, API schemas, file types, identifiers, and linking attributes.
4. **Controlled sample checks:** inspect a minimal data volume, mask unneeded content, and restrict authorized viewers.
5. **Reconcile live flows:** inspect copy jobs, sync tasks, CI exports, and flows to vendors.
6. **Lifecycle reviews:** find ownerless copies, preview environments for closed branches, stale test data, and backup stores.

Automated discovery tools can help spot emails, ID numbers, and sensitive patterns. However, they can miss contextual data, internal IDs, or inferred info; they can also false-alarm on harmless strings. **Combine scan outputs with source and business understanding.**

### 4.3. Mapping data, not just listing store names

*Data mapping* describes **where data moves from and to, how it transforms, and who can receive it**. For non-production, draw less obvious branches too:

~~~mermaid
flowchart LR
    P["Production<br/>(real personal data)"] -->|"Data export request"| G{"Is real data needed?"}
    G -- "No" --> S["Generate synthetic data<br/>per scenario"]
    G -- "Yes, approved exception" --> M["Minimize, transform,<br/>assess risk"]
    S --> Q["QA / staging environment"]
    M --> Q
    Q --> L["Logs, traces, screenshots"]
    Q --> A["CI artifacts / test reports"]
    Q --> V["Integrated services / vendors"]
    Q --> R["Delete on expiration"]
    L --> R
    A --> R
    V --> R
~~~

This diagram is an illustrative model. Every arrow needs **authorization conditions, executor, storage location, and controls**. Any "transformation" step must be verified for identifiability-reduction effectiveness; a copy with a few fields masked does not automatically become non-personal data.

## 5. Classifying and Evaluating Test Data Sources

### 5.1. Common source categories

| Data source | Likelihood of personal data | Control notes |
| --- | --- | --- |
| **Purely synthetic** data | Usually low if generated independently of real personal data. | Still check generated data does not collide with real IDs or tie to real testers. |
| Developer-written fixtures | Depends on example origin. | Avoid pasting raw error payloads, customer profiles, or tokens into source code. |
| Public data | Can be personal data if relating to identifiable people. | Do not treat "public" as free license for any purpose. |
| **Partially masked** prod data | Often still identifiable via IDs, linkages, free text, rare attributes. | Assess re-identification risk and missed fields. |
| **Pseudonymized** data | Usually still personal data when linking keys exist. | Protect keys/mappings and restrict usage scope. |
| **Effectively anonymized** data | May be non-personal data under assessed context. | Must check reasonable identifiability, auxiliary sources, and tech shifts. |
| Raw production copy | High risk because it holds real data broadly. | Consider only under exception with purpose, basis, and proper controls. |

**Synthetic data** can be generated from independent rules or by models trained on original data. If a generator trains on real data, evaluate risks of memorizing or reconstructing personal records. The label "synthetic" **does not automatically prove** data cannot link to individuals.

### 5.2. Choosing sources by testing objective

| Test objective | Often suitable option | Must verify |
| --- | --- | --- |
| Form validation tests | Dummy fixtures with valid/invalid values. | Test length boundaries, formats, Unicode characters thoroughly. |
| Access-control tests | Dummy accounts across roles and data scopes. | Actual permissions at APIs, not just UI. |
| Pagination or performance tests | Bulk-generated data matching needed distributions. | Synthetic data has realistic scale and skew to reflect system behavior. |
| Aggregate report tests | Synthetic datasets with small groups, large groups, and edge cases. | Test individual-inference risks and UI filters. |
| Reproducing data-specific bugs | First model the bug-triggering structure with minimal fixtures. | If real data is forced, enforce exception controls and tight scope. |
| Business UAT | Dummy scenarios semantically close to business workflows. | Avoid using real employee/customer profiles as default examples. |
| Testing data deletion | Dummy records spread across simulated DB, logs, index, cache, and backups. | Verify deletion across dependent systems and prevent resurrection. |

Useful dummy data needs **the right shape and edge cases**, not real people's identities.

## 6. Creating Safe and Sufficiently Representative Test Data

### 6.1. Design from test requirements

Before generating data, specify:

- Which function and conditions must be verified?
- Are table relationships, time-series histories, or special distributions needed?
- Which fields must preserve format, length, uniqueness, or cross-dependencies?
- Must multiple users, permission states, malformed inputs, and rare edge cases be simulated?
- Can test outcomes be verified using data unrelated to real people?

For instance, to test lesson progress, you only need dummy records showing "not started", "in progress", "completed", and broken-link edge cases. Real learner study histories are unnecessary.

### 6.2. Completely fictional fixtures

Example using dummy names and `.invalid` email domains with IDs unlinked to live systems:

~~~json
[
  {
    "learner_id": "TEST-L-001",
    "display_name": "Simulated Learner 01",
    "email": "learner01@example.invalid",
    "lesson_id": "privacy-lesson-01",
    "progress_percent": 0
  },
  {
    "learner_id": "TEST-L-002",
    "display_name": "Simulated Learner 02",
    "email": "learner02@example.invalid",
    "lesson_id": "privacy-lesson-01",
    "progress_percent": 65
  },
  {
    "learner_id": "TEST-L-003",
    "display_name": "Simulated Learner 03",
    "email": "learner03@example.invalid",
    "lesson_id": "privacy-lesson-01",
    "progress_percent": 100
  }
]
~~~~

This is illustrative data; in implementation avoid real emails/phones or IDs that could accidentally send notices to real people. Using a test domain does not block emails if the system remains wired to send outbound mail; configure isolated test notification channels.

### 6.3. Representativeness lives in rules, not identifiers

To test performance, generate adequate volume and scale. To test classification, create boundary in/out values. To test authorization, create distinct role accounts with clear relationships.

Some hard-to-reproduce bugs need realistic distributions: concurrent transactions, missing values, very long names, multilingual characters, single-member groups, or skewed foreign keys. **Statistical properties and business relationships** can be simulated without carrying real people's identifying info.

### 6.4. When a real data sample must be transformed

Do not merely drop `full_name` and conclude safety. A transformation workflow should consider:

1. **Reduce columns and rows:** keep only what is needed to reproduce the issue.
2. **Remove or replace direct identifiers:** emails, phone numbers, proper names, ID numbers.
3. **Handle indirect identifiers:** account IDs, device IDs, IPs, linking keys, precise timestamps.
4. **Inspect free-text fields:** notes, comments, addresses, chats may mention third parties.
5. **Preserve required consistency:** foreign keys and table joins may need deterministic transformation rules.
6. **Check rare attributes:** combinations of age, location, title, and timestamp can re-identify individuals.
7. **Verify output:** try re-identifying, inspect authorized samples manually, and evaluate auxiliary data sources.
8. **Re-assess when transferring to recipients:** external parties may hold linkable data unknown internally.

Masking, tokenization, or pseudonymization reduce risk under appropriate conditions. They **do not automatically guarantee anonymity** or replace processing basis and transparency duties.

## 7. Control Gates Before Moving Production Data into Testing

The design principle is **preferring sufficiently representative dummy data**. Where goals cannot be met with less-data options, the organization needs an exception review and approval process before moving real data.

| Mandatory question | Significance | Expected evidence |
| --- | --- | --- |
| What is the exact bug or test need? | Blocks "copy everything for convenience" requests. | Bug ticket, test plan, completion criteria. |
| Why are dummy fixtures insufficient? | Verifies necessity of real data. | Results of trying alternatives and their limits. |
| Which data types and how much volume are needed? | Minimizes affected individuals. | Field list, extraction scope, rationale per data category. |
| Are sensitive data or vulnerable people involved? | Assesses risk severity and heightened duties. | Data classification, risk notes, and control conditions. |
| Are basis, purpose, and transparency appropriate? | Establishes processing conditions. | Assessment record per applicable law/policy. |
| Who has access and where will data travel? | Restricts flows, copies, and recipients. | Authorized user list, storage location diagram. |
| When is it deleted and who confirms? | Prevents real data lingering post-fix. | Expiration trigger/duration, owner, verification plan. |
| Is residual risk acceptable? | Decides whether execution proceeds. | Assessment outcome and authorized approver. |

**Blocking gate:** Lacking a clear purpose, justification for real data, or adequate protection and deletion capabilities, halt copying until resolved through organizational processes.

Where law or internal policy requires a privacy impact assessment, transfer assessment, or additional processing records, execute them per applicable conditions. This lesson sets no single statutory threshold across all industries and countries.

## 8. Technical Controls in Development Environments

### 8.1. Separating environments and identities

- Separate accounts, permissions, and access secrets between production and non-production where architecturally fitting.
- Prevent test services from accidentally writing to prod stores or sending prod notifications.
- Never put real credentials directly inside fixtures, config files, or logs.
- Enforce provisioning and revocation workflows for developers, QA, contractors, and service accounts.
- Control network connectivity and reachability across environments per actual need.

Prefixing a database with `test-` creates no protective boundary. Boundaries must be enforced via configuration, permissions, and appropriate checks.

### 8.2. Personal machines and ephemeral workspaces

For data permitted in local environments, examine managed devices, disk encryption, access rights, storage paths, folder syncing, screen sharing, and cleanup on completion. Do not copy real data onto personal devices or unapproved storage channels.

Ephemeral branch preview environments need an owner, permitted data level, and automated cleanup on branch closure. Spin-up-and-forget test environments can leave behind databases, buckets, snapshots, and artifacts longer than intended.

### 8.3. Access and export protection

Access to test data must be proportionate to role and purpose. For datasets still carrying individual identifiability, consider time-bounded access, restricting exporters, logging necessary accesses, and separating processing environments from result-viewing environments.

If data must be supplied to a testing vendor, evaluate role, purpose, field scope, processing locations, contract terms, subprocessors, and end-of-processing disposition. Never infer that "testing-only" allows skipping sharing governance.

## 9. CI/CD, Logs, and Artifacts: Often Overlooked Copies

### 9.1. Common leakage paths

- Failing tests print full HTTP bodies containing names, emails, tokens, or responses.
- Automated screenshot tools capture displayed account info.
- `HAR` files carry URLs, headers, cookies, session IDs, or form inputs.
- Error trackers attach crash dumps, stack traces, or environment variables.
- Pipelines retain caches, artifacts, reruns, or HTML reports long-term.
- Prod data accidentally lands in snapshot tests and gets committed to the repo.
- AI debugging assistants receive raw logs or error payloads with real people's info.

A record with a short database retention period can persist much longer inside CI artifacts or ticket exports without separate governance.

### 9.2. Pipeline control points

| Control point | Implementation example | Verification method |
| --- | --- | --- |
| Input data | Test jobs use dummy fixtures by default. | Review import jobs and data sources. |
| Logs and error messages | Avoid printing tokens, sensitive bodies, and unneeded personal info. | Test failure branches, not only happy paths. |
| Screenshots and video | Use dummy accounts; restrict content and viewers. | Inspect sample generated artifacts. |
| Artifacts and caches | Define retention limits, read rights, and auto-deletion. | Verify configs and expiration events. |
| Credentials | Manage secrets via approved vaults; keep out of output files. | Check runner permissions and outputs for exposed secrets. |
| External integrations | Use test endpoints or sandboxes. | Test that no notifications go to real people. |
| Error handling workflow | Never paste payloads with real data into tickets or broad public chats. | Review error info samples and access controls. |

Controls must cover **unexpected outcomes**: test failures, timeouts, crashes, retries, and recovery, since those branches normally log far more info than normal execution.

## 10. Privacy in AI-Assisted Testing and Analytics Data

AI tools can help generate fixtures, write tests, or triage errors. Yet pasting real data into prompts, attachments, or evaluation tools can create a new data flow to the vendor or the tool's logging system.

### Questions to answer

1. **Inputs:** which fields are included? Are there names, account IDs, learning histories, comments, or info about people not directly using the tool?
2. **Purpose:** is the tool generating tests, summarizing errors, or training/evaluating models? Distinct purposes must be separated.
3. **Recipients:** how may recipients retain or use input/output data? Are sub-systems or vendors involved?
4. **Outputs:** could outputs echo sensitive data, infer traits about a person, or embed private info into test reports?
5. **Retention:** how are prompts, uploaded files, responses, and logs retained? Are deletion and related rights supported?

**Reasonable example:** asking a tool to create 30 dummy learner profiles by rule set: 3 progress states, fictional names, test email domains, zero real personal data.

**Example requiring review and avoided by default:** pasting an export file containing individual employee learning histories into an external AI tool to "generate realistic test cases".

The right choice depends on organizational policy, tool configuration, processing conditions, and necessity. Verify against actual terms and settings rather than relying on marketing claims that a tool is "enterprise-safe".

## 11. Retaining and Deleting Data in Non-Production

Test data may need to live for a few hours, one release cycle, or an approved duration. No universal retention period fits every case; base it on **specific purpose, test needs, obligations, and applicable rules**.

### 11.1. Lifecycle control points

| Stage | Questions |
| --- | --- |
| Dataset creation | Who creates, from which source, what scope, under which purpose? |
| Distribution | Who receives copies, where, does it create artifacts or partner-sent data? |
| Usage | Who views, edits, exports; is new data created relating to real people? |
| Review | Is the test purpose finished; which copies are no longer needed? |
| Termination | What triggers deletion, who executes, and what proves completion? |
| Restoration | Upon restore or pipeline rerun, could deleted data reappear? |

If data was sent to a partner, coordinate handling scope and obligations at the recipient. If backups cannot be edited directly, govern permissions, backup lifecycles, and controls preventing expired data from re-entering active systems post-restore.

### 11.2. Sample policy description

~~~yaml
dataset: qa_learning_fixture
environment: qa
source: independently_generated_synthetic_data
purpose: validate_learning_progress_workflows
owner: qa_team
allowed_recipients:
  - authorized_developers
  - authorized_testers
retention:
  trigger: test_cycle_completed
  duration: defined_by_approved_policy
  action: delete_dataset_and_related_artifacts
review_when:
  - production_data_requested
  - new_external_recipient
  - new_data_fields
  - environment_scope_changed
~~~

This is an **example describing governance metadata**, not a ready-to-use config file or a default valid retention period. `defined_by_approved_policy` must be replaced with an approved concrete rule.

### 11.3. Delete across the entire flow, not one table

Cleanup may need to inspect: databases, buckets, snapshots, CSV exports, logs, traces, screenshots, CI artifacts, caches, developer machines, shared drives, vendors, and spawned preview environments. Verify results proportionately, while avoiding saving all deleted data as "evidence".

## 12. Fulfilling Data Subject Rights When Data Sits in Testing

Individuals may request access, correction, deletion, or other rights under applicable rules. If the organization placed identifiable data into non-production, those copies must be considered when handling requests, even if invisible in user-facing UIs.

Example: a learner requests deletion and production deletes it, yet the QA database still holds a profile copy from last month. Rights fulfillment risks being incomplete if the team does not know that copy exists.

Required control points:

1. **Ability to locate relevant data:** asset catalogs and necessary linking keys must suffice for lookup within authorized scope.
2. **Distinguish real from dummy data:** avoid hunting for a requester inside purely fictional fixtures.
3. **Evaluate requests and exceptions:** rights, conditions, and retention duties under applicable law.
4. **Coordinate stores and recipients:** copies in QA, artifacts, exports, and vendors where relevant.
5. **Evidence-based response:** explain handled scope, appropriate limits, and maintain minimal audit trails.

A pseudonymized copy may still require review if the organization retains mapping keys. Removing full names in test environments is insufficient to exclude a dataset from data subject rights governance.

## 13. Practice Scenario: Reproducing a Bug on a Learning Platform

### 13.1. Context

Learner A reports a bug: when resuming an in-progress lesson, progress drops from 65% to 0%. An engineer proposes copying the entire production database to staging to investigate. The database contains accounts, emails, study histories, free-text notes, and info about many others.

The business goal is **finding the root cause of the progress-resume bug**, not analyzing everyone's study histories.

### 13.2. Control-chain analysis

| Step | Question | Reasonable action |
| --- | --- | --- |
| Purpose | Under what conditions does the exact bug appear? | Document actions, before/after state, version, and expected result. |
| Needed data | Are real learners' identities or notes required? | Start with dummy records sharing similar relationships and state. |
| Data source | Can the scenario be rebuilt from events and state-transition rules? | Build a fixture simulating 65% → resume → 0% bug. |
| Permissions and environment | Who needs to reproduce, and where? | Use permission-scoped QA isolated from live integrations. |
| Logs | Do logs print full account info? | Keep only needed diagnostic info; avoid printing tokens and private payloads. |
| Exception | What if dummy data fails to reproduce? | Submit justified request, minimize data strictly, assess and approve per workflow. |
| Completion | How will data and artifacts be disposed of? | Set expiration, clean up when bug closes, verify copies. |

### 13.3. Sample bug-reproduction fixture

~~~json
{
  "case_id": "TEST-RESUME-65",
  "user_id": "TEST-LEARNER-007",
  "lesson_id": "LESSON-PRIVACY-09",
  "saved_progress_percent": 65,
  "previous_session_closed": true,
  "action": "resume_lesson",
  "expected_progress_percent": 65,
  "observed_bug_progress_percent": 0
}
~~~

The fixture needs no email, phone number, real name, personal quiz scores, or other learners' data. It represents only **technical state relevant to the bug**.

### 13.4. What if the bug only occurs on production data?

Then the team must document why fixtures failed to reproduce, identify the **minimal subset** enabling diagnosis, strip irrelevant fields, and evaluate transformation methods. If real info remains necessary, follow the exception workflow, restricting accessors, environment, purpose, retention, and deletion evidence. Never copy the whole database to a laptop or share via chat to save time.

In some cases, teams can investigate **inside a controlled environment** and export only reduced-information technical findings. Weigh this option alongside security and practical operational requirements.

## 14. Additional Practice Scenarios

### Scenario A — Snapshot test accidentally saves a real email

A UI test compares before/after screenshots. A developer runs the test using a production account and commits an image showing a personal email into the repository.

**What to do:** halt spread and handle per appropriate data/incident workflow; identify where the image was copied, who had access, and removal or restriction steps. Then fix fixtures and test configs to use only dummy accounts. Deleting the file on the current branch may not address copies in repository history, caches, or artifacts.

### Scenario B — Staging sends emails to customers

QA tests a course-completion reminder workflow. Staging is accidentally wired to the real email service and uses an address list from a production copy.

**What to do:** cut or restrict the sending channel, assess recipient scope, email contents, and impact; trigger incident response if needed. Add test endpoints, test domains, outbound blocks, or equivalent safeguards.

### Scenario C — Error logs capture form contents

While testing an endpoint, the system logs entire request bodies for easy debugging. Payloads include free-text feedback containing third-party data.

**What to do:** determine what data level is actually needed for diagnosis; strip or omit sensitive fields in logs, enforce access controls and retention, inspect observability stores and copies. Never treat logs sitting outside the primary database as grounds to skip personal data governance.

### Scenario D — Test data lingers after branch closure

A preview environment spins up automatically with a sample database from staging. The branch was closed, yet the database, logs, and bucket remain active.

**What to do:** re-establish ownership and data source, assess remaining data, handle per retention/deletion confirmation. Design expiration mechanisms tied to branch lifecycle and review justified exceptions.

## 15. Seven-Step Non-Production Data Discovery and Mapping Process

A workable process can follow seven steps:

**Step 1 — Define scope.** List environments, user groups, and dev tools: local, dev, QA, staging, UAT, preview, CI/CD, logs, artifacts, tickets, integrations, and backups. Document inventory scope.

**Step 2 — Identify owners.** For each environment and flow, find business and technical owners plus the contact for privacy requests.

**Step 3 — Catalog sources.** Classify synthetic data, manual entries, prod copies, partner data, test-generated data, and auxiliary system data.

**Step 4 — Draw flows and copies.** Trace from creation to DB, logs, reports, artifacts, vendors, and post-test storage. Mark transformations, linkages, and exports.

**Step 5 — Assess necessity and identifiability.** Examine data types, affected individuals, purpose, linking sources, access rights, retention, sensitivity, and impact.

**Step 6 — Apply controls.** Prefer synthetic; restrict real data extraction when justified and approved; configure permissions, logs, integration blocks, retention, and deletion.

**Step 7 — Verify and update.** Test in live environments, inspect sample artifacts and exports, check leftover data; update the map when pipelines, tools, recipients, or data categories change.

### Data map record template

~~~yaml
asset_id: QA-LEARNING-PROGRESS
environment: qa
asset_type: relational_database
source: generated_test_fixtures
purpose: validate_resume_and_completion_flows
data_subjects:
  - fictional_test_profiles
data_categories:
  - synthetic_account_ids
  - synthetic_learning_progress
linked_systems:
  - test_application
  - ci_test_reporting
access:
  - authorized_qa
  - authorized_developers
retention_basis: approved_test_cycle_policy
deletion_owner: qa_environment_owner
review_triggers:
  - source_changes
  - new_integration
  - new_data_category
  - production_import_requested
~~~

The template above only describes a dummy fixture set. In live environments, fields like *source*, *data_subjects*, *linked_systems*, and *retention_basis* must reflect reality rather than intended plans.

### Verification matrix by transition gate

| When | What must be known before proceeding |
| --- | --- |
| Before creating dataset | Test objective, needed data shape, synthetic generation plan. |
| Before importing production | Exception rationale, minimal scope, basis, approver, retention limit. |
| Before sharing error files | Whether real data or secrets sit in file, recipients, and approved channel. |
| Before emitting CI artifacts | Access permissions, present info, retention, and deletion method. |
| Before connecting vendors | Transmitted data, purpose, conditions, and processing location. |
| When closing ticket/branch/test cycle | Which environments, copies, logs, files, and integrations must be cleaned up. |
| When changing tech or purpose | Whether sources, flows, classification, risk assessment, and notices need updating. |

## 16. Roles and Collaborative Responsibilities

| Role | Typical responsibilities |
| --- | --- |
| Product or business owner | Define test objectives, genuinely needed data categories, and affected individuals. |
| Development engineer | Build fixtures, limit logs/payloads, maintain env configs, and remove self-made copies. |
| QA / test lead | Design representative scenarios, govern test datasets, test results, and artifacts. |
| DevOps / platform | Manage env permissions, pipelines, stores, backups, expiration, and ephemeral infra. |
| Data engineer | Track sources, import pipelines, transformations, and re-identification risks. |
| Security | Support access controls, transit protection, secrets management, and incident response. |
| Privacy / legal lead | Assess basis and obligations, support exceptions, data subject rights, and impact assessments as needed. |
| Vendor management | Define sharing terms, recipient roles, and offboarding disposition. |

Actual titles may vary. What matters is **every copy and transfer flow has an accountable owner**; never leave a test environment off the map thinking "some other team probably manages it".

## 17. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Dev and QA contain no real data so no inventory is needed." | Check import sources, logs, test accounts, and auxiliary tools instead of assuming from environment names. |
| "Production copies only serve testing so they are always justified." | Must demonstrate necessity, scope, processing conditions, and protection/deletion controls. |
| "Deleting names or swapping IDs makes it anonymous." | Mapping keys, behavioral sequences, auxiliary data, and free text can still identify individuals. |
| "Synthetic data is always safe." | Data generated from real sources can recreate info; test logs can capture real testers' data. |
| "Only the staging database needs protection." | CI artifacts, screenshots, tickets, logs, caches, backups, and external tools can retain data. |
| "Deleting in production automatically removes QA copies." | Copies usually need separate workflows or integration with rights-execution tasks. |
| "Once tests finish, retention no longer matters." | Copies, ephemeral environments, and auxiliary data must be cleaned up on schedule. |
| "Test data cannot be sent to real people by mistake." | Email/SMS integrations or production APIs may still be active and cause real-world impact. |

## 18. Self-Check Questions

**Question 1.** A developer downloads the entire learner table from production to a personal laptop to fix a status display bug. What must be checked first?

**Hint:** Specific purpose and genuinely needed data, feasibility of reproducing with dummy fixtures or a minimized subset, approval conditions, access controls, storage location, and deletion plan.

**Question 2.** The QA database contains only dummy users, yet the logging system records employee emails logging in via SSO. Can you conclude the entire environment has no personal data?

**Hint:** No. Logs can contain data relating to real employees even when business data is synthetic.

**Question 3.** A CSV file deleted `name` yet kept `employee_id`, course completion date, and department. Is it non-personal data?

**Hint:** Cannot conclude yet. Assess employee ID linkability, rare attributes, and auxiliary data; this may still be personal data.

**Question 4.** Why include CI artifact stores and ticketing systems in the data map?

**Hint:** Because screenshots, logs, bug reports, or payloads can contain personal data and exist outside the primary database with different permissions and retention limits.

**Question 5.** A preview environment for a closed branch is still running. Which control points are missing?

**Hint:** Owner governance, expiration rules tied to branch-close events, cleanup of data/copies, and outcome verification.

**Question 6.** When should privacy impact assessment be considered in testing?

**Hint:** When processing carries significant risk, uses sensitive data, large scale, new sharing, or technologies/inferences affecting individuals, and in cases required by applicable rules.

**Question 7.** How can performance testing goals be met without real accounts?

**Hint:** Generate synthetic data at sufficient scale with distributions, relationships, and edge cases close to target system conditions; verify representativeness with technical criteria.

## 19. End-of-Lesson Checklist

Before putting a dataset into development or testing environments, confirm:

- [ ] Specific test objective and criteria are defined.
- [ ] Feasibility of synthetic or lower-granularity data has been assessed.
- [ ] Source, data categories, data subjects, and identifiability are determined.
- [ ] If real data is present, basis, necessity, approval, and applicable duties are assessed.
- [ ] Mapped from source to database, logs, tickets, artifacts, backups, and recipients.
- [ ] Access restricted by task and unneeded production connections severed.
- [ ] Email/SMS paths, integration endpoints, and external side-effects checked.
- [ ] Data in logs, screenshots, reports, and pipeline error branches inspected.
- [ ] Retention duration or end criteria, owner, and cleanup mechanism configured.
- [ ] Mechanism to support data subject rights considered when environments hold real data.
- [ ] Re-assessment triggers defined when sources, purposes, tools, or recipients change.
- [ ] Appropriate evidence exists to verify critical control points.

Never treat a checklist as automatic certification that a system is fully compliant. Its value lies in **spotting gaps early**, assigning remediation, and verifying results.

## 20. Conclusion

Development and testing environments are part of the **data lifecycle**, not an exemption zone from privacy. Personal data can travel from production to QA, be generated in test logs, sit inside CI artifacts, reach vendors, or linger in preview environments after the purpose ends.

For the **SECURITY_DATA_PROTECTION_PRIVACY** module, the critical work is **accurately discovering existing data, fully mapping sources and recipients, minimizing data from design, placing controls at every step, ensuring transparency and data subject rights, and governing sharing, retention, and deletion**. High-risk activities or significant changes require additional review, including privacy impact assessments where appropriate.

**An engineering team that understands its test data flows can test more effectively and explain: where data comes from, why it is needed, who may view it, where copies remain, and when expiration is enforced.**
