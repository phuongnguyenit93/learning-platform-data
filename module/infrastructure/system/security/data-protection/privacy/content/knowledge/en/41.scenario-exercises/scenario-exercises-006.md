# Bringing Production Data into Testing

A bug only manifests when the system processes realistically structured data: Vietnamese diacritics, long addresses, deeply relational profiles, historical records, or rare business edge cases. Consequently, development teams sometimes propose copying production data into a test environment to reproduce the bug. Doing so may help find the root cause, yet it creates extra copies of personal data, expands who can access it, and alters where data is stored, shared, backed up, or deleted.

The lesson **"Bringing Production Data into Testing"** belongs to the **Scenario Exercises** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. It situates the decision to use production data within end-to-end lifecycle privacy protection: purpose specification, collection minimization, transparency, subject rights fulfillment, sharing governance, retention/deletion, and privacy impact assessments. The focus is on selecting suitable data and environments, governing justified exceptions, protecting data throughout the process, and verifying post-test cleanup.

After this lesson, learners will be able to:

- Explain why production data is not automatically permitted in development, testing, demos, or training.
- Prioritize synthetic data, simulated fixtures, transformed data, and strictly controlled production data.
- Assess purpose, necessity, scope, sensitive data, recipients, and risks before creating copies.
- Design test environments with appropriate access controls, networking, logging, backups, retention, and monitoring.
- Plan de-identification/anonymization, test re-identification potential, and bound data to the bug-reproduction objective.
- Execute exception approval, data transfer, testing, result handling, copy deletion, and evidence storage workflows.

## 1. Opening Scenario: A Bug Only Reproduces on Real Data

An appointment booking system hits an error when a user has multiple appointments, changes phone numbers, and has a name with special characters. The current synthetic dataset has only one appointment per person, short names, and standardized phone numbers. The development team proposes copying the entire production database to staging to reproduce the bug.

This proposal raises several questions:

- Is the entire database truly necessary, or only a small set of bug-related records?
- Can synthetic data be generated that preserves the bug-triggering structure, relationships, and characteristics?
- If real data is needed, which fields must remain intact and which can be replaced?
- Does staging have the same access controls, encryption, logging, backups, and monitoring as production?
- Do testing vendors, APM tools, ticketing systems, or contractor accounts receive the data?
- Who approves it, what is the expiration period, and how do we prove all copies were deleted?

**Decisions do not start with "can we export the database?"** They start with "what must we observe to determine the bug's root cause?" The more specific the objective, the smaller the required dataset.

### Risks of Copying Production

1. **Creating extra copies:** data resides in staging, personal laptops, export files, snapshots, logs, and test artifacts.
2. **Expanding access:** developers, testers, contractors, or CI accounts may view data outside their original job scope.
3. **Purpose creep:** data collected for live service is repurposed for debugging, demos, or ad hoc testing.
4. **External sharing:** fixtures, traces, screenshots, or bug reports may be uploaded to third-party tools.
5. **Improper retention:** test copies escape source retention schedules or lack owners.
6. **Re-identification:** stripping names while retaining birth dates, customer IDs, addresses, or foreign keys still identifies individuals.
7. **Impact on subject rights:** deletion or restriction requests may fail to propagate to test copies.

## 2. Decision Rule: Production Data Is an Exception

A sound workflow prioritizes less intrusive alternatives:

| Option | Characteristics | When to Consider |
|---|---|---|
| **Synthetic data** | Artificially generated without taking real personal records as direct input | First choice for functional, load, integration testing, and most demos |
| **Simulated fixture** | Small dataset capturing exact bug conditions with fake values | When reproducing a specific edge case or data relationship |
| **Transformed production data** | Selected fields replaced, aggregated, or coarsened; linkage risk still assessed | When real structure/distribution is essential and transformations suffice |
| **Restricted production data** | Strictly a needed subset, fields, and window inside a controlled environment | Exception when lower-data options cannot meet a proven objective |
| **Full production copy** | Broad duplication of both data and relationships | High risk; considered only in extraordinary cases with rigorous assessment and approval |

**Fake-looking data is not automatically safe if created by copying real records and changing only names.** If rare values, relationships, or attribute combinations remain intact, someone with auxiliary info can identify subjects. Similarly, encrypting or hashing identifiers does not necessarily make data anonymous.

