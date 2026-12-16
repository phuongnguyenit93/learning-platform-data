# Masking Sensitive Data and Restricting Access Permissions

## 1. Useful Test Data Must Come with Appropriate Protection

A team testing a meeting-room booking app needs data to verify login, room booking, authorization, notifications, and reporting. The closer data resembles reality, the more valuable tests are: accented names, emails, phone numbers, booking history, attendees, tenants, roles, and statuses. However, a copy of a production database can contain personally identifiable information, private meeting schedules, email addresses, identifiers, tokens, or internal content. Moving that raw data into a test environment can expose information to people or tools who do not need it.

The answer is not making test data useless. The team needs to create or prepare data representative enough for test objectives while **masking sensitive data and restricting access permissions** strictly to work needs.

These two controls complement each other:

- **Data masking:** replacing, transforming, removing, or presenting data in ways that reduce identifiability or exposure of sensitive values.
- **Access restriction:** ensuring only authorized users, service accounts, and workflows can read, modify, export, or share data within their assigned scope.

Masking does not replace authorization. Nor does authorization make a raw production copy automatically suitable for every environment. Data selection, transformation, access control, storage, transmission, retention, and deletion must work together.

Within the **Test Data** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module, this lesson helps you design safe ways to use data while preserving testing value.

After this lesson, you can:

1. Identify sensitive data and classify data by protection level.
2. Apply data minimization and choose synthetic data where suitable.
3. Distinguish masking, anonymization, pseudonymization, tokenization, and encryption.
4. Select masking methods aligned with test objectives and re-identification risk.
5. Preserve relationships, consistency, and needed data characteristics after transformation.
6. Design access permissions using least privilege, roles, scopes, and expiration.
7. Protect credentials, logs, screenshots, exported files, and backups.
8. Define approval, tracking, retention, revocation, and deletion processes for test data.
9. Collect evidence demonstrating that data and access permissions are controlled.

**Running Scenario (for learning):** A meeting-room booking application stores employee details, emails, phone numbers, meeting titles, attendees, tenants, bookings, and audit logs. Values in this lesson are illustrative; never use real individuals' data.

## 2. Identifying and Classifying Sensitive Data

### 2.1. What Data Needs Protection?

Sensitive data is not limited to passwords or card numbers. In business systems, data can identify individuals or disclose internal details either standalone or in combination.

Examples:

- **Identifying data:** full names, emails, phone numbers, addresses, employee IDs, photos.
- **Account credentials:** passwords, password hashes, reset tokens, session IDs, access tokens, API keys.
- **Organizational data:** tenant IDs, department structures, roles, member lists.
- **Schedule and activity data:** meeting titles, attendees, times, rooms, booking histories.
- **Financial or contract data:** transaction IDs, payment details, pricing, invoices.
- **Health or special category data:** if handled by the product.
- **Operational data:** internal addresses, topologies, error logs, configurations, and system info.
- **Linkable metadata:** IPs, device IDs, precise timestamps, or correlation IDs traceable back to a person.

A field without a name can still be sensitive. For instance, one person's booking history combined with rooms, timestamps, and attendee lists can reveal their activities.

### 2.2. Classification by Protection Level

Organizations should maintain formal classifications. If none exist, ask the data owner or security/privacy owner rather than inventing levels on your own.

Illustrative model:

| Level | Examples | Typical Handling Considerations |
| --- | --- | --- |
| Public | Published help documentation | Can be used broadly within permitted scope |
| Internal | Environment names, non-secret feature codes | Shared only within the organization |
| Sensitive | Employee emails, booking histories, audit details | Restrict access, mask, or use synthetic data |
| Highly restricted | Credentials, tokens, special identifiers, trade secrets | Keep out of routine test datasets; use dedicated secret vaults or substitute data |

Category names and protection requirements must follow organizational policy. Data considered public in one context can become sensitive when combined with other data.

### 2.3. Identify Data Owner and Usage Purpose

For each dataset, determine:

- Who owns or is accountable for the data?
- For what purpose was the data collected?
- Which test objective requires these fields?
- Who is authorized to use it?
- Which environments are permitted to store it?
- Are there retention, storage-location, or deletion requirements?
- Can synthetic data substitute instead?

Never copy an entire table merely because one test needs a few fields. Identify the smallest dataset sufficient to test the objective.

### 2.4. Build a Data Inventory

| Field/Data Group | Classification | Test Purpose | Approach |
| --- | --- | --- | --- |
| Employee name | Sensitive | Test Unicode rendering | Synthetic names |
| Email | Sensitive | Test validation/notifications | Test-reserved domain |
| Phone | Sensitive | Test format rules | Convention-based mock numbers |
| Meeting title | Potentially sensitive | Test characters and length | Synthetic text |
| Booking ID | Internal/linkable | Test relationships | Isolated test IDs |
| Access token | Highly restricted | API authentication | Short-lived tokens in secret store |
| Audit record | Sensitive | Test traceability | Synthetic or properly transformed data |

