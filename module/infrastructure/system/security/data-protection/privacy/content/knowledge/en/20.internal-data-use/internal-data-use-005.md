# Using Real Data in Test Environments

> **Chapter:** Internal Data Use  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Focus:** Identifying risks when bringing personal data of users, customers, employees, or partners from live operations (production) into development, testing, staging, demo, or experimental environments; choosing synthetic/fake data, genuinely anonymized data, or less intrusive options; considering real-data exceptions only with a demonstrable need, appropriate processing conditions, upfront controls and approvals, plus deletion plans and post-verification evidence.

A development team needs to reproduce an invoice rendering bug. An engineer exports a full copy of the production database and puts it into staging to “have realistic data,” then shares the environment link with QA and contractors. Staging uses a shared admin account, logs every request, connects to the live email service, and has no post-test deletion policy. The rendering bug is fixed in one day, yet the copy containing addresses, phone numbers, transaction history, and support notes persists for months.

From a technical viewpoint, testing succeeded. From a privacy viewpoint, the organization just created **another personal data storage location**, **another group of people with access**, **new sharing flows**, and **a data lifecycle with no clear end**. An attacker is not required for risk to arise: the very workflow of using real data for testing increased individual exposure.

Therefore, the right question is not just “Does production data help reproduce bugs faster?” but:

> **“Can this test achieve its goal using non-real personal data? If not, which exact subset of real data is needed, who may use it, under what conditions, for how long, and how do we prove both proper control and proper deletion?”**

Within **SECURITY_DATA_PROTECTION_PRIVACY**, this decision directly connects to **processing purpose, data minimization, transparency, data subject rights, Privacy by Design, recipient governance, retention and deletion, and privacy impact assessment (PIA/DPIA)**.

> **Legal boundary:** This lesson presents practical principles and workflows; it neither assumes every piece of production data is legally prohibited from all test environments nor treats “for QA” as an automatic legal basis. Using real personal data must be examined against **purpose, organizational role, processing basis/conditions, information provided, data categories, vendors, and actually applicable law**. GDPR may be referenced as a legal framework example, yet **GDPR does not apply by default to all activities in Vietnam**. Risk criteria/scores in this lesson are governance illustrations, not legal thresholds.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why real personal data in dev/test/staging/demo creates new risks even when production is well protected.
2. Distinguish **fake/mock data, synthetic data, genuinely anonymized data, pseudonymous data, masked/encrypted data**, and identifiable real personal data.
3. Apply the priority order **no real data → reduced/transformed data → controlled limited testing → real data only when genuinely permitted and necessary**.
4. Identify specific technical reasons needing real data, rather than relying on the vague excuse “fake data isn't like production.”
5. Evaluate purpose, processing basis/conditions, proportionality, notices, retention, and subject rights before copying.
6. Design boundaries between production and non-production: identities, permissions, networks, keys, logging, egress, vendors, and temporary files.
7. Plan minimal sampling, generating test data that is structurally equivalent without retaining unnecessary identifying details.
8. Protect CI/CD environments, build systems, snapshots, backups, issue trackers, and AI tools that could accidentally hold real data.
9. Execute the lifecycle **request – evaluate – approve – prepare – test – verify – delete – reconcile**, with accountable evidence.
10. Respond when production data is discovered copied outside workflow or transmitted to third parties.

## 2. Concepts and Environment Boundaries

### 2.1. Production and Non-Production Environments

**Production (live operational environment)** is where services are delivered to users and the organization's real data processing activities occur. **Non-production** can include:

| Environment | Common purpose | Privacy risks easily overlooked |
| --- | --- | --- |
| **Local development** | Engineers run and fix apps on dev machines | Dump files left on personal drives, cloud-synced, or read by other tools |
| **Development server** | Integrate in-progress features | Broad access, shared accounts, default secrets |
| **QA/Test** | Functional, regression, and automated testing | Screenshots, test videos, failure logs, data lingering across cycles |
| **Staging/Pre-production** | Verify near-production releases | Easy to confuse “staging resembles prod” with needing prod data |
| **UAT** | Business users verify fitness | Many non-technical staff accessing real data |
| **Demo/Sandbox** | Presentations, training, integration trials | Environments may open externally or to vendors |
| **CI/CD runner** | Automated builds, tests, and deployments | Artifacts, logs, caches, and external runners storing payloads |
| **Incident reproduction** | Reproduce hard-to-hit bugs/incidents | Time pressure pushes real records outside workflow |

Environment names do not guarantee safety. A well-secured staging environment still needs defined **purpose and permissions for real data**; an encrypted local disk can still be an out-of-purpose or uncontrolled copy point.

### 2.2. What Is “Real Data”?

In this lesson, **real data** means data taken from user activity or real operational sources that relates to an identified or identifiable individual, including after some fields are altered if that person can still be identified or linked.

Examples:

- Name, email, phone number, address, customer ID.
- Transaction records, learning history, support history, or chat contents.
- IP, cookie ID, device ID, behavioral events, and location.
- Health records, financial data, HR info, or children's data.
- Pseudonymous codes with a mapping table back to identities.
- Behavioral features or event sequences distinctive enough to link to a person.

**Not only data with a “name” column is personal data.** A transaction record or rare journey can re-identify someone when combined with other information.

### 2.3. Not All Data from Production Contains Personal Data

Unlinked technical metrics, public configurations, aggregated data meeting appropriate anonymity standards, or fake data may not require the same personal-data protection level. However, **actual properties must be verified**, rather than assuming safety merely from deleting names or changing emails.

### 2.4. Hidden Components of Non-Production

A test environment is not just one database. Data can reside in:

- Snapshots, backups, and object storage.
- Container volumes, disk images, and virtual machines.
- Records in queues, event buses, or caches.
- Search indexes, data warehouses, and analytical notebooks.
- Error trackers, APM, monitoring, and crash reports.
- Screenshots, videos, and traces from automation tools.
- CSV/JSON/SQL files and employees' Downloads folders.
- CI artifact bundles, build logs, and runner caches.
- Git history, pull requests, comments, wikis, or internal chats.
- Testing vendors, SaaS services, or AI tools.

Thus, deleting the staging database while leaving dumps in CI artifacts **is not the end of a real dataset's lifecycle**.

## 3. Why Should Real Data Not Be the Default?

### 3.1. Expanding the Number of Data Locations

A personal profile originally needing access in only a few production systems can end up on engineers' laptops, test stores, QA dashboards, and vendor systems. **Every new location** increases risks of unauthorized access, out-of-purpose use, retention violations, and difficulty fulfilling rights requests.

### 3.2. Test Environments Change Constantly

During testing, teams may:

- Disable optimizations or change configurations.
- Create technical accounts and inconsistent data.
- Enable verbose debugging and extra logging.
- Reset/restore data repeatedly.
- Grant temporary access to contractors.
- Run experimental scripts less vetted than production code.
- Intentionally trigger errors, bulk-load data, or simulate abnormal traffic.

These actions are reasonable on **fake data**, yet create significant risks when real data enters the same environment.

### 3.3. Data May Be Used Beyond Its Original Purpose

A user provides an address for shipping; that purpose differs from a software contractor displaying that address on a demo dashboard. Copying from production to staging is **an additional processing activity**, requiring assessment of purpose and actual conditions.

### 3.4. Real Data Increases Risk of Accidental Live Actions

Staging may still connect to:

- Live email/SMS gateways.
- Payment providers in live mode.
- CRM or shipping webhooks.
- Push notification platforms.
- Identity verification services.
- Analytics/advertising SDKs.

A misconfigured test run can send real invoice emails, charge money, send SMS messages, or update user profiles. **Not only data leakage, but unexpected real writes** are also a hazard.

### 3.5. Hard to Delete and Account for Lifecycle

Months later, nobody remembers what date a dump came from, who downloaded it, which snapshots hold it, or whether a vendor copied it further. When an individual requests erasure or an incident occurs, the organization may no longer have a copy map to act upon.

### 3.6. Test Results Are Not Necessarily Better

Production data often has uneven quality, missing fields, or historical quirks. Copying indiscriminately can leave QA missing edge cases while forcing them to guard a massive dataset. **The properties needing testing** matter more than **how much real data is present**.

## 4. Principle for Selecting Test Data by Intrusiveness

A practical priority order:

1. **Fake data or team-authored fixtures:** Unrelated to real people; repeatable, easy to construct boundary errors.
2. **High-quality synthetic data:** Generated to simulate structural/distributional properties, with controls against recreating real records.
3. **Genuinely anonymized data:** Used only after appropriate assessment of re-identification potential and context; never assume field masking achieved anonymity.
4. **Pseudonymous/transformed production data:** May still be personal data; check basis and corresponding controls.
5. **A limited real-data subset:** Considered only when a specific goal cannot be reasonably met by less intrusive means, the activity is permitted under law/policy, and full approvals and safeguards exist.

**This is a governance priority order, not a list of “legal authorization tiers.”** Some methods of generating synthetic data from production are also personal data processing at the generation step; extraction must be controlled and checks performed to ensure synthetic data does not inadvertently memorize source records.

### 4.1. When Are Fixtures Best?

Fixtures written with fake data are ideal for:

- Testing required/optional validation.
- Testing order state machines.
- Testing tenant and role permissions.
- Testing extreme counts, Unicode strings, time zones, leap days.
- Testing consent/withdrawal logic, retention, and rights requests.
- Integration tests with mock endpoints.
- Triggering authorization failures in controlled scenarios.

Fixtures can be **richer than real data** because creators deliberately cover rare cases.

### 4.2. When Is Synthetic Data Useful?

Synthetic data can simulate:

- Distributions of name lengths, items/order counts, transaction statuses.
- Event frequencies and one-to-many relationships.
- Dataset heterogeneity.
- Missing or malformed data ratios.
- System volume and load.

However, if a generative model is trained on a very small or sensitive dataset, it can **memorize or reconstruct real records**. Therefore, never slap “synthetic = completely safe” on it; evaluate the method and check similarity/linkability risks.

### 4.3. When Is Real Data Truly Hard to Avoid?

Some bugs depend on hard-to-simulate historical quirks: corrupted character encoding in legacy data, complex correlations across multiple migrations, bugs occurring only with abnormal record relationships, or non-standard legacy rows.

Even then, ask:

1. Can we describe the **fault-triggering property** without taking full user profiles?
2. Can we build a simulating fixture after analyzing properties in an authorized environment?
3. Can we run limited queries/tests directly in production via a safe workflow, exporting only **de-identified technical indicators**?
4. Can we take only one record or a tiny subset, transformed/masked appropriately before transfer?
5. If real personal data is unavoidable, do we have **permissions, conditions, evidence, and a sufficiently protected environment**?

Never choose “dump all of production” simply because it is fastest.

## 5. Distinguishing Anonymization, Pseudonymization, Masking, and Synthetic

| Term | Operational meaning | Risks/limitations |
| --- | --- | --- |
| **True anonymization** | Data processed so individuals can no longer be identified per applicable legal/contextual assessment | Must assess re-identification, cross-source linking, and tech advances |
| **Pseudonymization** | Replacing direct identifiers with codes, keys, or separately managed mappings | Usually still personal data if re-linkable |
| **Masking** | Hiding or partially transforming values, e.g., displaying email as `a***@...` | May only be UI-deep; backend/logs may still hold real data |
| **Encryption** | Protecting data from parties lacking the key | Data can be decrypted; does not equal anonymity |
| **Tokenization** | Replacing values with tokens reversible via a vault/token service | Tokens can still bind to people or be detokenized; examine substance |
| **Synthetic data** | Generated records, not direct copies of individuals | Generators trained on real sets can memorize or leak source info |
| **Fake data (test fixtures)** | Team-authored records covering logic and edge cases | Must ensure real people's addresses/emails/phones aren't accidentally used |
| **De-identification** | Broad term for measures reducing identity linkage | Protection levels vary; does not automatically satisfy legal anonymity |

