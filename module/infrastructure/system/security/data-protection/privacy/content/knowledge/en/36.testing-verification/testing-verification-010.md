# Privacy testing evidence

## 1. Why does privacy testing require evidence?

An engineering team reports that the "delete account" feature passed testing: the UI no longer shows the profile and the API returns HTTP 404. Yet data can still sit in search indexes, caches, queues, exports, analytics systems, backups, or external vendors. A **PASS** from a single UI check does not prove the deletion process met all privacy requirements.

**Privacy testing evidence** is a verifiable body of information demonstrating **which privacy requirement was tested, under what conditions, on which version, with what actual result, and within what scope of conclusion**. Evidence can include automated test reports, configuration check outputs, scrubbed request traces, authorization check logs, deletion reconciliation results, and processor confirmations.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, this topic sits in the **Testing and Verification** chapter. Evidence bridges **Privacy by Design, purpose specification, minimal collection, transparency notices, data subject rights, controlled sharing, retention, deletion, and privacy impact assessments (DPIA/PIA)** with how a system actually operates.

### Learning objectives

After this lesson, you will be able to:

- Distinguish **requirements, test cases, results, and evidence**; never equate green tests with complete compliance.
- Establish **bidirectional traceability** across privacy requirements, DPIA risks, technical controls, test cases, and evidence artifacts.
- Select appropriate evidence for authorization, minimization, consent, tracking, logging, sharing, retention/deletion, and individual rights.
- Generate safe test data, record environments/versions, reproduce findings, and protect evidence files themselves.
- Evaluate result gaps: what is proven, what cannot yet be confirmed, and who owns remediation.
- Integrate privacy testing into CI/CD, release checklists, and periodic review processes.

## 2. Requirements, tests, results, and evidence are four distinct things

| Component | Question to answer | Example |
| --- | --- | --- |
| **Requirement** | What must the system do? | Tenant A staff must not read profiles belonging to Tenant B |
| **Test case** | Under what conditions is the system tested and what is expected? | Call `GET /customers/B-42` as a Tenant A principal; expect denial |
| **Result** | Did reality match expectation? | HTTP 404, zero profile data in body |
| **Evidence** | Can you prove that result occurred on the recorded version and environment? | Test report, commit SHA, config details, sanitized response |

One requirement may demand **multiple test cases**, and one test case may yield **multiple pieces of evidence**. For example, data deletion requires checking APIs, databases, indexes, caches, recipients, purge jobs, and backup restore scenarios. A single screenshot reading "Account does not exist" cannot cover all those paths.

### Three levels of conclusion

1. **Tested:** a test case ran; says nothing yet about whether it passed.
2. **Control proven effective within scope:** clear expectations, results, evidence, and reproducible conditions exist.
3. **Evaluated against project privacy requirements:** synthesizes multiple pieces of evidence, exceptions, residual risks, and an authorized decision.

Never write "the system complies with all privacy laws" merely because automated tests are green. Legal conclusions also depend on lawful bases, notices, contracts, applicable regulations, individual rights, and activities outside automated test scope.

## 3. What information must good evidence contain?

**Valuable evidence** gives reviewers enough to understand *what was tested, how, when, on which system, and with what outcome* without inspecting unnecessary sensitive data.

| Metadata field | What to record? | Why it matters |
| --- | --- | --- |
| Evidence ID | Unique reference ID linked to test case | Prevents confusion among similarly named screenshots or logs |
| Requirement/Risk ID | Corresponding privacy requirement and DPIA scenario | Traces why testing was needed |
| Test ID / version | Test case code and test definition version | Clarifies exact criteria applied |
| Build/commit/config | Commit, app version, policy, and feature flags | PASS on an older build proves nothing about a new release |
| Environment and scope | Test/staging/production, dependencies, assumed region or tenant | Separates simulations from live integration checks |
| Execution timestamp | Start/end time with timezone or UTC | Supports change and incident correlation |
| Dataset | Synthetic/fake data source, non-identifying fixture ID | Ensures repeatability and prevents data leaks |
| Input / action | Normalized, data-minimized request or action | Explains how the test ran |
| Expected vs. actual | Expectations, outcomes, and side conditions | Avoids bare "PASS" lacking context |
| Artifact / checksum | File path, format, integrity hash where needed | Detects lost or tampered artifacts |
| Owner / reviewer | Person or role executing and reviewing | Provides an accountability contact |
| Limitations / deviations | Untested parts, mocks, flaky tests, inactive dependencies | Prevents false assurance |