## 3. Principles for Selecting and Using Test Data

### 3.1. Data Minimization

Collect and use only the fields, records, and time span required for the test objective.

For example, to test sorting bookings by time, fake booking IDs, start/end times, fake room IDs, and statuses may suffice. Real emails, phone numbers, or meeting contents are unnecessary.

### 3.2. Purpose Limitation

Data prepared for one purpose must be used strictly for that approved purpose. A dataset prepared for migration testing is not automatically authorized for demos, training, personal analytics, or sharing with vendors.

If the purpose changes, re-evaluate and obtain re-approval through the proper workflow.

### 3.3. Least Privilege

Users and services receive only the permissions needed for their task:

- Testers receive read-only access to datasets when modification is unnecessary.
- Automation accounts access only their respective test schemas/APIs.
- Defect investigators inspect only relevant records.
- Data stewards do not automatically require access to every production system.
- Export or download permissions are restricted separately when risk is high.

### 3.4. Separation of Environments

Clearly separate production, staging, integration, QA, development, and local environments. Each environment needs:

- Dedicated accounts and credentials.
- Appropriate network boundaries.
- Permitted datasets.
- Dedicated access permissions.
- Independent backup, retention, and cleanup policies.

Never reuse production credentials for automated tests. Never move real data through pipelines or personal laptops simply because a test environment lacks data.

### 3.5. Accountability and Traceability

Record:

- Who requested the dataset?
- Who approved it?
- Who generated or transformed the data?
- Who was granted access?
- Who accessed or exported it?
- When do permissions expire?
- Where is the dataset stored and when is it deleted?

The goal is explaining data origin and lifecycle—not hoarding infinite logs or recording unnecessary sensitive contents.

## 4. Safe Ways to Create Test Data

### 4.1. Synthetic Data

**Synthetic data** is artificially created data simulating the structure, distribution, or properties under test without drawing directly from real individuals' personal info.

Examples:

- Names: Nguyen An, Tran Binh (illustrative synthetic names only).
- Email: `employee001@example.test`.
- Room: `ROOM-TEST-01`.
- Booking ID: `BK-TEST-0001`.
- Meeting title: Recurring schedule test - sample 01.

Advantages:

- Lowers risk of real data exposure.
- Allows crafting boundary values and rare scenarios.
- Easy to reset and recreate.
- Can be tailored for multiple tenants/roles.
- Fits automation and CI.

Limitations:

- May not reflect exact production distributions, complexity, or dirty historical quirks.
- May miss unusual legacy records.
- Does not prove the system handles every piece of real data cleanly.

### 4.2. Schema- and Business-Rule-Based Generation

Synthetic data should obey schemas, constraints, and business rules:

- Foreign keys point to existing records.
- Start time precedes end time.
- Bookings do not overlap when scenarios forbid it.
- Tenants and owners are valid.
- States follow the state model.
- Unique keys do not collide.
- Date/time values use defined timezones.

Random data violating too many constraints may test only validation rather than representing valid business flows.

### 4.3. Controlled Seed Data

**Seed data** is a structured initial dataset preparing baseline state for tests.

A seed set may include:

- Tenant A and Tenant B.
- Employee, Admin, and Viewer roles.
- Empty rooms and booked rooms.
- Draft, Confirmed, and Cancelled bookings.
- Recurring series with multiple occurrences.
- Pending events and synced events.
- Boundary values for time and length.

Each seed set needs a version, purpose, owner, and reset mechanism. Never place real info in seed files.

### 4.4. Using Processed Production Data Only When Truly Needed

Some scenarios require near-real distributions or correlations. Before using production-sourced data, assess:

1. Can a sufficiently representative synthetic dataset be created instead?
2. Which exact fields are strictly necessary?
3. Have the data owner and privacy/security owner approved?
4. Is the masking method appropriate and verified?
5. Can records, fields, and time windows be reduced?
6. Does the target environment enforce proper access controls, encryption, and retention?
7. Who is accountable for auditing and deleting the dataset?

Use source data only with clear justification and an approved process. Never dump production into QA just to save time.

## 5. Distinguishing Masking, Anonymization, Pseudonymization, Tokenization, and Encryption

### 5.1. Data Masking

**Data masking** is a set of techniques that transforms or replaces data to reduce exposure of sensitive values while preserving attributes needed for testing.

For example, real emails can be replaced with `user001@example.test`. Phone numbers can be replaced with test strings matching the format validators check.

Masking can take forms such as:

- Static masking on a data copy.
- Dynamic masking upon display.
- Deterministic masking so identical inputs map to identical outputs.
- Random masking changing values every time.
- Partial masking revealing only a fragment.
- Substitution, shuffling, redaction, or generalization.

Masking does not automatically guarantee anonymity. If mapping tables or auxiliary data allow linking back, identification risk remains.