### 5.1. Dropping Names and Emails Is Not Enough

Suppose a record has: **transaction date, location coordinates, rare occupation, exact amount**. After deleting name and email columns, an individual can still be identified by combining with public data. Check:

- Direct identifying attributes.
- Linkable attributes (quasi-identifiers).
- Rare values or distinctive event sequences.
- Cross-referencing potential with other accessible sources.
- Who has access to keys/mapping tables.
- Usage context and data recipient group.

### 5.2. Hashing Emails Does Not Automatically Anonymize Data

Emails have predictable value spaces and can be matched. A direct hash, especially shared across parties, can facilitate data linking. Even with stronger pseudonymization, behavioral records can remain personal and carry processing obligations.

### 5.3. UI Masking Is Not Export-Copy Masking

A dashboard displaying **n***@example.invalid** does not mean CSV files, API logs, or staging databases removed the original email. Controls must occur **before data leaves the authorized zone**, and downstream copies must be checked.

### 5.4. Transform Preserving Relationships Without Keeping Keys in Test

Business testing may require customer–order–invoice relationships. **New fake IDs unrelated to real IDs** can maintain consistency across mock tables. If a mapping table to production IDs exists, protect it inside the authorized zone; do not move it to non-production unless genuinely necessary and permitted.

### 5.5. Limitations of k-Anonymity or Simple Noise

Generalization, rounding, noise addition, or k-anonymity can help in appropriate contexts, yet **are not blanket proof that all information is anonymous**. Check sensitive attributes in small groups, multi-query inference, skewed data, and external linkage.

## 6. A Copy of Real Data Is a New Processing Activity

### 6.1. Operations to Include in Assessment Scope

Moving data from production to test can include:

1. Reading or exporting data from production sources.
2. Copying over networks/files/backups or cloud accounts.
3. Transforming, filtering, masking, and validating data.
4. Storing in test databases or object storage.
5. Granting access to QA, Engineering, contractors, or vendors.
6. Executing tests, queries, analysis, debugging, or logging.
7. Creating copies in snapshots, CI artifacts, caches, screenshots.
8. Setting retention, destroying, and verifying no out-of-scope copies remain.

Each operation can involve distinct purposes, processors, geographic regions, and risks. Do not only ask “Is the test database encrypted?”

### 6.2. Assessing Lawfulness and Transparency

Questions for Privacy/Legal/owners:

- What is the specific purpose of using real data for testing?
- Does it align with the original collection purpose and processing basis/conditions under applicable law?
- Is there a lower-data option achieving equivalent results?
- Which data categories are involved—sensitive, children's, or HR data?
- Which individuals may be affected and what happens if data leaks or is misused?
- Will new vendors or contractors gain access?
- Do regional/territorial transfers carry specific obligations?
- Do notices, contracts, subject rights, and retention remain accurate?
- Is a PIA/DPIA or other prior assessment required?

**Never interpret “company-owned data” as freedom to use it for any purpose.** Operating a system does not erase individuals' rights and interests.

### 6.3. Can “Contract” or “Legitimate Interest” Be Used?

This depends on the legal regime, activity type, purpose, necessity, and corresponding conditions. Never attach one blanket basis to all copies. For instance, testing to maintain service operations may relate to ensuring functionality, yet **putting entire sensitive profiles onto a contractor's personal laptop** still requires separate necessity, proportionality, and control assessment.

### 6.4. Do Not Solve via an “Agree to All QA” Checkbox

If an organization relies on or must use consent under law, valid consent conditions must be satisfied. Inserting a blanket signup checkbox to copy all real data into every test environment **does not automatically legitimize** unnecessary, out-of-purpose, or insufficiently transparent processing.

### 6.5. Do Not Substitute Approval Thresholds for Law

An internal process may say “requires approval if over N records,” yet **a single highly sensitive record** can still demand deep review. Risk scores and data volume assist governance; they do not decide lawfulness on their own.

## 7. Demonstrating Technical Necessity

### 7.1. Template for “Why Is Fake Data Insufficient?”

A good request states:

> “Bug [description] occurs only with [specific data property] in version [version]. We tried fixture [ID] and synthetic [ID] but could not reproduce it because [evidence-backed reason]. We propose [bounded testing method], require [minimal fields], and will retain for at most [approved duration], under [controls/approvals] and deletion/verification [workflow].”

A polite request is not enough for approval; it provides **information to scrutinize necessity**.

### 7.2. Evidence of Tried Alternatives

Can record:

- Fixture set, edge cases, and why reproduction failed.
- Schemas or statistics showing the fault property needing simulation.
- Evaluation of generating equivalent synthetic data.
- Results of controlled/authorized tests on production returning only technical indicators.
- Feasibility of building a minimal fake record from the understood fault pattern.
- Why the proposed subset cannot be reduced further.

Without trying alternatives, requesting “full production dump” fails to demonstrate necessity.

### 7.3. Historical-Data Bugs Do Not Mean Needing All History

For example, a migration fails on orders with unusual payment states. An approach can be:

1. Identify the state group or state-transition sequence causing failure.
2. Build the state graph with fake data to reproduce it.
3. Run authorized queries on production outputting only necessary properties.
4. If still insufficient, consider a small subset transformed inside a secure zone.
5. Only then consider a real-data exception, with approved scope, retention, and safeguards.

## 8. Special Hazards in QA, Staging, and Demos

### 8.1. Real Data Exposed in Screenshots and Videos

End-to-end test tools often capture screenshots on failure. If the UI displays real names, emails, addresses, health statuses, or balances, images may attach to issue trackers and CI artifacts with broader access than the database.

**Measures:** Prefer fixtures; limit screenshots when data is present; apply substantive redaction, artifact permissions, TTLs, and avoid broad sharing.

### 8.2. Debug Queries Leaving Data in Logs

Developers may turn on request/response, query-parameter, exception-stack, and trace debugging. Logs can ship to external monitoring SaaS and persist longer than the test itself.

**Measures:** Separate technical data from payloads, redact at source, audit APM configurations, and set purpose-driven retention.

### 8.3. Production Data Used for Product Demos

Demos for prospects or vendors often have many viewers, get recorded, and get reshared. Never use an existing customer's real profile as a “nice sample” without proper conditions. Clearly fake characters and transactions are better.

### 8.4. Test Environments Sending Real Emails or Payments

Staging holding real emails alongside live provider credentials can fire unintended messages. Never rely on “don't click Send” in the UI; configure **sandbox endpoints, deny-by-default egress or sinkholes**, test accounts, and test error paths.

### 8.5. Many Staff Holding Read Access Without Need

In production, only support agents may view certain profiles. When copied to test, the entire QA team and contractors may hold admin access. That changes who can access data and must be evaluated **for that exact activity**, not accepted just because everyone “works for the company.”

## 9. Protecting Data Beyond Encryption Alone

### 9.1. Control Dimensions

| Dimension | Critical question |
| --- | --- |
| **Purpose** | Used for which specific bug/test; could it be reused for demo/AI/analytics? |
| **Data** | Can we avoid collecting, strip fields, shorten history, or replace with fake data? |
| **People** | Who genuinely needs access, for how long, and can they export? |
| **Environment** | Are networks, IAM, keys, logging, backups, and providers isolated? |
| **Egress** | Can it send emails, webhooks, SDKs, tickets, artifacts, or reach the Internet? |
| **Time** | When testing finishes, how will data and copies be deleted/revoked? |
| **Rights** | Can copies be traced and subject-rights obligations fulfilled? |
| **Evidence** | Who approves, verifies, monitors, and confirms deletion? |

### 9.2. Encryption Is Often Necessary Yet Insufficient

If every engineer can decrypt and export, disk encryption does not prevent out-of-purpose access. If a test system can send real emails, TLS protects transport yet **does not prevent sending data to the wrong recipients**.

### 9.3. A “Non-Prod Uses Fake Data Only” Policy Must Be Enforced

A wiki sentence does not stop a script loading a dump onto staging. Needed:

- Policy clarifying scope and exceptions if permitted.
- Dataset identification/checks before import.
- Access controls and approval gates.
- High-quality fake data templates so teams do not seek workarounds.
- Monitoring sensitive data in artifacts/logs where appropriate.
- Workflow to detect, report, contain, and delete out-of-workflow copies.

**Privacy by Design** means the safe choice becomes **the easiest path**, rather than just reminding people “don't copy production.”

## 10. Decision Workflow Before Using Real Data

### 10.1. Four-Layer Decision Gate

A governance workflow should answer in order:

1. **Test objective:** What technical or business issue must be proven?
2. **Less intrusive options:** Can fixtures, synthetic data, genuinely anonymized data, aggregate indicators, or limited in-place source checks work?
3. **Live activity conditions:** If personal data is still needed, are purpose/basis/conditions, roles, notices, subjects, and scope appropriate?
4. **Protection and verification:** Before copying, are environment, users, permissions, egress, expiry, subject rights, incident plans, and evidence sufficient?

**Do not jump straight to step 4** to say “it's encrypted so we can use it” when step 2 or 3 has not been met.

### 10.2. Decision Flowchart

~~~mermaid
flowchart TD
    A[Need to reproduce bug or test] --> B[Write scenario and needed data properties]
    B --> C{Are fixtures/synthetic or non-personal data sufficient?}
    C -- Yes --> D[Use fake data, test, and record results]
    C -- Not yet --> E[Evaluate bounded testing inside authorized production zone]
    E --> F{Can reduced technical indicators be extracted?}
    F -- Yes --> G[Export only needed properties, build fixtures]
    F -- No --> H[Propose real personal data exception]
    H --> I{Purpose, legal conditions, and necessity verified?}
    I -- No --> J[Do not copy; redesign method]
    I -- Yes --> K{Environment, vendors, permissions, egress, expiry, deletion verified?}
    K -- No --> J
    K -- Yes --> L[Approve bounded, time-limited exception]
    L --> M[Extract/transform inside secure zone]
    M --> N[Test and monitor within scope]
    N --> O[Revoke permissions, delete all copies, reconcile]
    O --> P[Close record with evidence and lessons learned]
~~~

This diagram is a **sample internal workflow**. For activities requiring separate impact assessments or legal conditions, complete those before processing per regulations; never use an “approved” box to skip obligations.

### 10.3. “No Time to Build Synthetic” Is Not an Exception

Deadline pressure is real, yet does not prove necessity for a production copy. Organizations should invest in fixture generators, baseline datasets, and protected test environments **before** emergencies arise.

### 10.4. Decisions Need Accountable Owners

Database export permission does not grant authority to change purpose. Business owners define the need; engineers prove necessity; Security evaluates protections; Privacy/Legal checks processing conditions and rights; Operations runs the lifecycle; authorized owners decide per governance rules. Depending on law and organization, some decisions require independent experts or data protection officers.

## 11. Exception Request Template: Minimum Required Info