A decision to use production data must minimally establish:

- Specific test objective and why synthetic data is insufficient.
- Minimal required fields, subject counts, and usage duration.
- Verified processing basis, notice, legal/contractual conditions, and party responsibilities.
- Environment, accessing identities, safeguards, and all data destinations.
- Owner, approver, expiration time, deletion plan, and closure evidence.

## 3. Distinguishing Environments and Usage Purposes

Not all non-production environments are alike. Determine **who uses them, why, which data, and which systems receive it**.

| Environment | Typical Purpose | Recommended Data |
|---|---|---|
| Local development | Logic development and single-case bug reproduction | Synthetic fixtures, mock responses |
| Unit/integration tests | Testing functions, API contracts, and component interactions | Synthetic data, factories, mock services |
| CI pipeline | Automated testing on every build | Synthetic fixtures, deterministic reproducible fake data |
| QA/staging | Production-like flow testing and acceptance | Synthetic or transformed/approved data as needed |
| Performance/load testing | Measuring load, capacity, distributions, and query behavior | Synthetic dataset at matching scale/distribution |
| UAT/demo/training | Internal users/customers learning features | Fictional demo dataset; never use real profiles for demos |
| Forensic/incident investigation | Investigating real incidents under assigned duties | Only necessary evidence in an isolated investigative store |

**Calling an environment "staging" is not a security control.** A staging environment with broad admin accounts, debug plugins, public URLs, and broad backups can pose higher risk than production. Before placing any personal data there, assess actual configurations and integration flows.

### Separating Purposes

- Functional testing does not automatically authorize using data for demos.
- Debugging a bug does not automatically authorize ingesting records into analytics stores.
- Performance testing does not automatically require retaining full profile contents.
- Staff training does not require opening real customer histories when fake data illustrates the scenario.
- Incident investigation may require real evidence under separate procedures, yet that evidence should not be dumped directly into dev environments.

## 4. Assessing Necessity Before Requesting Data

Frame the testing objective as an answerable question:

**Vague example:** "Need the production database to test stability."

**Specific example:** "Need to reproduce an appointment sorting bug when an account has 12 appointments—3 canceled, 2 rescheduled, and one timestamp stored in a different time zone. Must preserve relationship counts and statuses; names, emails, and phone numbers do not affect the bug."

The specific example shows a structurally equivalent synthetic fixture can be built without transferring real contact info.

### Necessity Analysis Table

| Question | Expected Evidence | If Missing |
|---|---|---|
| Which bug needs reproduction? | Ticket, error code, reproduction steps, and expected outcome | Insufficient basis to request production data |
| Which fields trigger the bug? | Code path, schema, query, or input boundary analysis | Attempt isolation with synthetic data first |
| Which data properties must remain? | Cardinality, relations, lengths, distributions, encoding, nulls/duplicates | Do not copy unneeded fields |
| Can equivalent data be generated? | Fixture or generator test results | Document limitations and try alternatives |
| How many records are needed? | Minimum count reproducing the bug condition | Do not take whole tables or entire tenants |
| How long must it be kept? | Test execution window and closure condition | Do not create unbounded copies |
| Who must access it? | List of roles and duties | Narrow permissions or halt request |

If production data is genuinely needed to understand an unusual situation, document **what cannot be recreated with fake data** and why. "Faster" or "more convenient" rarely justifies copying personal data at scale.

## 5. Selecting Test Data Generation Methods

### 5.1. Synthetic Data

Synthetic data is built from rules, generators, models, or scenarios designed by QA. A good generator can produce:

- Valid one-to-many, many-to-many relationships, and foreign keys.
- Missing, duplicate, boundary, Unicode, special-character, and very long strings.
- Cross-timezone timestamps, state transitions, and complex event sequences.
- Size or frequency distributions close to live systems for load testing.
- Simulated sensitive data types to test masking, access controls, and deletion workflows.

Do not use random emails or phone numbers that might belong to real people. Use reserved example domains like `example.invalid`, unresolvable domains, or internal fixture conventions. For ID numbers, payment cards, and health data, use clearly synthetic test values rather than plausible values that could collide with real individuals.

### 5.2. Case-Specific Fixtures