### 5.2. Anonymization

**Anonymization** processes data so individuals can no longer be reasonably identified within the usage context, even when considering external data sources combinable under an appropriate risk model.

Anonymization is harder than deleting names. Removing names while keeping emails, phone numbers, employee IDs, or rare timestamp/meeting-room combinations can still identify someone.

Never claim a dataset is anonymized simply because a few direct identifiers were dropped. Assess re-identification risk from remaining columns and auxiliary sources.

### 5.3. Pseudonymization

**Pseudonymization** replaces direct identifiers with pseudonyms while remaining linkable back to individuals via separately held auxiliary information.

For example, a real Employee ID is replaced with `EMP-PSEUDO-014`. If a protected mapping table exists, someone authorized to read the mapping can link the pseudonym back to the real person.

Pseudonymization reduces direct exposure, yet the data can still count as personal or sensitive depending on context and policy. Never treat pseudonyms as public data.

### 5.4. Tokenization

**Tokenization** replaces sensitive values with representative tokens. A token management system may store mappings or offer controlled lookup mechanisms.

For example, a real employee code is replaced with `TOK-8F31`. The token has meaning only inside the designed system and cannot be decoded outside the token service.

Tokenization is useful when referential linkability must be preserved without letting original values enter test environments. Protect the token vault/mapping and strictly control who can resolve tokens.

### 5.5. Encryption

**Encryption** transforms data into an unreadable form without the appropriate key. Encryption protects data at rest or in transit, yet anyone authorized to decrypt can still view the original contents.

Therefore:

- Encryption protects data confidentiality in specific states.
- Masking changes how data appears in a dataset or interface.
- Pseudonymization/tokenization swap identifiers while potentially preserving linkability.
- Anonymization aims to reduce individual identifiability irreversibly within reasonable bounds for the context.

These techniques can complement one another, but they are not interchangeable.

### 5.6. Comparison Table

| Technique | Can Original Values Be Recovered/Linked? | Common Purpose | Notes |
| --- | --- | --- | --- |
| Masking | Depends on method; may or may not | Use less sensitive data for tests | Must evaluate auxiliary columns and mappings |
| Anonymization | Aims to prevent reasonable identification | Analytics or sharing processed data | Requires re-identification assessment |
| Pseudonymization | Linkable via auxiliary information | Preserve record links while hiding direct IDs | Protect mapping tables |
| Tokenization | Resolvable via token service/vault | Substitute values with tokens | Protect vault and resolution permissions |
| Encryption | Decryptable with key | Protect data at rest/in transit | Does not hide content from key holders |

## 6. Choosing the Right Masking Technique

### 6.1. Substitution

Replace real values with synthetic values matching the type or characteristics under test.

Examples:

- Real name → synthetic name.
- Real email → `tester017@example.test`.
- Real meeting title → Sample meeting 017.
- Real address → test address unlinked to any real person.

Avoid emails or phone numbers that might belong to real individuals. Use domains and number ranges reserved for testing per organizational standards.

### 6.2. Redaction

Delete or replace contents with a masking marker:

- Password → `[REDACTED]`.
- Access token → `[SECRET_REMOVED]`.
- Meeting body → `[PRIVATE_CONTENT]`.

Redaction fits cases where tests do not need the original value. However, if a field is required, substitute a valid test value so schemas do not break.

### 6.3. Partial Masking

Show only part of a value:

- Email → `u***@example.test`.
- Phone → `******1234`.
- Account code → `****-****-0421`.

Partial masking works well for UI display or verifying masking display rules. It is insufficient if remaining fragments remain identifiable in datasets, logs, or when joined with other details.

### 6.4. Shuffling

Swap values across records to retain certain distributions while breaking direct links to subjects.

For instance, shuffling room values or display names across test records.

Risk: shuffling can create invalid combinations or break valid relationships. Verify constraints, foreign keys, and business logic after transformation.

### 6.5. Generalization

Reduce granularity:

- Exact timestamp → date or rounded hour.
- Exact age → age bracket.
- Precise location → broad region.
- Rare values → grouped buckets.

Generalization lowers identifiability, yet reduces the ability to test precision-dependent behaviors. Apply only when the remaining granularity suffices for the test objective.

### 6.6. Deterministic Masking

Identical inputs always yield identical substitute outputs under the configured mechanism.

For example, an Employee ID maps consistently to one test ID across linked tables. This preserves joins and relationship tests.

Keep in mind:

- Small-domain inputs are easy to guess if unsalted/unprotected hashes are used.
- Outputs must avoid collisions within scope.
- Never invent custom cryptographic algorithms.
- If reverse mapping is required, protect the mapping under separate permissions.
- Record algorithm/config versions to reproduce data.

### 6.7. Random Masking

Substitute values vary across generations or records.

Advantages include breaking stable links back to source data. Disadvantages include breaking cross-table consistency, hindering test reproduction, and complicating multi-run comparisons.

