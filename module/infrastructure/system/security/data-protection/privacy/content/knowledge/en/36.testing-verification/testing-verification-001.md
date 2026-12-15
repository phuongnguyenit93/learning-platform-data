# Privacy acceptance criteria

## 1. What are privacy acceptance criteria?

**Privacy acceptance criteria** are a set of **specific, testable, and evidence-backed** conditions that a feature, service, data flow, or release must satisfy before it can be considered compliant with the defined personal data protection requirements. These criteria answer the question: **When does the development team have sufficient grounds to conclude that the feature has implemented the privacy requirements properly?**

For example, the requirement "the application respects privacy" is too vague for acceptance. A clearer criterion is: "When a test account has not enabled optional analytics, opening a screen neither generates nor sends analytics events to the SDK; evidence includes the SDK configuration, network observation results, and receiver records." That criterion specifies the **input conditions, behavior to verify, expected outcome, and evidence**.

Within the **Testing and Verification** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, acceptance criteria help embed **Privacy by Design** into development and operations workflows. They must cover the personal data lifecycle: purpose specification, data minimization, transparency notices and data subject rights, access/sharing controls, retention, deletion, monitoring, and privacy impact assessments in the applicable context.

After this lesson, learners will be able to:

1. Translate privacy requirements from policies or designs into **verifiable acceptance conditions**.
2. Distinguish between an **acceptance criterion**, a **test case**, **evidence**, **residual risk**, and a release authorization decision.
3. Write criteria in **Given–When–Then** format for both valid flows and denied, disconnected, and error flows.
4. Build a traceability matrix linking **purpose → data → policy → control → test → evidence → owner**.
5. Evaluate critical control areas: minimization, consent, access control, API/search, logging, SDKs, retention/deletion, data subject rights, and third-party sharing.
6. Define a **release gate**, exception handling, and re-verification after changes without claiming absolute safety from a few isolated tests.

## 2. How acceptance criteria differ from requirements, test cases, and compliance conclusions

| Concept | Core question | Illustrative example |
| --- | --- | --- |
| **Privacy requirement** | What must be protected or fulfilled? | Only collect data strictly needed for appointment booking. |
| **Acceptance criterion** | What can be observed to decide whether the requirement is met? | The booking payload contains no GPS location, contacts, or date of birth when they do not serve the purpose. |
| **Test case** | Which specific steps and data are used to test? | Submit a request using a test account, capture authorized network traffic, and inspect requests sent to the backend and SDK. |
| **Test evidence** | What proof exists of the actual result? | Schema check output, redacted sample request, test report, build version. |
| **Residual risk** | What risk remains after passing the verified criteria? | Another SDK might update its auto-collection behavior in a future version. |
| **Release decision** | Who approves the release, on what basis, and under what remaining conditions? | The owner confirms mandatory criteria pass and all exceptions are approved per process. |
| **Legal compliance assessment** | To what extent are obligations and exceptions under applicable regulations met? | A specialized team reviews the lawful basis, notices, data rights, and market-specific requirements. |

**Passing technical tests does not automatically prove compliance with all legal regulations.** Deadlines for fulfilling rights, categories of data that must be retained, consent requirements, or impact assessment standards can vary by country, industry, age group, purpose, and organizational role. Acceptance criteria must be designed **from defined and approved policies**, rather than assuming a single legal value and applying it across the entire product.

## 3. Characteristics of a good acceptance criterion

A good privacy acceptance criterion should have:

- **Specific purpose:** states why a piece of data or behavior is allowed or disallowed.
- **Clear scope:** which features, services, environments, tenants, roles, UI channels, APIs, SDKs, exports, and data recipients are in scope.
- **Reproducible conditions:** account state, user choices, simulated age/permission group, network failures, input data, and relevant configuration.
- **Observable outcome:** which data appears or does not appear, which permissions are blocked, which system processes the request, and which state is persisted.
- **Pass/fail criteria:** not merely "reviewed"; if there is a measurable threshold, it must reference a policy source and unit of measurement.
- **Evidence and accountability:** requires redacted test logs, reports, configurations, verifier, and build version.
- **Negative cases:** tests unauthorized users, unconsented states, expired tokens, tampered requests, or unexpected copies.
- **Risk linkage:** identifies the privacy threat or impact that the criterion prevents or mitigates.

Comparison:

| Weak criterion | Verifiable criterion |
| --- | --- |
| "The application protects PII well." | "The profile API only returns role-allowlisted fields; testing with a user in another tenant returns neither the profile nor metadata confirming out-of-scope existence." |
| "Does not collect excessive data." | "The booking flow with test data only sends fields in the approved data contract; the gateway, event bus, and SDK do not automatically add location, contact list, or out-of-purpose form fields." |
| "Users can opt out." | "When optional analytics is declined, no analytics events are generated or sent on cold start, foreground, background, or when an offline queue is replayed." |
| "Data will be deleted." | "Valid deletion requests are processed across inventoried stores within the policy-defined timeframe; records that must still be retained have a documented reason, restricted access, and separate retention limit; results are reconciled." |
| "Logs are secure." | "Passwords, tokens, cookies, and sensitive request bodies are not written to application logs, collectors, APM, or exports in tested scenarios; only the request ID and standardized error code are recorded." |