| Field | Description to record |
| --- | --- |
| **Request ID** | Tracking reference; never put PII in titles |
| **Bug or objective** | Property needing testing, linked to test case/incident |
| **Why fake data fails** | Tried options, outcomes, and limitations |
| **Intended source** | System, record group; do not attach dumps to the request |
| **Field list** | Only genuinely required data and relationships |
| **Subject group** | Customers/employees/children or relevant group |
| **Sensitivity categories** | Labels and contextual analysis, not just column names |
| **Purpose and processing conditions** | Assessment against law and notices/collection source |
| **Volume** | Max record count, timeframe, and unit |
| **Transformation method** | Filtering, reduction, pseudonymization, aggregation; re-identification review |
| **Target environment** | Exact ID, region, owner, network, permissions |
| **Accessors** | Accounts/groups with need and duration |
| **Vendors/egress** | Recipients, outbound paths, blocked parts, related obligations |
| **Side-effect prevention** | Email, SMS, payments, webhooks, live analytics |
| **Expiry** | Start time, expiration, and renewal conditions |
| **Deletion mechanism** | Databases, snapshots, CI artifacts, caches, logs, and copies |
| **Post-verification evidence** | Job ID, deletion confirmation, access review, evidence storage |
| **Owner and approvals** | Reviewers, conditions, and decision |
| **Residual risk** | Consequences to individuals, uncertainties, and mitigations |

### 11.1. Define **Verifiable** Scope

Asking for “minimal data” is too vague. Replace with:

> “Check only order statuses for records from the legacy migration version, without names, phones, addresses, or messages. At most [approved record count], during [timeframe], only in [environment], with zero outbound connections; delete before [deadline].”

This still requires approval, yet is far easier to verify and reconcile than “copy database for QA.”

### 11.2. Approval Must Precede Extraction

Never export data first and email “asking for approval” after the file already exists. Separate:

- Approval of **need and condition review**.
- Authorization to **extract** by a restricted role.
- Authorization to **import** into the exact target environment.
- Authorization to **access and execute tests**.
- Confirmation of **deletion/closure** upon completion.

Organizations may combine administrative steps, yet must retain sufficient evidence of substantive decisions.

### 11.3. Expiration Is Not Just Closing a Ticket

Approved expiration must trigger revoking permissions, stopping jobs, deleting copies, and verifying. If testing extends, re-review need and conditions rather than extending indefinitely by editing a date in the ticket.

## 12. Separating Production and Non-Production

### 12.1. Separating Identities and Access Rights

Controls can include:

- Separate cloud accounts/subscriptions/projects where appropriate.
- Role- and environment-based IAM, avoiding shared default admin groups.
- Never reusing production credentials or real customer accounts.
- Service accounts with dedicated scope, expiry, and rotation policies.
- MFA and sessions proportionate to risk.
- Approved provisioning, minimal logging, and post-need reviews.
- Avoiding shared accounts that obscure who viewed/exported.

**Different database names are not real separation** if tests share credentials and every engineer can enter both.

### 12.2. Separating Networks and Egress

Especially when non-production holds real personal data:

- Do not let test environments arbitrarily reach production.
- Block connections to live email/SMS/payment providers when unneeded.
- Allow outbound only to assessed endpoints.
- Separate storage accounts/buckets and download permissions.
- Restrict admin networks, remote access, and contractors.
- Monitor abnormal traffic, especially exports and third-party calls.
- Inspect DNS, proxies, webhooks, tag managers, and shared SDKs.

A staging rule saying “don't send real emails” while still holding a live API key **is insufficient control**. Configure layers so unintended actions are blocked at the proper enforcement tier.

### 12.3. Keys and Secrets

Do not copy private keys, tokens, user passwords, or production secrets to test to make environments “realistic.” Use dedicated secrets, separate environments, and mocks. If data contains password hashes or auth credentials, evaluate stripping them completely when unneeded for the scenario, not just renaming columns.

### 12.4. Protecting Developer Machines

Even when policy allows a restricted exception on developer machines, check:

- Is the device managed, encrypted, and patched?
- Are admin rights and personal accounts separated?
- Do dump files sync to personal clouds/automatic backups?
- Can IDE/plugins read open code and data files?
- Are egress controls, anti-malware, and appropriate logging active?
- Is data verifiably deleted upon expiration?

A common risk-reducing practice is **prohibiting real datasets from leaving managed processing zones**, rather than trying to turn every employee laptop into a production-grade data store.

### 12.5. Restricting Reverse Connections to Production

Non-prod should not have write access back to production databases or live customer systems. If a diagnostic exception exists, tightly bind functions, permissions, and approvals; prefer supervised in-place queries inside production over linking both environments with a shared connection.

## 13. Designing Test Data Without Copying Real Identifiers

### 13.1. Start from **Properties** Instead of Records

Testing registration might need:

- Valid/invalid email formats.
- Accented Unicode names, multi-character strings, whitespace.
- Users lacking phone numbers.
- Duplicate/unlinked records.
- Timestamps across time zones.
- Records with unusually high order counts.
- Roles/tenants and object-level permissions.

All of these can be built with fixtures without any real customer list.

### 13.2. One-to-Many Relational Data

Example of one customer with multiple orders:

| Test customer | Test order | Scenario |
| --- | --- | --- |
| test-user-001 | test-order-001 | Paid, shipping |
| test-user-001 | test-order-002 | Refunded |
| test-user-002 | test-order-003 | Cancelled |
| test-user-003 | none | Account with zero transactions |

All IDs and details in the table are **mocked**, unrelated to production IDs. This can scale to thousands of records using seeded generators for repeatable tests.

### 13.3. Deliberately Constructing Edge Cases

Rare cases are where fake data excels:

- February 29 and year-end transitions.
- Combined-diacritic Vietnamese, non-BMP characters, emojis.
- Missing fields that were valid under legacy versions.
- Soft-deleted, pending-sync, or expired records.
- Concurrent order creation.
- Intentionally broken relationships to test integrity checks.
- Users withdrawing consent between two batches.
- Data belonging to another account to test authorization.

You do not need a real person's profile just to get a Unicode string or a refunded order.

### 13.4. Scale and Distributions

For performance testing, scale and distributions must resemble reality, yet values can remain non-personal. If distributions are measured from production, consider exporting **aggregated statistics with reduced inference risk** instead of records; tiny cohorts can still leak info.

### 13.5. Sensitive Data in Fixtures

Use fake labels such as **Medical Scenario A** or **Test Document Type**, never copying real people's stories, photos, or health texts. Document ID fields should use clearly non-real values like **TEST-ID-0001**, separating format-validation tests from anything matching a real individual.

### 13.6. Safe Fake Domains and Contacts

In examples and tests, prefer **example.invalid** or organization-controlled test domains, email/SMS sinkholes, and fake contact IDs. Never pick random emails or phone numbers that might belong to real people and let the system send outbound messages.

## 14. Caution When Generating Synthetic Data from Personal Data

### 14.1. Generating Synthetic Data Is Processing

Even if final outputs contain no personal data, accessing/training on real records can still be personal data processing. Identify **who generates it, in which environment, using which data, retained how long, and whether model memorization/reconstruction risks exist**.

### 14.2. Evaluate Representativeness and Privacy Together

A synthetic dataset can closely match source statistics yet:

- Retain a few rare records verbatim.
- Copy original text strings or identifiers verbatim.
- Produce field combinations deducible to one person in a small set.
- Memorize particularly sensitive events.
- Drop critical edge cases, causing inaccurate tests.

Therefore, run both **utility checks** and **disclosure-risk checks**; never treat one similarity metric as a safety guarantee.

### 14.3. Checking Duplication and Re-Identification

Checks may include:

- Are any rows identical or near-identical to source records on relevant features?
- Do real emails, phone numbers, addresses, or original IDs appear?
- Can rare values be linked via external sources?
- Can a subject be inferred to have been in the training set?
- Are query limits or model-inversion defenses present if sharing the generative model?

Run checks **inside an authorized data zone**, avoiding exporting the production comparison set into wide-access environments.

### 14.4. Do Not Label “Anonymized” Merely Because AI Generated It

If a model only transforms each record by swapping names while keeping remaining fields intact, the result may be **pseudonymization or masking**, not true anonymization.

### 14.5. Record Conclusions and Sharing Limits

If a dataset is assessed as qualifying for non-personal use in a specific context, still document **assessment scope, assumptions, recipients, and usage conditions**. Giving it to a researcher who holds another linking source can alter re-identification potential.

## 15. Privacy Risk Assessment for Non-Production

### 15.1. Do Not Score Only External Attack Risk

Scenarios can include:

- QA looking up friends' or colleagues' profiles without a task.
- Dumps sent to personal cloud storage.
- Test screenshots with customer info posted to a public issue tracker.
- Staging sending real SMS or firing partner webhooks.
- Sensitive data sent to unassessed SaaS monitoring/AI.
- Test datasets lacking retention kept for years.
- Production-erased data still appearing in staging.
- Contractors granted test access retaining it post-contract.
- Test snapshots used for demos to other customers.

### 15.2. Likelihood and Impact

**Likelihood** asks how probable an event is within the evaluated scope/conditions. **Impact** asks the consequences to individuals if it occurs: loss of control, harassment, fraud, exposure of health, employment, finances, location, or rights.

| Scenario | Factors affecting likelihood | Factors affecting impact |
| --- | --- | --- |
| Dump sitting on laptop | Device management, permissions, file sharing | Data types, subject count, sensitivity, copyability |
| Screenshot in CI | Auto-capture enabled, who views artifacts | Displayed content, retention, publicness |
| Real email from staging | Whether credentials and endpoints are blocked | Misdirected content, consequences, recipient count |
| Contractor accesses dataset | Permissions, authentication, expiry, monitoring | Sensitive data and out-of-purpose reuse risk |
| Deleted in prod, still in test | Refresh/deletion schedule and copy map | Subject rights, prolonged risk, or misuse |

Internal scores only help prioritize; **they never authorize copying if the activity lacks a valid basis/conditions**.

### 15.3. Triggers for Deeper Assessment

- Datasets holding health, biometrics, children's data, granular location, or private circumstances.
- Large scale or ability to combine multiple sources into rich profiles.
- Contractors or vendors outside current processing scope.
- Environments with hard-to-control outbound connectivity.
- Long-retained or widely copied data lacking revocation/deletion mechanisms.
- Particularly severe harm if disclosed or misused.
- Unclear which fields are collected, who accesses, or whether re-identifiable.

Where required by law, consider **PIA/DPIA, consultation, or extra safeguards** prior to the activity. Never assume a fixed L×I score dictates statutory DPIA obligations.

### 15.4. Assessing Residual Risk

A control counts as effective only once implemented and evidenced. For example, promising “we'll block live email before the demo” does not reduce current misdirected-send likelihood while live credentials remain active. Document separately **current risk, mitigation plan, and expected post-remediation level**.

## 16. Data Subject Rights When Test Copies Exist

### 16.1. Why Individual Rights Apply to Non-Production

Real personal data in staging or QA can remain personal data processed by the organization. Never assume that being an “internal copy” exempts it from access, rectification, erasure, restriction, or other rights under applicable law.

### 16.2. Common Problems

- Individual requests erasure; production handles it, yet staging lacks an inventory entry to find it.
- User withdraws choice for a secondary purpose; test copies remain in out-of-scope experiments.
- Profile corrected at source, yet old test images and snapshots hold wrong values.
- Data persists in CI artifacts longer than the production source itself.
- During incident response, teams do not know who received copies or still uses them.

### 16.3. Managing Rights Across Sources and Copies

Designs should include:

1. **Dataset identification**: dataset ID, source, timestamp, scope, and owner.
2. **Location map**: target environments, storage, logs, artifacts, vendors.
3. **Accountable owners**: who receives and executes relevant requests.
4. **Execution mechanism**: delete, restrict, refresh, or block use per legal conditions.
5. **Verification**: do not delete in just one table; check related copies.
6. **Evidence**: record tasks and outcomes without duplicating all sensitive data again.

Rights and exceptions may vary by law; for instance, backups or evidence retained for another obligation have distinct rules. Yet **evaluate and explain truthfully**, never using “test” as a blanket refusal excuse.

### 16.4. Root Solution: Avoid Creating Unneeded Copies

If QA uses solely fake data unlinked to real people, a customer's production erasure request will not require hunting down a matching QA copy. **Minimizing collection and copying by design cuts both risk and rights-fulfillment burden.**

## 17. Exception Runbook: From Request to Lifecycle Closure

### Phase A — Intake and Challenging Necessity

**Inputs:** Bug scenario, ticket, test goal, hypothesis about data properties, and reason requiring verification.

**Participants:** System/business owner, engineering, QA, Security, and Privacy/Legal contact if real personal data is involved.

**Actions:**

1. Document the issue to reproduce without putting real personal data into the ticket unnecessarily.
2. Check fixtures, synthetic data, genuinely anonymized data, or bounded at-source testing.
3. Evaluate benefits and limits of alternatives.
4. If real-data need remains, define exact minimal fields and records.
5. Screen processing conditions, rights, vendors, impact assessments, and risks.

**Stop gate:** No valid purpose or necessity unproven → **do not copy real data**; keep developing safer test methods.

### Phase B — Verify Target Environment

Before extraction, responsible owners verify:

- Environment ID and owner.
- Who holds read, export, update, and admin permissions.
- Network connections, outbound paths, and configured credentials.
- Vendors, cloud regions, subprocessors, and observability tools.
- Screenshot capture, artifact/log generation, and backups.
- How temporary files, scratch data, and expiry limits are enforced.
- Monitoring and permission revocation mechanisms.
- Deletion verification and handling if tests abort early.

**Stop gate:** Environment has untraceable shared accounts, uncontrolled live connections, or no deletion plan → remediate first.

### Phase C — Assessment and Approval

The record must capture:

- Approved or denied decision per workflow.
- Field/record scope, test goal, duration, and authorized accessors.
- Pre-transfer data treatment measures, if any.
- Reviewed obligations regarding notices, processing basis, sensitive data, or transfers.
- Residual risk and mandatory preconditions before execution.
- Authorized executor and independent verifier when required.

**Never let an unauthorized person's signature substitute for conclusions on applicable law.**

### Phase D — Prepare Data Inside Authorized Zone

If approved:

1. Prefer extracting/transforming **directly inside the governed source zone**.
2. Never export full records and trim them afterward on a laptop.
3. Never transfer pseudonym mapping keys, passwords, OTPs, or production secrets to test.
4. Verify schemas and data actually traversing the transfer path.
5. Assign dataset ID, owner, expiration timestamp, and usage scope.
6. Protect transfer channels and access permissions proportionately to risk.
7. Log minimal operational evidence without storing another dump inside audits.

### Phase E — Scoped Testing

- Run only approved test cases.
- Do not reuse the dataset for demos, other research, or AI training.
- Do not enable raw-payload logging “to see better” without assessment.
- Do not arbitrarily expand users or target environments.
- Halt if signs appear of data leaving scope, hitting live endpoints, or landing in unplanned CI artifacts.
- Record technical findings in **minimized form**, sufficient for the team to reproduce via fixtures in the future.

### Phase F — Closure, Deletion, and Verification

Upon completion or expiration:

1. Stop jobs, close access paths, and revoke temporary permissions.
2. Delete the dataset from the test environment via appropriate mechanisms.
3. Locate and handle copies in snapshots, object storage, containers, local caches, exports, CI artifacts, and external tools.
4. Check deletion/restriction per backup and recovery rules; never promise all backups vanish immediately when systems have separate lifecycle schedules requiring assessment.
5. Verify data will not automatically recreate via restores, pipeline refreshes, or queue replays.
6. Save **minimal deletion evidence**: dataset ID, job reference, verifier, timestamp, scope, and approved residual exceptions.
7. Update tickets, close permissions, and build a safe fixture once root cause is understood.

### 17.1. Principle of “States” Instead of Promises

| State | Meaning | What it does NOT state |
| --- | --- | --- |
| REQUESTED | Proposal submitted, not yet assessed | “Permitted to use” |
| ALTERNATIVES_REVIEWED | Less intrusive options evaluated | “Real data is mandatory” |
| LEGAL_AND_SECURITY_APPROVED | Conditions assessed within scope | “Every copy is protected forever” |
| DATA_PREPARED | Dataset prepared/reduced per design | “Already imported to test” |
| TEST_ACTIVE | Approved test is running | “Usable for other purposes” |
| TEST_DONE | Test cases finished | “Data is deleted” |
| CLEANUP_IN_PROGRESS | Handling copies | “All data is gone” |
| CLEANUP_VERIFIED | Verified within scope and policy | “Zero residue in unverified places” |
| CLOSED | Record complete with accountable owner | “Cannot reopen if error found” |

## 18. Retention, Deletion, and Anti-Resurrection

### 18.1. Real-Data Use Must Have an Upfront Expiration

Never write “delete when no longer needed” without dates or owners. An exception record can specify:

- Usage start time.
- Expected end time.
- Maximum duration before re-review.
- When permissions auto-lock or tests halt.
- When to delete or transition to an approved retention workflow.
- Who is accountable for verification.

**There is no single universal day-count** valid for all data. Duration must fit purpose, obligations, and real circumstances.

### 18.2. Copies to Include in Cleanup Plans

| Location | How data can linger | Verification question |
| --- | --- | --- |
| Test database | Tables, indexes, snapshots | Were dataset/instances deleted within exact scope? |
| Object storage | Dump/CSV/parquet/image files | Are replicas or object versioning enabled? |
| VM/container | Disk images, volumes, build layers | Are temporary images/volumes retained? |
| Local machine | Downloads, project folders, caches | Did cloud sync or personal backups capture it? |
| CI/CD | Artifacts, runner caches, logs | What are TTLs and download permissions? |
| Issue tracker | Attachments, screenshots, comments | Are there images/data needing redaction and disposal? |
| Observability | Traces/request bodies, exceptions | Is identifying data present with separate retention? |
| Vendors | Debug files, sandboxes, support services | Is disposal confirmed and further obligations checked? |
| Backups | Periodic snapshots | Are usage, restore, and retention controlled? |
| Events/queues | Messages, dead-letter, replay | Can it rewrite data after deletion? |

### 18.3. Backups and Retention Obligations Differ from Everyday Copies

There is no blanket rule that every backup must be deleted instantly or may be kept forever. Determine **purpose, legal conditions, accessibility, lifecycle schedules, recovery mechanisms, and impact on rights requests**. If an exception retains a copy under an obligation, restrict its use strictly to that purpose.

### 18.4. Preventing Data from Returning After Deletion

A staging pipeline that periodically restores old production snapshots can **automatically recreate data** after deletion. Check:

- Cron jobs and data refreshes.
- Dead-letter queues and retries.
- Source files in object storage.
- Template snapshots for new environments.
- Caches/CDNs and search indexes.
- Environment restore/clone features.
- Whether vendors hold separate caches.

Cleanup verification must include a **controlled simulated restore or replay test**, not merely a database `DELETE` statement.

### 18.5. Do Not Turn Deletion Evidence into a New Copy

Never attach full before/after data to “prove” deletion. Usually dataset IDs, artifact checksums where appropriate, job IDs, record counts/statuses, and authorized confirmations suffice. If a checksum could link sensitive data, protect and scope it too.

## 19. CI/CD, Test Automation, and Logging

### 19.1. Runners Are Data Processing Environments

When unit/integration/e2e tests touch real data, CI runners can:

- Retain workspaces and caches after jobs finish.
- Write console outputs and exceptions containing data.
- Produce artifacts downloadable across the entire project.
- Record screen videos and network traces.
- Stream logs to external CI providers.
- Hold secrets or tokens reaching production.

Therefore, never assume CI is “just running code, no data.”

### 19.2. Default to Fixtures in Pipelines

A sound pipeline should:

- Generate fake data before each test run using a fixed seed when needed.
- Run tests on ephemeral databases with job-created data.
- Never reach production to pull records.
- Block production hosts/credentials and out-of-scope live services.
- Limit screenshots/traces or run UIs without real data.
- Clean temporary workspaces/artifacts per verified config.
- Include authorization and purpose/rights tests using fixtures.

### 19.3. Detecting Accidental Production Data Insertion

Checks can be designed:

1. Datasets must carry a **manifest/provenance** noting data class and owner.
2. If the manifest indicates real personal data, jobs must halt unless backed by an exact-scope approved exception.
3. Scan artifacts/logs for forbidden data patterns appropriately without shipping new sensitive content to external scanners.
4. Check database connection sources and egress endpoints.
5. Monitor and report bulk data imports into non-prod environments.

**Note:** Regex scanning is only a signal; it cannot detect all personal data or prove data is unidentifiable. Manifests can be misdeclared; controls must rely on **trusted sources and permissions**, not self-asserted files.

### 19.4. Risks from Screenshots and Reports

Especially on test failure, frameworks may save:

- Screenshots of profile areas.
- HAR/network responses.
- DOM snapshots.
- Session videos.
- Console logs and traces.

If a real-data exception exists, review **each artifact type**, download permissions, storage locations, expiry, and cleanup. Safer still is **using fixtures** for UI tests.

### 19.5. Keep Real Data Out of Git

Git history retains old values even after a subsequent commit deletes the file. If a PII dump is found in a repo, report via proper security/privacy channels, restrict access, assess clones/pushes to external services, and execute appropriate remediation. Deleting the file in a new commit **does not prove data vanished from history or clones**.

## 20. Contractors, Vendors, and AI Tools

### 20.1. A QA Contractor Can Become a New Data Recipient

When contractors or vendors gain access to staging holding real customer data, evaluate:

- What role do they play in the processing activity?
- What contracts, instructions, and access conditions apply?
- Can they download/export, record videos, or store local files?
- Are there subprocessors or external testing tools?
- Do access regions/territories trigger specific obligations?
- When will data and access be revoked?
- How do incident and notification workflows operate between parties?

Having a vendor sign an NDA does not automatically allow accessing every data type; an NDA is **a contractual measure**, not a substitute for necessity, processing conditions, or real controls.

### 20.2. A Vendor Sandbox Is Not Guaranteed Closed

A provider may label a service “sandbox” yet:

- Log payloads for debugging.
- Allow broad support staff access.
- Retain data longer than the test environment.
- Route data across processing regions automatically.
- Use data to improve its own services.

Inspect documentation, contracts, and technical behavior—never trust the product name alone.

### 20.3. AI Tools for Debugging

Pasting stack traces containing emails, chat contents, or health data into external AI tools can create **a new sharing activity**. Before using AI:

- Verify whether the tool is approved and what data scope is allowed.
- Prefer generating stack traces with fake data or stripping payloads.
- Check what info is sent, stored, used for training, or transferred onward.
- Do not use generative models to decide whether a dataset is anonymous without proper assessment.
- Maintain remediation steps if real data is sent by mistake.

### 20.4. Analytics Tools in Testing

A staging app can emit real events into the production analytics account, polluting reports and exposing test IDs/attributes holding PII. Separate projects, keys, endpoints, and egress controls; prefer mocks or disabling unneeded streams.