Use random masking when cross-record consistency is irrelevant or when separate mechanisms maintain relationships.

### 6.8. Choosing Methods by Test Objective

| Test Objective | Potentially Suitable Technique | What Must Be Preserved |
| --- | --- | --- |
| Email validation | Substitution | Syntax, test domain |
| Phone display | Partial masking or synthetic | Format and length |
| Multi-table joins | Deterministic substitution/tokenization | Stable join keys |
| Distribution statistics | Generalization or synthetic | Needed distribution |
| Protecting sensitive log content | Redaction | Log structure and non-sensitive correlation ID |
| Testing UI field masking | Dynamic masking | Role-based display rules |
| Large-scale analytics | Synthetic or assessed anonymization | Representativeness and low re-identification risk |

## 7. Static Masking and Dynamic Masking

### 7.1. Static Data Masking

**Static masking** transforms data in a copy or dataset before placing it into the test environment. Original values are replaced or removed in the target dataset.

~~~mermaid
flowchart LR
    A["Approved source"] --> B["Select minimal fields and records"]
    B --> C["Mask / transform in controlled zone"]
    C --> D["Validate schema and relationships"]
    D --> E["Processed dataset"]
    E --> F["Permitted QA / Staging"]
~~~

Advantages:

- Target dataset contains no original sensitive values.
- Suitable for environments with many users.
- Can be audited before granting access.
- Masked datasets can be versioned.

Limitations:

- Requires managing the dataset creation pipeline.
- Can alter distributions or relationships.
- If masking is incomplete, secondary fields can still identify individuals.
- Transformed data must be validated prior to distribution.

### 7.2. Dynamic Data Masking

**Dynamic masking** obscures or transforms data at access/display time based on roles or policies, while original data may remain in the source.

Examples:

- Testers see only `a***@example.test`.
- Data stewards have permission to see full values in controlled environments.
- APIs return masked fields for standard roles.

Advantages:

- Enforces role-based display policies.
- Avoids maintaining separate copies for every user group.
- Useful for certain admin interfaces or queries.

Limitations:

- Original values still exist at the source.
- Can leak via exports, alternate queries, logs, caches, or unmasked APIs.
- Does not replace authorization, row/column-level security, or database controls.
- Every access path—not just the UI—must be tested.

### 7.3. Comparison

| Perspective | Static Masking | Dynamic Masking |
| --- | --- | --- |
| Timing | Before dataset is used | At access or display time |
| Target dataset | Holds transformed values | May still hold original values |
| Goal | Eliminate sensitive data in copies | Restrict displayed values per policy |
| Main risk | Incomplete masking or broken integrity | Leakage via unmasked access paths |
| Testing | Pipeline, target data, relations, re-identification | Roles, APIs, exports, caches, queries, bypasses |

Never use dynamic masking as an excuse to grant all test accounts read access to raw data.

## 8. Maintaining Consistency and Testing Value After Masking

### 8.1. Referential Integrity

When substituting identifiers, linked tables must share consistent mappings.

Examples:

- `employee_id` in `Employees`.
- `organizer_id` in `Bookings`.
- `attendee_id` in `MeetingAttendees`.
- `actor_id` in `AuditEvents`.

If each table masks independently, the same individual ends up with different IDs, breaking joins or forming false relationships.

### 8.2. Preserve Unique Constraints and Foreign Keys

After masking, verify:

- Primary keys do not collide.
- Unique keys remain unique.
- Foreign keys still resolve.
- One-to-many and many-to-many relations remain valid.
- No orphan records exist.
- Tenant boundaries hold.
- State transitions remain reproducible.

### 8.3. Preserve Data Properties Needed for Tests

Masking must preserve attributes tied to test objectives, such as:

- String length and format.
- Types and value domains.
- Value distributions.
- Cross-field correlations.
- Duplicate frequencies.
- Temporal relationships.
- States and histories.
- Unicode or locale characteristics.

There is no need to keep irrelevant properties. For instance, an email-masking UI test only needs valid formatting, whereas distribution statistics tests require preserving aggregate shapes.

### 8.4. Check Re-Identification Risk

A dataset lacking names can still hold rare combinations:

- A unique role within a small department.
- Precise timestamps paired with meeting rooms.
- A distinctive booking sequence.
- Hashed employee IDs drawn from a small domain.
- Meeting titles mentioning project or client names.

Evaluate combinations of fields and linkable external sources—not just single columns in isolation.

### 8.5. Post-Masking Quality Verification

A masking pipeline should include verification steps:

1. Valid schema and data types.
2. Unique/FK constraints intact.
3. Tenant and permission boundaries unreversed.
4. Sensitive fields absent outside authorized bounds.
5. Dataset contains no real secrets or tokens.
6. Representative test cases still pass.
7. Mappings/keys stored separately from the dataset when required.
8. Verification reports do not print original values.