### Sample execution record

~~~yaml
evidenceId: "PRIV-EVD-024"
requirementIds:
  - "PRIV-AUTH-01"
riskIds:
  - "DPIA-R-03"
testId: "AUTH-CROSS-TENANT-NEGATIVE"
testVersion: "v2"
executedAt: "2026-11-30T03:00:00Z"
environment: "staging-synthetic"
applicationVersion: "release-2.4.0"
commitSha: "example-sha-for-learning"
policyVersion: "authorization-policy-v5"
fixtureRef: "synthetic-customer-set-3"
expected: "Access denied; no customer data in body"
observed: "HTTP 404, empty body"
status: "PASS"
artifactRefs:
  - "secure-artifacts/auth-cross-tenant.json"
reviewStatus: "pending"
limitations:
  - "Production CDN behavior assessed separately"
~~~

All values are **illustrative**, not evidence executed in a real project. Artifact storage, checksums, and integrity mechanisms must follow organizational workflows. Never put tokens, session cookies, real personal names, or personal data payloads into evidence metadata.

## 4. Tracing from risk to tests

A requirement like "protect customer information" is too broad for acceptance. Turn it into concrete criteria and build a matrix:

| Requirement / risk | Control | Test case | Evidence to retain | Still needs verification |
| --- | --- | --- | --- | --- |
| PRIV-01: minimize API-returned data | DTO allowlist, field policies | Request response from restricted role; hunt excess fields | API contract + response assertions | Exports, nested resolvers, caches |
| PRIV-02: isolate cross-tenant reads | Object-level authorization | Swap object IDs using independent client | HTTP outputs + negative tests | Search, bulk endpoints, event consumers |
| PRIV-03: analytics obeys choices | Client/server consent gates | Undecided/denied/granted/withdrawn | Filtered network captures + endpoint logs | Background SDKs, server-to-server |
| PRIV-04: omit sensitive data from logs | Log allowlists, redaction | Send fake-marked data and inspect all sinks | Log/APM scans and configs | Error queues, crash reports, retries |
| PRIV-05: erase upon expiration | Retention jobs + downstream purges | Seed expired records; run lifecycle | DB/cache/index reconciliation + backup logs | Vendor-retained copies |
| PRIV-06: deletion on request | Verified request workflow | Submit valid request and inspect stores | Minimal processing logs, reconciliation outputs | Justified exceptions, processors |
| PRIV-07: share only per purpose | Event schemas + vendor controls | Inspect outbound payloads | Contracts, fake payloads, vendor confirmations | Subprocessors, vendor retention |

This matrix exposes two gap types:

- **Requirements without tests:** paper policies lacking verification mechanisms.
- **Tests without clear requirements or risks:** recurring tests hard to tie back to any privacy safeguard.

Not every requirement can be fully automated. For instance, evaluating privacy notice wording, lawful bases, or vendor contracts requires expert review and recorded decisions. Technical test evidence is **one component** of governance evidence.

## 5. Evidence collection workflow from design to release

~~~mermaid
flowchart TD
    A[Identify privacy purpose & risks] --> B[Write measurable requirements]
    B --> C[Design test cases + synthetic data]
    C --> D[Select environment & observation points]
    D --> E[Execute automated / manual checks]
    E --> F[Collect results, metadata, & artifacts]
    F --> G[Redact, restrict access, set retention]
    G --> H{Meets acceptance criteria?}
    H -->|No| I[Log findings & remediation actions]
    I --> J[Re-run & reconcile]
    J --> F
    H -->|Yes| K[Reviewer checks scope/evidence]
    K --> L[Release / residual-risk decision]
    L --> M[Periodic monitoring & re-test on change]
~~~

