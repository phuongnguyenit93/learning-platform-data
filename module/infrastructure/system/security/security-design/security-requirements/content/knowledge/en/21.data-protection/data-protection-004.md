# Data masking

## 1. From security goals to concrete requirements

Data masking is hiding or replacing sensitive data so that a person, system, or environment receives only the level of information needed for its work. Displayed values may be partially masked, substituted with other data, or omitted from results, depending on the intended use.

For example, support staff need the last four digits of a phone number to verify a record, but do not necessarily need the full number. Developers need relationally valid data to test orders, yet generally do not need real customer names, emails, and addresses.

In the **Data protection** chapter, “sensitive data must be masked appropriately” is still only an intent. Security requirements design must clarify:

- Which data needs masking, in which locations, and before which disclosure boundaries?
- Who may see original values, and who may see only masked values?
- How much information is retained, and for what business need?
- When policy is missing or a processing component fails, what must the system do?
- Which tests and evidence allow concluding the requirement is met?

After this lesson, learners should be able to build an inventory of fields needing masking, select handling approaches for each data flow, write measurable requirements, and link them to risks, architecture, testing, and operations.

Roles, requirement codes, durations, and thresholds in this lesson are examples for a multi-tenant customer management system. They are not mandatory levels for every organization.

## 2. Capabilities and limits of masking

### 2.1. Masking does not create access permissions

Suppose agent A is not authorized to access customer B's profile. Returning profile B with a masked phone number can still expose that the customer exists, order IDs, transaction statuses, or other information.

The decision order must be clear:

1. Authenticate the subject and establish the tenant from trusted context.
2. Check permissions for the requested record and operation.
3. Select the field set the subject is permitted to receive.
4. For received fields, apply original or masked mode per policy.

Masking reduces disclosed information within an already-established permission scope. It does not replace object-level, tenant-level, or purpose-level access control.

### 2.2. Distinguish related measures

| Measure | Primary purpose | Points to keep in mind |
|---|---|---|
| Masking | Hide or substitute values per usage context | Asterisks do not prove the whole record is safe |
| Encryption | Protect confidentiality via algorithms and keys; those authorized to decrypt can recover data | Disk encryption does not automatically restrict application-level readers |
| Tokenization | Replace data with tokens; reversibility depends on mapping vault or token generation design | Tokens are not automatically public data |
| Pseudonymization | Reduce direct attachment of data to an individual; extra info may enable re-linking | Replacing names with codes does not automatically remove identifiability |
| Anonymization | Aim to make re-identification infeasible under the evaluated context and adversary model | Cannot conclude compliance merely by masking names and emails |
| Synthetic data | Generate data for a purpose such as testing | Data generated from real sources still needs evaluation for source-data disclosure |

A solution may combine multiple measures. Requirements should state the protection property to achieve rather than merely saying “use a masking tool.”

### 2.3. Masked data can still be sensitive

The last four digits of a phone number, transaction dates, a small geographic area, and a rare order can be enough to link a record to external information. A stable token also enables connecting the same person's activities across multiple datasets.

Therefore, a “masked” label does not answer who may share the data. Retained attributes, combinability, dataset size, query capabilities, and information an adversary might know must all be evaluated.

## 3. Starting from threat model and data flows

### 3.1. Running scenario

A customer management system has the following flows:

- Support staff open profiles within their assigned tenant.
- Handlers of a special task need to view a contact field in full for a short duration.
- Backend uses contact info to send business notifications.
- Development teams receive non-production test data.
- Logs, traces, error reports, and audits go to a separate observability system.
- Report-export tasks generate downloadable files or transfer data to an analytics store.

Each flow has different data-access needs. A UI phone-masking function does not cover all of these flows.

| Risk ID | Threat scenario | Requirement needed |
|---|---|---|
| R-DP-01 | Compromised support account harvests contact info in bulk | Profile authorization, server-side masking, export limits, and anomalous-access detection |
| R-DP-02 | Production copy placed in a broadly accessible test environment | Use synthetic data or transformed copy verified before release |
| R-DP-03 | Response is masked, yet requests, exceptions, or traces still hold raw data | Control data before writing to observability systems |
| R-DP-04 | Users with arbitrary query access infer values from filter predicates or counts | Restrict query capabilities and assess inference beyond column masking |
| R-DP-05 | Caches or export files created with high privileges are reused for lower privileges | Segregate results by privilege; check permissions at creation and retrieval |
| R-DP-06 | Restore or rollback loses masking policies | Restore policies and verify permissions before reopening sensitive flows |