### 20.5. Vendor Cannot Confirm Deletion

If debug files went to a vendor lacking deletion evidence, never claim all copies vanished. Manage status, contracts, revocability, and residual risk per workflow; authorized people evaluate next obligations.

## 21. End-to-End Example: Legacy Invoice Import Bug

### 21.1. Scenario

An invoicing system has records from legacy versions. After an upgrade, some invoices render incorrectly because `taxAmount` was stored across multiple types and some line items lack a `currency` attribute. QA asks to snapshot the entire production database to hunt the bug.

### 21.2. Evaluating Real Need

Fault-triggering properties may include:

- Tax amounts represented as floats or strings depending on version.
- Missing currency code.
- Regional decimal separators.
- One or more missing detail lines.
- Inconsistent applied migration history.

**There is no technical reason needing customer names, home addresses, account numbers, support notes, or other service histories** to test an invoice parser.

### 21.3. Better Approach

1. From schema/migration docs, build fixtures covering data versions.
2. Create test records with the problematic numbers and states.
3. Run parser unit tests and DB integration tests using fixtures.
4. If unreproducible, inspect **statistical properties** or run authorized read-only checks inside production returning minimal technical indicators.
5. Consider a tiny real subset via the exception workflow only after proving those options fail.
6. Once root cause is found, encode it as a fake fixture for long-term regression.

### 21.4. Unsuitable Justification

> “We need a full data copy because the parser works on real invoices.”

This fails to separate **structural properties of data** from **customer identities and private contents**.

### 21.5. Better Proposal

> “Need compatibility testing on legacy invoice data focusing on currency/tax fields and migration states. The team built fixtures for [error groups] but has not yet simulated [specific property]. Proposing evaluation of extracting structural indicators inside the authorized zone, without exporting customer identities, to build equivalent fixtures. If real records remain necessary, a separate request will be opened with pre-approved scope, conditions, and controls.”

The long-term asset is a **fake-data regression test suite**, not a production dump becoming QA's permanent property.

## 22. YAML Template: Controlled Request to Use Real Data

The following record is a **hypothetical example illustrating approval structure**, not a real legal decision. Fields still marked **pending** mean **extracting or using data is not yet permitted**.

~~~yaml
request_id: "TEST-DATA-EXAMPLE-005"
service: "SECURITY_DATA_PROTECTION_PRIVACY"
chapter: "Internal Data Use"
topic: "Using real data in test environments"
ticket_reference: "BUG-EXAMPLE-INVOICE-PARSER"
purpose:
  objective: "Reproduce legacy invoice parser bug"
  exact_failure: "Failure when currency is missing and taxAmount is string"
  prohibited_reuses:
    - "Sales demos"
    - "AI training or independent analytics"
    - "Testing other features outside assessed scope"
alternatives:
  fixture:
    status: "attempted"
    limitation: "Have not yet simulated one specific migration case"
  synthetic_data:
    status: "proposed"
  controlled_in_place_test:
    status: "under_review"
source:
  environment: "production"
  system_reference: "invoice-service"
  raw_personal_data_export: "not_authorized"
data_scope:
  fields_proposed:
    - "legacy_invoice_version"
    - "tax_amount_data_type"
    - "currency_presence_flag"
  excluded:
    - "customer_name"
    - "email"
    - "phone"
    - "shipping_address"
    - "payment_instrument"
    - "support_messages"
  max_records: null
  time_window: "Must be specified for real request"
data_classification:
  contains_personal_data: "pending_assessment"
  sensitive_categories: "pending_assessment"
  reidentification_risk: "pending_assessment"
governance:
  processing_purpose_review: "pending"
  applicable_law_review: "pending"
  necessity_and_proportionality: "pending"
  affected_rights_review: "pending"
  pia_dpia_screening: "pending"
  authorized_decision: "not_approved"
target_environment:
  reference: "quarantined-test-project"
  owner: "test-platform-owner"
  permitted_accounts: []
  dedicated_credentials: true
  production_write_access: false
  outbound_network_policy: "deny_by_default"
  live_email_sms_payment: "disabled_and_verified"
  ci_artifact_policy: "no_raw_personal_data"
lifecycle:
  valid_from: null
  expires_at: null
  deletion_method: "must_be_defined_before_approval"
  copies_to_verify:
    - "test_storage"
    - "temporary_exports"
    - "runner_artifacts"
    - "monitoring_logs"
    - "backups_under_applicable_policy"
  cleanup_verified_at: null
evidence:
  review_references: []
  transformation_test: "pending"
  environment_control_test: "pending"
  final_cleanup_reference: null
status: "requested_not_authorized"
~~~

### 22.1. Why Does the Template Contain No Customer Records?

An approval record does not need dumps or user names. It needs **source IDs, field types, scope, and evidence** so authorized reviewers can evaluate it. If an error sample is needed, prefer a fake example stripped of identifying factors.

### 22.2. Why Does the Proposed Data Still Need Assessment?

The three fields `legacy_invoice_version`, `tax_amount_data_type`, and `currency_presence_flag` look technical. Yet when tied to a unique record or identifying ID, they can still constitute personal data in context. Never assume “metadata = non-personal.”

### 22.3. Approval Conditions Must Have Technical Enforcement

A decision in a governance system should bind to:

- Specific dataset ID and target environment.
- Authorized user/group list with automatic expiration.
- Import, schema, and volume-limit rules.
- Blocks on outbound paths and live services.
- Cleanup jobs and confirmation mechanisms.
- Alerts when subjects or usage scope change.

**A YAML file containing `authorized_decision: approved` does not prove it was legitimately approved.** Real systems need trusted decision sources, signatures or proper access controls, and tamper-resistant audits.

## 23. TypeScript Example: Generating Fake Fixtures Without Reading Production

The code below creates **completely fake** order data from a fixed seed for regression testing; it reads no database, processes no real customer data, and sends no emails. This is an educational example, not a synthetic data generator guaranteeing statistical representativeness for all business needs.

~~~ts
type TestUser = {
  id: string;
  displayName: string;
  email: string;
};

type TestInvoice = {
  invoiceId: string;
  userId: string;
  status: "draft" | "paid" | "refunded" | "cancelled";
  currency?: "VND" | "USD";
  taxAmount: number | string;
  legacyVersion: 1 | 2;
};

type TestFixture = {
  users: TestUser[];
  invoices: TestInvoice[];
};

function seededRandom(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    return state / 4294967296;
  };
}

function createFakeInvoiceFixture(
  seed: number,
  userCount: number
): TestFixture {
  if (!Number.isInteger(userCount) || userCount < 1 || userCount > 10000) {
    throw new Error("userCount outside allowed demo range");
  }

  const next = seededRandom(seed);
  const users: TestUser[] = [];
  const invoices: TestInvoice[] = [];

  for (let i = 1; i <= userCount; i++) {
    const id = "fake-user-" + i.toString().padStart(4, "0");
    users.push({
      id,
      displayName: "Test Learner " + i,
      email: "learner-" + i + "@example.invalid"
    });

    const count = 1 + Math.floor(next() * 4);
    for (let order = 0; order < count; order++) {
      const legacyVersion: 1 | 2 = next() < 0.35 ? 1 : 2;
      const statusChoices: TestInvoice["status"][] = [
        "draft", "paid", "refunded", "cancelled"
      ];
      const status = statusChoices[Math.floor(next() * 4)];
      const taxAmount = 5000 + Math.floor(next() * 50000);

      const invoice: TestInvoice = {
        invoiceId: "fake-invoice-" + i + "-" + order,
        userId: id,
        status,
        taxAmount: legacyVersion === 1
          ? String(taxAmount)       // Legacy string format
          : taxAmount,              // New numeric format
        legacyVersion
      };

      // Edge case: legacy record missing currency.
      if (!(legacyVersion === 1 && order === 0)) {
        invoice.currency = next() < 0.8 ? "VND" : "USD";
      }
      invoices.push(invoice);
    }
  }
  return { users, invoices };
}

const example = createFakeInvoiceFixture(42, 3);

// All IDs/emails are fake; example.invalid receives no real mail.
// Never copy IDs, addresses, documents, or chat content from production
// into this fixture; never call live APIs/providers in tests.
void example;
~~~

### 23.1. Why Use a Seed?

A seed makes runs on the same generator version produce **identical test data**, helping compare before/after bug fixes. You do not need a real record to reproduce migration cases, null fields, or one-to-many relationships.

### 23.2. Why Do Emails Use `example.invalid`?

This is an example domain that never delivers real email. Avoid generating random addresses that might belong to real users. In email test runs, use **sinkholes or sandbox providers** rather than outbound Internet connections.

### 23.3. Follow-Up Tests You Can Write

- Parser handles both string and numeric `taxAmount`.
- Missing `currency` has defined behavior.
- User cannot read another user's invoices.
- Cancelled/refunded records are not double-counted as revenue.
- Exports contain only records within the verified account scope.
- When closing a fake account, test data is deleted/restricted to the right state.

To test a malformed real-world record, **describe the fault-triggering property** and build a matching fixture rather than pasting production data into source code.

### 23.4. Limitations of the Example

This generator does not model real statistical distributions, evaluate AI fairness, or produce values for services requiring valid ID/phone numbers. For those cases, use assessed specialized generators, provider-supplied sandboxes, or appropriate data-reduction workflows—never substitute random identifiers that could collide with real people.

## 24. Technical Control Gates Before Importing Data

Organizations can integrate policy-as-code to **detect or block** out-of-scope imports into non-production. However, code checking a few metadata fields is never a substitute for IAM, network policies, and substantive assessment.

### 24.1. Check Manifests Instead of Reading Raw Datasets in CI

A simple check can read metadata from a trusted source:

- Has the dataset been classified?
- Is the data from production or generated via fixtures?
- Does it contain identifiable or pseudonymous personal data?
- Is there an approved exception matching the exact dataset/environment/expiry?
- Is the target endpoint in the approved allowlist?
- Is a cleanup job bound to the dataset?

Checks should run **before the import operation**, rather than waiting until data lands in staging.

### 24.2. TypeScript Example: Blocking High-Risk Manifests

This code simulates a small policy gate. In reality, **`approvalRecord` must come from an authenticated governance system, immutable by permissions and impossible for the importer to forge**.

~~~ts
type DataOrigin = "fixture" | "synthetic" | "production_derived";
type DataClass = "non_personal" | "personal" | "unknown";

type DatasetManifest = {
  datasetId: string;
  origin: DataOrigin;
  classification: DataClass;
  targetEnvironment: string;
  containsLiveCredentials: boolean;
  cleanupPlanReference?: string;
};

type TrustedApproval = {
  datasetId: string;
  targetEnvironment: string;
  expiresAtEpochMs: number;
  approvedByTrustedWorkflow: boolean;
};