Fixtures simulating a specific bug stay small, easy to review, and repeatable:

~~~json
{
  "case_id": "BOOKING-TIMEZONE-042",
  "account_ref": "synthetic-account-042",
  "appointments": [
    {
      "appointment_ref": "appt-demo-001",
      "state": "confirmed",
      "local_time": "2026-11-30T09:00:00+07:00",
      "source_timezone": "Asia/Ho_Chi_Minh"
    },
    {
      "appointment_ref": "appt-demo-002",
      "state": "cancelled",
      "local_time": "2026-11-29T18:30:00+07:00",
      "source_timezone": "Asia/Ho_Chi_Minh"
    },
    {
      "appointment_ref": "appt-demo-003",
      "state": "rescheduled",
      "local_time": "2026-11-30T02:00:00Z",
      "source_timezone": "UTC"
    }
  ],
  "contact_email": "fixture-042@example.invalid",
  "private_note": "SYNTHETIC_NOTE_ONLY"
}
~~~

These values are synthetic. Fixtures should carry a version, owner, and purpose; there is no need to insert real names/emails just to make examples look natural.

### 5.3. Transformed Data

When production characteristics must be preserved, apply one or more techniques:

- **Substitution:** replace names, emails, phone numbers, and IDs with synthetic values.
- **Generalization:** convert birth dates to age bands or GPS coordinates to broader regions when the objective still holds.
- **Perturbation:** adjust figures in a manner evaluated as suitable for statistical goals.
- **Shuffling:** permute values across records; check whether attribute combinations and relations remain identifying.
- **Bounded sampling:** select only minimal records and fields; sampling alone does not erase identifiability.
- **Aggregation:** provide counts/rates instead of individual-level records.
- **Relationship regeneration:** replace IDs and foreign keys with synthetic IDs, preserving relational topology needed for testing.

No single transformation fits every dataset. If a mapping key remains, data stays pseudonymous and re-linkable. If rare attribute combinations remain unchanged, re-identification risk may stay high.

## 6. Distinguishing Masking, Pseudonymization, and Anonymization

These terms are not synonymous:

| Method | What It Does | Reversible/Linkable? | Notes |
|---|---|---|---|
| **Masking** | Hides part of a value, e.g., showing only last four digits | May still identify or recover from other sources | Suited for limited display; does not automatically make data safe for broad sharing |
| **Pseudonymization** | Replaces identifiers with fake codes; key/lookup table can re-link | Yes, if additional info exists | Pseudonyms still require protection as linkable personal data |
| **Anonymization** | Transforms so identification is no longer reasonably possible within usable context and means | Goal is no reasonable reverse linkage | Requires re-identification assessment; not mere name deletion or ID hashing |
| **Synthetic generation** | Creates artificial data without directly copying personal records | Depends on method and memorization/matching risk with generative models | Assess data sources, collision risks, and inference potential |

### Examples

- Masking email as `n***@example.invalid` may still reveal the exact address if viewers know the domain and other details.
- Replacing `customer_id` with `cust-00042` is not anonymization if the mapping table still exists.
- Hashing phone numbers with SHA is not inherently safe because the phone number space can be brute-forced.
- Removing names while keeping exact birth dates, postal codes, and rare transaction histories still allows re-identification via public data.

**Only call data anonymous after a justified assessment of re-identification risk in its usage context.** If linkability remains, manage it as personal data under applicable rules.

## 7. Designing the Test Environment Before Receiving Data

An approved test environment using production data must be designed to **minimize unauthorized access, dissemination, and retention beyond the objective**.

| Layer | Controls to Consider |
|---|---|
| Identity and access | Individual accounts, MFA, least privilege, time bounds, periodic reviews, and auto-revocation |
| Isolation | Separate networks, projects, tenants, buckets, databases, and secrets from production |
| Encryption | In transit and at rest; key management, decryption rights, and key lifecycle |
| Outbound connections | Restrict egress; block sending to unapproved analytics/ads/AI providers |
| Logging | Never log raw payloads; audit accessors, exports, and permission changes |
| Backup/snapshots | Disable if unnecessary or set dedicated retention; control restores |
| Endpoints | Prohibit downloads to personal devices, USBs, synced folders, or unmanaged devices |
| Vendors | DPA/processing terms, access permissions, data regions, subprocessors, and deletion |
| Monitoring | Alert on bulk downloads, anomalous access, and out-of-scope copying |
| Cleanup | Owner, expiration, deletion jobs, copy verification, and exception handling |