## 9. Access Control Based on Least Privilege

### 9.1. Authentication and Authorization

- **Authentication:** verifies the identity of a user or service.
- **Authorization:** determines what that identity is permitted to do on which resources.

Successful login does not imply permission to read every dataset. Every data access request must pass appropriate authorization checks.

### 9.2. Role-Based Access Control (RBAC)

RBAC assigns permissions via roles.

Example roles for a QA environment:

| Role | Example Permissions |
| --- | --- |
| Test Viewer | Read designated test datasets |
| Test Engineer | Read/write project test schemas |
| Data Steward | Create, mask, and verify datasets |
| Test Automation | Call APIs and access data needed for suites |
| Environment Admin | Administer environment within scope |
| Security Auditor | View audit/access logs per permission |

Design roles around real job functions. Never grant admin roles simply because someone needs to run one query.

### 9.3. Attribute-Based Access Control (ABAC)

ABAC evaluates permissions based on attributes:

- User/team.
- Project/module.
- Data classification.
- Environment.
- Tenant.
- Time window or approval status.
- Device or network context if policy requires.

Example: a tester may read the `booking-qa` dataset of Project A in staging only during an active assignment window.

### 9.4. Scope and Row/Column-Level Access

Beyond roles, restrict via:

- **Scope:** API token permitted only for `booking:test:read`.
- **Row-level security:** read only records belonging to the assigned tenant.
- **Column-level security:** deny access to `email` or `phone` columns.
- **Schema-level permission:** access only the QA schema.
- **Operation-level permission:** allow reading while blocking export or delete.

Test both direct and indirect access paths. Hiding a UI button is insufficient if APIs or databases still permit the operation.

### 9.5. Least Privilege and Separation of Duties

Principles:

- Grant the minimum permissions required for the task.
- Separate dataset creation, approval, and usage duties when risk demands.
- Ban shared untraceable accounts.
- Use dedicated service accounts for automation.
- Time-bound and audit admin privileges.
- Revoke access once assignments end.
- Periodically review roles and memberships.

### 9.6. Lifecycle-Based Access Permissions

~~~mermaid
flowchart TD
    A["Access request"] --> B["Identify purpose and dataset"]
    B --> C["Data owner / approver reviews"]
    C --> D{"Approved?"}
    D -->|"No"| E["Reject and log reason"]
    D -->|"Yes"| F["Grant least-privilege, time-bound access"]
    F --> G["Monitor and audit"]
    G --> H["Expired / role changed"]
    H --> I["Revoke access and verify"]
~~~

## 10. Protecting Credentials, Secrets, and Authentication Data

### 10.1. Credentials Are Not Ordinary Test Data

Never store real passwords, private keys, API keys, access tokens, or recovery codes in:

- Source code or repositories.
- Public test fixtures.
- Committed config files.
- Screenshots or bug tickets.
- Logs/traces.
- Shared spreadsheets.
- Seed datasets.
- Unprotected documentation.

Use dedicated test credentials with minimal scopes and appropriate lifetimes.

### 10.2. Secret Management

Use organization-approved secret management mechanisms:

- Secret store or vault.
- Runtime injection instead of hardcoding.
- Rotation and expiration.
- Access auditing.
- Separate secrets across environments.
- Revocation upon exposure or end of need.
- Never print secrets in pipeline outputs.

Do not build custom secret stores or custom encryption schemes when governed platforms already exist.

### 10.3. Passwords in Tests

To test login, use test accounts with dedicated passwords kept in a secret store or secure fixture mechanism. Never use production passwords or real password hashes as test data.

Password hashes are also sensitive data. Never export real hashes into environments accessible to unauthorized users.

### 10.4. Tokens and Sessions

- Tokens must carry proper audience, scope, and expiry.
- Use dedicated test tokens.
- Never write full tokens into logs.
- Avoid reusing tokens across multiple tests if it breaks traceability or widens privileges.
- Revoke sessions at test completion when necessary.
- Test refresh/expiration using synthetic test data.

## 11. Protecting Data in Logs, Screenshots, and Reports

### 11.1. Logs Can Leak Data

Logs frequently capture:

- Request/response bodies.
- Emails or phone numbers.
- Authorization headers.
- Session IDs.
- Search queries.
- Meeting titles.
- Stack traces with sensitive variables.
- SQL parameters or record payloads.

Design logging to scrub or mask sensitive fields at the point of emission. Never rely on "only engineers read logs."

### 11.2. Correlation IDs Instead of Sensitive Identifiers

To trace processing steps, use correlation IDs or non-sensitive test entity IDs. Avoid placing emails or phone numbers in URLs, trace names, or metric labels.

### 11.3. Screenshots and Videos

Before attaching:

- Check for real emails, phone numbers, avatars, and names.
- Hide private meeting contents and calendars.
- Remove tokens or URLs containing sensitive query strings.
- Watch out for notifications and browser autofill.
- Use test accounts and synthetic datasets.
- Keep needed evidence while stripping unrelated details.