### 3.2. Identify enforcement boundaries

```mermaid
flowchart LR
    U[User] --> A[API: authentication and authorization]
    A --> D[(Source data store)]
    D --> P[Select fields and apply policy]
    P --> R[Data-restricted response]
    R --> U
    A --> L[Allowlisted events]
    L --> O[Logs and traces]
    D --> M[Controlled transformation zone]
    M --> V[Verify release conditions]
    V --> T[(Test store)]
```

The diagram separates restricting data when returning responses from creating releasable test datasets. The transformation zone still touches raw data and must be protected at source level, including temporary files and job logs.

If masking lives in the application, raw values still exist in backend memory. That design does not protect against a fully compromised backend. Record this limit and choose complementary controls matching the threat model.

## 4. Selecting the right masking form

### 4.1. Static masking for derived datasets

Static masking transforms a copy before providing it to another environment or recipient. After release, revoking permissions at the source does not automatically revoke downloaded copies.

Specifications must cover data sources, where transformation runs, substitution methods, output validation, recipients, retention duration, and handling of old copies. If a mapping table back to original data exists, protect that table as sensitive data and never ship it to parties permitted only to use transformed data.

Example: replace names and contact info in a test copy while consistently changing linking identifiers between customer and order tables within the same release.

### 4.2. Dynamic masking at access time

Dynamic masking chooses what data to show based on subject and context at read time. Original data stays stored at the source. Enforcement may occur in the database, service layer, or a controlled data-access component.