Never let a test environment holding real data share default admin accounts, secrets, or log sinks with production without assessing scope and isolation controls. Encrypting a test database is pointless if every developer holds decryption keys and can download the entire dataset.

### Controlled Data Flow Diagram

~~~mermaid
flowchart TD
    A[Bug ticket and test objective] --> B{Can synthetic reproduce it?}
    B -->|Yes| C[Create synthetic fixture]
    B -->|No| D[Evaluate transformation or exception]
    D --> E{Approved with proper safeguards?}
    E -->|No| F[Halt production data request]
    E -->|Yes| G[Extract minimal subset]
    G --> H[Mask / pseudonymize / validate]
    C --> I[Isolated test environment]
    H --> I
    I --> J[Bounded testing]
    J --> K[Handle results and revoke access]
    K --> L[Delete data, caches, artifacts, and copies]
    L --> M[Verify, store evidence, close exception]
~~~

## 8. Approval Workflow When Production Data Is Needed

Never leave decisions in verbal chats or a casual "sure, copy the DB" message. Exception records must let reviewers verify why data was used and when it must stop.

### Sample Workflow

1. **Open request:** ticket describing the bug, objective, reproduction steps, environment, and assignee.
2. **Prove necessity:** document synthetic/fixture attempts tried and why they fell short.
3. **Bound scope:** select exact tables, fields, record counts, time windows, and needed relations.
4. **Classify data:** identify personal data, sensitive data, children, secrets, third-party data, and free text.
5. **Assess risk:** identifiability, access, sharing, reuse, duration, environment, and subject impact.
6. **Verify legal/contractual conditions:** processing basis, notice, party roles, transfer limits, and obligations.
7. **Authorized approval:** data owner, privacy/legal, security, and environment owner per organizational process.
8. **Prepare environment:** configure ACLs, network rules, logging, backups, secrets, expirations, and monitoring.
9. **Controlled extraction/transformation:** use reviewed scripts; record source, schema, counts, and validate output.
10. **Execute tests:** use data strictly for the stated objective; never divert to demos/analytics or other tests.
11. **Conclude and delete:** revoke access, delete files, databases, caches, artifacts, excess logs, and copies per plan.
12. **Verify closure:** responsible verifier confirms outcomes, remaining exceptions, and cleanup evidence.

**Requesters must not self-approve the entire exception.** Separate the data owner, privacy/legal reviewer, environment operator, and independent verifier proportionate to scale, risk, and organizational policy.

### Sample Exception Request

~~~yaml
request_id: TESTDATA-EXC-042
purpose: reproduce_timezone_ordering_bug
service: booking-test
environment: isolated_qa
synthetic_attempt:
  tried: true
  result: insufficient_for_specific_legacy_case
production_data_exception:
  requested: true
  source: booking-production
  allowed_tables:
    - appointment
    - appointment_status_history
  excluded_fields:
    - customer_name
    - contact_email
    - contact_phone
    - private_note
  maximum_records: 40
  transformation: replace_all_identifiers_and_contacts
access:
  named_test_roles_only: true
  end_date: 2026-12-02
retention:
  cleanup_due: 2026-12-02
  backups_disabled_for_test_copy: true
approvals:
  data_owner: pending
  privacy_review: pending
  security_review: pending
status: not_approved
~~~

This is an **illustrative template**, not actual permission to access production. Dates, table names, record counts, and approvers must be replaced with verified values. `pending`/`not_approved` indicates the request has not been granted; never flip it to `approved` merely because the form is filled out.

## 9. Minimal Subset Extraction and Transfer Controls

Even after an exception is approved, extraction itself creates risk if scripts are overly broad or mappings leak.

### Design Principles

- Use **table and field allowlists**; never export entire tables by default.
- Filter records using defined bug criteria; cap counts and time windows.
- Drop unrelated fields at the source wherever feasible.
- Replace direct identifiers and linking keys; preserve relational integrity via dataset-specific pseudonyms.
- Never extract credentials, tokens, secrets, attachments, or free text unless strictly necessary.
- Log counts, checksums, script versions, and executor; avoid writing record contents into audit logs.
- Transfer over approved encrypted channels; verify destination and avoid broad sharing links.
- Decrypt only inside the authorized environment; never download to personal laptops.