Never alter images in ways that distort the bug being proven. When redacting info, clearly mark redacted regions.

### 11.4. Bug Reports and Tickets

Include only minimal data needed to reproduce:

- Synthetic or properly coded test account IDs.
- Test booking IDs.
- Request IDs/correlation IDs.
- Expected/actual results.
- Sanitized logs.
- Steps and build info.

Never attach full database dumps or huge export files when a ticket needs only a few records.

## 12. Storage, Transmission, Retention, and Deletion

### 12.1. Safe Storage

Datasets must reside in approved locations:

- Access-controlled storage.
- Encryption at rest per policy.
- Equivalently protected backups.
- Restricted sharing permissions.
- Never stored on personal devices or public folders unless permitted.
- Clear separation among raw, in-process, and masked datasets.

### 12.2. Data Transmission

- Use approved, encrypted transfer channels.
- Verify recipients and authorizations.
- Never send sensitive files over unapproved chat/email channels.
- Never paste data into public pastebins, public issue trackers, or unapproved external tools.
- Use checksums or integrity checks when workflows require them.
- Log source, sender/recipient, and timestamp.

### 12.3. Retention

Every dataset needs an expiration period or deletion trigger:

- End of test campaign.
- End of release support window.
- End of assignment.
- End of approved duration.
- Deletion request or security incident.

Never hoard datasets indefinitely "just in case." If retention is needed for reproduction, document the justification, owner, and review deadline.

### 12.4. Secure Deletion

Deleting a dataset must account for:

- Primary copy.
- Exported/downloaded copies.
- Temporary files.
- CI artifacts.
- Caches.
- Backups and snapshots per retention policy.
- Mappings/token vaults once purpose ends.
- Associated credentials and service accounts.

A single file-delete command does not automatically remove all replicas or backups. Follow organizational procedures to confirm deletion scope and record results.

## 13. Designing a Dataset Creation and Provisioning Workflow

### 13.1. Dataset Preparation Flow

~~~mermaid
flowchart TD
    A["Define test objective and needed fields"] --> B["Classify data and assess risk"]
    B --> C{"Is synthetic data sufficient?"}
    C -->|"Yes"| D["Generate synthetic / seed data"]
    C -->|"No"| E["Request approval for source and transformation"]
    E --> F["Select minimal records and fields"]
    F --> G["Mask / tokenize / transform in controlled zone"]
    D --> H["Validate schema, relations, and privacy"]
    G --> H
    H --> I{"Checks pass?"}
    I -->|"No"| J["Adjust method and re-verify"]
    J --> H
    I -->|"Yes"| K["Store dataset in permitted environment"]
    K --> L["Grant least-privilege, time-bound access"]
    L --> M["Monitor, revoke access, and clean up"]
~~~

### 13.2. Data Request Record

A data request should specify:

- Test objective.
- Required dataset and fields.
- Data classification.
- Target environment.
- Requesting users/team.
- Access duration needed.
- Generation/masking method.
- Owner and approver.
- Retention/cleanup plan.
- Evidence to retain.

### 13.3. Pre-Release Dataset Checklist

- [ ] Does the dataset match objective and scope?
- [ ] Can synthetic data replace sensitive sources?
- [ ] Has the data owner approved if required?
- [ ] Have sensitive fields been transformed?
- [ ] Are all secrets and credentials removed?
- [ ] Are mappings/token vaults protected separately?
- [ ] Do relationships and constraints remain valid?
- [ ] Is representativeness sufficient for testing?
- [ ] Has re-identification risk been reviewed?
- [ ] Are storage, access, and retention configured?
- [ ] Is someone assigned cleanup accountability?

## 14. Testing the Data and Permission Controls Themselves

### 14.1. Test Masking Completeness

Verify sensitive fields are processed everywhere they might surface:

- Database tables/views.
- API responses.
- Exports/downloads.
- Logs/traces.
- Caches/search indices.
- Screenshots/test reports.
- Backups and pipeline artifacts.

Do not check only one column or one UI screen.

### 14.2. Test Role-Based Visibility

Create accounts per role:

- Test Viewer.
- Test Engineer.
- Data Steward.
- Environment Admin.

Verify:

- Viewer reads only granted datasets.
- Engineer cannot read secrets or production sources.
- Data Steward uses data-management rights only within scope.
- Admin cannot cross tenant or project boundaries when restricted by policy.
- Expired accounts are denied.
- Users removed from groups lose permissions within required timelines.

### 14.3. Test Direct Access and Bypasses

Do not test only the UI. Exercise permitted access paths within authorized scope:

- Call APIs directly.
- Query export endpoints.
- Try alternate URLs or object IDs.
- Inspect schema or file storage access.
- Use service accounts.
- Check caches or search APIs.

The goal is verifying authorization is enforced at proper boundaries rather than relying on hidden UI buttons.