function canImportToTest(
  manifest: DatasetManifest,
  approval: TrustedApproval | null,
  nowEpochMs: number
): { allowed: boolean; reason: string } {
  if (manifest.containsLiveCredentials) {
    return { allowed: false, reason: "Contains live credentials" };
  }

  if (!manifest.datasetId || !manifest.targetEnvironment) {
    return { allowed: false, reason: "Missing required metadata" };
  }

  if (manifest.classification === "unknown") {
    return { allowed: false, reason: "Data classification missing" };
  }

  // Illustrative gate only: fixture/synthetic data
  // must still be checked for source and re-identification risk.
  if (
    manifest.origin !== "production_derived" &&
    manifest.classification === "non_personal"
  ) {
    return { allowed: true, reason: "Non-personal data candidate" };
  }

  if (!approval?.approvedByTrustedWorkflow) {
    return { allowed: false, reason: "Missing trusted approval" };
  }
  if (
    approval.datasetId !== manifest.datasetId ||
    approval.targetEnvironment !== manifest.targetEnvironment
  ) {
    return { allowed: false, reason: "Approval scope mismatch" };
  }
  if (approval.expiresAtEpochMs <= nowEpochMs) {
    return { allowed: false, reason: "Approval expired" };
  }
  if (!manifest.cleanupPlanReference) {
    return { allowed: false, reason: "Missing cleanup plan" };
  }
  return { allowed: true, reason: "Passed illustrative metadata gate" };
}

// Never send a real dataset just because the function returns allowed: true.
// Real systems must verify approvals server-side, network policies,
// permissions, reduced contents, and processing obligations.
~~~

### 24.3. Do Not Use Validation Code to “Self-Legitimize” Data

`approvedByTrustedWorkflow: true` can be spoofed if sourced from untrusted input. Real systems must verify origin, permissions, scope, and decision trails. A code gate must pair with:

- Extraction prohibitions/policies at source.
- Infrastructure permissions on datasets/targets.
- Network and credential controls.
- Data scanning or classification where appropriate, with controlled permissions and locations.
- Authorized approval workflows.
- Import and cleanup monitoring.

### 24.4. Testing the Policy Gate

| Scenario | Expected result |
| --- | --- |
| Team-created fixture containing no personal data | Permitted per environment policy |
| Unclassified dataset | Blocked, requires classification |
| Unapproved production dump | Blocked |
| Approval with different dataset ID | Blocked |
| Approval matches dataset but wrong environment | Blocked |
| Expired approval | Blocked |
| Bundle contains production credentials | Blocked and reported to security workflow |
| Contains pseudonymous data self-labeled `non_personal` | Do not rely solely on label; require independent verification |
| Approved yet missing cleanup plan | Blocked until plan exists |
| Has approval and cleanup, yet live email connection remains | Must be blocked by separate infrastructure/egress controls |

**No simple TypeScript function proves data is anonymous, has a valid basis, or will actually be deleted.** The code illustrates binding workflows to enforcement points.

## 25. Data Flow Diagram and Copy Creation Points

~~~mermaid
flowchart LR
    A[(Production data)] --> B[Assess need and conditions]
    B --> C{Can use fixtures/synthetic?}
    C -- Yes --> D[Build fixtures without real personal data]
    C -- No --> E[Review exception and approve]
    E --> F[Extract/transform inside authorized zone]
    D --> G[(Isolated test environment)]
    F --> G
    G --> H[Test execution]
    H --> I[CI artifacts and screenshots]
    H --> J[Logs and monitoring]
    G --> K[Snapshots and backups]
    H --> L[Vendors and external tools if any]
    I --> M[Cleanup and verification]
    J --> M
    K --> M
    L --> M
    G --> M
~~~

The diagram intentionally highlights **where copies arise from testing**, not just the target database. Paths from production into the exception branch require approved controls and conditions; without sufficient basis, the workflow halts at evaluation.

### 25.1. State Diagram of a Test Dataset

~~~mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> SafeFixture: Fake data sufficient
    Proposed --> ExpertReview: Real data requested
    ExpertReview --> Rejected: Conditions unmet
    ExpertReview --> Approved: Bounded approval granted
    Approved --> Prepared: Permitted extract/transform
    SafeFixture --> Testing
    Prepared --> Testing
    Testing --> Cleanup: Completed or expired
    Cleanup --> Verified: Copies reconciled within scope
    Verified --> Closed
    Rejected --> [*]
    Closed --> [*]
~~~

A case with remaining copies to handle **should not be marked Verified** just because the test job finished. Workflows must support failure states, retention exceptions, and incident investigation in real operational systems.

## 26. When Real Data Appears in Test Outside Workflow

### 26.1. This Is a Signal to Evaluate, Not Just Data Hygiene

An engineer spots real emails in staging, QA finds real account numbers in a screenshot, or Security gets an alert that a dump landed in an improper bucket. Evidence may not yet confirm unauthorized access, yet **never treat it as a routine test glitch and erase all traces**.

What must happen is **detect – contain – assess – remediate – inform per obligations – prevent recurrence**, with designated owners.

### 26.2. Initial Steps for the Discoverer

1. Record **environment/dataset ID, timestamp, discovery channel, and symptoms** minimally.
2. Do not duplicate PII images/files across multiple chats.
3. Report to Security/Privacy/Operations via the incident channel per severity and process.
4. Do not access extra records yourself to “check who is in there.”
5. Do not delete logs that may be needed for investigation; cooperate to preserve evidence safely.
6. If ongoing external transmission is possible, notify those authorized to contain or follow an authorized runbook.
7. Never declare “nobody viewed it” without verifying permissions, access logs, and egress paths.

### 26.3. What Operations and Security Must Determine

| Question | Possible verification sources |
| --- | --- |
| Where did the dataset originate? | Export jobs, dataset manifests, storage/versions |
| Which field groups does it contain? | Controlled schema and inspection checks, without broad copying |
| Which environments or copies received it? | Network, storage, CI, queues, and vendor records |
| Who had access? | IAM, sessions, access logs, and group permissions |
| Was data downloaded/shared onward? | Access audits, egress, recipient logs where feasible |
| Did data trigger real notifications or transactions? | Email/SMS/payment/webhook logs per permissions |
| Is there risk of continuation or recreation? | Snapshot restores, cron jobs, CI artifacts, backups |
| Are legal notifications/responses required? | Privacy/Legal contact based on law and investigation findings |

### 26.4. Pausing and Harm Reduction

Measures can include revoking links, locking permissions, blocking outbound traffic, stopping import jobs, isolating environments, reducing readability, or deleting copies after preserving required evidence. Decisions must balance **urgent containment, system safety, and trail preservation**, per authorization and real context.

### 26.5. Assessing Notification Obligations

There is no single universal notification deadline across all incidents, organizations, or countries. Authorized leads must assess **data categories, activities, accessibility, harms, applicable law, and obligations to individuals/regulators/customers**. Never assume a fixed deadline just from studying another legal regime.

### 26.6. Fix Root Cause Instead of Only Deleting Files

If the bug is a pipeline refreshing staging from production nightly, deleting today's dump solves nothing. Lock down unauthorized copy sources, add provenance/approval checks, fix permissions, adjust the pipeline, and re-test.

### 26.7. Post-Incident Review and Lessons

Close the incident when:

- Impact scope and uncertainties are documented.
- Copies are handled per appropriate decisions.
- Dangerous permissions/configs are fixed.
- Notification obligations were assessed and executed if required.
- Root causes and detection conditions were inspected.
- Runbooks, training, fixtures, and pipelines were updated to reduce recurrence.

## 27. Roles and Responsibilities in Test Data Governance

### 27.1. Suggested Assignments

| Role | Responsibility for test data |
| --- | --- |
| **Product/Business owner** | Define test objective, need scope, and service impact |
| **Engineering** | Demonstrate fault properties, build fixtures, fix code, avoid unnecessary copies |
| **QA/Test engineer** | Design test cases and edge cases; verify test data holds no out-of-scope PII |
| **Data owner/Data engineering** | Sources, lineage, extraction/transformation, and field limits when permitted |
| **Security** | IAM, networks, secrets, egress, monitoring, and incident response |
| **Privacy/Legal** | Review purpose, basis/conditions, rights, recipients, retention, and PIA/DPIA per law |
| **Operations/SRE** | Environment separation, permission ops, cleanup, backups, and verification |
| **Vendor/Procurement owner** | Coordinate contracts and contractor/vendor scope |
| **Support** | Escalate rights inquiries or real data appearing out of environment; supply approved info |

One person may wear multiple hats in small teams, yet it must remain clear **who holds decision authority, who executes, and who verifies**, especially for real-data exceptions.

### 27.2. Illustrative RACI Matrix

In the table, R = Responsible (executes); A = Accountable (decision responsibility in process); C = Consulted; I = Informed. The matrix does not establish statutory controller/processor liability or replace applicable legal conditions.

| Activity | Product/Owner | Eng/QA | Data/Ops | Security | Privacy/Legal |
| --- | --- | --- | --- | --- | --- |
| Define test cases and needed data | **A** | **R** | C | I | C when personal data exists |
| Design fixtures/synthetic data | C | **A/R** | C | C | C per risk |
| Assess conditions for using real personal data | C | C | C | C | **A/R** legal assessment per governance |
| Approve business exception scope | **A** within authority | R provides evidence | C | C | C/approve conditions if mandatory |
| Prepare/transform permitted dataset | I | C | **A/R** | C | C |
| Control IAM/network/egress | I | C | **R** | **A** | C |
| Execute test cases in scope | I | **A/R** | C | I | I |
| Revoke, delete, and reconcile copies | I | R cleans test artifacts | **A/R** | C | C |
| Coordinate test data incident | I | R on discovery | R containment | **A** security coordination per governance | C/assess legal obligations |

Never assign a single person as A for **all** fundamentally different decisions. For instance, a feature approver does not substitute for authoritative judgment on processing basis or incident notification.

### 27.3. Boundaries for Staff with Export Privileges

A DBA may hold production query rights for operational duties. That does not grant them authority to send data to QA's laptops. Likewise, a contractor authorized for UI testing has no automatic right to view real customer profiles.

### 27.4. Resolving Disagreements

If Product wants “real data because it's faster,” QA says fixtures fall short, Security flags unblocked outbound, and Privacy hasn't reviewed conditions, document clearly:

- Which test cases are urgent.
- Missing evidence for each option.
- Unfinished risks/conditions.
- Decision to pause, narrow scope, or redesign.
- Owners and milestones to verify conditions.

Never spin up an environment via a private chat message if formal approval gates are unmet.

## 28. Eight Practice Scenarios

### Scenario A — Engineer Downloads CRM Dump to Personal Laptop

An engineer needs to debug a customer search bug and downloads the entire CRM—names, phones, notes, and purchase history—to a personal laptop. The laptop has full-disk encryption, so the engineer believes the data is safe.

**Analysis:** Disk encryption mitigates physical theft risk, yet fails to address purpose, necessity, access by other apps, personal cloud sync, retention, and copy deletion. Most dump fields are unneeded to test search.

**Resolution:** Stop further copying; if it occurred outside workflow, report via proper channels; assess scope, preserve needed evidence, revoke/delete per instructions, and build search fixtures with Unicode, long strings, statuses, and permissions.

**Lesson:** **Encryption does not replace authorization to move real data to another environment.**

### Scenario B — Staging Sends Real SMS to Customers

A staging user table copy contains real phone numbers. Registration tests hit the production SMS gateway and send hundreds of OTPs to users.

**Analysis:** An unintended side effect of a test configuration, causing annoyance, making users suspect account compromise, and pushing data through a vendor outside test scope.

**Resolution:** Sever live connection, identify scope and emitted events, assess obligations and responses, audit credentials/endpoints, use vendor-supplied test numbers or appropriate sinkholes, create fake fixtures, and test egress blocks.

**Lesson:** **Real data + live credentials + test automation** can cause real harm even without hackers.

### Scenario C — Dataset Masks Names Yet Keeps Precise Locations

Analytics drops name and email columns from location data and moves it into a test environment with broad permissions. The data retains minute-level coordinates and dates spanning weeks.