### SQL Example: Extracting Permitted Fields

~~~sql
-- Illustrative example within an approved workflow.
-- Do not run directly on production without confirmed authorization and scope.
SELECT
    appointment_id,
    status,
    scheduled_at,
    timezone_code,
    created_at
FROM appointment
WHERE status IN ('confirmed', 'cancelled', 'rescheduled')
  AND created_at >= TIMESTAMP '2026-11-01'
  AND created_at < TIMESTAMP '2026-11-08'
ORDER BY appointment_id
LIMIT 40;
~~~

This query illustrates allowlisting and bounding only. Real systems must check joins to history tables, permissions, identification risks via IDs/timestamps, and whether queries create unexpected temp files/logs. If `appointment_id` links back to real customers, replace it before moving to test or protect the mapping separately.

### Pre-Transfer Checks

| Check | Question |
|---|---|
| Correct source | Which database/replica, version, and point in time? |
| Correct scope | Do table, field, and record counts match approval? |
| Excess data | Any out-of-scope emails, names, tokens, free-text notes, files, or metadata? |
| Linkage | Do foreign keys and IDs permit linking back to subjects? |
| Outputs | Where were CSVs, SQL dumps, objects, logs, checksums, and temp files written? |
| Destination | Are account, bucket, project, region, and ACLs correct? |
| Access | Who can download, read, copy, or re-export? |
| Expiration | Are auto-revocation and deletion jobs configured? |

## 10. Verifying Quality of Transformed Data

Transforming too little leaves identification risk; transforming too much destroys bug characteristics. Balance **privacy risk reduction** with **testing utility**.

| Property | May Need to Preserve for Testing | Can Change/Reduce |
|---|---|---|
| Relationship counts | Cardinality, child record counts, event ordering | Original relational IDs |
| Length/encoding | Unicode, escape characters, bug-inducing long strings | Identifying text content |
| Distributions | Null/duplicate/frequency patterns needed for the bug | Personal values and rare combinations |
| Time | Relative intervals, time zones, boundary states | Real timestamps if unneeded |
| Identifiers | Uniqueness within the dataset | Replace production IDs with synthetic IDs |
| Text | Length/language/format needed for reproduction | Names, addresses, contacts, private details |
| Files | MIME type, size, structure, technical metadata | Real content, embedded metadata, EXIF, identifying signatures |

### Post-Transformation Verification Criteria

1. Schema is valid and relational constraints hold.
2. All direct identifying IDs are consistently replaced.
3. No mapping keys or secrets remain in the transferred dataset.
4. Rare attribute combinations do not create significant identifiability.
5. Free-text fields, files, metadata, and multimodal data have been inspected.
6. Target bug still reproduces, or evidence explains any lost property.
7. Dataset can be recreated from generators/fixtures without retaining transformed production copies long-term.

**Statistical similarity does not prove anonymity.** A dataset closely resembling production may still harbor rare records or near-verbatim copies. When using generative data trained on personal records, evaluate memorization and membership inference risks using appropriate methods.

## 11. Sharing, External Tools, and Artifacts Generated During Testing

Even with a safe dataset, testing tools can inadvertently spawn extra copies:

- Test reports dumping full requests/responses on assertion failure.
- Screenshots or session replay videos recording real names/emails.
- APM/traces capturing raw requests and responses.
- CI artifacts retaining fixtures, dumps, or temp files.
- Bug tickets attaching CSVs, screenshots, or logs.
- Testing vendors, SaaS tools, or AI services receiving data.
- Caches, retry queues, and DLQs holding copies after jobs finish.

| Flow | Control |
|---|---|
| Test runner → logs | Log only test IDs, request references, and assertions; never raw records |
| Test runner → artifacts | Allowlist saved files; restrict retention and download rights |
| Browser → screenshots/video | Use synthetic datasets, mask fields, disable capture if unneeded |
| QA → tickets | Record reproduction steps and synthetic data; never attach real profiles |
| CI → providers | Inspect telemetry, SDKs, and regions; never ship datasets externally unapproved |
| Test database → backups | Disable or use short lifecycle; control restores |
| Dataset → developer device | Prohibit local downloads if unneeded; if excepted, use managed devices with auto-wipe |