### 14.4. Test Tenant Isolation

With Tenant A and Tenant B:

- User A reads record A: permitted per policy.
- User A reads record B: denied.
- User A edits/exports record B: denied.
- Queries filter by tenant without trusting client-supplied tenant IDs.
- Audits log denied actions per policy.

Check side effects: denied requests must not produce copies, export files, or data mutations.

### 14.5. Test Access Lifecycle

- Grant properly scoped permissions.
- Change roles.
- Expire permissions.
- Remove user from group.
- Disable service account.
- Rotate secrets.
- Verify old sessions/tokens lose access if required by policy.

### 14.6. Sample Test Case: Viewer Sees Only Masked Email

**TC-DATA-MASK-ROLE-01 — Viewer cannot read full email**

- **Objective:** verify Viewer role sees only masked values.
- **Test basis:** hypothetical data policy `DATA-PRIV-02`.
- **Preconditions:** QA dataset contains a synthetic record; Viewer and Data Steward are two distinct accounts.
- **Steps:** log in as Viewer → open record → check UI → call read API per permitted access → check export if available.
- **Expected:** Viewer sees only masked email; no endpoint or export returns full value; Data Steward views full value only if policy permits and in an approved environment.
- **Evidence:** role, sanitized responses, screenshots, audit logs, and policy version.
- **Note:** never use a real person's email to demonstrate masking.

### 14.7. Sample Test Case: Access Revocation

**TC-DATA-ACCESS-REVOKE-02 — User loses access after assignment ends**

- **Preconditions:** Test Engineer holds read access to `booking-qa` until expiration time.
- **Steps:** verify access before expiry → end assignment/revoke access → attempt access again with same account via UI and API → check audit logs.
- **Expected:** post-revocation requests are denied; no data served from cache or fresh exports; revocation event logged per policy.
- **Evidence:** access request IDs, timestamps, before/after role membership, audit logs.
- **Limitation:** results support only the access paths and timestamps tested.

## 15. Handling Findings and Data Incidents

### 15.1. When Real Data Is Discovered in a Test Environment

- Stop unnecessary access or sharing immediately.
- Do not copy elsewhere for "quick investigation."
- Keep only minimal information needed to report per procedure.
- Notify the data owner/security/privacy contact via approved channels.
- Record environment, source, data type, and known scope without duplicating the data.
- Follow containment, cleanup, and incident response instructions.
- Never delete evidence or alter sources without guidance.

### 15.2. When Masking Is Inconsistent

For example, `employee_id` in `Employees` is masked to `EMP-001`, yet `Bookings` still holds the real ID. Risks:

- Can join back to the real person.
- Foreign keys can break.
- One table leaks identifiers even after another table was masked.

Log the finding, identify affected fields, halt dataset distribution if risky, fix the pipeline, and re-run validation before granting access.

### 15.3. When Permissions Are Overly Broad

If a tester can read datasets outside scope:

- Record role, resource, operation, and minimal evidence.
- Stop accessing out-of-scope data immediately.
- Report to the owner/security per procedure.
- Request permission tightening and re-verify.
- Audit similar service accounts or groups if assigned.

### 15.4. Sample Finding

**FIND-DATA-ACCESS-01 — API returns unmasked email to Viewer role**

- **Environment:** QA, build RC-X (hypothetical).
- **Role:** Test Viewer.
- **Resource:** synthetic record `EMP-TEST-014`.
- **Expected:** email masked per policy.
- **Actual:** detail endpoint returns full email field.
- **Evidence:** request ID, safely sanitized response, policy version, audit log.
- **Impact:** sensitive data may be exposed to unauthorized roles.
- **Status:** requires triage per security process.

## 16. Common Mistakes

| Mistake | Consequence | Better Practice |
| --- | --- | --- |
| Using raw production dumps | Broadens people and systems accessing real data | Prefer synthetic; if real source is needed, require approval & transform |
| Deleting only names | Combined fields still identify people | Assess all fields and linkability |
| Treating pseudonymized as anonymous | Ignores mapping and re-identification risk | Protect mappings and classify properly |
| Simple hashing on guessable IDs | Reversible via dictionary attacks | Use tokenization or governed keyed mechanisms |
| Masking tables independently | Breaks FKs/joins or leaks IDs via another table | Mask consistently across relationships |
| Masking only in the UI | APIs/exports/logs still leak | Test every access path |
| Granting admin rights for testing convenience | Expands blast radius | RBAC/ABAC and least privilege |
| Sharing accounts | Cannot audit who accessed what | Individual accounts and dedicated service accounts |
| Writing tokens to logs | Credentials risk exposure | Redaction and secret management |
| No dataset expiration | Datasets outlive their purpose | Owner-backed retention and cleanup |
| Deleting only primary copies | Artifacts, backups, and caches retain copies | Govern full lifecycle per policy |
| Skipping tenant-isolation tests | Cross-tenant read/write exposure | Test UI, API, export, and storage boundaries |