**Note:** A criterion such as "there must be no sensitive data in any log at any time" can be an appropriate design goal, but a few spot samples cannot prove an absolute assertion. Specify **controls at the source**, automated schema checks, testing across multiple data paths, and change-monitoring mechanisms to obtain stronger evidence.

## 4. Building criteria from data flows and risk models

Do not start from an off-the-shelf checklist without knowing what data the feature processes. The appropriate sequence is:

~~~mermaid
flowchart TD
    A[Identify feature and processing purpose] --> B[Inventory data and data paths]
    B --> C[Identify data subjects, recipients, roles, and risks]
    C --> D[Map against applicable policies and obligations]
    D --> E[Select design controls with owners]
    E --> F[Write acceptance criteria with observable outcomes]
    F --> G[Define tests, test data, and evidence]
    G --> H{Meets acceptance conditions?}
    H -- No --> I[Fix, evaluate exception, or block release]
    I --> F
    H -- Yes --> J[Confirm release gate and monitoring plan]
    J --> K[Re-verify on change or incident]
~~~

### 4.1. Modeling a data flow

For each flow, describe:

1. **Data subject:** end users, employees, children, or other relevant individuals.
2. **Purpose:** booking, system operations, authentication, product analytics, or another purpose.
3. **Data elements:** collected fields, derived fields, IDs, metadata, logs, and free-text content.
4. **Source:** forms, mobile SDKs, APIs, devices, partner organizations, or existing data.
5. **Transformations:** normalization, masking, tokenization, aggregation, scoring, profiling.
6. **Destinations:** databases, search indexes, event buses, APM, data warehouses, vendors, and exports.
7. **Authorization:** roles, tenants, field-level permissions, purpose, and consent state where required.
8. **Retention/deletion:** retention trigger timestamps, storage locations, backups/archives, and valid retention holds.
9. **Rights and notification:** how data subjects are informed and how valid requests are handled.

Without mapping the data flow, acceptance criteria can easily test only the frontend while missing copies in logs, queues, or partners.

### 4.2. Maintaining traceability to spot gaps

| Risk ID | Purpose and data | Control ID | AC ID | Test ID | Evidence ID |
| --- | --- | --- | --- | --- | --- |
| R-01 | Collecting contact list outside booking purpose | C-MIN-01: payload allowlist | AC-MIN-01 | T-MIN-01 | EV-SCHEMA-01 |
| R-02 | Analytics running without a valid choice | C-CONS-01: purpose gate | AC-CONS-01 | T-CONS-01 | EV-NET-02 |
| R-03 | User in another tenant sees profiles | C-AUTH-01: server-enforced scope | AC-AUTH-01 | T-AUTH-01 | EV-API-03 |
| R-04 | Personal data persists in debug logs | C-LOG-01: logging allowlist | AC-LOG-01 | T-LOG-01 | EV-LOG-04 |
| R-05 | Vendor export persists beyond purpose | C-LIFE-01: inventory and retention | AC-LIFE-01 | T-LIFE-01 | EV-LIFE-05 |

These IDs are illustrative only. One requirement may need multiple tests, and one test may support multiple criteria. The matrix helps reveal where an objective has a policy but **no control**, a control but **no test**, or tests but **missing evidence**.

## 5. Running example: a simulated booking application

Consider **CareSchedule**, a fictional consultation booking application. Users create accounts to select appointments, receive confirmation notifications, and may **optionally enable usage statistics**. Support staff may only view appointments within their authority; the product analytics team only needs aggregate metrics.

**Assumed specification for learning:**

- The booking function requires an **account identifier**, target time slot, and an appropriate contact channel.
- GPS location, phone contacts, ID document photos, or full health history are not needed for ordinary booking.
- Product analytics is an optional purpose **defined by the organization as relying on appropriate consent in this example**; the initial state does not allow it.
- Support staff have group-scoped permissions and must not search or export all appointments across other groups.
- Data must have retention periods per approved policy; the example does not invent a single statutory period across markets.

All people, accounts, and details in the examples are **synthetic data**. This is not a claim about any specific system or jurisdiction.

### 5.1. Sample feature-level criteria list

| ID | Acceptance condition | Observable passing outcome |
| --- | --- | --- |
| **AC-MIN-01** | Booking creation flow only collects fields serving the defined purpose | Payloads, records, and events contain no fields outside the allowed catalog. |
| **AC-TRANS-01** | Notice provides required information prior to processing as applicable | Test accounts see the right content/version; privacy links work. |
| **AC-CONS-01** | Optional analytics does not run before a valid choice | No analytics events or IDs are sent to optional destinations prior to permission. |
| **AC-CONS-02** | Choice withdrawal is enforced end-to-end | New sends stop; queues and ingestion paths handle events per policy, with evidence. |
| **AC-AUTH-01** | Cannot read data of another tenant/group | APIs, search, exports, and stats do not leak out-of-scope data. |
| **AC-FIELD-01** | Sensitive fields appear only per specific authorization | Not exposed via JSON, filters, sorting, facets, suggestions, or errors. |
| **AC-LOG-01** | Telemetry and logs do not record secrets/PII outside purpose | Logger, collector, APM, and storage destinations verified across test scenarios. |
| **AC-LIFE-01** | Retention and deletion apply to inventoried storage locations | Policy evidence and execution results verified across sources, replicas, and relevant vendors. |
| **AC-RIGHTS-01** | Valid data rights requests are processed per workflow | Requester verification, status tracking, decision, and completion evidence exist. |
| **AC-SHARE-01** | Only approved datasets and recipients receive shared data | Exports/SDKs do not transmit extra fields or destinations outside the data contract. |