Do not assume masking in the database means reports, traces, and screenshots are masked. Run a canary end-to-end across scenarios to verify every sink.

## 12. Access Control and Monitoring During Use

Test access must match exact duties and expire once unneeded:

- Individual accounts; no shared users/passwords.
- MFA and managed devices proportionate to risk.
- Read rights scoped per dataset/project; separate export or decryption rights.
- Service accounts with narrow scopes, dedicated credentials, and expirations.
- Monitor bulk downloads, off-hours access, or anomalous sharing.
- Log accessor, timestamp, action, and ticket/approval ID; avoid logging contents.
- Review access before testing, on role changes, and upon completion.
- Enforce automated revocation when exceptions expire.

A developer reproducing a bug does not automatically need production database admin rights. If a specific field must be inspected, grant approved scoped access; if transformed data is needed, data ops can execute extraction rather than granting broad direct access.

## 13. Retention, Deletion, and Copy Handling Post-Testing

**Finishing test runs does not mean data has vanished.** Inventory every copy created from extraction through ticket closure.

| Location | What to Check |
|---|---|
| Source/destination exports | Temp files, staging directories, buckets, and share links |
| Test database | Primary tables, temp tables, snapshots, and read replicas |
| Local caches | App caches, browser storage, and working directories |
| Queues/DLQs | Retry messages, error payloads, and downstream consumers |
| Logs/APM/traces | Canaries, raw requests, exceptions, and log exports |
| CI artifacts | Test reports, screenshots, coverage artifacts, and attachments |
| Tickets/chat | Uploads, previews, copies, and discussion threads |
| Backups | Snapshots, object versions, and restore points |
| Providers | Vendor stores, subprocessors, and deletion verification workflows |

### Cleanup Workflow

1. Stop jobs and revoke temporary credentials/permissions.
2. Delete test datasets and intermediate files across inventoried stores.
3. Clear caches, queues/DLQs, artifacts, screenshots, and ticket attachments per procedure.
4. Handle snapshots/backups per approved schedule and mechanism; do not claim instant deletion while immutable copies persist.
5. Request vendor data-handling confirmation under contract where relevant.
6. Re-verify via canaries or manifests within observability limits.
7. Record results, remaining exceptions, owners, and expiration dates.

If a data subject requests erasure or restriction while the dataset is in use, reconcile copies and assess applicable obligations. Never ignore requests because data sits in staging or is labeled "just for testing."

## 14. Evidence and Exception Governance

Exception records should let auditors answer: **who requested it, why it was needed, which data, who approved it, where it was used, for how long, who accessed it, and how it was deleted**.

### Sample Test Data Usage Log

~~~yaml
test_data_use_id: TDU-042
request_ref: TESTDATA-EXC-042
purpose: reproduce_timezone_ordering_bug
service: booking-test
dataset_ref: isolated-fixture-042
source_classification: transformed_production_subset
approved_scope:
  record_limit: 40
  fields:
    - appointment_id_transformed
    - status
    - scheduled_at_shifted
    - timezone_code
environment: isolated_qa
access_group: booking-qa-temporary
expires_at: 2026-12-02T18:00:00+07:00
cleanup:
  status: pending
  verified_by: null
review:
  data_owner: approved_in_example
  privacy: approved_in_example
  security: approved_in_example
~~~

This is a **fictional** template, not real approval evidence. Do not put personal names, source data, or mapping keys into logs when reference IDs suffice. In practice, approvals must bind to real identities in an authorized approval system; examples do not replace that process.

### Exception Closure Criteria

- Testing completed or objective no longer requires the data.
- Temporary permissions and credentials revoked.
- Datasets and copies handled per plan.
- Canary/manifest check results and backup/provider statuses recorded.
- Any unpurged exceptions have owners, bases, deadlines, and isolation controls.
- Tickets close only when a verifier holds evidence; never close solely on verbal assurances from the executor.

## 15. Comprehensive Scenario: Bringing Production Data into Staging