Dynamic masking should not be treated as a complete barrier against users able to run arbitrary queries. For SQL Server, Microsoft explicitly documents inference limits via queries and recommends combining permission management, auditing, and other protections. Account for these limits when choosing architecture rather than assuming all queries are safe once a mask is attached. [Microsoft Learn: Dynamic Data Masking](https://learn.microsoft.com/en-us/sql/relational-databases/security/dynamic-data-masking)

Architectural requirement example: support roles access only operation-constrained business APIs; they must not run arbitrary SQL on sensitive columns just because masking is configured on those columns.

### 4.3. Redaction at output emission points

Redaction removes or hides sensitive parts before data is written or sent to a destination. This helps with logs, errors, events, documents, and export files.

For structured logs, prefer explicitly selecting allowlisted fields to record. Logging entire objects and running regular expressions to find sensitive data struggles with new fields, nested structures, encodings, and free text.

### 4.4. Common transformations

| Transformation | When potentially appropriate | Risks or rules to specify |
|---|---|---|
| Full replacement with fixed value | No need to distinguish original values | Loses correlation; agree on representation |
| Partial retention | Business needs to verify a small portion of data | Remaining portion may still identify or aid guessing |
| Format-preserving fake data | UI and format testing | Must prevent sending real emails, SMS, or transactions from test environments |
| Consistent identifier substitution | Testing multi-table relationships | Creates linkability; bound consistency domain |
| Generalization | Only age brackets or regions needed instead of exact birth dates or full addresses | Rare groups may still identify individuals |
| Field or record removal | Data unnecessary for approved purpose | Assess business impact and dataset representativeness |

Do not use unkeyed hashes as a general guarantee for hiding phone numbers or predictable identifiers. Adversaries can try candidate values and match them. Keyed mechanisms can reduce some offline guessing risks when keys stay secret, yet still require assessing key exposure, transformation-service permissions, and linkability. Do not invent custom cryptographic algorithms for this problem.

## 5. Building the field catalog and disclosure matrix

### 5.1. A policy row needs more than a column name

For each field or field group, record:

- Owner, sensitivity level, and permitted purposes.
- Format, source, derived fields, and known copies.
- Roles, object scope, tenant, and conditions for viewing raw values.
- Representation when masked, missing, or unprocessable.
- Applicable channels: API, UI pages, exports, events, logs, caches, test copies.
- Requirement owner, test criteria, and evidence to retain.

Column names are not enough to spot sensitive data. Contact information can hide in notes, metadata, attachments, or JSON strings stored in text columns.

### 5.2. Example matrix for customer profiles

Values below are synthetic fixtures; `0000001234` is an illustrative string only, not for contact. Display policies are choices of the example.

| Field | Illustrative original | Standard support | With appropriate business permission | Test data |
|---|---|---|---|---|
| Full name | Nguyễn Lan Mẫu | `[NAME_MASKED]` | Read only when task and policy allow | Generated fake name |
| Phone number | `0000001234` | `******1234` | Dedicated permission to view full field | Controlled test string; no external contact |
| Email | `lan.mau@example.invalid` | `[EMAIL_MASKED]` | Read per approved permission and purpose | Test address never used for real sending |
| Date of birth | `1994-06-15` | Field omitted | Granted only for justified business needs | Age group or substitute per test goals |
| Free-text notes | May contain sensitive data | Field omitted | Separate permission; not inherited from contact-read permission | Removed or replaced with synthetic text |
| Access token | Do not place sample values in profile | Not returned and not logged | Not exposed via support features | Never copy production secrets |

Permission to view one field does not imply permission to view all fields. Interactive read permission also does not grant bulk export, transfer to other systems, or logging rights.

### 5.3. Specify edge cases

For phone numbers in the example, policy might specify:

- Valid value after normalization: fixed prefix `******` and exact last four digits.
- Missing value: return `null` if disclosing field presence is acceptable on that channel.
- Malformed, too-short, or non-normalizable value: return `[MASKED]`; do not return the raw input.
- Do not preserve original length in masked strings if the business does not need to know length.
- New sensitive field lacking policy: omit on low-privilege channels and raise a configuration error to the responsible team.

Keeping four trailing digits is a business decision in the example. Other roles or risks may require full masking.

## 6. Writing measurable and verifiable requirements

### 6.1. Requirement statement template

> In **[context]**, when **[subject performs operation]** on **[data scope]**, the system must **[concrete behavior]** at **[enforcement boundary]**. When **[error or missing condition occurs]**, the system must **[safe behavior]**. Compliance is proven by **[tests and evidence]**.

Weak requirement: “Personal info must be masked appropriately.” This does not identify fields, actors, channels, or pass conditions.

More specific requirement: “The profile API must return phone numbers as `******` plus the last four digits for standard support roles already authorized to access the profile; response bodies must not contain the full value or alternate fields allowing recovery of that value.”

### 6.2. Illustrative requirement set

| ID | Requirement statement | Acceptance criteria and evidence |
|---|---|---|
| REQ-MSK-01 | All profile APIs for standard support must enforce the disclosure matrix server-side after checking record and tenant permissions. | Test each endpoint by role and tenant; inspect actual network bodies, including nested fields and errors. |
| REQ-MSK-02 | Permission to view full phone numbers must be granted separately, bound to user, profile, and task; valid for at most 10 minutes in this example. | Test before, during, and after expiration; changing profile, tenant, or task cannot reuse approval. |
| REQ-MSK-03 | Responses, caches, and export files for lower privileges must not reuse copies containing raw data created for higher privileges. | Read with high privilege then low privilege; low-privilege results still follow policy. |
| REQ-MSK-04 | Logs, traces, and error reports in the profile flow contain only approved fields; never log raw contacts or authentication secrets. | Use recognizable fixtures in success and error branches; inspect observability outputs within test scope. |
| REQ-MSK-05 | Test copies may be released only after transformation, field-scope checks, and data-constraint verification. | Retain policy version, check reports, and release decision; all mandatory checks must pass. |
| REQ-MSK-06 | When policy is invalid or transformation fails, the system must not fall back to returning raw data. | Inject faults; receive denial or field-omitted response plus operational event without raw data. |
| REQ-MSK-07 | New sensitive fields or output channels must have policies and tests before opening to lower privileges. | Schema or API contract changes missing classification must fail mandatory checks. |
| REQ-MSK-08 | After restore or rollback, reopen sensitive flows only after verifying policies, permissions, and masking behavior. | Drills include role-based read cases; failing checks block opening the corresponding flow. |

Do not use “no raw data found in one scan” as the sole evidence for whole-system assurance. Test reports must state exact datasets, channels, versions, and observed locations.

### 6.3. Contextual performance measurement

One can add: under a reference load of 200 requests per second, up to 50 profiles per response, and documented environment configuration, policy evaluation plus masking adds p95 latency of at most 20 ms during a 15-minute run after warm-up.

This is an example of a measurable threshold. Organizations must choose load and budgets suited to reality. If not met, optimize or constrain features; do not drop masking just to return data faster.

## 7. Linking requirements to enforcement architecture

### 7.1. Protect before the disclosure boundary

Masking only in the browser does not protect data already sent to the browser. Users can inspect responses, application state, or locally stored data.

For APIs, a common design builds output DTOs from an allowlisted field set. Avoid directly serializing entities containing raw data and hoping each controller remembers to strip enough fields.

Having DTOs is not enough: legacy endpoints, exports, download links, subscriptions, messages, and error branches must all be covered. Centralized enforcement points reduce omissions, but every outbound path must be proven to pass through them or have equivalent controls.

### 7.2. Illustrative pseudocode

The snippet below illustrates decision ordering, not a complete authorization library or phone normalization algorithm.

```text
function readCustomerForSupport(request):
    context = trustedAuthenticatedContext(request)
    requirePermission(context, "customer.support.read")

    customer = repository.findWithinTenant(context.tenantId, request.customerId)
    requireAuthorizedObject(context, customer)

    decision = policy.evaluate(
        subject = context.subject,
        tenant = context.tenantId,
        customerId = customer.id,
        action = "read_support_profile",
        trustedTask = context.authorizedTask
    )

    if decision.missingOrInvalid:
        return denyWithoutSensitivePayload()

    output = newAllowedSupportDto()
    output.customerId = customer.id
    output.phonePreview = safePhonePreview(customer.phone)
    output.emailPreview = "[EMAIL_MASKED]"

    if decision.allowFullPhone:
        requireActiveApprovalFor(context, customer.id, "phone")
        requireSuccessfulAuditAppend(
            actor = context.subject,
            objectReference = customer.id,
            field = "phone",
            task = context.authorizedTask,
            policyVersion = decision.policyVersion
        )
        output.fullPhone = customer.phone

    return output

function safePhonePreview(value):
    if value is absent:
        return null

    normalized = normalizeUsingApprovedPhoneRules(value)
    if normalized is invalid or digitCount(normalized) <= 4:
        return "[MASKED]"

    return "******" + lastFourDigits(normalized)
```

Tenant, permissions, and approvals must be verified server-side; do not trust client-supplied parameters like `unmask=true` or self-declared roles. A request may reference a business task, but the server must check that the subject is actually authorized for that task.

In the example, if audit logging fails, viewing the raw value is denied. This is a choice for privilege-escalation operations in the sample system and must be documented as a requirement. Audits record references, decisions, and policy versions; they do not record the viewed phone number.

### 7.3. Caches and asynchronous jobs

Caches can invalidate a masking decision that was right when data was generated. Options include not caching responses containing raw data, caching sources inside a controlled zone and applying policy on read, or partitioning caches by all attributes affecting permissions.

Adding role to the cache key may not be enough. Permissions can also depend on user, tenant, profile, task, approval expiration, and policy version. Behavior when those attributes change must be defined.

For background exports, check permissions at request time, at processing time if jobs wait long, and before granting download access. Unguessable URLs do not replace access permissions; files containing raw data need appropriate scope and download lifetimes.

## 8. Masking for non-production environments

### 8.1. Define objectives before copying

Testing pagination, API contracts, formatting, or many business errors can use synthetic fixtures. Use data derived from real sources only when there is a defined need and appropriate safeguards.

Transformation pipeline specifications should state:

1. **Inputs:** permitted sources, field scope, record selection, and snapshot time.
2. **Processing zone:** job identity, least privilege, temporary storage, transit paths, and authorized accessors.
3. **Transformations:** per-field rules, relationships to preserve, secrets to remove, and free-text handling.
4. **Verification:** schema checks, residual-data checks, key relationships, and business constraints.
5. **Release:** provide only to approved recipients and environments after mandatory checks pass.
6. **Lifecycle:** data retention, temporary files, reports, backups, and expiration or disposal mechanisms.

### 8.2. Preserve utility within needed scope

Changing `customer_id` in the customer table without changing it correspondingly in the orders table can break test systems. Conversely, using one stable substitute identifier across all environments for years increases data-linkability.

Requirements should constrain the consistency domain: the same customer gets the same substitute identifier across tables within a single release; independent releases do not automatically retain linkage unless business testing requires it.

Uniqueness, foreign keys, chronological ordering, value ranges, and lengths also need verification. Changing birth dates or transaction timestamps must not silently break business logic and skew test conclusions.

Synthetic identifiers used in unique fields need collision handling. Hashing and truncating does not guarantee uniqueness.

### 8.3. Prevent impact on real systems

Fake data can still trigger notifications or payment integrations. Non-production requirements must combine blocking outbound paths, using test sinks, and separating integration credentials.

Do not copy production access tokens, passwords, API keys, or cookies to “keep data realistic.” Those are operational secrets, not data needed for test-suite fidelity.

### 8.4. Never release incomplete outputs

A pipeline failing mid-run can leave output containing both raw and masked data. A `PARTIAL` state is not eligible for use. Recipients access only the release area after verification passes, never the job's working directory directly.

Temporary files and source snapshots retain source-data protection levels throughout their defined lifecycles. Deleting a working file does not prove all copies in snapshots or backups are gone.

## 9. Covering logs, errors, and less-visible outbound paths

### 9.1. Safe logs must still be useful

Logs need to show who performed what action, on what scope, when, and with what result. This can usually be achieved with event codes, internal references, policy versions, and correlation IDs rather than copying payloads.

OWASP recommends considering excluding, masking, or appropriately handling passwords, access tokens, session identifiers, sensitive personal data, and secret keys before logging. This forms the basis for building per-event allowlisted log fields. [OWASP Logging Cheat Sheet: Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude)

Example event for viewing raw values:

```json
{
  "event": "sensitive_field_reveal",
  "actorRef": "staff-test-17",
  "tenantRef": "tenant-test-a",
  "objectRef": "customer-test-42",
  "field": "phone",
  "taskRef": "case-test-09",
  "decision": "allowed",
  "policyVersion": "mask-policy-v3",
  "correlationId": "trace-test-08"
}
```

References can still enable linking activities and must have restricted access and retention. Do not call them anonymous data merely because customer names are absent.

### 9.2. Channels to include in requirement scope

| Channel | Easily missed vulnerability | Point to verify |
|---|---|---|
| Request, response | Middleware stores full body before masking | Collection configs and actual data at destination |
| Exceptions | Messages interpolating inputs, SQL parameters, or objects | Client errors and payloads sent to error trackers |
| Traces, APM | Agents auto-capturing query parameters, bodies, or span attributes | Allowlisted attribute lists and agent configuration |
| Messages, dead-letter queues | Failed payloads kept intact in broader-privilege locations | Read permissions, retention, and error-copy contents |
| Exports, reports | Background jobs using identities able to read raw data | Per-recipient policies and file-download permissions |
| Documents, images | Information inside free-form content or attachments | Separate process; do not infer from column masks |
| Debug, admin tools | Admin paths bypassing safe DTOs | Authorization, enforcement points, and action logs |
| Backups, recovery | Source copies or old configs reappearing | Backup protection and post-restore checks |

Masking data after sending it to an external service does not undo the prior disclosure. Processing must occur before the boundary where the recipient is not authorized to see raw data.

## 10. Designing threat-driven tests

### 10.1. Verify both required and prohibited conditions

Checking solely for `******1234` is insufficient. Verify the response does not simultaneously contain `phoneRaw`, nested objects holding the raw number, debug headers, or unauthorized full-data fetch links.

Check field allowlist contracts combined with recognizable fixtures to catch leaks across identified channels. String searching does not catch every transformation or inference, so it is only one piece of evidence.

| Test case | Setup or action | Expected result |
|---|---|---|
| TC-MSK-01 | Standard support reads permitted profile | Receives only approved fields and specified masked format |
| TC-MSK-02 | Same user reads profile in another tenant | Denied or not found per API contract; does not receive even masked version |
| TC-MSK-03 | Active approval for right profile and field | Only approved field shows raw value; audit contains no raw value |
| TC-MSK-04 | Approval expired, revoked, or used on another profile | No raw value exposed; stale decision not served from cache |
| TC-MSK-05 | Missing, short, malformed, or special-character fixtures | Boundary rules honored; no branch returns raw input |
| TC-MSK-06 | High-privilege then low-privilege read on same object | Cache does not expose raw value to low privilege |
| TC-MSK-07 | Policy or transformation component fails | No fallback to raw value; errors and logs stay safe |
| TC-MSK-08 | Trigger business and storage errors with sensitive fixtures | Client, logs, traces, and error reports receive no forbidden fields |
| TC-MSK-09 | Export CSV or run background job after permission revocation | Receives no raw-value file outside permissions at corresponding time |
| TC-MSK-10 | Add new sensitive field or endpoint | Field does not auto-release to low privilege without policy |
| TC-MSK-11 | Test pipeline fails mid-run | Does not release data lacking complete transformation and verification |
| TC-MSK-12 | Restore old snapshot and config | Sensitive flows open only after permission and masking checks pass |

### 10.2. Given–When–Then criteria

```gherkin
Scenario: Cache does not expose phone number after raw-view permission expires
  Given profile customer-test-42 belongs to tenant-test-a
    And staff has approval to view phone number until time T
    And staff read the raw value before time T
  When staff reads again after time T
  Then response contains only phonePreview per standard support policy
    And response contains no fullPhone or equivalent field
    And no raw value appears in headers or data download paths
```

For stable tests, use a controllable clock in the test environment. Define the exact expiration boundary, e.g., approval is no longer valid when current time is greater than or equal to T.

### 10.3. Transformation properties

Properties can be specified rather than only a few example values:

- Valid inputs yield outputs matching the approved pattern.
- Invalid inputs are never echoed verbatim as an error-handling shortcut.
- Only permitted retained portions appear in the result.
- Display functions do not modify values in the source store.
- Consistency is guaranteed only within the defined domain, such as within the same release.
- Missing values are not turned into strings easily mistaken for real data.

Properties must fit policy. “Output always differs from input” is not enough to prove safety, and may be inappropriate if the input is already a masked representation.

## 11. Common design traps

### 11.1. UI masks while API returns raw data

The UI box shows stars while the network body holds the full number. Server boundaries and response contracts must be defined; test the actual data transmitted.

### 11.2. Read permission automatically becomes unmask permission

The support role grants both profile access and full-contact reads. Separate permissions by field, operation, and purpose; test bulk export separately.

### 11.3. Ignoring derived data

Email is masked yet filenames contain the email, or phone numbers remain in notification text. Requirements must cover derived representations and channels, not only source columns.

### 11.4. Retaining attributes that enable re-linking

Names are replaced while birth dates, small regions, rare occupations, and transaction histories remain intact. Evaluate attribute combinations and reduce detail by purpose; do not label “anonymous” prematurely.

### 11.5. Applying the same rule to every channel

Agents may need the last four digits on the support screen, while logs do not need them. Each destination must have its own purpose and disclosure level.

### 11.6. Bad input leaks raw data

A masking function returns the raw value if it does not recognize the format. The safe rule is to omit, fully mask, or reject per contract; log errors without interpolating sensitive data into messages.

### 11.7. Ignoring write paths

Masking typically governs read representation. It does not prohibit editing columns, overwriting values via another endpoint, or validating inputs. Update permissions and input checks need separate requirements.

## 12. Traceability across the development lifecycle

A requirement delivers value when it connects risk to real behavior and evidence. Maintain the following matrix in design docs:

| Risk | Requirement | Architectural decision | Test or evidence | Example owner |
|---|---|---|---|---|
| R-DP-01 | REQ-MSK-01, REQ-MSK-02 | Role-scoped DTOs; dedicated field-view permission; timed approvals | TC-MSK-01 through TC-MSK-04 | Application team, data owner |
| R-DP-02 | REQ-MSK-05 | Dedicated transform zone; release only after verification | Pipeline report, TC-MSK-11 | Data team |
| R-DP-03 | REQ-MSK-04 | Allowlisted events; filter at source | TC-MSK-08, observability outputs | Application team, operations |
| R-DP-05 | REQ-MSK-03 | Permission-scoped cache and export files | TC-MSK-06, TC-MSK-09 | Platform team |
| R-DP-06 | REQ-MSK-08 | Policy versioning; pre-open service checks | TC-MSK-12, drill records | Operations team |

When changing schemas, adding export channels, switching APM providers, or editing roles or caching, re-evaluate related requirements. Tests passing on a prior version do not prove the new version remains compliant.

In operations, track denials due to missing policies, transformation errors, raw-view requests, ineffective revocations, and pipelines failing verification. Metrics help spot issues; they themselves must not collect extra sensitive payloads.

## 13. Practice exercise

A support system currently returns the same object containing name, email, phone number, birth date, and notes to the UI, CSV exports, and debug logs. The development team receives a weekly copy of production. Support staff work within one tenant and occasionally need to view a full phone number for a confirmed task.

Build a specification containing:

1. Data flows and at least three boundaries where data could be disclosed outside its purpose.
2. Field classification; minimal info for the UI screen, CSV, logs, and test environments.
3. At least five numbered requirements with scope, failure behavior, and acceptance criteria.
4. Conditions for viewing raw values, duration, record scope, and revocation method.
5. Test cases for cross-tenant access, expired approval, cache, export, and pipeline failure.
6. Residual risks, especially profile linkability and the fact that the backend still touches raw data.

A convincing design tells who receives which data, through what path, under what conditions, and with what evidence boundaries hold. Data masking then becomes a set of security requirements that can be implemented, tested, and maintained across the system lifecycle.