**Analysis:** Location sequences are distinctive and reveal home/work places. Removing names/emails fails to anonymize; data can re-identify via cross-referencing.

**Resolution:** Assess contextual re-identification risk, reduce precision or use synthetic/aggregates where appropriate, limit permissions and duration, and check processing conditions before calling it non-personal.

**Lesson:** **Partial de-identification is not true anonymization.**

### Scenario D — Synthetic Generator Memorizes Rare Health Records

Data science trains a test-data generator on a small number of health records. Outputs reproduce nearly verbatim descriptions of rare cases, despite changing patient IDs.

**Analysis:** Synthetic outputs can leak source info via memorization; the sensitivity and rarity of health data create severe potential consequences.

**Resolution:** Pause sharing the generated set, assess source/target, test for duplicates and identification risk, tune generation or use expert-built fixtures without copying profiles. Using real data in training must also be evaluated under applicable processing conditions.

**Lesson:** **“Model-generated” does not prove data is anonymous.**

### Scenario E — Error Screenshots in External Issue Tracker

UI tests run using real customer accounts. On failure, the framework captures screenshots displaying addresses and transaction history, attaching them to a vendor issue tracker readable by people outside the project.

**Analysis:** Copies left the test database via artifacts, adding recipients and potentially long retention. Deleting test records after fixing the bug is insufficient.

**Resolution:** Report through proper channels, restrict access/reclaim files per workflow, check download histories and copies, switch UI tests to fixtures, protect artifacts, configure screenshots, and audit the vendor.

**Lesson:** **Test-data leaks often happen in automated logs/images/files, not just databases.**

### Scenario F — Load Testing with 1 Million Real Records

Performance team asks to copy one million payment records needing “large scale and realistic distribution.” They do not need names displayed, yet want real emails, addresses, and account numbers kept in the test database.

**Analysis:** The goal is volume, distribution, and relationships—not identities. Data can be generated simulating size, missingness, cardinality, status history, and relationships from appropriate statistics.

**Resolution:** Build a performance synthetic generator, measure needed correlation properties, check inference risks from small stats, and use controlled storage/test networks. Evaluate real data only if an unsimulatable property is proven.

**Lesson:** **Large-scale testing does not require many real personal profiles.**

### Scenario G — Employee Data Used for HR System UAT

A UAT group uses real employees' salary records, performance reviews, and leave histories in a new HR system. UAT participants include managers across departments with no need to see one another's data.

**Analysis:** Employment dynamics, contextually sensitive data, reputational/financial impact, and broad access create high risk. “Everyone is an internal employee” is no basis to use real salary profiles.

**Resolution:** Prefer fake profiles per role and business case, separate permission tiers, review processing conditions/impact assessments; if a genuine exception exists, restrict fields/people/duration and safeguard on an assessed basis.

**Lesson:** **An internal UAT team does not strip HR data of privacy.**

### Scenario H — User Requests Erasure, Staging Keeps Copy

An individual submits a valid erasure request. Production handles it, yet staging holds an old snapshot; QA keeps refreshing from it, keeping the profile alive and visible in test reports.

**Analysis:** Test copies lacked lifecycle and rights governance. Data resurrects after cleanup, contradicting confirmation given to the user.

**Resolution:** Identify affected test datasets, assess legal obligations and exceptions, handle snapshots/refreshes, block recreation, check vendor/artifact access, and update records per workflow. Long-term, move tests to fixtures.

**Lesson:** **A test copy can prolong harm and falsify data-deletion promises.**

## 29. Control Test Matrix Before Using an Environment

### 29.1. Egress Verification

| Test | Expected result |
| --- | --- |
| Staging calls live email gateway | Blocked or routed strictly to configured sandbox provider |
| Test uses phone number other than issued test numbers | No real SMS sent |
| App sends production webhook from test | Blocked without appropriate config/authorization |
| Test analytics SDK emits events | Reaches only dedicated environment/endpoint in assessed scope |
| Test attempts write to production database | Rejected by credentials/network/backend |
| QA tries exporting whole dataset with limited read role | Blocked by IAM and logged properly |
| External AI tool called with sensitive payload | No uncontrolled flow; blocked or payload stripped when appropriate |

Never rely on **“everyone will remember not to click Send.”** When a mistake has major consequences, enforcement must block it at execution time.

### 29.2. Lifecycle Verification

| Test step | What to verify |
| --- | --- |
| Import new fixture | Has defined manifest, source, owner, and scope |
| Run failing tests | Creates no out-of-scope logs/screenshots with real data |
| Approved window expires | Permissions/jobs revoked or transitioned properly |
| Clean environment | Dataset and copies handled per plan |
| Restart containers | Ephemeral volumes carry no out-of-scope data |
| Re-run pipeline | Does not automatically pull stale production snapshots |
| Restore test backup | Does not recreate data supposed to be deleted/restricted outside permitted conditions |
| Contractor contract ends | Permissions revoked; vendor copies confirmed per contract |
| User exercises erasure right | Related real datasets have handling path or assessed exception |

### 29.3. Role-Based Authorization Checks

Tests should simulate:

1. QA in Project A cannot view real data authorized for Project B.
2. Engineer with controlled read access cannot create out-of-scope exports.
3. Contractors cannot extend their own access.
4. Break-glass admin has purpose, expiry, logs, and review mechanisms.
5. Service accounts cannot use production secrets in staging.
6. Staff switching roles or leaving projects lose dataset access.
7. Artifacts/issue trackers do not hold unassessed broader access than source data.

### 29.4. Testing “Paper-Only Policy” Scenarios

A policy states **non-production contains no PII**. Test with a fake dataset carrying metadata `production_derived/personal` to confirm the gate blocks import. Then verify network policies block live email calls and production secrets. Use **fake data** for containment tests; never use real profiles to prove controls work.

### 29.5. Never Treat All Tests Passing as “Data Is 100% Safe”

A test run only supports conclusions within the tested scope, version, and config. Document assumptions, unknowns, changes that could affect behavior, and re-test schedules. Datasets holding real personal data must still satisfy purpose/processing conditions, not just security tests.

## 30. Execution Checklist for Technical and Governance Teams

### 30.1. Before Proposing Real Data

| Question | Evidence or action |
| --- | --- |
| What is the exact test objective? | Test case, fault property, and result to prove |
| Are real identities needed? | Explain why fixtures/synthetic fail |
| Have less intrusive options been tried? | Test IDs, recorded outcomes, and limitations |
| Can we test inside source zone outputting stats/properties? | Bounded query option evaluated |
| Are all fields/records/timeframes needed? | Specific allowlist and boundaries |
| Does data involve children, HR, or sensitive categories? | Classification and contextual impact on individuals |
| Could data remain re-identifiable post-transform? | Linking source analysis and key access review |
| Are purpose/basis/conditions assessed? | Privacy/Legal record under applicable law |
| Will new vendors or contractors receive data? | Roles, contracts, scope, and processing locations |
| Are notice/PIA/DPIA obligations triggered? | Screening and workflow decision |
| Did authorized approver sign off prior to extraction? | Scoped, time-bound, conditional decision |

### 30.2. Before Importing

| Question | Evidence or action |
| --- | --- |
| Are exact dataset and approved target verified? | Dataset ID, target ID, and manifest |
| Does extraction/reduction run inside authorized zone? | Controlled job, schema, and output |
| Are production credentials/secrets stripped? | Verification step and matching tests |
| Is IAM bounded to exact people and duration? | Permissions and audit check |
| Can tests write/update production? | Reverse-path block tested |
| Are email/SMS/payments/live webhooks blocked? | Egress test results and sandbox config |
| Can logs/APM/CI store real payloads? | Redaction config, TTL, and permissions |
| Are snapshots, backups, local files, or object storage involved? | Anticipated copy map |
| Are cleanup mechanisms and owners assigned? | Plan and expiration dates |
| Can out-of-bounds movement be detected/handled? | Alerts and escalation paths |

### 30.3. During Testing

| Question | Expected result |
| --- | --- |
| Does team use data strictly for approved test cases? | No reuse for demos/AI/other purposes |
| Have any people or vendors been added? | All changes pre-reviewed/approved |
| Were new screenshots, dumps, or artifacts created? | Scope, viewers, and expiry controlled |
| Did new legal conditions or purposes arise? | Pause and re-review before expanding |
| Was any data exported outside controlled paths? | Halt, report incident, remediate promptly |
| Did tests uncover root cause? | Convert insight into fake regression fixtures |

### 30.4. Upon Completion

| Question | Evidence or action |
| --- | --- |
| Were jobs stopped and temporary access revoked? | Access audit and configurations |
| Were database and temporary files cleaned? | Cleanup outcome and confirmation |
| Were snapshots/CI artifacts/logs/vendors checked? | Copy inventory and status |
| Do backups have lifecycle and anti-resurrection controls? | Appropriate policy/restore tests |
| Does deletion evidence store excessive data? | Keep only references and needed details |
| If a retention exception exists, who approved and what scope? | Review record and duration |
| Were bug findings converted into fixture test cases? | Regression tests independent of real PII |
| Must risk register and notices/rights be re-evaluated? | Closure decision or follow-up plan |

### 30.5. A Rule of Thumb for Staff

> **Never self-extract – never self-share – never self-retain – never self-declare deleted.**  
> Every real-data exception requires right purpose, right conditions, right people, right environment, right duration, and right evidence.

This is an internal reminder, **not a replacement for approval workflows or legal assessment**.

## 31. Common Misconceptions

**“Staging belongs to the company so it can hold all production data.”** No. Internal environments still have distinct purposes, access rights, copies, and obligations.

**“Encrypted data is anonymous data.”** Encryption protects against parties lacking keys; data can be decrypted and still relates to real people.

**“Removing names and emails equals anonymity.”** Remaining attributes can link or re-identify in specific contexts.

**“Hashing IDs/emails guarantees personal data is gone.”** Hashes can be guessed, matched, and linked across sources; substantive assessment is needed.

**“Synthetic data is always 100% safe.”** Generators trained on real records can memorize source data or produce near-identical records.

**“Accurate testing requires real data.”** Many syntax, relational, authorization, migration, and performance bugs are better tested with fixtures or synthetic data.

**“Large-volume testing needs a big production dump.”** Volume and distribution can be simulated without keeping real names/addresses/account numbers.

**“An NDA with a vendor is enough.”** Necessity, processing conditions, permissions, recipients, retention, and actual verification are still needed.

**“QA has test admin rights so they can view all profiles.”** Technical permission does not create business need or authority over real personal data.

**“Internally used data needs no notice or purpose.”** Internal processing still requires checking legal conditions and what notices individuals received.

**“We can export first to check the bug, then ask permission later.”** Appropriate requests and approvals must happen **before** risky data copying.

**“After testing, just DELETE the staging table.”** Data may linger in logs, artifacts, files, snapshots, backups, vendors, or queues.

**“Test backups must always be deleted immediately without assessment.”** Govern per purpose, obligations, lifecycle schedules, and recovery mechanics; no single rule fits every copy type.

**“Deleting the primary source means everything is deleted.”** Old snapshots or refresh pipelines can recreate data afterward.

**“Screenshots aren't personal data.”** Test screenshots can contain names, private content, addresses, or other identifiers.

**“Only the database needs access control.”** CI artifacts, issue trackers, notebooks, files, logs, and vendors can also hold data.

**“We've had no incidents, so we don't need copy controls.”** Zero reported incidents does not prove data wasn't accessed or misused.

**“AI tools just help debug, so pasting real logs is fine.”** Sharing PII logs with AI can create a new processing activity and recipient.