**Context:** an education platform team finds a bug when parent accounts have multiple students, payment histories, and support notes. QA wants to load the entire production database into staging because current fixtures fail to model all relationships.

### Initial Proposal

- Dump the entire database.
- Upload the SQL file to a shared team drive.
- Grant all developers staging access.
- Enable debug logging to inspect raw requests and responses.
- Keep staging populated for feature testing across upcoming sprints.

### Risk Analysis

| Proposal | Issue | Handling Direction |
|---|---|---|
| Dump entire database | Scope exceeds bug goal; likely includes children and payments | Isolate needed relations; try synthetic fixtures first |
| Upload to shared drive | Spawns copies and widens recipients | Use controlled stores, duty-scoped access, and encryption |
| Access for all developers | Overly broad permissions beyond job need | Approved QA group, individual accounts, auto-expiration |
| Raw debug logging | Prompts/responses and notes could enter APM | Metadata-only, canaries, and sink inspections |
| Multi-sprint retention | Unclear purpose/duration, hard to clean up | Time-bound exception; re-review if goals change |

### Reasonable Decision

1. Build a synthetic generator modeling parent–multi-student relationships, fake payment histories, and fictional support notes.
2. If a historical edge case exists only in production, document the needed properties and prove fixtures cannot reproduce it.
3. Data owner and privacy/security review the exception: take a minimal subset, drop names/contacts/irrelevant notes, replace IDs, and transform relations.
4. Transfer the dataset via controlled storage to isolated QA; limit readers and disable unnecessary sharing paths.
5. Test with canaries so logs, reports, and screenshots exclude dropped fields.
6. Post-test, revoke access, delete dataset/copies per plan, handle backup exceptions, and store evidence.

### Post-Test Review Questions

- Can the synthetic dataset become a permanent fixture for future regression tests?
- Were any retained fields ultimately unnecessary once root cause was understood?
- Which logs/artifacts were generated and who can view them?
- Is there risk a student's data can be linked via IDs, birth dates, or family relations?
- Are deletion and access-review mechanisms automated for future runs?

## 16. Production Data Test Matrix in QA Workflows

The tests below use **synthetic datasets or approved exception environments**, never unauthorized access to real records.

| ID | Scenario | Expected Result |
|---|---|---|
| PRODTEST-01 | Ticket requests production data without a concrete objective | Workflow blocks transfer; demands purpose clarification |
| PRODTEST-02 | Synthetic fixture reproduces the bug | No production exception created |
| PRODTEST-03 | Synthetic fails, analysis documented | Exception evaluated only after authorized review |
| PRODTEST-04 | Export includes out-of-allowlist columns | Pipeline rejects or strips fields pre-transfer |
| PRODTEST-05 | Dataset exceeds approved record count | Threshold control detects and halts transfer |
| PRODTEST-06 | Direct IDs/mapping keys remain in transformed data | Validation fails; dataset access denied |
| PRODTEST-07 | Free-text field contains unrelated personal data | Stripped/transformed and verified via canary |
| PRODTEST-08 | Unauthorized user tries reading test database | Denied; attempt logged |
| PRODTEST-09 | SDK/APM receives raw requests when only metadata allowed | Test fails; fix logging before closing exception |
| PRODTEST-10 | Screenshot/test report generated with sensitive fields | Artifacts contain no out-of-scope sensitive values |
| PRODTEST-11 | Access expires yet account still reads dataset | Detected and revoked; all post-expiry access investigated |
| PRODTEST-12 | Test done yet dataset lingers in caches/queues | Purged per plan and re-verified |
| PRODTEST-13 | Backup/restore resurrects test data | Recovery workflow applies active deletion/control schedules |
| PRODTEST-14 | New purpose added (demo or model training) on same dataset | Requires new purpose assessment and approval |
| PRODTEST-15 | Subject submits valid deletion request during testing | Dataset and related copies routed through workflow |

### Canary Test Example

**Given:** an approved test dataset contains only transformed IDs, statuses, and shifted timestamps; source data had `PROD_EMAIL_CANARY_042` in a dropped contact field.  
**When:** QA runs test flows, generating events, reports, and screenshots.  
**Then:** the canary never appears in the test database, logs, traces, reports, artifacts, or shared files; unauthorized users cannot read the dataset; temporary access expires after the end timestamp.