The ACs above still need to be **parameterized by endpoint, user, environment, policy version, and test data** for real acceptance; the table serves as the backbone of traceability.

## 6. Writing criteria in Given–When–Then

**Given–When–Then** syntax describes the input state, action, and observable outcome. A good criterion covers both the **happy path** and **negative paths**. For privacy, negative paths are often where critical bugs surface: unauthorized users, lack of consent, non-existent objects, network interruptions, or recently revoked permissions.

### 6.1. Data minimization — allow only necessary fields

~~~gherkin
Feature: Minimal collection during booking
  Scenario: Payload contains no fields outside the data contract
    Given a valid test account in CareSchedule
    And the booking data contract allows only account_ref, slot_ref, contact_channel
    When the account submits a booking request with valid test data
    Then the API accepts and stores only fields serving the defined purpose
    And the event bus and monitoring tools do not add location, contacts, or date of birth
    And schema checks and test records at destinations meet the defined outcome

  Scenario: Client sends extra out-of-scope fields
    Given the same test account and data contract
    When location_gps and contacts_dump are added to the request
    Then the API rejects disallowed fields or strips them per approved design
    And those values are neither stored nor forwarded to logs, queues, SDKs, or analytics stores
~~~

**Decision point:** Whether the API chooses to **reject** or **strip** fields outside the allowlist must be specified upfront; do not write an ambiguous criterion allowing both if they produce different security, audit, or API compatibility consequences. When rejecting, error logs must not print the raw sensitive payload.

### 6.2. Consent — do not process optional purposes without a valid state

~~~gherkin
Feature: Optional product analytics
  Scenario: No valid consent yet
    Given a test account with analytics_preference set to UNKNOWN
    And the SDK is configured not to auto-collect for this purpose before a valid choice
    When the application cold-starts and opens the booking screen
    Then no optional analytics events are sent or queued for sending
    And the essential booking function continues operating under its processing basis

  Scenario: Withdrawing consent while the device is offline
    Given a test account that previously allowed analytics and has optional events in the queue
    When the user withdraws consent and the device later reconnects
    Then the client stops sending blocked events per the withdrawal policy
    And the server verifies trusted state before accepting any batch
    And evidence confirms the outcome at the client, collector, and in-scope destinations
~~~

This is an example for **a purpose determined by policy to rely on consent**. Do not apply this clause blindly to every type of security log or essential operation if it has another properly governed processing basis. For each purpose, the criterion must specify when it takes effect, how previously collected data is handled, SDK state, and offline queues.

### 6.3. Access control — enforce limits across all computations

~~~gherkin
Feature: Cross-tenant data protection
  Scenario: Accessing a record outside the tenant
    Given user-A has permissions only in tenant-A
    And ticket-B belongs only to tenant-B
    When user-A calls read, search, or export APIs for ticket-B
    Then no ticket-B data is returned
    And totals, facets, autocomplete, and error messages do not reveal out-of-scope resources
    And no side effects or exports occur outside the granted scope

  Scenario: Permission revoked after data is cached
    Given user-A was previously allowed to view ticket-X
    And search results for ticket-X were cached
    When user-A's permission is revoked
    Then subsequent requests obey current permissions
    And caches and indexes do not serve prohibited data per the revocation policy
~~~

It is **not enough** to omit out-of-scope rows from the items array: totals, scores, facets, suggestions, cursors, errors, and caches can also leak existence or attributes.

### 6.4. Data subject rights — test unauthorized requesters too

~~~gherkin
Feature: Handling data access requests
  Scenario: Valid request within authorized scope
    Given a test data subject verified per the approved process
    When they request a copy of data within the scope provided by policy
    Then the system records a request ID and intake timestamp
    And aggregates data only from approved in-scope sources
    And delivers the result securely within the applicable policy deadline
    And maintains evidence of processing and status for each involved source

  Scenario: Unauthorized person requests someone else's data
    Given requester-A does not validly represent user-B
    When requester-A requests a copy of user-B's profile
    Then the system neither discloses content nor gives out-of-scope confirmation
    And records minimal audit metadata for handling the attempt
~~~

Do not hardcode a specific number of days to resolve requests in acceptance criteria without an **applicable policy and legal source**. You can reference `rights_policy_version` and `deadline_rule_id` in the test system, then verify the deadline against the rule appropriate to each request.

## 7. Criteria set across the personal data lifecycle

### 7.1. Before collection: purpose and transparency

**Criteria to consider:**

- Each data field has a **purpose ID**, usage description, and owner; fields without a purpose must not be added to the product merely for convenience.
- Notices match **actual processing practices**, including telemetry, SDKs, recipients, retention periods, and relevant rights.
- When processing requires user choice, the interface enables genuine action, does not pre-enable options contrary to policy, and avoids deceptive design.
- When purposes or recipients change materially, the system identifies when a new assessment/notice/choice is needed; change versions are managed.

**Evidence:** field catalog, data flow map, notice screens and tested release build, choice configuration, SDK/network observations, and owner sign-off.

### 7.2. Collection and storage: data minimization