**“No names in the SQL dump means no users can be identified.”** Behaviors, locations, IDs, timestamps, and record relationships remain linkable.

**“One real-data approval covers every test and every environment.”** Scope, duration, accessors, and objectives must be bounded; changes may require re-review.

**“Marked `approved` in YAML makes it lawful.”** Metadata fields can be edited; trusted approval sources and real-condition assessments are required.

**“Just reducing row counts lowers all risks to low.”** One highly sensitive record or irreversible consequence can still pose severe risk.

**“Tests don't write to production so real people are unaffected.”** They can still send emails/SMS, leak data, or trigger external decisions.

**“Keep the test dataset long-term because we'll keep fixing bugs.”** Require expiry, re-review, cleanup, and long-term fake-fixture testing.

**“Low risk on a matrix is enough basis to use data.”** Risk assessment does not replace purpose and legal conditions.

**“Users agreed to terms so any data can enter testing.”** Blanket terms do not satisfy processing conditions, necessity, purpose limits, and rights.

**“Test copies don't involve individual access/deletion rights.”** If still personal data, copies must be analyzed within applicable obligations and exceptions.

**“Rolling back config recalls data sent to a vendor.”** Data may already have been received/stored or copied further; reconcile actual consequences.

**“More access makes QA faster and more effective.”** Broad access increases risk and weakens traceability; grant per need and duration.

**“Privacy is Legal's job; test data is purely technical.”** Requires collaboration across Product, QA, Engineering, Data, Security, Operations, Privacy/Legal, and vendor owners.

## 32. Self-Check Questions and Exercises

### 32.1. Foundational Questions

1. Why does copying a production database to staging increase risk even before unauthorized access occurs?
2. How does real data in test environments differ from fake fixtures regarding purpose, access, retention, and data subject rights?
3. Distinguish **true anonymization**, **pseudonymization**, **masking**, **encryption**, and **synthetic data**. Which do not automatically remove personal nature?
4. A QA engineer only needs to test a date-parser bug on historical data. Do they need entire customer profiles? Which less intrusive options should be tried?
5. Why does hashing emails not guarantee a dataset became anonymous?
6. A staging environment holds real data yet is closed off from the Internet. Are conditions to use that data satisfied? Why?
7. A contractor signed an NDA and holds a QA account. May they view all real customer data?
8. Distinguish **test finished**, **database deleted**, and **copies verified handled**.
9. Why must screenshots, HAR traces, and CI artifacts appear on the test-data map?
10. Why must synthetic data generated from health records still be checked for memorization/reconstruction?
11. What advantages does a fixed-seed fixture generator offer over a production dump?
12. Can a 1–5 risk score self-legitimize a production data copy? Why?
13. If test backups hold real data, can we say every backup must be deleted immediately or kept forever?
14. When a user requests erasure, how must an organization consider test copies under law and practical scope?
15. If staging holds real email addresses and live SMTP credentials, what risks exist even if nobody steals data?
16. Which fields must an exception approval specify regarding data, purpose, environment, accessors, duration, and cleanup?
17. Why turn a bug discovered via real data into fake fixtures once root cause is understood?
18. Name three signs that a test-data manifest may be misdeclared or untrustworthy.
19. Why separate legal review, business approval, technical execution, and post-verification?
20. When real customer data is found in a public issue tracker, what should you do first and what must you avoid?

### 32.2. Exercise A — Redesigning Invoice Parser Tests

**Hypothetical context:** A sales system has data across three versions. The new parser fails when `taxAmount` is a string, `currency` is missing, and dates use legacy formats. QA wants to snapshot the entire production database.

**Tasks:**

1. Separate **fault-triggering properties** from **identities and private contents**.
2. Design a fixture set with at least six cases: three versions, two tax types, missing currency, non-standard dates, and an abnormal order–invoice relationship.
3. Identify fields **not needed** (e.g., names, addresses, support history).
4. Explain why fixtures still guarantee test-case accuracy.
5. Suppose fixtures fail to reproduce: describe an assessed bounded-query plan inside the source zone exporting only needed properties.
6. If an exception must be requested, list conditions requiring approval **before** extraction.
7. Design the final step so regression tests no longer depend on real records.

**Passing criteria:** Never rely on “it's faster” alone; demonstrate lower-data options, repeatable tests, and an exit path from production-data dependency.

### 32.3. Exercise B — Auditing Staging and Egress Paths

**Hypothetical context:** Staging for a learning app uses a user-table snapshot with real emails and phones. Environments share a cloud account; staging holds live email-provider credentials and live CRM webhooks. Engineers want to run automated signup tests.

**Tasks:**

1. Draw flows from staging to email, SMS, CRM, logs, CI, and vendors.
2. Classify risks of data being **read**, **sent**, **modified**, and **over-retained**.
3. Propose replacing the snapshot with fake data using `example.invalid` emails and appropriate test numbers.
4. Show how to separate credentials, IAM, and production/non-prod endpoints.
5. Design tests proving staging cannot send real emails/SMS.
6. Build a response workflow if tests accidentally sent out-of-scope notifications.
7. Identify logs and artifacts requiring post-test review.

**Passing criteria:** Controls prevent impact at execution points rather than relying on QA “remembering to turn off the button.”

### 32.4. Exercise C — Auditing an “Anonymized” Dataset

**Hypothetical context:** A test dataset strips names and emails yet retains minute-level GPS coordinates, transaction history, work dates, and a fixed pseudonym code. The mapping table back to real user IDs lives in another service accessible to the same engineering team.

**Tasks:**

1. Classify this set as definitively anonymous or still linkable. Explain.
2. List at least three information sources that could aid re-identification.
3. Assess impact if the dataset leaks to a contractor.
4. Propose reducing precision or using aggregates/synthetic data per test objective.
5. State checks required before claiming “anonymized.”
6. Note contextual limits: could a dataset be safe for one recipient group yet unsafe if recipients acquire a new linking source?

**Passing criteria:** Never use dropping two columns as sole proof of non-personal status; evaluate re-identification mechanics too.

### 32.5. Exercise D — Designing a Time-Bound Exception Workflow

**Hypothetical context:** After several attempts, a team proves a bug reproduces only with a hard-to-simulate historical property and proposes an exception using a very limited number of production records in an isolated environment.

**Tasks:**

1. Draft a record following Section 22's template without real personal data.
2. Specify subject group/data categories, purpose, minimal fields, and tried options.
3. Identify who must review necessity, processing conditions, Security, and subject rights.
4. Describe environment separation, permissions, credentials, and egress.
5. Specify expiry, owner, halting, and copy deletion.
6. List data that may appear in CI, logs, snapshots, and vendors.
7. Write **denial conditions** if ownership/accountability or cleanup remains vague.
8. Build a post-verification evidence table without attaching real data.

**Passing criteria:** Approval is not “arbitrary data use”; it binds clearly to purpose, environment, people, duration, and evidence.

### 32.6. Exercise E — Responding to Real Data Exposed via Artifacts

**Hypothetical context:** An automated test ran against a real account. On failure, CI posted profile screenshots and logs containing transaction details into an artifact shared across many teams. A contractor downloaded the artifact before discovery.

**Tasks:**

1. Write an internal incident notice stating known facts and unverified unknowns.
2. Identify where data could have been copied onward.
3. Outline containment steps, evidence preservation, and what not to do.
4. Distinguish roles of Security/Operations/Privacy/Legal/Vendor owner.
5. Identify criteria for evaluating external notification obligations under applicable law; **do not guess a universal statutory deadline**.
6. Design replacing the test with fixtures and preventing real-data images/logs from reappearing.
7. Propose post-response assessment depending on whether the vendor confirms artifact handling.

**Passing criteria:** Never claim “nobody read it” without evidence; fix the source and artifact controls, not just delete one link.

### 32.7. Exercise F — Checking Erasure Rights Across Environments

**Hypothetical context:** A user completed a valid erasure request in production. The organization has two stagings, one data lab, three test artifacts holding screenshots, one backup, and a weekly refresh pipeline.

**Tasks:**

1. Draw data lineage from production to copies.
2. Classify copies holding personal data, fake copies, and genuinely anonymized sets if evidenced.
3. Identify owners, lookup paths, and obligations/exceptions under applicable law.
4. Define handling workflows for copies remaining within erasure or restriction scope.
5. Design tests ensuring the refresh pipeline does not recreate out-of-scope processed data.
6. Determine honest response wording if backups have separate lifecycles and conditions.
7. Propose architectural changes so non-prod stops receiving real profile copies.

**Passing criteria:** Govern rights across the full lifecycle; never equate primary DB deletion with complete deletion.

### 32.8. Group Exercise — Debating a Release Decision

Split roles:

- **QA:** Wants exact bug reproduction within a short deadline.
- **Engineering:** Presents fixture, synthetic, and at-source testing options.
- **Product:** Describes user impact of the bug.
- **Security/Ops:** Demonstrates or flags gaps in environment boundaries.
- **Privacy/Legal:** Reviews purpose, processing conditions, rights, and impacts.
- **Vendor owner:** Identifies which contractors or providers data could reach.

Each group must answer:

1. Why is real data needed or unneeded?
2. Which options were tried and what is the evidence?
3. Which conditions **block proceeding**?
4. Who owns permissions, egress, cleanup, and confirmation?
5. When must the decision be re-evaluated?
6. After fixing the bug, how do we prevent ongoing real-data dependency?

The output is a **conditional, evidence-backed decision**, not merely an “approved” or “rejected” label.

### 32.9. Guided Answer Key

A solid answer need not choose the exact same technical solution in every scenario. Core points:

- **Person-centered:** Examine consequences for users, customers, employees, and affected third parties.
- **No default real data:** Check fixtures, synthetic data, aggregates, or limited at-source tests first.
- **Accurate classification:** Recognize linkability and re-identification; never equate masking/pseudonymization with anonymity.
- **Valid processing conditions:** Purpose, basis, notices, rights, recipients, and applicable law are evaluated substantively.
- **Data minimization:** Use only necessary fields, records, timeframes, and people.
- **Environment separation:** No live credentials or production write-back paths; block egress.
- **Copy governance:** Account for snapshots, logs, CI, files, and vendors.
- **Lifecycle:** Expiration, permission revocation, cleanup, verification, anti-resurrection.
- **Incident readiness:** When out-of-scope leakage occurs, report, contain, legally assess, and fix root cause.
- **Verifiability:** Decisions and actions carry necessary evidence without building new PII stores inside audits.

## Conclusion

**Using real data in test environments** can help solve hard-to-reproduce technical problems, yet simultaneously creates **new processing activities, storage locations, access groups, copies, and personal data risks**. Calling an environment “internal,” “staging,” or “sandbox” does not grant authority to use all production data, and encryption does not substitute for purpose, necessity, transparency, or subject rights.

The right approach starts from **avoiding real data whenever unnecessary**: build rich fixtures, synthesize data carefully, deliberately craft edge cases, and extract only needed technical properties. When real personal data must still be considered, it requires **specific justification, legal condition assessment, authorized approval, narrow scope, isolated environments, egress blocking, time limits, vendor governance, and deletion/verification plans across every copy**.

Good practice turns insights learned from real data into **test fixtures unlinked to real people**, rather than keeping dumps around for years. When embedded into design, CI/CD, access control, operations, and incident response, **Privacy by Design** enables engineering teams to test accurately while respecting purpose, choice, transparency, individual rights, and organizational accountability **throughout the entire personal data lifecycle**.