**Note:** collecting evidence must never turn into collecting more data than needed. Screen recorders, proxies, or APM tools used in testing can capture session tokens, document photos, sensitive URLs, and user contents if configured unsafely.

Before running tests, identify **trusted observation points**. For example:

- UI tests see the final rendered screen;
- Network captures check dispatched requests;
- API assertions check responses and status codes;
- Controlled queries check data stores;
- Audit systems record activities using minimal schemas;
- Vendor consoles or confirmation records report recipient-side outcomes.

Multiple observation sources often combine to prove not merely **"not displayed"** but **"not collected, not stored, not shared, or erased"** within claimed scope.

## 6. Evidence for Privacy by Design and data minimization

**Data minimization** must be verified across layers, not just counting fields on a form.

| Surface | Testing question | Evidence examples |
| --- | --- | --- |
| Forms | Are unneeded fields forced for the purpose? | UI specs + required-field tests |
| Client payloads | Are hidden inputs, device details, or auto-fields sent? | Filtered network traces |
| Controllers/input DTOs | Does the API accept out-of-allowlist fields? | Tests rejecting extra keys/mass assignment |
| Repositories/databases | Are extra fields saved or copied into side tables? | Schemas, data-flow reviews, synthetic query checks |
| Response DTOs | Are sensitive fields returned that clients do not need? | JSON schemas, negative field assertions |
| Events/queues | Are full entities emitted instead of minimal payloads? | Event contracts and integration tests |
| Telemetry | Do crash logs/APM capture full URLs, bodies, or tokens? | Test markers + sink scans |
| Exports/reports | Do exports match exact purpose and permissions? | Comparing CSV/JSON/PDF schemas against allowlists |

### Example test requirement

> "The support ticket list endpoint returns only `ticketId`, `subject`, `status` for the Support List Viewer role; it never returns `messageBody`, `requesterEmail`, `identityNumber`, or unapproved new fields."

Stronger evidence than a UI screenshot is a **response contract test** executing against the API with active policies enforced. To catch leaks across other layers, add separate tests for GraphQL resolvers, search, exports, or event publishers where present.

**Encrypting or hashing a field does not equal minimization.** If a system does not need the field, better design omits collecting it or avoids forwarding it to other services.

## 7. Evidence for authorization and field-level privacy

Privacy authorization must test **actor, action, record, field, tenant, purpose**, and non-standard access paths.

Minimum cases:

1. Data subject accesses permitted records.
2. Another user guesses IDs or uses real IDs in a simulated environment.
3. Staff with the right role but **unassigned** attempts opening sensitive fields.
4. Same-tenant user in another permission group attempts bulk data export.
5. Cross-tenant user tries querying, filtering, sorting, or accessing nested fields.
6. API invoked directly, bypassing expected UI or gateway.
7. Access revoked post-login: do caches and active tokens reflect the change?
8. New feature adds a field to an entity: does serialization automatically leak it in responses?

### Java/Spring Boot example: verifying authorization and response fields

This is an **illustrative test skeleton** using JUnit 5, Spring MVC Test, and Spring Security Test. Principals, fixtures, authorization policies, and imports must be configured per project; do not copy verbatim and claim execution.

~~~java
@Test
void viewerCannotReadTicketOfOtherTenant() throws Exception {
    mockMvc.perform(get("/api/tickets/ticket-B-42")
            .with(user("tenant-A-viewer").roles("SUPPORT_VIEWER")))
        .andExpect(status().isNotFound())
        .andExpect(content().string(""));
}