- The server accepts only allowed fields and data types; it does not arbitrarily accept objects with new metadata.
- Passwords, OTPs, tokens, and out-of-purpose sensitive content are not written to URLs, logs, or telemetry.
- Required fields are distinguished from optional fields; flows missing optional fields are tested.
- Controls prevent free-text entry of out-of-policy data into metadata, tags, error messages, or analytics events.
- Where pseudonymization is needed, mapping mechanisms, lifecycle, and linkability are managed; **hashes/tokens are not automatically anonymous data**.

**Evidence:** schema tests, API contracts, redacted logs/traces, diff between expected and actual payloads, and storage inspection results.

### 7.3. Use: purpose limitation and access control

- Every endpoint enforces **authentication** and **authorization** for the right object, data field, tenant, and purpose.
- Filters/search do not disclose out-of-scope records via totals, facets, suggestions, sorting, or exploitable response differences.
- Background jobs, service accounts, and analytics queries have dedicated least-privilege roles, not global admin rights by default.
- Permissions are not bypassed at the cache, export, semantic/vector search, or downstream API layer.
- Disabled or withdrawn optional purposes stop receiving data via SDKs, queues, or pipelines.

**Evidence:** multi-role authorization tests, cross-tenant checks, request path traces, cache checks, and negative query results.

### 7.4. Sharing: recipients and data boundaries

- The list of exporters, webhooks, SDKs, and vendors matches the approved data flow.
- Only fields necessary for the **approved purpose** are sent; export paths do not exceed the caller's scope.
- Processor configurations, processing regions, access controls, and retention are verified within auditable scope.
- Shared data has protections in transit and mechanisms to handle related requests per each party's responsibilities.
- Statistical outputs are assessed for inference risk, especially small groups and overlapping queries.

**Evidence:** egress inventory, network destinations, data contracts, export tests, vendor configurations, and required approvals.

### 7.5. Retention and deletion: not just deleting the main table

- A retention policy exists **by data category and purpose**, including the event that starts the retention clock.
- Expiration or valid deletion requests are executed across **in-scope** stores and copies, such as DBs, search indexes, caches, object storage, analytics, vendors, and exports.
- Backups and legally required archives have restore controls, read permissions, expiration workflows, and procedures to reapply requests after restore.
- Exceptions for security, investigation, or legal obligations record the **reason, restricted usage rights, and review period/condition**, and are not used to continue expired purposes.
- Reconciliation evidence exists, not just a UI "deleted successfully" message.

**Evidence:** retention policy version, deletion job results, recipient manifests, reconciliation reports, and restore/non-resurrection tests.

### 7.6. Monitoring and incident handling

- Log pipelines, APM, error reports, and alerts do not automatically capture credentials or out-of-purpose sensitive payloads.
- Log level changes, new SDKs, or new exporters must be tested and monitored.
- A process exists for logging personal data incidents, preserving evidence, scoping investigation access, and tracking a timeline separating **occurrence – detection – confirmation – action**.
- Notification decisions and timelines are evaluated under **applicable regulations and roles**, without hardcoding an assumed legal formula for every incident.

**Evidence:** log tests, schemas, dashboard/export permissions, response playbooks, tabletop exercises, and appropriately authorized decision records.

## 8. Boundaries and edge cases requiring acceptance

A system may pass normal user flows yet fail immediately when **errors, state transitions, or privilege misuse** occur. Therefore, test at least these categories:

| Boundary group | Test scenario | What must be proven |
| --- | --- | --- |
| **Undefined state** | Consent UNKNOWN, user has not chosen, policy service temporarily fails | Consent-dependent purposes do not auto-enable; essential services follow their separate policy. |
| **State change** | Consent withdrawn, role changed, permission revoked, contract ended | New flows and caches do not use stale state beyond allowed scope. |
| **Offline and retry** | Mobile queue accumulates events and network later recovers | Blocked data is not replayed; server re-verifies trusted state. |
| **Shared device** | User A logs out, user B logs in | A's telemetry or personal cache is not misattributed to B. |
| **Tenant switching** | Altering tenant ID in request, filter, or cursor | Server uses only authenticated/authorized tenant; no out-of-scope leak. |
| **Small groups** | Report contains one person; two queries differ by exactly one person | No personal information inferred beyond statistical policy. |
| **System errors** | Exceptions, debug flags, trace sampling, network timeouts | Logs/SDKs do not record raw request bodies, secrets, or private info. |
| **Data restore** | Restoring from a snapshot containing pre-deletion records | Deleted data is not restored as active records contrary to policy. |
| **Upgrades** | New SDK, API schema, search mapping, feature flag | No unreviewed fields or destinations appear. |
| **Children and sensitive data** | Representative consent unverified or expired | Conditional flows are blocked; authority and child's rights verified per policy. |
| **Fraudulent requests** | User A requests download or deletion of B's profile | B's data is neither disclosed nor altered; appropriate audit logged. |

These cases must be included in test fixtures and acceptance conditions for relevant features. Not every feature needs every test case, but **excluding a risk category** requires a documented rationale.

## 9. Specific criteria for children, sensitive data, and impact assessments

A product processing children's data or sensitive data needs acceptance criteria for **age/permission groups, authorized representatives, sharing restrictions, and special data categories**. Do not assume a single age threshold across all countries or services.

Examples:

- **AC-CHILD-01:** When a policy-defined purpose requires verified representative consent, **unknown/pending verification/withdrawn** states do not allow that purpose to process data.
- **AC-CHILD-02:** A representative who no longer holds authority or is in a dispute does not automatically get to view a child's private content; requests follow an authorized workflow under safe conditions.
- **AC-SENS-01:** Analytics flows and logs contain no diagnoses, private content, precise location, or sensitive fields that do not serve an approved purpose.
- **AC-DPIA-01:** If initial screening determines processing falls within the scope requiring a privacy impact assessment under applicable policy/law, the feature does not pass the release gate before the assessment and mandatory actions are approved.

**Consent should not be used to justify excessive collection.** Even with a valid choice, purpose limits, data minimization, recipients, and security controls still require independent acceptance.

## 10. Acceptance evidence: what it proves and how to protect it

A criterion must not be marked **PASS** simply because a developer says "fixed." Define the **evidence type**, observation scope, verifier, and confidence level. Nor must testing create new leaks by putting real personal information into screenshots or test reports.

| Evidence type | Used to verify | Common limitations |
| --- | --- | --- |
| **Test runner report** | Given–When–Then cases pass/fail on a specific build | Only proves executed cases; depends on fixtures and environment. |
| **Schema/contract validation** | Allowed fields and data types in payloads | Does not by itself prove SDKs or other channels are not collecting. |
| **Redacted API response** | Row/field permissions, error states, and endpoints | Can miss caches, exports, and background flows. |
| **Authorized network capture with synthetic data** | Destinations, timing, payloads within observed scope | May miss delayed batches, unpermitted TLS interception, or server-side data. |
| **Logger/SDK/vendor configuration** | Auto-capture, field filtering, retention, and exporters | Configuration does not always reflect actual runtime behavior. |
| **Deletion reconciliation log** | Stores processed, timestamps, outcomes, and exceptions | May not cover external exports outside the system. |
| **Test UI screenshots** | Notices, choices, permission flows, and displayed state | Correct UI does not prove backend enforcement. |
| **Approval minutes and risk review** | Who accepted conditions and residual risks | Does not replace technical testing. |

### 10.1. Metadata to attach to evidence

A minimal evidence package should include:

~~~json
{
  "acceptance_criterion_id": "AC-CONS-02",
  "test_case_id": "T-CONS-02",
  "result": "PASS",
  "build_id": "careschedule-test-2026-11",
  "environment": "controlled-test",
  "policy_version": "privacy-policy-example-v3",
  "test_data_set": "synthetic-fixture-01",
  "tested_at": "2026-11-30T03:00:00Z",
  "evidence_refs": ["EV-NET-02", "EV-BACKEND-02"],
  "reviewer_role": "privacy-test-reviewer",
  "limitations": "Excludes other SDKs enabled via remote configuration"
}
~~~

This is **synthetic data**, not a real test report. Record application version, feature flag settings, SDK versions, permission conditions, and scope. When a criterion is only partially tested, the result must be **PARTIAL / NOT_VERIFIED** or the equivalent process status—never falsified as PASS.

### 10.2. Test data and evidence access control

- Use **simulated accounts, test identifiers, and synthetic data** to test paths.
- Never put real passwords, tokens, customer profiles, or real children's data into test logs, screenshots, or tickets.
- Store evidence in a location with appropriate access control, retention period, deletion process, and access history.
- When investigating production records is unavoidable, operate within approved scope using minimized extracts; do not bulk-download real data to personal development environments.
- Clearly note which evidence is only a **point-in-time sample** and does not prove continuous compliance across all states.

## 11. Example of automated validation against a data contract

The following plain TypeScript snippet illustrates an input validation layer **before queueing or forwarding an optional analytics event**. It demonstrates properties testable via unit tests, not a replacement for authorization, SDK configuration, auditing, and end-to-end checks.

~~~typescript
type AnalyticsDecision = "UNKNOWN" | "DENIED" | "GRANTED" | "WITHDRAWN";

const allowedEventFields = new Set([
  "event_name",
  "screen",
  "duration_bucket",
  "schema_version",
]);

const allowedScreens = new Set(["HOME", "CALENDAR", "SETTINGS"]);
const allowedBuckets = new Set(["0-499ms", "500-999ms", "1000ms+"]);

type AnalyticsEvent = {
  event_name: string;
  screen: string;
  duration_bucket: string;
  schema_version: number;
};

function mayQueueOptionalAnalytics(
  decision: AnalyticsDecision,
  fields: Record<string, unknown>
): fields is AnalyticsEvent {
  // This illustrative purpose only processes based on valid active consent.
  if (decision !== "GRANTED") return false;
  if (Object.keys(fields).some((key) => !allowedEventFields.has(key))) {
    return false;
  }
  if (fields.event_name !== "screen_rendered") return false;
  if (typeof fields.screen !== "string" ||
      !allowedScreens.has(fields.screen)) return false;
  if (typeof fields.duration_bucket !== "string" ||
      !allowedBuckets.has(fields.duration_bucket)) return false;
  return fields.schema_version === 1;
}

const safeEvent = {
  event_name: "screen_rendered",
  screen: "CALENDAR",
  duration_bucket: "500-999ms",
  schema_version: 1,
};

const unsafeEvent = {
  ...safeEvent,
  email: "synthetic@example.test",
};