Canaries verify observed paths. They do not automatically prove all provider/backup copies vanished; reconcile data store inventories, configs, and recipient confirmations.

## 17. Stop and Escalation Triggers

Halt dataset transfer or usage upon encountering any of the following:

- Unclear purpose or unaccountable data owner.
- Unproven claim that synthetic/fixtures are insufficient alongside a full-DB request.
- Unclassified/unassessed children's, health, financial, biometric, or intimate data.
- Unknown recipients, storage regions, vendors, or subprocessors.
- Credentials, tokens, secrets, or unrelated third-party data inside the dataset.
- Environments with public access, shared credentials, debug capture, or uncontrolled egress.
- Missing expiration, cleanup owner, or copy-verification capability.
- Active data rights requests, legal holds, or ongoing incidents uncoordinated with owners.
- Signs real data was downloaded/shared outside approval.

If data reaches unauthorized destinations, follow organizational incident response: contain, restrict access, preserve minimal evidence, identify recipients/copies, assess privacy impact, and determine applicable obligations. Never delete files merely to hide dissemination trails.

## 18. Roles and Responsibilities

| Role | Responsibilities |
|---|---|
| Requester/QA lead | Describe bug, objective, scope, and evidence of synthetic attempts |
| Data owner | Confirm sources, fields, subjects, and proposed data scope |
| Privacy/DPO or equivalent | Assess purpose, basis, minimization, subject rights, and risks |
| Security | Assess environment, IAM, encryption, logging, monitoring, and transfer |
| Engineering/platform | Build allowlisted extraction, generators, masking, and automated cleanup |
| Legal/compliance | Verify statutory/contractual obligations and applicable conditions |
| Vendor manager/procurement | Review vendors, subprocessors, and processing/deletion terms |
| Exception approver | Approve or reject within authority, with conditions and expiration |
| Closure verifier | Verify dataset, access, and copies were handled with evidence |

Smaller organizations may combine roles, yet high-risk decisions still warrant appropriate review and separating the closure verifier from the person directly creating/moving the data whenever possible.

## 19. Pre-, During-, and Post-Use Checklists for Production Data

### Before Use

- [ ] Ticket states bug goal, reproduction steps, and needed data characteristics.
- [ ] Synthetic/fixtures attempted; reasons why insufficient documented with evidence.
- [ ] Sources, subjects, data categories, sensitive fields, and third-party data identified.
- [ ] Table, field, record, time, and relational scopes explicitly bounded.
- [ ] Purpose, basis, notices, contracts, and subject rights assessed per applicable rules.
- [ ] Data owner, privacy/legal, security, and environment owner approved within authority.
- [ ] Test environment isolated; ACLs, MFA, egress, logging, backups, and monitoring verified.
- [ ] Expiration, owner, revocation mechanism, and copy-deletion plan established.

### During Use

- [ ] Extract strictly allowlisted fields and approved limits; never export full unnecessary tables.
- [ ] Transform identifiers and check linkage/re-identification potential.
- [ ] Use approved stores/transfer channels; never download to out-of-scope devices or services.
- [ ] Disable raw request/response logging, screenshots, or session replay beyond need.
- [ ] Access monitored and reviewed; anomalies handled promptly.
- [ ] Purpose, scope, and expiration never creep into demos, analytics, or training.

### After Use

- [ ] Test jobs stopped and temporary access/credentials revoked.
- [ ] Databases, exports, files, caches, queues, artifacts, screenshots, tickets, and backups reconciled.
- [ ] Vendors/recipients requested to handle copies where applicable.
- [ ] Canary/manifest or equivalent checks confirm cleanup scope.
- [ ] Unpurgeable exceptions have owners, bases, isolation controls, and review dates.
- [ ] Test results retain minimal data without recreating production copies in reports.
- [ ] Closure evidence and verifier recorded; synthetic fixtures updated to avoid repeat exceptions.

**Takeaway:** production data is collected for live operations, not automatically for testing. Prioritize **synthetic data and fixtures**, prove necessity before requesting exceptions, tightly bound fields/recipients/timeframes, and protect every copy. A workflow is complete only after **revoking access, handling data, and verifying cleanup** while retaining minimal evidence. That is how Privacy by Design applies to software development and testing itself.