## 17. Practice Exercise: Preparing a Safe Room-Booking Dataset

### 17.1. Scenario

The team needs to test:

- Displaying organizer name, email, and phone number.
- Employee, Admin, and Viewer permissions.
- Reading booking calendars per tenant.
- Calendar Provider sync.
- Exporting booking history reports.
- Verifying audit trails.

A proposed source dataset includes employee names, emails, phones, tenants, rooms, meeting titles, attendees, booking times, statuses, and actor IDs. No approval has been granted to use a production copy.

**Tasks:**

1. Classify fields by sensitivity level.
2. Identify minimal fields needed per test objective.
3. Propose a synthetic dataset in place of real source data.
4. Select masking for email, phone, meeting title, and actor ID.
5. Identify fields needing deterministic mapping to preserve relations.
6. Design roles and scopes for Viewer, Engineer, Data Steward, and Automation.
7. Write API/export tests to confirm masking cannot be bypassed.
8. Design tenant-isolation tests.
9. Propose retention, cleanup, and evidence to record.
10. State actions if a real token or email appears in QA logs.

### 17.2. Suggested Approach

| Field | Approach | Rationale |
| --- | --- | --- |
| Employee name | Synthetic name | No real identity needed |
| Email | `userNNN@example.test` | Keeps format without external delivery |
| Phone | Convention-based test numbers | Checks format without contacting people |
| Tenant ID | Isolated test IDs | Preserves tenant isolation |
| Meeting title | Synthetic text | Avoids leaking real meeting topics |
| Booking ID | Unique test ID | Test traceability |
| Actor ID | Deterministic test mapping | Preserves audit links if needed |
| Token | Short-lived runtime secret | Never stored in datasets |

### 17.3. Self-Evaluation Criteria

A strong solution:

- Assigns classification and purpose to every field.
- Prefers synthetic data wherever sufficient.
- Preserves needed relationships in masking without leaking mappings.
- Scopes permissions by role, tenant, resource, and duration.
- Tests APIs/exports/logs, not just the UI.
- Includes retention, cleanup, and ownership.
- Keeps secrets and unnecessary real data out of evidence.

## 18. Project Record Templates

### 18.1. Test Data Request

~~~text
Request ID:
Project / test objective:
Dataset / fields required:
Data classification:
Source (synthetic / approved transformed source):
Environment:
Users / roles:
Purpose and scope:
Masking / transformation:
Owner / approver:
Access start / expiry:
Retention / cleanup:
Evidence required:
~~~

### 18.2. Masking Specification

~~~text
Dataset / version:
Source classification:
Field:
Purpose in test:
Transformation method:
Deterministic or random:
Relationship / key constraints:
Re-identification considerations:
Validation checks:
Mapping/key location and owner:
Approval:
~~~

### 18.3. Access Request and Review

~~~text
User / service account:
Project / environment:
Dataset / resource:
Role / scope:
Operations allowed:
Tenant / row / column restrictions:
Business justification:
Approver:
Grant time:
Expiry:
Review date:
Revocation evidence:
~~~

### 18.4. Dataset Release Checklist

~~~text
Dataset ID / version:
Purpose:
Synthetic or transformed source:
Classification review:
Masking validation:
Schema / referential integrity:
Secret scan:
Re-identification review:
Storage / encryption:
Access policy:
Retention / deletion date:
Owner:
Release approval:
~~~

### 18.5. Data Cleanup Record

~~~text
Dataset ID / version:
Cleanup trigger:
Primary storage:
Exports / temporary copies:
CI artifacts / cache:
Backup scope:
Mapping / token vault:
Credential revocation:
Deletion method / policy:
Verification evidence:
Owner / date:
Exceptions:
~~~

## 19. Summary: Useful Data Must Go Hand in Hand with Proper Controls

Test data must be representative enough to verify functionality, yet sensitive data usage must be constrained by purpose, environment, and permissions. Synthetic data is usually the preferred choice when it satisfies test objectives. Whenever real source data requires processing, there must be clear justification, approval, verified masking methods, and lifecycle governance.

Keep six principles in mind:

1. **Know what data is sensitive:** classify both single fields and identifiable combinations.
2. **Use only needed data:** minimize fields, records, duration, and users with access.
3. **Choose the right technique:** distinguish masking, anonymization, pseudonymization, tokenization, and encryption.
4. **Preserve consistency:** verify keys, relations, distributions, and test-needed attributes.
5. **Grant least privilege:** clear roles, scopes, tenants, expiration, and audits.
6. **Manage the full lifecycle:** create, mask, verify, store, share, review, revoke, and delete.

A safe dataset is not merely one with swapped names. It must be evaluated on identifiability, data relationships, access paths, and actual usage. Every conclusion about masking or access control must rest on evidence from all relevant layers and state residual limitations clearly.