console.assert(mayQueueOptionalAnalytics("UNKNOWN", safeEvent) === false);
console.assert(mayQueueOptionalAnalytics("DENIED", safeEvent) === false);
console.assert(mayQueueOptionalAnalytics("GRANTED", safeEvent) === true);
console.assert(mayQueueOptionalAnalytics("WITHDRAWN", safeEvent) === false);
console.assert(mayQueueOptionalAnalytics("GRANTED", unsafeEvent) === false);
~~~

**Explanation and limitations:**

1. Rejecting the **email** field in the example is a criterion specific to the analytics schema; it does not mean email is forbidden for all business operations.
2. The field list must be governed by purpose, not arbitrarily expanded just because the analytics vendor supports many parameters.
3. The **GRANTED** decision must originate from a trusted, currently valid state, not merely a client-asserted string.
4. A wrapper does not stop an SDK from auto-collecting data before this function is called; native startup, network traffic, and backend paths must be checked.
5. You must verify data **is not enqueued** when unpermitted, as well as handle pending queues and revocation per policy.
6. **console.assert** here only illustrates the test idea; in real projects use a test runner, assertions that throw on failure, result checks, and reports tagged with build ID.

### 11.1. From unit tests to end-to-end

| Test layer | What it verifies | What remains unproven if testing only this layer |
| --- | --- | --- |
| Validation function unit tests | Decision gate, schema, enum values, negative cases | Whether actual SDKs and backend comply |
| API/queue integration tests | Input/output fields, permissions, retries, event bus, server state | SDKs initializing or sending directly outside the pipeline |
| Vendor contract tests | Fields/endpoints, schema changes, and mappings | Actual retention and exports without inspection rights |
| App end-to-end tests | Cold start, opt-out, offline, logout, and network flows | Every scenario across every device, OS, and version |
| Post-deployment checks | Runtime configuration, sample events, production permissions | Absolute guarantee that bad data will never occur in the future |

**Both static and dynamic checks are needed.** A passing unit test does not replace verifying the full data flow, especially when SDKs, background jobs, or external vendors are involved.

## 12. Acceptance rules at CI/CD and release gate

There is no single threshold for every product. Organizations should define **mandatory criterion categories, approval authorities, finding classifications, and exception policies** based on risk.

### 12.1. Result statuses

| Status | Meaning |
| --- | --- |
| **PASS** | All conditions verified within the defined scope and evidence meets expectations. |
| **FAIL** | Violation of expected outcome observed; must be fixed or handled per process. |
| **BLOCKED** | Test cannot run due to environment, tooling, or test data dependencies; cannot count as passing. |
| **NOT_VERIFIED** | Insufficient evidence for part or all of the scope. |
| **NOT_APPLICABLE** | Documented decision explaining why the criterion does not apply to this feature. |
| **EXCEPTION_APPROVED** | Exception approved per authority, scope, duration, and mitigations; not synonymous with PASS. |

For example, an organization may define a **stop-ship** condition when the system sends data to a vendor outside purpose, unauthorized users can read profiles, or a mandatory children's data criterion is unmet. Actual priority depends on data type, exploitability, impact scope, and applicable obligations.

### 12.2. Illustrative release gate

~~~mermaid
flowchart TD
    A[Build and data-flow inventory] --> B[Run automated tests and configuration checks]
    B --> C[Reconcile AC coverage and evidence]
    C --> D{Critical FAIL or unverified mandatory AC?}
    D -- Yes --> E[Block release; assign fix and re-test]
    E --> B
    D -- No --> F[Review residual risks and exceptions]
    F --> G{Approved with proper authority?}
    G -- No --> E
    G -- Yes --> H[Approve release, version and store evidence]
    H --> I[Monitor runtime and re-test on changes]
~~~

**Do not turn EXCEPTION_APPROVED into an automatic way to ignore bugs.** Exceptions require: rationale, scope, impact level, owner, approver, compensating controls, review deadline, and conditions for halting processing if risk increases. A finding involving a mandatory obligation cannot be unlawfully "accepted" via an internal checkbox.

### 12.3. Changes that trigger re-verification

- Adding new fields to forms, APIs, data warehouses, or logs.
- Changing processing purposes, notices, consent flows, role permissions, or sharing rules.
- Integrating a new SDK/vendor, changing endpoints, updating SDK versions, or enabling auto-collection.
- Modifying search/filters, aggregations, exports, caches, or search indexes.
- Changing retention, backup, restore, deletion rules, or data rights handling.
- Changing target markets, user groups, age brackets, or served countries.
- Following a leak incident, vulnerability discovery, or impact assessment that surfaces new requirements.

## 13. Work organization: who is accountable for each criterion?

Privacy acceptance criteria are a shared responsibility with clear assignments. **Do not hand everything over to QA**, because QA cannot unilaterally decide whether a processing purpose has a valid basis or whether an exception is acceptable.

| Role | Typical responsibilities |
| --- | --- |
| **Product owner** | Confirms purpose, product behavior, essential vs. optional features, and impact of refusal. |
| **Privacy/legal owner** | Defines obligations, policies, data rights requirements, approval authority, and impact assessment conditions. |
| **Data owner / data steward** | Inventories fields, data contracts, sharing scope, data classification, and retention. |
| **Engineering** | Implements controls across APIs, SDKs, pipelines, caches, storage, and observability tools. |
| **Security** | Reviews access control, secrets, auditing, log leaks, threats, and incident response. |
| **QA / test engineer** | Translates ACs into test cases, runs tests, collects evidence, tracks regressions and coverage. |
| **Operations / SRE** | Verifies runtime, configuration, retention jobs, backups, logs, alerts, and operational conditions. |
| **Release approver** | Weighs evidence, findings, exceptions, and makes decisions within delegated authority. |