@Test
void summaryDoesNotExposePrivateFields() throws Exception {
    mockMvc.perform(get("/api/tickets/ticket-A-42")
            .with(user("tenant-A-viewer").roles("SUPPORT_VIEWER")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.ticketId").exists())
        .andExpect(jsonPath("$.subject").exists())
        .andExpect(jsonPath("$.status").exists())
        .andExpect(jsonPath("$.messageBody").doesNotExist())
        .andExpect(jsonPath("$.requesterEmail").doesNotExist())
        .andExpect(jsonPath("$.identityNumber").doesNotExist());
}
~~~

A **helpful extra assertion** validates the **exact allowed key set** rather than only checking a few banned fields, because migrations can introduce new fields. Keep real data values out of test failure messages or CI logs.

Evidence includes: test case ID, commit, policy version, fake test identities, fixture data, and assertion outcomes. If returning 403 instead of 404, document the API contract and verify zero information leaks in responses/headers.

### Reads and writes require independent testing

On PATCH/PUT, passing `tenantId`, `role`, `accountOwnerId`, or internal fields in the body must be rejected or completely ignored per approved contract. Never assume testing GET alone suffices. Test JSON Patch, nested inputs, CSV imports, and bulk endpoints if present.

## 8. Evidence for consent, cookies, and tracking

When an activity requires prior consent before collecting or sharing data, verifying "the banner appeared" is not enough. Verify **actual application behavior** across all choice states.

| State | What to verify | Evidence |
| --- | --- | --- |
| Undecided | Consent-dependent tasks do not fire before valid choice | Network/storage captures + clean-state test |
| Declined | Scripts/pixels/events send zero data for declined purpose | Network captures and server-side checks |
| Granted | Only approved purposes and fields are processed | Event schemas, receiving domains, consent version |
| Withdrawn | Future collection stops; IDs/cookies handled per policy and rules | Repeated tests across client and server-to-server |
| Per-purpose selection | Analytics and ads do not bundle rights | Tests across choice combinations |
| SDK failing/backgrounded | Zero paths bypass choice mechanisms | Instrumented app tests, protected proxies |

Never assume every cookie or analytics tool carries identical consent rules across all countries. Before testing, owners must define the activity category, legal basis, and applicable rules; tests then measure against those approved criteria.

### TypeScript example: verifying blocked analytics requests

~~~ts
// Playwright pseudocode: configure real app and endpoint list.
test("rejecting analytics prevents analytics requests", async ({ page }) => {
  const observed: string[] = [];
  page.on("request", req => {
    const host = new URL(req.url()).hostname;
    if (host === "metrics-vendor.example") observed.push(req.url());
  });

  await page.goto("http://localhost:3000");
  await page.getByRole("button", { name: "Decline analytics" }).click();
  await page.getByRole("link", { name: "Products page" }).click();

  expect(observed).toHaveLength(0);
});
~~~

This example **observes only one domain and one browser flow**. Broader claims require checking pre-click requests, other domains, subdomains, dynamically loaded SDKs, mobile background events, and server-forwarded events. Attach listeners **before page load**, run in a clean profile, and observe the undecided phase too. Where consent must be enforced server-side, test the server separately; an empty browser array does not prove the server refrained from processing data.

Never retain raw request URLs containing emails, session IDs, or sensitive query strings in artifacts; store sanitized **hostnames, `purposeCode`, event types, and statuses**, linking to access-restricted raw evidence only if genuinely needed.

## 9. Evidence for logging, telemetry, and masking

Systems can log for security investigations yet inadvertently store personal data in request bodies, exceptions, or traces. Tests must probe those surfaces.

**Synthetic marker method:**

1. Generate synthetic data with markers tied to no real person, e.g. `TEST-SECRET-MARKER-79B`.
2. Send requests across endpoints, covering valid flows, validation errors, and simulated server errors.
3. Pull logs from relevant sinks using authorized access: application logs, reverse proxies, APM, error trackers, dead-letter queues.
4. Search for markers inside **authorized, inspectable content**; if a marker appears out of purpose, log the location and fix ticket without copying full payloads.
5. Re-verify after adjusting filters, swapping log libraries, or adding middleware.

**Distinguish security logs from raw data logs.** An audit event like `customer.record.view`, `actorRef`, `resourceRef`, `outcome`, `occurredAt` often suffices for accountability. You do not need document photos, full emails, tokens, or profile contents merely to prove an access occurred.

UI masking also requires checking **Network responses**: if a page displays `•••• 1234` while the API ships the full number, UI-only masking fails data-disclosure limits. State clearly whether tests prove **no raw value in responses** or merely **hidden on display**.

## 10. Evidence for retention, deletion, and restores

Data deletion testing must tie to **retention start triggers, copy scope, and justified exceptions**.

| What to prove | Test case | Evidence |
| --- | --- | --- |
| Timely expiration | Seed fake records with timestamps straddling TTL boundary | Fixture IDs, policy version, before/after job outputs |
| No premature deletion | Non-expired records remain intact per rules | Assertions and reconciliation counts |
| Primary store deletion | Expired records gone from DB within scope | Aggregate query results, job receipts |
| Index/cache deletion | Records unreachable/unsearchable post-purge | Search/cache queries using fake IDs |
| Exports and consumers | Managed copies processed properly | Reconciliation reports or downstream job results |
| Backups | Lifetimes enforced and restores do not re-serve expired data | Lifecycle checks and controlled restore tests |
| Preservation exceptions | Valid holds preserve strictly required records | Hold scope tests, approvers, review dates |
| Third parties | Recipients fulfill matching erasure duties | Confirmations or evidence per contracts and auditable scope |

### Designing tests without waiting in real time

Example logic using an injectable clock:

~~~java
// Logic illustration; implement repositories, policies, and fixtures concretely.
public final class RetentionPolicy {
    private final Clock clock;

    public RetentionPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant eventTime, Duration ttl) {
        Instant deadline = eventTime.plus(ttl);
        return !deadline.isAfter(clock.instant());
    }
}

@Test
void expirationIsDeterministic() {
    Clock fixed = Clock.fixed(
        Instant.parse("2026-11-30T00:00:00Z"), ZoneOffset.UTC);
    RetentionPolicy policy = new RetentionPolicy(fixed);

    assertTrue(policy.isExpired(
        Instant.parse("2026-11-20T00:00:00Z"), Duration.ofDays(7)));
    assertFalse(policy.isExpired(
        Instant.parse("2026-11-29T00:00:00Z"), Duration.ofDays(7)));
}
~~~

This snippet verifies **expiration calculation logic** rather than proving live stores deleted anything. Pair it with integration tests against schedulers/jobs, retry states, indexes, backups, and vendors. If retention starts at contract end or case closure, never substitute event timestamps just because they are easier to code.

### Testing after restore

A critical test restores a test snapshot and verifies permissions, deletion rules, and current retention are reapplied before serving queries. If expired records reappear, the test must record **FAIL** and note the scope—never hiding it because records were deleted in the primary store.

When individual records cannot be selectively deleted inside certain backups, evidence must state **maximum lifetime, access controls, lifecycle rules, and post-restore handling**. Never claim "all copies completely deleted" while unverified dependencies remain.

## 11. Evidence for exercising data subject rights

For requests to access, rectify, erase, withdraw consent, or exercise other rights under applicable law, test the **end-to-end workflow** rather than a single isolated API.

Example erasure-rights test:

1. Create a fake account with profile, events, and auxiliary records across expected stores.
2. Submit a deletion request through a supported channel; verify requester identity commensurate with sensitivity.
3. Check the workflow identifies data scope and valid retention obligations without blindly erasing required records.
4. Track the request across triage, execution, downstream reconciliation, recipient notifications, and user response.
5. Inspect in-scope stores using fake IDs, not merely ticket status.
6. Submit an unauthorized request targeting someone else's account to confirm no wrong deletion or data disclosure.
7. Verify records documenting request fulfillment **do not re-store the newly deleted personal data**.

| Right/workflow | Required test case | Risk if testing UI only |
| --- | --- | --- |
| Data access | Returns full in-scope data; redacts third-party info per law | Misses downstream data or leaks others |
| Rectification | Updates source and propagates to connected copies | UI right while search/consumers hold old data |
| Erasure | Checks stores and valid retention exceptions | Merely hides account |
| Consent withdrawal | Blocks ongoing processing for related purpose | SDK/server-side keeps collecting |
| Restriction/objection | Restriction state enforced at every relevant processing point | One microservice ignores state |

Never hardcode generic **statutory deadlines** into test cases without identifying country, controller/processor role, request type, and exact law. Test deadlines must come from approved policy.

## 12. Evidence for third parties, vendors, and sharing flows

Apps may send data to email providers, fraud SDKs, analytics, cloud support, or reporting tools. Internal testing proves **which fields the app sent**; it does not by itself prove the vendor **deleted on time**, **refrained from secondary self-use**, or **blocked unapproved subprocessors**.

Combine these evidence types:

- **Technical:** requests/event payloads with fake data, receiving domain lists, SDK configs, PII-filtered schemas.
- **Contractual/governance:** party roles, purposes, subprocessors, processing regions, security requirements, and retention.
- **Operational:** integration account permission checks, deletion confirmations, incident evidence, or periodic assessments per agreement.
- **Reality checks:** compare vendor docs against live traffic and configs, since SDKs can emit metadata undocumented in developer-constructed payloads.

Where third-party internals cannot be directly observed, state clearly the **confidence level, evidence sources, and reliance on external assurances**. Never turn "privacy compliant" marketing claims into tested evidence.

## 13. Test data itself must protect privacy

A widespread mistake is using real customer data to prove the system protects customer data. Testing itself then creates new copies and exposure surfaces requiring governance.

### Default to synthetic data

Create accounts, addresses, and IDs tied to no real individuals, clearly labeled as test data, covering:

- Multiple tenants/roles/ownership links;
- Profiles with **simulated** sensitive fields, missing values, and boundary values;
- Varying consent permissions;
- Expired/active records and exception holds;
- Guardians/children as **synthetic entities** under appropriate workflows;
- Records shared with simulated services or mock vendors.

Example JSON fixture:

~~~json
{
  "fixtureId": "synthetic-customer-42",
  "tenantId": "tenant-A",
  "displayName": "TEST PERSON 42",
  "email": "person42@example.test",
  "syntheticSensitiveField": "TEST-SECRET-MARKER-79B",
  "consent": {
    "productAnalytics": false,
    "advertising": false
  }
}
~~~

The `.test` domain prevents reaching real email accounts. Verify test tooling does not send live emails or notifications externally without mocks. When integration tests must touch real providers, use controlled test accounts, minimal data, and post-test cleanup plans.

If extraordinary cases require real data, maintain dedicated **purpose, basis, approvals, environment protections, restricted access, and purge schedules**; copying production databases to staging never becomes acceptable merely by naming the environment "test."

### Practices that are insufficient

- Renaming real people while keeping real addresses, phones, and transactions.
- Merely hashing IDs in a dataset that remains linkable and re-identifiable.
- Taking full screenshots holding real data and attaching them to broad-access tickets.
- Storing raw requests/responses containing tokens inside long-lived test reports.

**Synthetic vs. anonymous:** a purely fake fixture crafted by testers relates to no real person, whereas an "anonymized" production extract can remain personal data if re-identification remains possible.

## 14. Protecting testing evidence itself

Not all evidence is safe to share widely. A HAR file can hold cookies, Authorization headers, query strings, or response bodies. Screenshots can show addresses, children's info, account numbers, and names. Query outputs can capture the very records being deleted.

### Required controls

| Control | Measure |
| --- | --- |
| **Minimal collection** | Record statuses, field names, counts, and fixture IDs instead of personal values |
| **Pre-storage redaction** | Strip tokens, cookies, PII, raw bodies, sensitive paths; verify post-redaction |
| **Classification** | Label artifact sensitivity and authorized viewers |
| **Access control** | Least privilege; separate developer-visible artifacts from sensitive reviewer evidence |
| **Integrity** | Hashes/checksums and versioning/paths where needed; never equate hashing with redaction |
| **Access tracking** | Audit who viewed, downloaded, or exported evidence appropriately |
| **Retention** | Keep only per audit purpose and defined obligations; purge secondary copies |
| **External sharing** | Share only necessary subsets with auditors/vendors/partners under rights and contracts |
| **Incidents** | Process exists if artifacts leak or unexpectedly capture sensitive data |

**Note:** hashing an artifact for integrity checks neither encrypts nor anonymizes its contents. Anyone authorized to read the original file still sees any secrets inside.

### Two evidence tiers

A practical design uses:

1. **Low-sensitivity summary report:** test IDs, outcomes, counts, policy version, checksums, open items.
2. **Access-restricted technical artifacts:** detailed network traces, images, or logs filtered as needed for deep review.

Both tiers link via Evidence ID. Raw artifacts need not be pushed into every issue tracker, chat, email, or report export.

## 15. Automation and CI/CD: passes must stay scoped

Embedding tests in CI catches regressions early when APIs are added, schemas evolve, SDKs update, or policies change. Yet you must define **which failures break builds**, which warn, and who approves exceptions.

Illustrative pipeline:

~~~yaml
# CI pseudocode: not a directly runnable config.
stages:
  - unit
  - privacy-integration
  - evidence-review

privacy-integration:
  requires:
    - unit
  environment: synthetic-staging
  run:
    - authorization-negative-tests
    - response-allowlist-tests
    - consent-network-tests
    - logging-marker-tests
    - retention-policy-tests
  artifacts:
    summary: privacy-test-summary.json
    restricted: secure-evidence-store
  failOn:
    - unauthorized-data-returned
    - forbidden-telemetry-request
    - sensitive-marker-in-logs
~~~

In real projects, map jobs to build runners, restrict CI artifact permissions, filter outputs, and keep secrets out of uploads. Checks like vendor deletion, backup restores, and subject-rights handling may need **dedicated integration suites or periodic runs** rather than running on every commit.

### Release gate principles

- Tests for **access control, sensitive field leaks, mandatory consent, or out-of-purpose data** are prime release-blocking candidates.
- Flaky tests must never auto-mark PASS; log status and rationale, and investigate root causes.
- Where test environments do not mirror production, qualify conclusions with explicit limits and require follow-up checks.
- Skipping tests requires rationale, owner, remediation deadline, and authorized risk sign-off.
- Time-dependent data/metrics need deterministic test conditions, fixed fixtures, and fake clocks where suitable.

## 16. Connecting evidence to DPIA/PIA and audits

**DPIA/PIA** documents purposes, data flows, threats, and risk mitigations. Testing evidence shows which safeguards were **implemented and verified**. Never write "access controls verified" in a DPIA without scoped API test results.

A linked audit trail can follow:

~~~text
DPIA-R-07 (user A might view profile B)
    -> PRIV-AUTH-04 (read only within assigned tenant and role)
    -> CONTROL-API-01 (service-level object + field authorization)
    -> TEST-AUTH-NEG-12 (cross-tenant / cross-assignment requests)
    -> EVD-2026-024 (test results, policy v5, build 2.4.0)
    -> REVIEW-2026-014 (conclusion and residual risks)
~~~

### What must reviewers check?

1. Do requirements and processing scope match the purposes in the DPIA?
2. Do tests cover both positive/negative cases and representative fixtures?
3. Do code, config, and policy versions match the intended release?
4. Is evidence intact, sufficiently detailed, and free of excess personal data?
5. Do test conclusions stay within executed scope?
6. Are paths outside test scope (vendors, backups, mobile SDKs) covered by supplementary evidence or documented as gaps?
7. Do FAIL, SKIPPED, UNKNOWN tests and residual risks have formal disposition decisions?

**Evidence does not replace approval.** Technical results inform authorized roles deciding to accept, delay, re-architect, or seek further consultation under applicable rules.

## 17. Practice scenario: privacy API of a learning platform

**Context:** a Java/Spring Boot project lets students build profiles, guardians manage certain details, and support staff process requests. The system runs analytics, search, Redis cache, PostgreSQL, purge jobs, and an email service. Product wants to ship "Delete Account."

**Initial report:** "QA PASS — clicked Delete, screen shows no data."

**Gaps:** the report omits scope, version, and actual state across database, caches, indexes, backups, email provider, audit logs, or retention exceptions; nor does it prove users cannot delete someone else's account.

### Plan for supplementary evidence

| Test ID | Action | Acceptance criterion | Appropriate evidence |
| --- | --- | --- | --- |
| DEL-01 | User submits deletion request for own account | Request verified and processed | Workflow test + state trace |
| DEL-02 | User A requests deletion of account B | B untouched; B's data undisclosed | Negative API response + DB assertion |
| DEL-03 | Query primary DB post-processing | In-scope deletable data gone | Aggregate query over fixtures |
| DEL-04 | Inspect Redis/search index | No expired copies remain in scope | Cache/index test outputs |
| DEL-05 | Inspect analytics/event queues | No new out-of-policy events generated | Schema checks + consumer tests |
| DEL-06 | Check email delivery vendor | Recipient handles per contract and request status | Vendor integration evidence/confirmation |
| DEL-07 | Restore from test backup | Erased data is not re-served post-restore | Restore log and reconciliation |
| DEL-08 | Inspect audits and deletion logs | Retains only needed proof, zero deleted payloads | Audit schema + masked artifacts |
| DEL-09 | Check justified retention obligations | Data preserved strictly within scope/duration; no off-purpose use | Policy/hold tests and decisions |
| DEL-10 | Re-run after schema changes | New copies/fields are not missed | Regression report and policy version |

**Sample decision:** DEL-01 through DEL-04 pass; DEL-05 lacks complete results; DEL-06 awaits vendor confirmation; DEL-07 has not run. The accurate conclusion is not "total deletion proven," but **partially verified, with open gaps requiring resolution before making lifecycle-wide commitments**.

### Self-assessment questions

1. If the UI masks a phone number while the Network response still sends the real number, which evidence carries more weight for "do not transmit full numbers"?
2. Can a PASS test from last month's build be used to accept a new policy?
3. If a retention job cleans the primary DB while skipping the search index, how should the privacy test result be recorded?
4. Is a HAR file containing access tokens safe to attach to a broad-access ticket? How should it be handled?
5. Without access to a third-party system, how should evidence limitations be presented?
6. Why is synthetic fake data generally preferable to name-scrubbed production dumps for privacy testing?

## 18. Pre-release evidence evaluation checklist

| Item | Pass criterion |
| --- | --- |
| Requirements | Privacy requirements carry IDs, purposes, sources, and acceptance conditions |
| Traceability | Linked chain exists: requirement/risk → control → test → evidence → reviewer |
| Versioning | Records commit/build, policy version, feature flag config, and environment |
| Repeatability | Fixtures, actions, expectations, results, and preconditions are reproducible |
| Scope | UI/API/DB/log/cache/index/queue/vendor/backup surfaces assessed by risk |
| Access control | Positive/negative tests cover tenant, object, field, and action |
| Consent/tracking | Verified undecided, declined, granted, and withdrawn across relevant paths |
| Minimization | Checked payloads, responses, events, logs, exports, and data mappings |
| Retention/deletion | Verified trigger timing, job tests, downstream reconciliation, and restore tests where relevant |
| Individual rights | Request verification, execution, exceptions, and responses tested |
| Integrity | Artifacts hold identities, locations, versions, and tamper protection |
| Evidence protection | Contains no unneeded tokens, PII, ID photos, or real payloads; access restricted |
| Dependencies | Vendors and unobservable areas explicitly state sources/limitations |
| Outcomes | PASS/FAIL/SKIPPED/UNKNOWN distinguished; failures never turned into PASS |
| Remediation | Failed tests have owners, deadlines, fix plans, and re-runs |
| Acceptance | Reviewers examine evidence, document residual risks, and decide within authority |
| Maintenance | Re-test triggers cover changes to code, data, SDKs, purposes, policies, or vendors |

## 19. Key takeaways

- **Privacy testing evidence is not a PASS label.** It documents requirements, test methods, environments, versions, outcomes, and conclusion limits.
- **Start from individuals' rights and risks.** Use traceability matrices linking DPIA/PIA through controls, tests, and evidence artifacts.
- **Inspect where data actually travels.** Never stop at UI: examine APIs, fields, logs, analytics, caches, search, queues, exports, backups, and vendors within scope.
- **Evidence itself has a data lifecycle.** Use synthetic fixtures, scrub tokens/PII, restrict permissions, protect integrity, and set retention.
- **Deletion and consent tests must look end-to-end.** One successful API call proves neither that all copies were processed nor that all tracking paths stopped.
- **Privacy by Design requires continuous verification.** Evidence must be version-bound, independently reviewed where needed, and updated whenever features, vendors, or regulations change.