A criterion should have **one lead accountable for the outcome**, though multiple people may verify individual pieces of evidence. For instance, the right to erasure spans backend, vendors, retention, and legal; a single UI screenshot saying "deleted" is insufficient for one team alone to conclude compliance.

## 14. Complete acceptance matrix for a release

The table below is an **illustrative example of organizing evidence** for CareSchedule, not real test results.

| AC ID | What is checked | Primary test cases | Expected evidence | Gate |
| --- | --- | --- | --- | --- |
| AC-MIN-01 | Booking payload contains only approved fields | Schema tests, extra-field requests, queue/log checks | EV-SCHEMA, EV-NET, EV-STORE | Mandatory |
| AC-TRANS-01 | Notice matches purpose/version | UI and content review, notice-unread case | EV-UI, NOTICE-VERSION | Mandatory per policy |
| AC-CONS-01 | Analytics blocked when UNKNOWN/DENIED | Cold start, background, network capture | EV-SDK, EV-NET, EV-VENDOR | Mandatory if purpose relies on consent |
| AC-CONS-02 | Withdrawal stops optional pipeline | Offline queue, server sync, retry | EV-QUEUE, EV-INGEST | Mandatory if purpose relies on consent |
| AC-AUTH-01 | Scope matches role and tenant | API, cache, search, export, unauthorized object tests | EV-AUTH, EV-SEARCH | Mandatory |
| AC-FIELD-01 | No leakage via filter/count/facet | Negative queries, facets, suggestions, cursors | EV-INFERENCE | Risk-dependent, usually critical |
| AC-LOG-01 | No secrets or unnecessary payloads recorded | Crashes, API errors, debug, APM traces | EV-LOG, EV-APM | Mandatory for secrets |
| AC-LIFE-01 | Retention/deletion policies operate | Jobs, backup restore, vendor reconciliation | EV-RETENTION, EV-DELETE | Mandatory per scope |
| AC-RIGHTS-01 | Rights fulfilled with appropriate verification | Valid and spoofed requests | EV-REQUEST, EV-AUDIT | Mandatory per regulation |
| AC-SHARE-01 | Shared only with approved destinations | Egress, exports, vendor config | EV-DESTINATION | Mandatory |

**How to read the gate:** "Mandatory per policy" is meaningful only once the policy and requirements are concretely defined. If a feature **does not process analytics**, analytics ACs may be confirmed as NOT_APPLICABLE with justification; do not fabricate a test run or falsely mark PASS.

## 15. Common mistakes and how to avoid them

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Writing only "compliant with privacy law" | Untestable and may mask unanalyzed obligations | Translate into measurable conditions tied to policy ID and applicable market. |
| Testing only a consent screen | SDKs or backend still collect data before/outside the UI | Test cold start, offline, vendors, queues, and ingestion. |
| Checking only API data return | Search counts, facets, caches, and exports still leak info | Test permissions across all outputs and computations leading to outputs. |
| Checking deletion only in primary database | Search indexes, backups, or vendors still retain copies | Reconcile data inventory and deletion paths cross-system. |
| Calling hashes/tokens anonymization | Linkability or re-identification risk remains | Evaluate data in context with an identification risk model. |
| Treating passing unit tests as sufficient | Actual SDK/runtime behavior may differ from tested code | Combine unit, integration, E2E, config, and destination evidence. |
| Using real customer data for negative tests | Creates new exposure risks and impacts real individuals | Use synthetic data, test accounts, and authorized scopes. |
| Picking arbitrary legal thresholds | Wrong deadlines/conditions for a specific market | Source from approved policy with owner and version. |
| Marking FAIL as "accepted" without process | Unmanaged risk and unsubstantiated release | Separate PASS, FAIL, NOT_VERIFIED, and properly authorized exceptions. |
| Skipping re-tests after SDK updates | Auto-capture or new endpoints alter the data flow | Regression tests and runtime monitoring after changes. |
| Evidence consists of screenshots with real PII or tokens | Creates additional sensitive copies in tickets and reports | Use synthetic fixtures, redact properly, and access-controlled evidence stores. |

## 16. Applied exercises

### Scenario A — A criterion that sounds good but cannot be tested

A product owner writes: "The application must be comprehensively secure and never violate privacy."

**Question:** Rewrite at least three testable acceptance criteria for the booking flow.

**Hint:** (1) Accept/store only approved fields and reject/strip excess fields; (2) users outside the tenant cannot read or infer record existence; (3) logs and traces contain no tokens or sensitive payloads across test flows. Each criterion needs scope, tests, and evidence.

### Scenario B — Analytics off yet network requests still occur

QA tests the DENIED state; the UI shows analytics is off. Upon restarting the app, an SDK sends an `app_open` event with an installation ID to the vendor.

**Question:** Can AC-CONS-01 be marked PASS because the frontend is right?

**Hint:** No. Analyze which purpose and policy apply to that event/SDK. If it is blocked optional analytics, the test fails; configure collection at the source and re-test via network/destinations. Do not assume every request to a vendor is unlawful without checking purpose and data, but never trust the UI alone.

### Scenario C — User deletes account

An API returns HTTP 200 and the UI says "deleted," yet the test user still appears in search results and a CSV exported last week.

**Question:** Which test cases are missing and how should the result be recorded?

**Hint:** Missing reconciliation of the index and exported copies under processing responsibilities. Record FAIL or NOT_VERIFIED for unmet scope; do not mark PASS from HTTP 200. Review policy and obligations to determine deletion/restriction measures for each copy.

### Scenario D — Read access revoked after cache population

An employee could previously view records while in group A. After moving to group B, the cache still returns group A records.

**Question:** How should the acceptance criterion be updated and what points need testing?

**Hint:** Add a post-permission-change condition: new requests must enforce current scope; test APIs, cache keys/invalidation, search, exports, and background services. Evidence must cover before/after permissions, responses, and minimized records.

### Scenario E — New feature for children

A learning app adds optional behavioral analytics for children. Engineering puts in a single "parent consents" checkbox without checking the representative or applicable conditions.

**Question:** Which ACs must be added?

**Hint:** Policy defining when whose consent is required, appropriate authority verification, UNKNOWN/PENDING states, purpose-separated choices, withdrawal across SDK/queue/backend, notices tested for children and representatives, and workflows for role or age changes. Do not use a universal age threshold.

## 17. Pre-acceptance readiness checklist

Before submitting a release for approval, the team can self-check:

- [ ] Updated list of purposes, data fields, owners, sources, and destinations exists for the upcoming release version.
- [ ] Identified policy/regulatory basis and reference IDs exist for ACs with legal requirements.
- [ ] ACs are phrased in terms of **inputs – behavior – observable outcomes – pass conditions – evidence**.
- [ ] Negative cases exist for missing permissions, wrong tenant, unconsented states, withdrawal, and system errors.
- [ ] Non-UI data channels reviewed: SDKs, APIs, search indexes, queues, logs, APM, backups, and exports.
- [ ] Test data is synthetic, creating no unnecessary copies of real personal records.
- [ ] Tests cover data minimization, notices/choices where applicable, purpose limitation, and authorization.
- [ ] Tests cover data subject rights, retention, deletion, backup/restore, and vendors within relevant scope.
- [ ] ACs involving children or sensitive data are verified against dedicated policies.
- [ ] PASS/FAIL/BLOCKED/NOT_VERIFIED/NOT_APPLICABLE statuses are explicit; never use "checked" in place of PASS.
- [ ] Evidence is tagged with build, environment, policy version, test data, and scope limitations.
- [ ] Open findings are triaged, assigned owners, remediated, or covered by valid, properly authorized exceptions.
- [ ] Release approver has sufficient evidence to decide, not relying solely on overall test pass rate.
- [ ] Monitoring signals and triggers for post-release **regression privacy testing** are defined.

## 18. Self-check questions

1. Why is "the product protects personal data" not yet a privacy acceptance criterion?
2. Is a PASS criterion when the frontend hides PII enough to conclude APIs, queues, logs, and SDKs leak no PII?
3. What is the difference between a **test case** and **test evidence**?
4. When relying on consent for optional analytics, which states must be tested besides GRANTED?
5. Why does an API returning only totals, facets, or autocomplete still require authorization and inference checks?
6. A deletion request succeeded only in the primary DB. What steps still need verification?
7. When can NOT_APPLICABLE be marked, and why must it not be replaced by PASS?
8. If a legal requirement has not been clarified for a new market, should you invent a deadline and sign off?
9. Why must a release gate distinguish FAIL, BLOCKED, and approved exceptions?
10. What technical changes can require a previously PASS criterion to be re-tested?

**Suggested answers:**

1. It does not specify conditions, observable behavior, tests, or evidence.
2. No; each processing path in scope must be verified, especially where data is written or copied.
3. A test case describes how to test; evidence consists of results, configurations, and traces proving actual execution.
4. UNKNOWN, DENIED, WITHDRAWN, expired/needs-review states, offline queues, and server batch ingestion.
5. Those outputs can reveal presence, attributes, or small-group information even without returning full profiles.
6. Reconciling search, caches, exports, vendors, backups, retention holds, and policy processing states.
7. When the purpose or component does not exist in scope and a verified rationale exists; PASS is reserved for tested and met requirements.
8. No; clarify applicable law, roles, and approved policy before setting criteria.
9. They represent distinct states of risk and evidence affecting release authorization authority.
10. Adding fields, changing schemas/SDKs/vendors, altering permissions, caches/search, purposes, policies, or deletion flows.

## 19. Key takeaways

**Privacy acceptance criteria turn privacy principles into verifiable, traceable conditions.** They must clarify purpose, data, recipients, permission scope, negative scenarios, observable outcomes, and evidence; they should never be a mere "privacy compliant" checkbox or an unverified assertion lacking test data.

Under **Privacy by Design**, start from processing maps and risks, cross-check approved policies, build criteria for the **entire data lifecycle**, then test with synthetic data across UI, APIs, SDKs, logs, search, backups, and vendors. Mark a criterion PASS only with proper evidence; disclose limitations, address failures, and re-verify whenever the system changes. **Good acceptance does not promise absolute safety; it establishes a trustworthy basis for decisions, monitoring, and continuous improvement.**
