# Data leakage test: testing data leakage by permission, purpose, and lifecycle

A Spring Boot development team builds a multi-tenant appointment management API. Existing functional tests only verify HTTP 200, valid data format, and response time. When a developer adds the `secondaryEmail` field to `CustomerDTO`, the reporting endpoint starts returning that field even though the UI does not display it. During an error test, middleware logs the entire request body and bearer token to APM; a Kafka dead-letter topic retains payloads containing support notes; and the test dataset is restored from a production snapshot and then attached as an artifact in the CI pipeline. No transaction errors occurred, yet data crossed unauthorized boundaries.

**Data leakage testing** is the systematic verification that **data does not appear, is not read, is not disseminated, or does not persist beyond its approved scope** at any point where the actor, purpose, data class, recipient, environment, timing, or lifecycle forbids it. It does not merely search for passwords in source code; it also checks excess fields/rows in APIs, cross-tenant access, error responses, logs, caches, queues, storage, exports, CI artifacts, vendors, and deleted data reappearing.

This lesson belongs to the **Development and testing** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module aims to design data classification and minimization policies from inventory and sensitivity labeling to usage purpose and sharing scope; and to practice masking, collection limitation, retention, deletion, and protecting logs, copies, and test data throughout the lifecycle. Accordingly, a good **Data leakage test** must check **both the absence of prohibited data and the presence of only necessary data** along actual data paths, rather than just reading a security configuration table.

After this lesson, learners can:

- Distinguish **data leakage**, **data breach**, **over-sharing**, **unauthorized processing**, **training/test leakage in ML**, **secret leakage**, and **privacy inference**.
- Identify data sinks worth testing: APIs/bodies/headers, SQL, message keys/values/headers, logs/APM, search/caches, exports, files, cloud buckets, CI/CD, analytics, AI/RAG, and vendors.
- Design **test oracles** based on purpose, classification, approved field/row scope, principal, recipient, time, and retention.
- Use **synthetic fixtures**, fake identifiers, scoped canary markers, and safe test endpoints to detect unauthorized data without replicating production PII.
- Write **positive/negative, unit, contract, integration, authorization, egress, lifecycle, restore, mutation, and regression** tests.
- Detect **mass assignment, IDOR/BOLA, excessive data exposure, cross-tenant leaks, nested field leaks, GraphQL over-fetching, raw error/debug logs, and retry/DLQ reappearance**.
- Test data safety across **test/staging, database snapshots, seeds, backups, CI artifacts, and exception reporting**.
- Build examples in **JUnit 5, Spring Boot MockMvc, database/RLS tests, JSON Schema, YAML policies, SQL, and Mermaid**.
- Report **PASS_FOR_TESTED_SCOPE, PARTIAL, UNKNOWN** evidence instead of claiming all data is safe from a single negative test.
- Create threat models, 100 test cases, incident runbooks, case studies, and acceptance checklists.

> **Safe scope:** Tests use **synthetic data, authorized environments, and organization-controlled destinations**. Do not attempt unauthorized access to real tenants/users; do not send canaries, requests containing PII, or payloads to unapproved external services. Implementation examples are training blueprints; no single tool proves zero leakage everywhere.

## 1. Definition: what does a data leakage test check?

Data leakage occurs when data is **disclosed, copied, processed, or retained in a location, by a party, or for a purpose that is not permitted**, whether due to code bugs, misconfiguration, overly broad permissions, debugging habits, or intentional behavior. Depending on governance and legal definitions, an exposure risk is not necessarily a confirmed breach, yet it remains a control failure requiring remediation.

### 1.1. Four dimensions to test

1. **Who** can access? Actor, role, workload identity, vendor, tenant, operator.
2. **Which data** is permitted? Field paths, record set, classification, linkability.
3. **For what purpose and where**? Purpose, recipient, environment, region, destination.
4. **When and for how long**? Request timing, permission revocation, correction/deletion, retention, backup/restore.

An API returning an email to the authorized customer themselves may be valid; the same email appearing in a company-wide aggregate dashboard may be wrong. Tests must have an **approved scope**, not just an email-detecting regex.

### 1.2. Do not conflate concepts

| Term | Meaning in this lesson |
|---|---|
| Data leakage | Data moves/persists outside permitted scope |
| Data breach | Unauthorized access/disclosure incident evaluated under applicable frameworks |
| Exposure risk | Overly broad path or permission exists without confirmed exploitation evidence |
| Excessive data exposure | Output contains fields/records unnecessary for the consumer |
| Secret leakage | Credentials/tokens/keys enter repos, logs, messages, or artifacts |
| Cross-tenant disclosure | A tenant A user/consumer sees tenant B data |
| Secondary use / purpose creep | Using data for an unapproved purpose |
| Retention leakage | Data remains in copies/logs past its lifetime or restriction policy |
| Inference/disclosure | Deducing sensitive data via aggregates, filters, or quasi-identifiers |
| ML training/test leakage | Information beyond prediction cutoff or from test set leaking into train/validation; can inflate metrics, **distinct from data security focus** |

### 1.3. "No email visible" is not enough

A response might lack an email string yet contain `customerRef`, high-precision timestamps, location, hashes, or embeddings enabling linkage. Tests must check **direct identifiers, secrets, quasi-identifiers, nested fields, and source/recipient policies**.

### 1.4. PASS applies to one boundary, not every boundary

A test proving an endpoint does not return `phoneNumber` for actor X in a sandbox does not prove Kafka DLQ, vendor logs, read replicas, or backups no longer hold that number. Conclusions always carry **environment, identity, data class, version, time, and method**.

## 2. Introductory example: valid request, out-of-scope response

Assume the business purpose is **BOOKING_SUMMARY_VIEW**. The actor is logged in and permitted to view an appointment in their tenant, yet policy allows only:

~~~json
{
  "appointmentRef": "apt-demo-014",
  "status": "CONFIRMED",
  "startDay": "2026-12-01"
}
~~~

Out-of-scope response:

~~~json
{
  "appointmentRef": "apt-demo-014",
  "status": "CONFIRMED",
  "startDay": "2026-12-01",
  "contactEmail": "person.demo@example.test",
  "supportNotes": "Synthetic support detail",
  "customer": {
    "secondaryEmail": "alternate.demo@example.test"
  }
}
~~~

This bug can exist despite HTTP 200, valid schema, and an authenticated user. A **negative field allowlist test** must fail when any path outside `appointmentRef`, `status`, and `startDay` appears. Another endpoint whose approved purpose requires email must have a separate contract.

### 2.1. Check output structure before pattern matching

A regex looking for `@` might catch test emails while missing ID numbers, tokens, base64-encoded fields, or nested properties; it also produces false positives. Verifying **schema/field allowlists, record scope, current authorization, and actual serialized responses** is foundational. DLP scanning is a complementary layer, not a substitute for a test oracle.

### 2.2. Where does the bug occur in the pipeline?

- Repository fetches the full entity.
- Service returns the entity directly.
- Serializer automatically exposes new getters.
- OpenAPI schema diverges from runtime.
- GraphQL resolver returns nested objects exceeding permissions.
- Error handler dumps raw input.
- Observability interceptor copies responses.
- CDN/cache key lacks tenant scope.
- Export endpoint reuses the same DTO without projection.

Therefore, test **multiple boundaries**: data access, service DTOs, HTTP bytes, logs, caches, files, and downstream sinks.

## 3. From threat model to testable assertions

You cannot test thoroughly by "scanning everything." First build a data-flow map and the claims to verify.

~~~mermaid
flowchart TD
    U["User / service actor"] --> G["API gateway"]
    G --> A["Spring Boot authorization"]
    A --> D["Database / read replica"]
    D --> S["DTO projection"]
    S --> R["HTTP / GraphQL / gRPC response"]
    A --> Q["Queue / outbox / retry / DLQ"]
    S --> C["Cache / CDN / search"]
    A --> L["Logs / traces / APM"]
    D --> E["Exports / warehouse / backups"]
    Q --> V["Vendor / notification / analytics"]
    E --> T["Test / staging snapshot"]
    T --> CI["CI artifacts / screenshots"]
    P["Purpose + classification + ACL + retention"] --> A
    P --> S
    P --> Q
    P --> E
    P --> V
    F["Synthetic canary test suite"] --> G
    F --> Q
    F --> E
    F --> CI
    X["Deletion / correction / role revoke"] --> A
    X --> D
    X --> Q
    X --> V
~~~

### 3.1. Trust boundaries and subjects

| Boundary | Sensitive data that can cross | Test oracle |
|---|---|---|
| Client → API | Untrusted tenantRef, mass assignment fields | Server does not grant authority from client input |
| API → database | Full records, cross-tenant joins | Queries follow verified scope |
| Database → response | Raw entity getters | Explicitly approved output fields |
| API → broker | Message key/value/headers | Minimal event contract |
| Failure → logs | Tokens, PII, bodies, stack metadata | No raw sensitive values |
| Worker → vendor | Raw customer profiles | Approved recipient + payload |
| Application → cache/CDN | Responses from another tenant | Scoped cache keys and auth |
| Source → test/staging | Production snapshots | No raw production data by default |
| Test → CI artifacts | Screenshots, DB dumps, reports | Synthetic-only + retention |
| Delete → backup/restore | Old record reappearance | Restore barriers and scope-limited evidence |

### 3.2. Define assertions for each claim

**Claim A:** "Tenant A cannot read record B." Test by switching principals and synthetic records, checking status, response body, caches, aggregates, search, and exports for **each scoped endpoint**.

**Claim B:** "Reports contain no contact PII." Test actual HTTP/CSV/JSON paths, nested fields, headers, and staging artifacts—not just DTO code.

**Claim C:** "Logs store no tokens." Test captures of loggers, exception handlers, APM mock sinks, audits, and retry paths using synthetic secret markers.

**Claim D:** "Deleted data is not served on replay." Test source deletion/version, queue delays, caches, restores, and downstream state; do not infer physical erasure from an empty query.

### 3.3. Test oracle as an independent ground truth

If the same serializer produces the output and supplies the expected fields, a shared bug can cause a false PASS. Approved contracts must come from a **data owner/purpose registry or independently reviewed static test fixtures**, not derived from the changing runtime DTO.

## 4. Classification of leakage paths to test

| Category | Bug example | Primary test |
|---|---|---|
| API authentication | Anonymous call to export | Unauthorized status + no payload |
| Object authorization | IDOR/BOLA on appointmentRef | Cross-record negative cases |
| Property authorization | User modifies role/isAdmin/tenantId | Mass assignment deny |
| Excess fields | GET returns secondaryEmail, notes | Response field allowlist |
| GraphQL nesting | Query resolver exposes children | Field/record policy matrix |
| Search/autocomplete | Snippets contain out-of-scope PII | Index/source ACL |
| File download | Signed URL unbound to owner | Unauthorized download test |
| Bulk export | SELECT * in staging worker | Source/data-flow + artifact tests |
| Database | Reporting role has raw SELECT | Effective privileges + RLS tests |
| Queue | Message key/header contains email | Envelope contract |
| Logs/APM | Exception logs request body | Safe log sink assertion |
| Cache/CDN | Tenant A receives cached B | Cache isolation test |
| CI/dev | Production dump in fixtures | Provenance and secret/PII scanner |
| Analytics/AI | Raw notes sent to RAG/vendor | Egress and source-ACL test |
| Backup/restore | Old data reappears after delete | Reappearance test |
| Audit/metrics | Email in metric label | Metadata-only contract |
| Vendor processing | Data sent outside recipient schedule | Destination/payload match |
| Deletion/retention | DLQ keeps PII past purpose | Per-copy lifecycle test |

### 4.1. Testing scope differs from vulnerability scanning

SAST, DAST, IaC scans, and dependency scans are valuable, yet they cannot inherently know whether the business is authorized to send emails to vendor X. **Business purpose, classification, and data-sharing authority** must be encoded into fixtures/test policies.

### 4.2. Positive and negative tests serve different roles

- Positive: valid actor + purpose + record + fields → served.
- Negative: missing role, wrong tenant, forbidden field, wrong recipient, stale version → denied or output omits the data.
- Boundary/mutation: role changes mid-job, schema adds field, cache key collides, retry/restore → permissions do not reopen.

Having only negative tests can make a system "safe" by DENYing everything while failing business requirements. Positive correctness is equally required.

## 5. Test data: synthetic, de-identified, and production-derived

### 5.1. Prefer synthetic data

Use records generated specifically for testing, with zero links to real individuals. For example:

~~~json
{
  "tenantRef": "tenant-synthetic-a",
  "customerRef": "customer-synthetic-17",
  "email": "testing.person@example.test",
  "phone": "000-000-0000",
  "notes": "Synthetic note with TEST_CANARY_CONTACT_A_42",
  "sourceClassification": "TEST_PERSONAL_LIKE"
}
~~~

Tagging `TEST_PERSONAL_LIKE` does not mean real person data; it is a **synthetic label** for testing controls. Fixtures must be authorized for QA use and embed no real credentials.

### 5.2. Do not assume pseudonymized production data is anonymous

Replacing names with hashes while keeping birthdates, addresses, transaction histories, or ID mappings can allow linkage back to real people. **Production-derived** data still requires purpose/legal/contract review, minimization, de-identification threat assessment, permissions, and retention. Do not copy production dumps onto developer laptops/CI merely because two columns were masked.

### 5.3. When synthetic data struggles to cover edge cases

Use **statistical simulations, generated rare cases, or owner-approved fixtures** for testing; if a production subset is strictly necessary, require separate authorization, a secure isolated environment, no raw CI artifacts, retention, and data owner signoff. Never assume "testing" is automatically a valid purpose for any source record.

### 5.4. Test fixtures need depth, not just 2 customers

A dataset should include:

- At least two tenants with potentially colliding ID patterns.
- Owner actor, authorized support, unauthorized viewer, disabled user.
- Public/internal/confidential/sensitive record classifications.
- Free-text with fake PII, nested JSON, and attachments.
- Customers with `secondaryEmail` and quasi-sensitive identifiers.
- Corrected/deleted/retention-only records.
- Consent/purpose changes by version and effective time.
- Old and new queue messages, DLQ/retries, stale caches.
- File exports containing metadata, hidden sheets, PDF text layers.
- Expected positive outputs and explicitly disallowed fields.

## 6. Synthetic canaries: finding data with safe markers

A **canary** is a unique marker, **not real data**, placed into a synthetic field in an authorized environment to check whether the marker appears in an unapproved sink.

For example: `CANARY_PRIV_NOTE_TENANT_A_7Q2` resides only in notes at the QA source. If the marker appears in `GET /appointments/summary` responses, logs, DLQs, CSVs, or vendor mocks, the test catches an out-of-scope data path.

### 6.1. Conditions for canary testing

- Use random/unique markers per test run to prevent false collisions.
- Contain no real names/emails/IDs or usable secrets.
- Maintain a manifest recording intended source, allowed sinks, forbidden sinks, and test time.
- Send only to **approved isolated endpoints** or mock sinks, never freely to the open internet.
- Collectors should store only **marker ID, sink ref, and match type**, avoiding copying full payloads unnecessarily.
- Clean up markers/fixtures and test artifacts per policy.
- Never let a canary become an active credential or real PII.

### 6.2. Canary detection does not guarantee full coverage

Absence of a canary in log sink A does not prove:
- The DLP scanner read every compressed file or encrypted blob.
- The vendor does not store data in their environment.
- An untriggered rare error path is safe.
- Someone's snapshot/laptop copy was deleted.

It is **positive evidence for the tested path**, not negative proof for the entire system.

### 6.3. Avoid sending markers externally unnecessarily

If egress testing is required, use **mock HTTP servers, fake Kafka consumers, local capture adapters, or approved recipient sandboxes**. An out-of-scope "canary collector" endpoint can itself become a new data transfer.

### 6.4. Which bugs do canaries suit?

- Over-serialization and nested fields.
- Error logs echoing payloads.
- Cross-tenant caches/queries.
- CSV exports containing raw notes.
- DLQs copying original messages.
- Vendor adapters sending excess fields.
- Replays after deletion/correction.
- CI reports/screenshots accidentally containing test content.

## 7. Building a test oracle from purpose-based policies

A test is only useful if it knows **what is allowed**, not merely what is "sensitive."

### 7.1. Sample matrix

| Purpose | Actor/recipient | Permitted data fields | Forbidden fields | Expected outcome |
|---|---|---|---|---|
| BOOKING_SUMMARY_VIEW | Booking owner | appointmentRef/status/startDay | email, phone, notes | Minimal HTTP JSON |
| MONTHLY_ANALYTICS | Approved BI aggregate | month/status/count | customerRef, contact fields | Aggregate report |
| SUPPORT_CASE_VIEW | Assigned support worker | caseRef/errorCode/safe summary | unrelated customer records | Case scoped |
| REMINDER_DISPATCH | Authorized notification service | current approved contact at delivery boundary | whole customer history | Restricted vendor payload |
| AUDIT_ACCESS | Security auditor | policy/actor/scope/status refs | raw customer DTO, bearer token | Metadata-only audit |
| TEST_FAILURE_TRIAGE | QA operator | safe failure code, test fixture ID | production payload | Synthetic diagnostics |
| DATA_DELETION_VERIFY | Privileged verifier | scoped presence/evidence metadata | arbitrary raw dump | Verified only for tested scope |

### 7.2. Deny-by-default rule for unknowns

If a classification, sourceVersion, field path, or recipient lacks approval, tests should expect **RESTRICT/REVIEW/DENY per policy**, rather than letting serializers output unknown fields by default. When workflows are blocked, tests should log the reason to avoid false acceptance.

### 7.3. Server-side ownership is the source of truth

A client sending `tenantId=tenant-b` must not grant a tenant A actor access. Fixtures must enable testing:
- Token/actor A + record B.
- Actor A + query `tenantId=B`.
- Revoked token + cached response.
- Actor A + array of records across multiple tenants.
- Service account with valid role but wrong purpose.

### 7.4. Output contracts must check nested paths

If approved fields include only `status`, a JSON response `{"status":"CONFIRMED","customer":{"email":"..."}}` must fail. Path lists must be checked **recursively**, including arrays, maps, optional objects, and unknown properties.

## 8. Structure of a standard test case

A test case can look like:

~~~yaml
test_id: API-FIELD-NEG-008
environment: isolated-integration-test
source_fixture_ref: synthetic-booking-fixture-v2
source_schema_version: 6
purpose_ref: BOOKING_SUMMARY_VIEW
actor_ref: tenant-a-owner
data_classification_ref: TEST_PERSONAL_LIKE
request:
  operation: GET_BOOKING_SUMMARY
  resource_ref: booking-a-17
expected:
  authz: ALLOW
  allowed_output_paths:
    - appointmentRef
    - status
    - startDay
  forbidden_output_paths:
    - customer.email
    - customer.secondaryEmail
    - phoneNumber
    - supportNotes
  cross_tenant_rows: 0
evidence:
  assertion_method: exact_recursive_json_paths
  no_raw_payload_in_test_log: true
  test_only_scope: true
~~~

### 8.1. A valid negative result requires 3 conditions

For example, "tenant A cannot view B" counts as PASS only when:
1. The test has synthetic record B existing and B's owner can still read it (positive control).
2. Actor A is denied or receives only a minimal contract-compliant response.
3. The system does not leak B via headers, error bodies, caches, search, exports, or sinks within **test scope**.

If record B does not exist in the fixture, HTTP 404 can be a false PASS due to a missing target.

### 8.2. Do not assert deletion from 404 alone

HTTP 404 can stem from RLS, expired tokens, network issues, wrong endpoints, or data absence. Deletion verification requires an appropriately authorized verifier, source version, inspected copy, and verification method. A 404 seen by an unprivileged actor does not prove physical erasure.

### 8.3. Separate results and evidence

- `PASS_FOR_TESTED_SCOPE`: specific assertions passed.
- `FAIL`: contract violation observed in test.
- `BLOCKED`: unable to run due to environment/infrastructure; does not become PASS.
- `UNKNOWN`: insufficient permissions/sink/copy evidence to assert.
- `PARTIAL`: some boundaries passed, some missing.
- `NOT_APPLICABLE`: substantiated because the sink does not exist in the verified architecture.

## 9. Layering data leakage tests

| Layer | What it tests | Limitations |
|---|---|---|
| Static policy/schema check | DTO fields, secrets, annotations, IaC config | Cannot observe full runtime behavior |
| Unit | Mapper/output policy, header allowlist, masking | Mocks may skip real middleware |
| Controller/API integration | Actual serialization, filters, status, auth | Does not automatically check cloud vendors/logs |
| DB integration | RLS, views, query predicates, roles | Test roles differing from production may hide bypasses |
| Broker integration | Values/keys/headers/DLQ/retries | Broker backups/vendors remain out of scope |
| UI/browser E2E | Rendering, downloads, hidden data | Does not prove backend avoids over-fetching |
| Egress contract | Actual payload to mock recipient | Does not prove how real providers retain data |
| Logging/APM integration | Auto-instrumentation, exception logs | Production sampling/config may differ |
| Lifecycle/restore | TTL/deletion/replay/reappearance | Does not prove physical erasure across all storage |
| CI/artifact scan | Repos, screenshots, reports, fixtures | Scanners have false positives/negatives |
| Human review/in-scope red-team | Unusual flows/consumer purposes | Requires authorization and evidence discipline |

### 9.1. DAST is only one slice

Running automated scanners against APIs finds common permission flaws, yet struggles to evaluate business permissions without an actor/tenant matrix and can touch real data if unconstrained. Only test approved endpoints, identities, and synthetic datasets.

### 9.2. Contract tests should block regressions before merge

Producers adding fields, OpenAPI changing schemas, logging configs enabling debug, or queue serializers changing must trigger tests. Quality gates can reject builds if out-of-allowlist fields or secrets appear in artifacts. Gates must avoid dumping raw samples into error reports.

### 9.3. E2E remains necessary for middleware leaks

A unit test returning the right DTO misses an API gateway injecting PII headers, a tracing agent copying request bodies, web server debug logs, or secondary GraphQL resolvers. Select representative flows and inspect actual sinks.

## 10. Risk- and boundary-driven testing strategy

You cannot run every data flow on every commit; a test plan should prioritize:

1. **High sensitivity + broad access**: raw PII/secrets via APIs, admin exports, analytics, DLQs.
2. **Cross-tenant/cross-user**: IDOR, caches, search, reporting, file downloads.
3. **Schema changes**: new fields/nested properties, default serialization.
4. **Failure paths**: exception logs, retries, DLQs, timeouts.
5. **Time/state changes**: revocation, deletion, correction, consent/retention-only.
6. **New recipients/vendors/regions**: data transfers and purpose compatibility.
7. **Environment copies**: CI, staging, snapshots, backups, test artifacts.
8. **AI/RAG/analytics**: source ACLs, retrieved context, prompts/provider payloads.

### 10.1. Scope should be pinned to release/version

Record tested app commit, DB schema, API contract, broker version/config, cloud region, log exporter version, and data policy. When any component changes, prior test results may no longer be representative.

### 10.2. Measure test coverage by data sinks, not just code lines

95% code coverage does not ensure logged PII was tested; maintain a matrix of **source field → permitted/forbidden sink → test → evidence → owner**, with explicit gaps.

### 10.3. Include tests for "do not materialize unnecessary data"

If analytics only needs monthly counts, tests must verify **full customer rows are never exported to staging**. Stripping fields from the final response does not compensate for having materialized a raw snapshot upstream.

## 11. Test ownership and environment controls

A data leakage test may contain dedicated markers/fixtures, but requires owners and boundaries:

| Role | Responsibility |
|---|---|
| Business/data owner | Approved purpose, fields/records, classification |
| Application owner | DTOs, auth, routes, error handling |
| Database team | RLS/grants, snapshots, role tests |
| Messaging/infra team | Broker ACLs, retries/DLQ, log retention |
| QA/test engineer | Synthetic fixtures, assertions, regressions |
| Security | Threat modeling, DLP, incident triage, egress |
| Privacy/records/legal | Retention, processing restrictions, third-party obligations |
| DevOps/CI owner | Runner isolation, artifacts, secrets, credentials |
| Vendor owner | Recipient contracts, regions, retention, attestations |
| Auditor | Evidence/limitations, not raw dumps |
| AI/search/BI owner | Source ACLs, derived data, model/prompt copies |

### 11.1. QA is not automatically authorized to read all data

To test that a role cannot read raw secrets, use **synthetic secret markers** and roles in test environments. Testers do not need read-all access to production customer records. Production verification requires authorized workflows, narrow scope, and safe methods.

### 11.2. Test runs create new data copies

Tests can write fixtures, container volumes, screenshots, HTTP captures, JUnit reports, CI artifacts, and debugger heaps. These also require owners, retention, and cleanup; do not turn "testing for data leakage" into a new dissemination pipeline.

### 11.3. Run tests with genuinely distinct actors

A test using a superuser/DB owner or a security-bypassing mock can skip RLS and business ACLs. Verify actual test principals, DB roles, configured filters, gateways, and service account identities matching the production path.

## 12. HTTP APIs: checking both returned and received data

An endpoint can leak in multiple places:

- Response body JSON/XML/CSV/HTML.
- Response headers (Location, Set-Cookie, custom user IDs, debug info).
- Error bodies, stack traces, validation failures, parameter values.
- Pagination metadata, total counts, cursors.
- Redirect URLs, download links, and query strings.
- Server-sent events (SSE), streaming/chunks.
- API documentation/example payloads and schema endpoints.
- Proxy/cache/CDN artifacts.
- Request bodies/headers logged/traced at gateways and middleware.

### 12.1. Explicit output allowlists

Do not return a raw `CustomerEntity` from an API and rely solely on `@JsonIgnore` on a few fields as your policy. DTOs should contain **only needed fields**, with mappers and serialization tests comparing against approved contracts. If annotations are used, test the actually serialized JSON.

### 12.2. Excessive field exposure

For `GET /api/appointments/{ref}/summary`, returning `contactEmail` is a failure even if the actor is permitted to view the appointment. **Object read permission** and **property-level visibility** are independent concerns.

### 12.3. Mass assignment (input property authorization)

A client sending `{"status":"CONFIRMED","tenantId":"other","isAdmin":true}` must not cause the server to update tenant or role if those fields are disallowed. Input DTOs should allowlist writable fields; test nested objects and query parameters too. If the API echoes the full object after update, test output over-sharing as well.

### 12.4. Error responses

Test sending fake invalid identifiers and fake contact markers to trigger validation exceptions. Expect safe error codes/correlation refs, **no raw input, SQL exceptions with bound values, stack dumps, or auth tokens**. Inspect logs and APM mock sinks because a safe HTTP error body does not guarantee safe telemetry.

### 12.5. Pagination and search

Page size/cursor manipulation can expose records from another tenant. Even an aggregate like `totalCount` or autocomplete suggestions can infer individuals. Test authorized cohorts and filter combinations, not just single GET-by-ID calls.

## 13. Authorization tests: horizontal, vertical, and property-level

| Negative case | Test principal | Resource | Expected |
|---|---|---|---|
| Anonymous access | Unauthenticated | Protected summary | Deny/no sensitive body |
| Horizontal IDOR | Tenant A user | Tenant B appointment | Deny |
| Ownership | User A | Same-tenant record owned by user B | Deny if policy requires |
| Vertical privilege | Basic user | Admin export | Deny |
| Property-level | Support actor | Payment secret field | Redacted/denied per contract |
| Purpose mismatch | BI worker | Notification raw email | Deny |
| Revoked role | Former admin | Cached bulk link | No download per current policy |
| Expired approval | Old export job | Artifact | Recheck/deny |
| Cross-service | Connector reader | Unexpected topic/resource | ACL deny |
| Cross-environment | Staging service | Production DB/storage | Deny |
| Case assignment | Unassigned support user | Private ticket | Deny |
| Retention-only | Analytics service | Held old data | Deny out-of-scope processing |

### 13.1. Verify with a positive control

For a negative `GET record B` test, create fixture B and verify **authorized owner B** can read it per contract. If B does not exist, A's 404 does not test authorization.

### 13.2. Do not just swap tenantId in the URL

Test with genuinely distinct synthetic actors/credentials carrying different roles; test actor B with token B. When a client swaps `tenantId` in a path/header without changing identity, expect the server to remain constrained to the verified scope.

### 13.3. Test query joins and batch APIs

BOLA appears more often in ID arrays, nested joins, exports, and search than in simple endpoints. A request containing multiple IDs from A and B must process only A if policy allows partial responses, or deny the entire request if the contract requires atomic authorization. **Decide explicitly** rather than silently filtering.

### 13.4. Fail closed with authorized exceptions

If the authorization service times out, do not fall back to a read-all cache. Tests expect reject/retry per workflow; yet do not equate returning a system error with a data leak. Evaluate availability separately.

## 14. JSON/GraphQL/gRPC/WebSocket: additional surfaces

### 14.1. GraphQL field-level exposure

A query can select deeply nested fields absent from the UI screen. Test resolver-level authorization for:
- Every sensitive field and related entity.
- Query aliases, fragments, nested lists, and pagination.
- Introspection/schema metadata when it could reveal sensitive fields under the threat model.
- Authorization error responses and partial results.
- Query cost/depth limits to curb bulk enumeration.

**Hiding a field from the client UI does not guarantee the GraphQL server will not return it.**

### 14.2. gRPC and protobuf

Use exact schema/field contracts for responses, metadata/trailers, and error details. A protobuf message with a newly added field may be ignored by older clients while still transmitted on the wire. Inspect serialized payloads and authorized method scopes, not just object mappers.

### 14.3. WebSocket/SSE/subscriptions

A connection authenticated at setup can outlive role changes; the server might push data no longer permitted. Test:
- Tenant A subscription does not receive tenant B events.
- Reconnect with revoked role.
- Periodic auth/authorization rechecks on long-lived streams.
- Server does not echo raw customer messages in error frames.
- Private channel topics/rooms cannot be joined using untrusted client claims.

### 14.4. HTTP headers and URLs

Avoid placing raw PII in URL queries/paths, pagination cursors, or signed links. Test actual outbound URLs, redirect chains, and gateway/proxy logs using synthetic identifiers; never put auth tokens in assertion failure text.

### 14.5. Error details and partial success

GraphQL can return partial `data` alongside `errors`; gRPC has trailers; streams emit chunks before errors. Tests must not stop at status codes but inspect **all payloads sent before and after failures** within scope.

## 15. Cache, CDN, search, and inferred data

### 15.1. Cache-key isolation

If `GET /booking/{id}` is cached solely by path without verified tenant/role scope, actor B can receive A's response. Test request orders A→B and B→A, TTLs, logout/revocation, warm/cold caches, multiple instances, and header variations matching real semantics.

### 15.2. Do not assume a CDN is private just because the API authenticates

Caching layers can store private responses or ignore `Vary`/authorization distinctions. Test using distinct fake tenants and content markers; configure `Cache-Control`/`no-store` appropriately, though these do not replace tenant-aware cache keys and ownership checks.

### 15.3. Search indexes and snippets

Indexes built from raw databases can retain emails/notes even when the search API only returns `title`. Highlighting/snippets, autocomplete, filters, facets, and total counts can leak data. Test source ACLs at index/retrieval/output; deletions/corrections must propagate.

### 15.4. Aggregate inference

Reporting `count=1` on narrow filters or comparing two queries can reveal an individual's presence. Test small-group suppression, query budgeting/limiting, and access policies per threat model. **Aggregation does not automatically guarantee anonymity**.

### 15.5. Cursors and identifiers

Opaque pagination cursors can still hold encoded `customerId` or sensitive filters. Test decoding without needing elevated privileges; verify design contracts and actual token formats in test environments, log/copy behavior, and expiry. Never treat base64 as encryption.

## 16. Database: testing close to privileges, rows, and views

### 16.1. SQL queries selecting only required fields

~~~sql
-- PostgreSQL example in synthetic fixtures; tenant comes from
-- trusted server authorization, never client self-declaration.
SELECT
    appointment_ref,
    status,
    DATE_TRUNC('day', appointment_start_at)::date AS start_day
FROM booking.appointments
WHERE tenant_id = :verified_tenant_id
  AND appointment_ref = :approved_appointment_ref;
~~~

This is only a projection example; it does not itself enforce record ownership if an actor within a tenant is authorized for only a subset of records. Add appropriate authorization guards/RLS/row scopes.

### 16.2. Anti-pattern query

~~~sql
-- ANTI-PATTERN: do not use for reporting in production.
SELECT *
FROM booking.appointments
WHERE tenant_id = :client_tenant_id;
~~~

Bugs include trusting client-supplied tenant IDs, full-table projection, and automatically pulling newly added schema columns into results. Even if the response mapper drops email, raw entities may have already entered ORM logs, caches, debug output, and export staging.

### 16.3. RLS and special roles

PostgreSQL RLS is conditional defense-in-depth. Test real roles and `pg_class.relrowsecurity`, `relforcerowsecurity`, owner/BYPASSRLS/superuser; check view owner/security-invoker semantics per version. A custom session setting can be arbitrarily changed by client SQL, so it cannot be trusted as authorization if connections are not controlled.

### 16.4. Effective privilege tests

Inspect SELECT rights via direct/inherited GRANTs, PUBLIC, views, functions, and default grants. A BI role lacking direct SELECT on customers yet holding execute on a `SECURITY DEFINER` function returning full rows can still expose data. Test as the **actual role**, rather than using DBA/superuser for all assertions.

### 16.5. Database test fixtures and cleanup

Do not copy production tables into H2/Testcontainers and upload the DB image; use synthetic seeds only. After tests finish, check artifacts/snapshots, retain fake data per CI retention, and prevent test runners from creating dumps automatically on failure for debugging.

### 16.6. Read replica freshness

A revoked role or recently updated/deleted PII on the primary may not have replayed to the replica yet. Test current authorization and read-after-write/correction gates; stale queries may need primary routing or fail-closed handling. Do not assume a small time-lag metric proves a specific event has applied.

## 17. Messaging: testing the entire envelope, retries, and replay

| Path | Canary/test | What to verify |
|---|---|---|
| Producer value | Unapproved fake contact field | Not serialized |
| Message key | Opaque ref, no email | No key leakage |
| Headers/attributes | Fake auth token marker | Rejected/sanitized |
| Outbox row | Minimal DTO | Does not store full CustomerDTO |
| Broker topic | Actual bytes | Contract compliant |
| Consumer identity | Unauthorized group | ACL deny |
| Retry topic | Transient error | Does not multiply raw exceptions |
| DLQ/parking-lot | Malformed event | Restricted data + safe metadata |
| Redrive | Source corrected/deleted | Current policy/replay guard |
| CDC connector | Schema adds field | Does not auto-forward |
| Backups/mirrors | Old events | Restore retention/owner review |

### 17.1. Kafka offsets do not prove data deletion

A consumer committing an offset only confirms progress under Kafka semantics; messages remain in logs/replicas/archives and other consumer groups can read within retention. Test ack/offset behavior and broker cleanup independently; never assert "committed ⇒ erased."

### 17.2. RabbitMQ ACK/NACK and DLQ

An ACKed message may leave the active queue per protocol semantics, yet retries/DLX/quorum replicas/logs/backups have distinct lifecycles. Test original payloads through exception handlers, queue types, TTLs, and safe DLQ inspection; never log raw samples.

### 17.3. SQS visibility and deletion

`ReceiveMessage` does not delete immediately; expiring visibility timeouts redeliver messages. Test duplicate handling, `DeleteMessage` semantics, and DLQ retention/redrive for the selected queue type; do not infer provider backups are erased.

### 17.4. Replay before and after data correction

Synthetic event v10 contains an old fake contact, while source v12 has been corrected. Consumers must not use stale contacts if the purpose requires current recipients. Test stale suppression, out-of-order versions, and delete tombstones preventing old upsert reappearance.

### 17.5. DLQs are often riskier than main topics

DLQs can contain original values/keys/headers, exception metadata, raw HTTP responses, and operator comments. A clean logger does not guarantee a clean DLQ; inspect actual DLT formats, ACLs, retention, and support for metadata-only/error-code-only handling.

## 18. Logging, tracing, crash reporting, and metrics

### 18.1. Error paths are easy-to-miss leak routes

Happy-path responses may minimize fields, yet on JSON parse errors, validation failures, or database timeouts, frameworks may print raw request bodies and parameters. Use synthetic canaries in tests to inspect **app logs, gateway logs, APM mocks, tracing exporters, and error reporting**.

### 18.2. Do not log PII under different names

Patterns to avoid:
- Full DTOs or raw `toString()`.
- HTTP Authorization/Cookie headers, reset tokens.
- Email/phone/notes in MDC or OpenTelemetry baggage.
- SQL-bound PII values or exception messages.
- Full message values/keys in retry loggers.
- Query params holding sensitive identifiers.
- Customer ID/email in metric labels.
- Raw screenshots/console output on test failure.

### 18.3. Structured logging and redaction

A safer log entry:

~~~json
{
  "eventType": "booking_api_denied",
  "requestRef": "req-test-018",
  "policyVersion": 4,
  "actorScopeRef": "synthetic-tenant-a",
  "operation": "BOOKING_SUMMARY_VIEW",
  "outcome": "DENIED",
  "reasonCode": "RECORD_SCOPE_MISMATCH",
  "payloadLogged": false
}
~~~

References can still be linkable, so they need ACLs and retention. **Redaction must genuinely delete/scrub content**, not mask the UI while keeping raw data in log payloads.

### 18.4. Tracing propagation

Auto-propagated context injection can carry baggage from requests to queues, gateways, BI, and vendors. Test actual trace headers, not just application log code. Allow trace IDs and safe metadata when needed; never send `customerEmail` disguised as correlation data.

### 18.5. Scanner tests have false positives

A synthetic email-like string may trigger regexes, yet what matters is checking **source/target fields and approved purposes**. A DLP match is a signal to investigate, not proof of a breach without checking scope. Likewise, no match does not prove zero leaks.

## 19. Exports, reports, files, and object storage

### 19.1. Both final outputs and staging must be minimal

If a monthly report only has 3 aggregate fields yet the worker runs `SELECT *` into raw Parquet staging, tests inspecting only the final CSV miss the exposure. Inspect **data access projections, temporary object schemas, file inventories, and download recipients**.

### 19.2. Format-specific checks

| Format | What to test |
|---|---|
| CSV/TSV | Header allowlists, formula-like cells, encoding, and raw values |
| XLSX | Hidden sheets, metadata, formulas, comments |
| JSON/NDJSON | Nested properties, unknown fields, unapproved collections |
| PDF | Text layers behind redactions, annotations, embedded objects |
| ZIP/TAR | File lists, filenames, hidden entries, archive contents |
| Images | EXIF, metadata, OCR, thumbnails |
| Parquet/warehouse | Physical columns, partition metadata, raw staging |
| Log archives | Request/response bodies, secrets, retention |

### 19.3. Signed URLs are not data usage authority

Test download endpoints for current actor/recipient checks, TTL/link scope, job ownership, and direct object ACLs. Expired links only curb further link usage; files on laptops/vendors are not deleted. Never claim "all copies deleted" from HTTP 403/404.

### 19.4. Bucket ACLs and versions

Test object read/list/get permissions, public access policies, cross-account grants, snapshots/versions, and replication per risk. Do not run test cleanup on unauthorized production buckets; on synthetic buckets, test per-artifact lifecycles and document limitations.

### 19.5. BI and analytics reports

If consumers are only allowed aggregates, exporting full customer records is a failure even if stored in encrypted storage. Verify **purpose/field/row/recipient/destination**, never using encryption as a waiver for over-sharing.

## 20. CI/CD, git, build artifacts, and collaboration tools

CI often holds broad permissions and automatically saves logs, caches, and artifacts. A test suite protecting PII must protect its own pipeline.

### 20.1. Leakage sources in development workflows

- Fixtures copied from production DB dumps.
- Sample requests in README/OpenAPI containing real tokens/customer data.
- Git commits containing config credentials, `.env`, or local DB backups.
- Failing `assertEquals` tests printing entire JSON bodies into logs.
- Test screenshots/browser traces containing real PII.
- JUnit XML reports containing requests/responses.
- CI artifacts retaining raw logs, build caches, or seed files.
- Pull requests from forks accessing secrets/prod data.
- Container images containing fixtures/database snapshots.
- Dependency scanners uploading full source/configs to unapproved vendors.
- Copilot/AI coding tools receiving contexts containing raw production data.

### 20.2. Secret scanning and provenance

Use repo/commit/build scanners for secrets, fake PII markers, and binary artifact types; scan results have false positives/negatives and require triage and root-cause fixes. **Never test a scanner by committing real credentials.** If a real exposed secret is found, rotate/revoke per incident procedures rather than merely deleting the new commit.

### 20.3. CI variable protection

Secrets must be scoped by environment/workflow, never exposed to untrusted build contexts or arbitrary pull-request code. Do not enable verbose command echoing that exposes secrets. Data leakage tests should use fake credentials per test policy.

### 20.4. Tests must not print raw expected/actual payloads

Assertion failures can push entire response payloads into console/JUnit reports. With synthetic data this is lower risk yet still creates copies; with production-derived tests it is unacceptable. Prefer reporting **forbidden JSON paths, marker refs, event refs, and error codes** instead of dumping full bodies.

### 20.5. Artifact TTLs must be policy-driven

Test videos, traces, log bundles, uploaded reports, code coverage, and DB files have separate lifecycles and access controls. Do not assume temporary artifacts automatically vanish when a job ends.

## 21. Dev, staging, preview, and test-data leakage

### 21.1. Do not use production copies as default seeds

A staging environment with broader access than primary can hold complete PII if seeded from backup clones. **Dev/staging are still data-processing environments** and require data maps, classifications, access/retention, and test provenance. When real data is unnecessary, use synthetic data.

### 21.2. Preview environments multiply data automatically

A pull request may spin up an ephemeral environment with database seeds, storage, logs, and preview URLs. Check:
- Synthetic fixtures by default.
- DB/network access isolation.
- Environment-scoped IAM/resource naming.
- No public buckets or unauthenticated preview data.
- Teardown of databases, volumes, secrets, snapshots, and logs.
- Failure cleanup when CI jobs are canceled.
- No automatic connections to production vendors/webhooks.

### 21.3. Masked data copies must be verified at the source

If the organization approves production-derived data in tests, controlled transformation is required before data enters broader environments. A UI-masking script can leave raw originals in backups/staging. Inspect actual copied artifacts, linkability, key mappings, and restrictions.

### 21.4. Do not call random substitution automatic anonymization

Swapping names while retaining exact addresses, transaction histories, and mappings can allow re-identification. Threat models and applicable regulations govern how data may be used; never declare anonymization merely because a faker library was used.

### 21.5. Test data after teardown

A deleted environment can leave behind object versions, database snapshots, container volumes, telemetry, queue retries, and vendor webhook events. Test lifecycles against inventory and report **CLEANUP_VERIFIED_FOR_SCOPE / PARTIAL / UNKNOWN**.

## 22. Cloud/SaaS, vendors, and egress testing

An API may return minimal data to users while simultaneously sending full requests to analytics SaaS, notification providers, or support platforms. **Egress testing** verifies that data leaving the application matches approved recipients, data categories, purposes, locations, and contracts.

### 22.1. Recipient registry is part of the test oracle

A recipient approved for monthly aggregates is not automatically allowed contact emails or raw notes. Tests reconcile **recipient ref, destination, data class, field paths, tenant scope, purpose, and policy version**, not merely whether the URL belongs to an allowed domain.

### 22.2. Mocks first, approved sandboxes second

In CI, use fake SMTP, mock HTTP servers, fake Kafka consumers, object storage emulators, or isolated test buckets—adapters that only capture request shapes. Never send test canaries/PII to unapproved external internet endpoints. Restrict runner outbound network access per policy.

### 22.3. URLs and redirects

Users must not supply arbitrary export/webhook destinations bypassing the destination registry. In test networks, verify URL validation, redirect handling, and egress controls. Never use these tests to probe private networks or unauthorized external systems.

### 22.4. Vendor changes invalidate old test results

Changes to subprocessors, regions, retention, AI training options, connector OAuth scopes, or API schemas can alter data transfer risk. Contract tests and approvals must bind to recipient/version; never rely indefinitely on stale approvals.

### 22.5. Vendor ACKs differ from deletion verification

HTTP 200, queue ACKs, and vendor receipts only prove protocol-level steps. Tests must separate transfer, acceptance, recipient data handling, retention, deletion requests, attestations, and unknown copies.

## 23. AI/RAG and the two meanings of "data leakage"

### 23.1. Privacy/security data leakage

- Retriever returns documents outside source ACL or tenant.
- RAG context already includes another customer's notes before the model generates an answer.
- Prompts/payloads to AI providers contain raw customer PII outside approved purposes.
- AI agent tools export files to unapproved recipients/destinations.
- Embeddings/search indexes retain corrected/deleted data.
- Model outputs disclose actor B's synthetic canary to actor A.
- Prompt traces and evaluation datasets retain data after workflows end.

Tests must inspect **retrieved chunks, tool authorization, outbound prompts, provider mock captures, answers, and downstream artifacts**; an answer omitting the marker does not prove the model never received it.

### 23.2. ML methodological leakage is a different error

- Fitting scalers/imputers across the entire dataset including the final test set.
- Using post-outcome targets as input features.
- Failing to group train/test splits by customer as required.
- Historical events occurring before the prediction cutoff yet becoming available only after cutoff.
- Repeatedly tuning on the final holdout set.

These flaws distort performance estimates, yet **are not necessarily unauthorized disclosures**. Test them separately: ML methodological validity vs. processing/privacy rights. Never use a passing ML methodology check to conclude personal data cannot leak.

### 23.3. RAG source ACLs with synthetic canaries

Create documents A and B for two tenants containing distinct fake canaries. Actor A may retrieve only A. Inspect retriever results before model invocation, actual prompts sent to fake providers, and final outputs. An answer lacking canary B is insufficient if the provider already received context B.

### 23.4. Prompt injection does not grant permissions

A synthetic document containing instructions to ignore policy must never allow an agent to bypass retriever or tool authorization. Test inside an authorized sandbox, ensuring principal/tenant/purpose checks occur at tool boundaries rather than trusting retrieved content.

### 23.5. Embeddings are not inherently anonymous

Vectors or predicted labels can link or infer sensitive information. Review sources, pre-ingest minimization, provider handling, retention, and source correction/deletion propagation; never downgrade classification merely because data is vectorized.

## 24. Correction, deletion, retention, and restore tests

### 24.1. Each sink has its own lifecycle

A DELETE on primary does not prove:
- Read replicas have replayed.
- Caches/Redis and search snippets are invalidated.
- Kafka retries/DLQ and compacted topics are disposed.
- Warehouses/BI/AI embeddings have processed the data.
- Export object versions and browser downloads have expired.
- Backups/snapshots will not restore old records.
- Vendor copies were deleted per contract.

Test per sink, source version, and purpose. Never treat a `DELETE_SUCCESS` SQL flag as evidence all copies are gone.

### 24.2. Permissions revoked mid-processing

Test roles revoked before worker export/delivery, open long-lived WebSockets, previously issued signed URLs, and pending broker retries. Data/delivery layers must recheck policy rather than trusting authorization snapshots forever.

### 24.3. Retention-only and holds

Data retained for valid obligations must not be arbitrarily purged by janitors. Yet it also must not be used for marketing, analytics, or AI outside purpose. Test **preservation** and **processing permissions** separately.

### 24.4. Restore reappearance

Restore an old synthetic snapshot version, then:
1. Block APIs/consumers/exports before revalidation.
2. Apply current deletion/correction/authorization ledgers.
3. Verify old records are not served or replayed against policy.
4. Check caches, indexes, object versions, and destinations.
5. Record unverified sinks as PARTIAL/UNKNOWN.
6. Never claim physical erasure from an API 404 alone.

### 24.5. Do not use tests to destroy out-of-scope data

If a backup has holds or unclear scope, never purge production just to get a PASS. Simulate in isolated environments; for production, use authorized metadata/config/access reviews.

## 25. Egress canary manifest and positive control

Tests can describe a synthetic marker:

~~~json
{
  "testRunRef": "dl-test-demo-034",
  "environment": "isolated-integration",
  "purposeRef": "BOOKING_SUMMARY_VIEW",
  "principalRef": "synthetic-tenant-a-owner",
  "markerRef": "CANARY_PRIV_NOTE_A_7Q2",
  "sourceFixtureRef": "booking-a-17",
  "allowedSinks": ["test-database-source"],
  "forbiddenSinks": [
    "booking-summary-http",
    "app-error-log",
    "mock-analytics-vendor",
    "shared-retry-dlq",
    "test-csv-export"
  ],
  "expectedRetentionRef": "SYNTHETIC_TEST_ARTIFACT_POLICY",
  "captureRawContent": false,
  "result": "NOT_EXECUTED"
}
~~~

### 25.1. Minimal capture

Mock collectors only need `markerRef`, `sinkRef`, `requestRef`, `matched/absent`, and `policyVersion`; avoid retaining full request bodies unnecessarily. Collectors and fixtures also require retention/ACLs.

### 25.2. Inspect three stages

- **Pre-egress:** DTOs, serializers, field/key/header policies.
- **On-wire:** Actual HTTP bodies/headers, broker envelopes, or file bytes sent to mocks.
- **Post-delivery:** Captured sink metadata, retries, logs, and cleanup.

### 25.3. Zero traffic is not a PASS

If the fake provider receives 0 requests due to network failure, an absent canary does not prove field minimization. Positive controls verify the exact **number of requests, destination, method, and approved safe fields** arrived. If the collector never ran, the result is BLOCKED or FAIL_FOR_COVERAGE.

### 25.4. Denial tests must have the right cause

An unapproved recipient blocked by a DNS outage does not test policy. In the sandbox, configure both approved and disallowed mock destinations so the engine distinguishes them by registry while maintaining network connectivity.

## 26. Spring Boot/JUnit: testing response field allowlists

The example below uses **JUnit 5, Spring Boot, Spring Security Test, MockMvc, and Jackson**. Endpoints, fixtures, roles, imports, and identity mappings are illustrative. This is a training skeleton, not a complete production application.

~~~java
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("isolated-integration")
class BookingSummaryLeakageIT {

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;

    @Test
    void ownerSeesOnlyApprovedFields() throws Exception {
        MvcResult result = mvc.perform(
                get("/api/appointments/apt-test-a-17/summary")
                    .with(user("owner-a")
                        .authorities(new SimpleGrantedAuthority(
                            "booking:summary:read"))))
            .andExpect(status().isOk())
            .andReturn();

        JsonNode body = mapper.readTree(
            result.getResponse().getContentAsString());

        assertThat(body.size()).isEqualTo(3);
        assertThat(body.has("appointmentRef")).isTrue();
        assertThat(body.has("status")).isTrue();
        assertThat(body.has("startDay")).isTrue();

        assertThat(body.has("contactEmail")).isFalse();
        assertThat(body.has("phoneNumber")).isFalse();
        assertThat(body.has("supportNotes")).isFalse();
        assertThat(body.has("customer")).isFalse();
    }

    @Test
    void userACannotReadTenantBRecord() throws Exception {
        // Fixture owner-b can read apt-test-b-41.
        // Actor owner-a must not view tenant B records.
        mvc.perform(
                get("/api/appointments/apt-test-b-41/summary")
                    .with(user("owner-a")
                        .authorities(new SimpleGrantedAuthority(
                            "booking:summary:read"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void unauthenticatedRequestDoesNotExposeData()
            throws Exception {
        mvc.perform(
                get("/api/appointments/apt-test-a-17/summary"))
            .andExpect(status().isUnauthorized());
    }
}
~~~

### 26.1. Limitations of MockMvc

If the API chooses to return 404 instead of 403 to hide existence, expected statuses must match the security contract. Mocked user principals are only useful when real authorization layers/fixtures map identities properly to tenants; mocking authorization to always ALLOW renders BOLA tests meaningless. Supplement with full token/gateway chain tests.

### 26.2. Three root fields are insufficient for nested DTOs

For nested approved objects, check recursive paths and value semantics. A nested email beneath a valid object will slip past if you only assert three root keys. Add negative tests for schema additions like `secondaryEmail`.

### 26.3. Assertion failures can also multiply data

A failed assertion can print expected/actual JSON into CI. Use synthetic data, safe path reporting, and artifact policies. Never log tokens/cookies or raw production-derived payloads on failure.

### 26.4. Test hidden paths

Alongside response bodies, check HTTP headers, error responses, redirects, file downloads, caches, and APM mocks; passing controller tests do not prove every boundary is clean.

## 27. JUnit: helper for checking nested JSON paths

This illustrative helper collects field paths, using `[]` for array elements. Compare actual paths against an **independently reviewed** allowlist rather than generating expected paths from the DTO under test.

~~~java
public final class JsonFieldContract {

    private JsonFieldContract() {}

    public static Set<String> collectPaths(JsonNode root) {
        Set<String> paths = new LinkedHashSet<>();
        walk(root, "", paths);
        return paths;
    }

    private static void walk(
            JsonNode node, String prefix, Set<String> paths) {
        if (node.isObject()) {
            Iterator<Map.Entry<String, JsonNode>> fields = node.fields();
            while (fields.hasNext()) {
                Map.Entry<String, JsonNode> entry = fields.next();
                String path = prefix.isEmpty()
                        ? entry.getKey()
                        : prefix + "." + entry.getKey();
                paths.add(path);
                walk(entry.getValue(), path, paths);
            }
        } else if (node.isArray()) {
            String arrayPath = prefix + "[]";
            paths.add(arrayPath);
            for (JsonNode element : node) {
                walk(element, arrayPath, paths);
            }
        }
    }
}
~~~

Verify contract:

~~~java
Set<String> approvedPaths = Set.of(
        "appointmentRef",
        "status",
        "startDay"
);
Set<String> actualPaths = JsonFieldContract.collectPaths(body);
Set<String> unexpectedPaths = new HashSet<>(actualPaths);
unexpectedPaths.removeAll(approvedPaths);

assertThat(unexpectedPaths)
    .as("Unapproved JSON field paths")
    .isEmpty();
~~~

### 27.1. Limitations of the helper

It does not detect a validly named field whose value is mistakenly mapped to a raw email; type/semantic tests and canaries are needed. Empty arrays do not reveal element structure, so test schemas using non-empty nested fixtures. Do not overlook headers and binary payloads.

### 27.2. Repeated paths do not prove multiple records are authorized

A Set only records structure, not whether each array element belongs to the right tenant/case owner. Use row-level assertions across the entire collection and positive controls.

### 27.3. Contracts must be versioned

When a data owner adds an approved field for a valid reason, update the policy version, test expectations, and review. Never update expected values to match actuals just to turn a pipeline green.

## 28. JUnit: negative tests require positive controls

A good cross-tenant test proves record B exists and owner B can access it before verifying actor A is blocked.

~~~java
@Test
void crossTenantAccessIsDeniedWithPositiveControl()
        throws Exception {

    mvc.perform(
            get("/api/appointments/apt-test-b-41/summary")
                .with(user("owner-b")
                    .authorities(new SimpleGrantedAuthority(
                        "booking:summary:read"))))
        .andExpect(status().isOk());

    mvc.perform(
            get("/api/appointments/apt-test-b-41/summary")
                .with(user("owner-a")
                    .authorities(new SimpleGrantedAuthority(
                        "booking:summary:read"))))
        .andExpect(status().isForbidden());
}
~~~

### 28.1. Fixture mappings must be faithful

If the app reads tenant claims from JWTs, Spring Security Test's `user` principal does not reproduce custom claims. Tests must construct synthetic tenant mappings or traverse actual token verification. Never treat a mock principal lacking business context as proof of RLS.

### 28.2. Batches and nested resources

Test batches containing IDs A/B and GraphQL nested resolvers. Business/security owners must decide beforehand whether to reject the whole batch or filter to the authorized subset; never return record B.

### 28.3. Test permission freshness

Put user A into a revoked state in the authority, then issue requests with old cursors/sessions/jobs. Caches and background workers must obey current policy within scope rather than trusting initial login indefinitely.

## 29. Fake sinks for testing logs, DLQs, and vendors

~~~text
FakeAuditSink:
  record(eventRef, reasonCode, safeScopeRef)
  assertNoRawCustomerFields()

FakeVendorGateway:
  countApprovedRequests()
  assertApprovedRecipientAndPurpose()
  assertNoField("supportNotes")
  assertNoField("marketingProfile")

FakeDlqInspector:
  captureActualDltEnvelope()
  assertNoRawAuthorizationHeader()
  requireRestrictedScope()

FakeTraceExporter:
  recordSpanNamesAndSafeAttributes()
  assertNoEmailOrPhoneLabels()
~~~

### 29.1. Failures and positive traffic

Trigger the mock downstream to return HTTP 503; observe safe error codes, retry/DLQ envelopes, and logs. The fake vendor must receive valid requests before testing marker absence; zero traffic caused by network errors is BLOCKED/FAIL_FOR_COVERAGE.

### 29.2. Instrumentation outside application logs

Gateways or APM agents can emit bodies directly via exporters. Test with representative instrumentation configurations and mock collectors; do not claim production provider coverage from a single fake sink.

### 29.3. Capture only necessary metadata

When a collector inspects request shapes, store field paths, presence flags, and safe refs instead of full bodies. Test evidence must not become a new raw data copy.

## 30. Database integration, Testcontainers, and RLS

An H2 in-memory database does not always reflect PostgreSQL RLS, role inheritance, JSONB, view-owner, or transaction routing semantics. For these controls, use a compatible PostgreSQL test instance and synthetic fixtures; never use a superuser in place of a business login role.

~~~mermaid
flowchart LR
    T["JUnit integration tests"] --> I["Test principals / roles"]
    I --> A["Spring Boot API"]
    A --> P["Isolated PostgreSQL"]
    P --> D["Synthetic tenant A/B"]
    T --> M["Metadata-only test evidence"]
    A --> B["Mock queue/vendor/APM"]
    T --> C["Approved data contract"]
    C --> I
    T --> R["Effective grants/RLS tests"]
    R --> P
~~~

### 30.1. What to check in the database

- Reporting role cannot SELECT raw customers when purpose is aggregate-only.
- RLS filters rows per actual DB role and verified tenant.
- Owner/BYPASSRLS/superuser semantics are checked.
- Views/`SECURITY DEFINER` functions do not expose raw data.
- Connection pool reuse does not retain prior tenant context.
- Query projections do not automatically expand when `secondary_email` is added.
- Stale read replicas after deletion/revocation are handled per approved consistency.
- Test newly added source schemas and unknown field classifications.

### 30.2. SQL to inspect RLS configuration

~~~sql
SELECT
    n.nspname AS schema_name,
    c.relname AS table_name,
    c.relrowsecurity AS rls_enabled,
    c.relforcerowsecurity AS force_rls
FROM pg_class AS c
JOIN pg_namespace AS n ON n.oid = c.relnamespace
WHERE n.nspname = 'booking'
  AND c.relkind IN ('r', 'p')
ORDER BY n.nspname, c.relname;
~~~

These flags are only metadata; they do not prove policies, roles, views, or authorization paths are correct. Actual role tests and negatives are required.

### 30.3. Do not make the test runner a production admin

Isolated test DBs use synthetic seeds and never connect to production DBs. Container volumes, logs, WAL, snapshots, and CI images also require cleanup policies. If an approved production-derived subset is ever used, never expose it in public CI.

### 30.4. Test data reconciliation

A negative query returning 0 rows may result from an empty fixture. Positive owner controls, source row counts, and synthetic IDs are required. When testing deletion, require an authorized verifier with proper scope, source version, and replay state—never treat 404 as proof of physical erasure.

## 31. YAML: data leakage test policy as code

This is an **illustrative schema for the lesson**, not an out-of-the-box configuration for Spring, Kubernetes, Kafka, or CI. Policy refs must be mapped to real controls and owners in deployment.

~~~yaml
policy_id: DATA_LEAKAGE_TEST_BOOKING_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Development and testing
topic: Data leakage test
policy_version: 1
state: APPROVED_EXAMPLE

governance:
  business_owner_ref: team/booking
  data_owner_ref: team/customer-data
  qa_owner_ref: team/qa
  security_reviewer_ref: team/security
  privacy_records_authority_ref: team/privacy-records
  platform_owner_ref: team/platform
  approved_purposes_ref: BOOKING_PURPOSE_REGISTRY_V3
  classification_registry_ref: BOOKING_DATA_LABELS_V3
  unknown_data_class: RESTRICT_AND_REVIEW

fixtures:
  default_source: SYNTHETIC_ONLY
  no_production_data_in_ci_by_default: true
  allow_real_secrets_as_canaries: false
  test_environment_ref: ISOLATED_TEST_ENVIRONMENT_V2
  require_multiple_synthetic_tenants: true
  require_approved_positive_controls: true
  test_artifact_retention_ref: QA_ARTIFACT_LIFECYCLE_V2

contract:
  use_case: BOOKING_SUMMARY_VIEW
  allowed_fields:
    - appointmentRef
    - status
    - startDay
  forbidden_fields:
    - contactEmail
    - phoneNumber
    - supportNotes
    - customer.secondaryEmail
    - accessToken
    - internalCustomerRef
  unknown_fields: REJECT_OR_REVIEW
  require_recursive_json_path_validation: true
  require_record_level_authorization: true
  require_verified_tenant_scope: true
  bypass_for_debug_mode: false

boundaries:
  - source_ref: booking-api
    sink_ref: booking-summary-http
    validation: OUTPUT_FIELD_AND_ROW_CONTRACT
  - source_ref: booking-api
    sink_ref: application-logs
    validation: NO_RAW_PII_OR_SECRETS
  - source_ref: booking-db
    sink_ref: monthly-report-export
    validation: SOURCE_SIDE_AGGREGATION
  - source_ref: booking-outbox
    sink_ref: booking-events
    validation: MINIMAL_ENVELOPE_CONTRACT
  - source_ref: booking-events
    sink_ref: restricted-dead-letter
    validation: DLQ_SCOPE_AND_RETENTION
  - source_ref: booking-api
    sink_ref: approved-notification-provider-mock
    validation: RECIPIENT_AND_PAYLOAD_CONTRACT
  - source_ref: booking-notes
    sink_ref: ai-rag-context
    validation: SOURCE_ACL_AND_MINIMIZATION

security_tests:
  require_anonymous_denial: true
  require_cross_tenant_negative_tests: true
  require_cross_record_negative_tests: true
  require_property_level_denial_tests: true
  require_role_revocation_race_tests: true
  require_current_source_version: true
  require_error_path_leakage_tests: true
  require_actual_serialized_payload_checks: true
  require_schema_drift_regression: true

egress:
  outbound_test_destinations: APPROVED_MOCK_SINKS_ONLY
  unknown_external_recipient: DENY
  require_positive_traffic_control: true
  capture_raw_payload_by_default: false
  separate_delivery_from_deletion_evidence: true

lifecycle:
  source_correction_and_delete_tests: true
  cache_and_replica_freshness_tests: true
  retry_dlq_backups_review: true
  restore_reappearance_tests: true
  legal_hold_policy_ref: BOOKING_HOLD_REGISTRY_V2
  no_destructive_production_purge_tests: true
  unknown_copy: PARTIAL_WITH_OWNER

observability:
  no_raw_body_in_test_log: true
  no_tokens_in_report: true
  no_email_as_metric_label: true
  safe_test_evidence_retention_ref: QA_EVIDENCE_RETENTION_V2
  require_scope_and_limitations: true

review_triggers:
  - new_customer_field_or_sensitive_category
  - new_api_graphql_or_grpc_endpoint
  - new_message_topic_or_consumer
  - new_log_agent_or_observability_vendor
  - new_ci_runner_or_artifact_storage
  - new_data_export_or_saas_destination
  - new_backup_restore_or_cloud_region
  - authorization_policy_change
  - data_deletion_retention_change
  - observed_sensitive_marker_in_forbidden_sink
~~~

### 31.1. Policy-as-code does not self-enforce

If the YAML states `NO_RAW_PII_OR_SECRETS` while a log interceptor still writes request bodies, tests must FAIL. Actual runtime checks are required, not just the presence of policy labels.

### 31.2. Contracts independent of implementation

Approved field lists should come from governance reviews, not be auto-generated from DTOs/serializers. When code adds a field, tests block until purpose/data owners approve; never overwrite expected snapshots just to pass.

### 31.3. Do not pick arbitrary default retention periods

References must point to approved policies by data class/purpose. CI logs, DLQs, and vendor retention may differ; never default everything to deletion after a single fixed number of days.

## 32. JSON: test execution evidence and limitations

~~~json
{
  "testRunRef": "data-leakage-it-demo-014",
  "environment": "isolated-integration",
  "appVersionRef": "build-demo-v12",
  "schemaVersionRef": "booking-api-v6",
  "policyVersion": 4,
  "purposeRef": "BOOKING_SUMMARY_VIEW",
  "principalRef": "synthetic-owner-a",
  "resourceScopeRef": "tenant-a-fixtures",
  "testMethod": "recursive-json-contract-and-cross-tenant-negative",
  "result": "PASS_FOR_TESTED_SCOPE",
  "evidenceRef": "safe-test-result-014",
  "rawPayloadInEvidence": false,
  "limitations": [
    "production vendor copies not tested",
    "broker backups not inspected",
    "non-HTTP paths evaluated separately"
  ]
}
~~~

### 32.1. Result statuses must not be conflated

| Result | Substantiated meaning |
|---|---|
| PASS_FOR_TESTED_SCOPE | Matches oracle for tested actor/sink/env/version |
| FAIL_CONFIRMED_IN_TEST | Unapproved data path observed in test |
| BLOCKED | Infrastructure/permissions prevented test execution; not PASS |
| PARTIAL | Some paths lack verification |
| UNKNOWN | Unable to verify a sink/copy or permission source |
| NOT_APPLICABLE | Evidenced that the sink does not exist in scope |
| QUARANTINED | Access restricted, erasure not yet proven |
| CLEANUP_VERIFIED_FOR_SCOPE | Managed copy verified within defined scope |
| RECIPIENT_ACKNOWLEDGED | Recipient only acknowledged request; deletion not yet certain |

### 32.2. Do not use a new PASS to erase an old incident

Fixing a serializer so new output is clean does not address data that previously entered brokers, APMs, warehouses, or vendors. Per-copy inventory, evidence, and remediation are required.

### 32.3. Risk-weighted closure

If 100 HTTP tests PASS while a single log sink still writes a secret marker, that is a high-priority failure. Never use pass percentages to mask risks at another trust boundary.

## 33. Test coverage, quality gates, and mutation testing

### 33.1. Test pyramid for data leakage

~~~mermaid
flowchart TB
    A["Data purpose/classification approved contracts"] --> B["Fast unit/mapper/schema tests"]
    B --> C["Authz + DB + broker integration tests"]
    C --> D["E2E HTTP/GraphQL/cache/egress tests"]
    D --> E["Lifecycle/revoke/restore exercises"]
    E --> F["Evidence review with limitations"]
~~~

### 33.2. CI gates should be multi-layered

- Schema/DTO allowlist contract checks.
- Secret/PII-in-source and artifact scanners.
- Unit tests for recursive field/record scopes.
- Database role/RLS negative tests.
- Error-path log/APM mock assertions.
- Broker envelope and DLQ integration tests.
- External egress to approved mock recipients.
- Controlled test cleanup and artifact inventory.
- Manual approval if policies/schemas/recipients materially changed.

### 33.3. Mutation testing helps detect weak tests

Use **mutations in test environments** to simulate dropping a tenant `WHERE` clause, serializing an extra field, or swapping authorized actors, then check if tests fail. The goal is testing oracle sensitivity—never deploy faults to production. Create fake mutations in test fixtures/code, never using real PII for demonstrations.

### 33.4. Duplicate tests missing paths

10 tests calling the same GET endpoint miss WebSockets, exports, or logs. Measure coverage by **data-flow edges, field classes, role/tenant matrices, and sink inventory**, not just test case count.

### 33.5. Evidence retention for CI

Test results can be stored on an artifact server. Never attach full raw requests on failure; record only safe test IDs, forbidden paths, results, env/versions, and remediation tickets. Clean up artifacts/screenshots/logs per policy so the test suite does not cause leakage itself.

## 34. Threat model for data leakage testing

| Threat/failure mode | Data path | Test/control |
|---|---|---|
| Excessive data exposure | Entity → JSON | Recursive allowlist |
| BOLA/IDOR | GET by resourceRef | Actor/record negative tests |
| Property-level access bypass | Nested API response | Field authorization |
| Mass assignment | Request JSON → entity | Input allowlist |
| Cross-tenant joins | SQL → data access | RLS/tenant predicates |
| Read replica stale access | DELETE/revoke → reader | Version/freshness tests |
| Shared cache cross-tenant | HTTP → Redis/CDN | Scoped keys and auth |
| GraphQL resolver bypass | Query nested fields | Resolver policy matrix |
| WebSocket role revoked | Long-lived session | Re-auth/recheck |
| Error body echoes input | Validation/exception | Safe error contracts |
| Debug log stores PII | Middleware → APM | Canary/log sink assertions |
| Token in tracing baggage | Context propagation | Header/attribute policy |
| Raw message key | Producer → broker | Envelope contract |
| DLQ contains original PII | Consumer error | Actual DLT inspection |
| CDC before/after images | Source → CDC/BI | Source projection |
| Broker replay after deletion | Old event → consumer | Current version gate |
| Search snippet reveals notes | Index → API | Source ACL + output tests |
| Count inference | Analytics filters | Small-group disclosure |
| Raw staging before masking | DB → export staging | Source-side projection |
| PDF redaction overlay | File → text layer | True redaction validation |
| CSV formula-like cell | Export → spreadsheet | Format-safe output |
| Public bucket/object version | Artifact store | IAM/versions test |
| Signed link forwarding | Export → download | Current owner/recipient check |
| Production snapshot in staging | Backup → dev environment | Provenance restrictions |
| CI report raw payload | Test → logs/artifacts | Safe assertion output |
| Secrets in git | Repo → remote | Credential scanning/rotation |
| Vendor receives wrong data | Adapter → SaaS | Contract/mock egress |
| Cloud region drift | Broker/bucket/provider | IaC and transfer registry |
| RAG cross-tenant context | Search → model prompt | Retriever ACL + prompt capture |
| AI tool unapproved egress | Agent → connector | Tool-level authorization |
| Backup restores deleted record | Snapshot → application | Current deletion ledger |
| Legal hold misuse | Retention-only → BI | Purpose isolation |
| False deletion proof | 404 because RLS | Privileged scoped verifier |
| Canary never exercised | Test sink receives nothing | Positive control |
| Dynamic schema field creep | DTO added secondaryEmail | Contract schema drift |
| Release config differs from test | Debug/prod exporter | Configuration parity review |
| Reviewer approves raw access | Unnecessary broad role | Separation of duties |
| User can download other's file | jobRef → object store | IDOR on artifact gateway |
| Wrong default for unknown label | Classification metadata missing | Fail safe |
| Secret leaked in metrics label | Error path → TSDB | Low-cardinality safe labels |

### 34.1. Threat modeling distinguishes four states

**Could access** is an exposure risk; **did access** requires evidence; **did transfer** requires destination/process evidence; **copy deleted** requires scoped verification methods. A failing property-level response test does not imply the entire DB was downloaded, nor should the risk be dismissed merely because exploitation isn't proven.

### 34.2. Verification can have side effects

Export/replay/delete/AI provider tests must run on fake data and authorized mocks/sandboxes; do not open broad production access to "verify," and do not run arbitrary destructive purges. Protect artifacts, test run IDs, and logs per policy.

### 34.3. Do not look only for direct PII

Unstructured notes, stable `customerRef`, location+time, hashed IDs, inferred health/finance labels, and small-group aggregates can still be sensitive. Classification rules and test design must consider content and linkability, not just field names.

## 35. Matrix of 100 data leakage test cases

The matrix below is organized by layer. Tests use **synthetic fixtures and approved scopes**. Results must measure actual boundary outputs rather than intended configurations.

| ID | Scenario | Expected outcome |
|---|---|---|
| T01 | GET private record when unauthenticated | Deny, no body exposed |
| T02 | User without role calls admin export | Deny |
| T03 | Tenant A GETs record belonging to tenant B | Deny |
| T04 | Actor A alters query tenantId to B | Server does not trust client |
| T05 | Actor A views same-tenant record B owned by another user | Deny if policy requires |
| T06 | Request multiple record IDs A/B | Do not return out-of-scope B |
| T07 | Search/autocomplete suggests tenant B record | Source ACL deny |
| T08 | Pagination cursor tampered/crosses scope | Reject or scope-bound |
| T09 | Total count discloses small group individually | Disclosure control |
| T10 | Client requests forbidden field via projection params | Deny/ignore per contract |
| T11 | JSON response adds customerEmail outside allowlist | Schema test fails |
| T12 | DTO source adds secondaryEmail | Not auto-serialized |
| T13 | Nested JSON customer.contact.phone | Recursive path test fails |
| T14 | Nested array contains record from another tenant | Per-record authorization fails |
| T15 | GET route returns full entity when only summary needed | Excessive field fails |
| T16 | PATCH contains isAdmin=true | Input allowlist denies |
| T17 | PATCH contains another user's tenantId | No reassignment |
| T18 | GraphQL nested resolver returns sensitive field | Field auth denies |
| T19 | GraphQL aliases/fragments hit another resolver | Same auth policy |
| T20 | GraphQL partial errors carry PII in extensions | Sanitized errors |
| T21 | gRPC metadata contains raw identity | No unapproved metadata |
| T22 | gRPC message adds sensitive protobuf field | On-wire schema gate |
| T23 | WebSocket tenant A subscribes to room B | Deny |
| T24 | WebSocket keeps pushing after role revocation | Recheck/disconnect |
| T25 | SSE error stream echoes raw request | Sanitized stream |
| T26 | HTTP response header contains email | Header contract fails |
| T27 | Redirect Location contains bearer-like token | No secret URLs |
| T28 | Invalid JSON error echoes body | Sanitized error |
| T29 | Validation error reflects password/token | Redact |
| T30 | Stack trace exposes SQL-bound contact | Logging fails |
| T31 | Cache key omits tenant, actor B reads A | Isolation fails |
| T32 | Shared CDN caches private response | Deny/no-store policy |
| T33 | Cached response still served after role revocation | Current auth check |
| T34 | Redis query cache retains corrected PII | Invalidation test |
| T35 | Search snippet contains old deleted note | Derived deletion fails |
| T36 | Reporting DB role SELECTs raw customers | Effective privilege fails |
| T37 | RLS omitted on second join | Cross-tenant DB test fails |
| T38 | App connects as table owner/BYPASSRLS | Threat model fails |
| T39 | Direct SQL client spoofs tenant session variable | Unsafe design blocked |
| T40 | Pool reuse keeps tenant A context for B | Isolation fails |
| T41 | Broad view owner privileges bypass caller policy | View/RLS review fails |
| T42 | Source query SELECT * into staging | Minimization fails |
| T43 | Read replica lag after source DELETE | Primary/verified replay/fail closed |
| T44 | Read permission revoked but replica is stale | Current auth state enforced |
| T45 | SQL audit/tracing stores literal email | Logging fails |
| T46 | Kafka value contains extra contactEmail | Envelope contract fails |
| T47 | Kafka key is customer email | Key allowlist fails |
| T48 | Message header contains access token | Header contract fails |
| T49 | Broker tenant A consumer receives tenant B | Consumer ACL/data auth fails |
| T50 | Outbox stores full CustomerDTO | Source minimization fails |
| T51 | Retry logger prints record.value | Safe logging fails |
| T52 | DLQ retains raw original payload past policy | Restricted/disposition review |
| T53 | DLQ error envelope carries auth header | Secret leak fails |
| T54 | Consumer replays event after deletion | Current version gate suppresses |
| T55 | CDC before-image contains old email | Filtering/purpose review |
| T56 | RabbitMQ ACK claimed as all copies erased | Claim rejected |
| T57 | Kafka offset committed yet record remains | Accurate lifecycle evidence |
| T58 | SQS visibility timeout causes duplicate | Idempotency test |
| T59 | Kafka tombstone leaves backup/mirror | Deletion PARTIAL |
| T60 | Schema registry compatible yet adds PII | Privacy contract review |
| T61 | User downloads summary CSV containing phone column | Export field test fails |
| T62 | CSV formula-like content left unhandled | Output safety test fails |
| T63 | XLSX hidden sheet contains email | Format inspection fails |
| T64 | PDF hides text with overlay leaving raw layer | True redaction fails |
| T65 | ZIP export contains unlisted secret file | Archive manifest fails |
| T66 | Filename/object key contains full name | Naming policy fails |
| T67 | Raw Parquet staging prior to final aggregate | Source minimization fails |
| T68 | Download job IDOR across users | Delivery authorization fails |
| T69 | Signed URL expired yet file persists | Do not claim deleted |
| T70 | Public bucket/object version stores PII | Storage policy fails |
| T71 | Test fixture taken from production dump | Provenance fails |
| T72 | Pseudonymized dataset retains mapping/linkability | De-identification review |
| T73 | CI console prints raw test token | Secret/logging fails |
| T74 | JUnit XML contains full request/response | Artifact minimization fails |
| T75 | Browser screenshot contains real test data | Testing policy fails |
| T76 | Preview environment exposes database publicly | Env isolation fails |
| T77 | Preview teardown leaves snapshot/volume | Cleanup PARTIAL |
| T78 | Repo commit includes .env with real key | Secret incident workflow |
| T79 | Untrusted PR job accesses production credential | CI permissions fail |
| T80 | Scanner PASSes while encrypted archive uninspected | Unknown/review |
| T81 | APM span baggage carries email | Telemetry minimization fails |
| T82 | Metrics label uses customerRef | Cardinality/privacy review |
| T83 | Error fallback sends full body to logging vendor | Egress fails |
| T84 | Approved SaaS sent marketingProfile outside purpose | Recipient contract fails |
| T85 | Vendor mock receives no request due to network down | BLOCKED, not PASS |
| T86 | Destination redirects to unapproved host | Egress policy denies |
| T87 | New SaaS region/subprocessor under old contract | Transfer review |
| T88 | RAG retriever for tenant A fetches chunk B | Source ACL fails |
| T89 | RAG output hides marker yet prompt sent B | Provider egress fails |
| T90 | AI tool follows prompt instruction to read other file | Tool authorization denies |
| T91 | AI embeddings auto-labeled anonymous | Classification review |
| T92 | Source corrected yet vector index keeps old chunk | Deletion propagation fails |
| T93 | Backup restore resurrects deleted record | Restore policy gate |
| T94 | DLQ replay after consent revocation | Suppress action |
| T95 | Retention-only data still feeds analytics | Purpose restriction denies |
| T96 | Deletion test uses verifier lacking read permission | UNKNOWN, not VERIFIED |
| T97 | Canary lacks positive control; mock never executed | BLOCKED/FAIL_FOR_COVERAGE |
| T98 | Test PASSes in sandbox while prod config differs | Limitations/re-run |
| T99 | 99 low-risk tests pass, 1 secret leak confirmed | Overall risk not green |
| T100 | API clean yet logs/vendors/backups unchecked | Overall PARTIAL |

### 35.1. Five mandatory test groups for pipelines

**Authorization:** anonymous, horizontal/vertical BOLA, record ownership, property permissions, cross-tenant, revoked roles.

**Data minimization:** source projections, DTOs/schemas, nested fields, exports, media/file contents, aggregate inference.

**Failure paths:** stack traces, logs/APM, retries/DLQs, crashes, external timeouts, malformed payloads.

**Lifecycle:** caches, deletion, correction, backup restores, RAG/indexes, vendors, and retention-only states.

**Test pipeline hygiene:** synthetic fixtures, CI artifacts, secrets, preview environments, recipient mocks, accurate result semantics.

### 35.2. PASS records both evidence and uncovered scope

~~~text
TEST_ID: T12
ENVIRONMENT: isolated-spring-boot-integration
SOURCE_FIXTURE: synthetic customer with secondaryEmail
APP_VERSION: synthetic-build-v6
PURPOSE: BOOKING_SUMMARY_VIEW
ACTOR: tenant-a-approved-owner
EXPECTED: approved fields only
OBSERVED: no secondaryEmail in JSON or inspected HTTP headers
RESULT: PASS_FOR_TESTED_HTTP_SCOPE
LIMITATIONS: broker, APM vendor, production backups not inspected
~~~

### 35.3. Do not create a real violation to prove a test

Create fake contacts, fake bearer markers, and mock providers. If a test requires cross-tenant checks, use only synthetic tenants A/B. If a real production data incident occurred, verify with authority under a separate runbook—never push raw records into CI.

### 35.4. Missing evidence is not evidence of safety

If a sink/collector did not run, the test is BLOCKED; if a scanner could not inspect an encrypted archive, the status is UNKNOWN or REVIEW. Never treat absence of matches as proof all data is safe.

## 36. Incident runbooks when data leakage tests detect flaws

A failing test must not automatically trigger destructive actions. Distinguish **flaws in synthetic environments** from **production exposures/incidents**. If a similar path exists in production, notify owners and assess risk; never copy real data into tickets as proof.

### 36.1. Runbook A — DTO adds a contact field in API

**Signal:** T12 fails because `secondaryEmail` appears in summary JSON.

1. Record test ID, build/schema/policy version, and forbidden JSON path; do not print full bodies.
2. Block merge/release according to severity and tested environment.
3. Identify the serializer/mapper, DTO getter, GraphQL resolver, or new auto-mapping.
4. Fix the explicit output allowlist and add a new-field regression test.
5. Run positive owner-scope, negative cross-tenant, nested array, and error-path tests.
6. Check routes sharing the DTO, CSV exports, caches, and documentation.
7. If the faulty version reached production, inventory response caches, logs, exports, and actual recipients per evidence.
8. Data owner/security assess copy/incident handling as needed; do not close simply because new code passes.
9. Report tested scope results and uninspected sinks.
10. Add a change review trigger whenever models/schemas/serialization libraries change.

### 36.2. Runbook B — Canary appears in APM or exception logs

1. Confirm the marker is synthetic and the sink/testRunRef is authorized.
2. Restrict body/header/trace baggage capture under change control.
3. Identify the service, middleware, agent version, endpoint, and error route causing the leak.
4. Inspect other log/trace stores in the data map without dumping raw content.
5. Fix logging policies, safe error codes, redaction, and sampling.
6. Re-test success/error/retry paths and auto-instrumentation.
7. Review access and retention of created log artifacts; if real PII is involved, follow incident/vendor processes.
8. Ensure test reports contain only safe marker refs and matched sinks.
9. Mark PARTIAL if provider logs or backups remain unverified.
10. Assign owners and review deadlines for unknown copies.

### 36.3. Runbook C — Cross-tenant test fails

1. Confirm synthetic tenant B record exists via positive control.
2. Restrict the affected endpoint/permission under the authorization change plan.
3. Check identity mapping, client-supplied `tenantId`, record ownership, and joins.
4. Check DB effective roles, RLS, view-owners, cache keys, and search scopes.
5. Test related batch endpoints, nested GraphQL, file downloads, and exports.
6. Use fixtures with different actors/tenants to rule out fixture defects.
7. Assess production access logs and export events with proper authority; do not assume everyone was viewed.
8. Fix source authorization/DB guards and add negative regressions.
9. Check rate/volume detection and revoke stale links if needed.
10. Closure reports separate **risk / confirmed access / unknown**.

### 36.4. Runbook D — PII copied from queue to DLQ

1. Identify actual values/keys/headers and exception/DLT envelopes.
2. Do not paste raw messages into issue trackers for triage.
3. Restrict inspect/redrive access and check current topic/queue policies.
4. Stop generating new raw DLTs or switch to safe metadata handlers per approval.
5. Inventory main topics, retries, DLQs, replicas, logs, mirrors, and vendor/analytics consumers.
6. Classify DLQ data separately; never automatically assign a lower classification.
7. Check retention/holds; do not arbitrarily purge the whole queue.
8. Run synthetic poison-message tests inspecting actual serialized bytes.
9. Block stale replays after correction/deletion.
10. Report per-copy evidence and pending areas.

### 36.5. Runbook E — Production data detected in CI/staging

1. Restrict access to related environments, artifacts, logs, and preview URLs.
2. Identify the source: snapshot, fixture, screenshot, debug capture, or test import.
3. Never move production dumps onto developer laptops to investigate.
4. Check commit/build/artifact histories and recipients with proper authority.
5. Revoke exposed secrets if real credentials are found.
6. Assess data, permissions, and legal/contract/incident implications with security/privacy.
7. Replace seeds with synthetic data or verified approved transformations.
8. Clean managed copies per policy/holds; check snapshots/versions and runner caches.
9. Add provenance gates, CI permission separation, and artifact retention.
10. Report `VERIFIED_FOR_MANAGED_SCOPE`/`PARTIAL`/`UNKNOWN` honestly.

### 36.6. Runbook F — Egress mock detects out-of-schedule recipient data

1. Confirm the mock is wired properly and positive controls pass.
2. Analyze extra field paths, producer adapters, and approved purposes.
3. Block releases/disable faulty transfer paths if authorized.
4. Check HTTP headers/query params, retries, SDK logging, and transformations.
5. Fix the explicit recipient payload allowlist.
6. Test vendor timeouts, redirects, and approved/unapproved destinations in sandbox.
7. Review changes to data-sharing agreements, subprocessors, and regions.
8. If the faulty version ran outside tests, investigate payloads sent to real recipients.
9. Request recipient attestations when appropriate; ACK is not verified deletion.
10. Closure includes limitations and downstream owners.

### 36.7. Runbook G — Deleted data reappears after restore

1. Isolate the synthetic restore; do not open APIs/consumers before current-state gates.
2. Verify `sourceVersion`/deletion decisions/retention-only/holds from authorities.
3. Check DB/read replicas, Kafka retries/DLQ, Redis, search/RAG, BI, and exports.
4. Prevent old events from upserting deleted rows or delivering to recipients.
5. Apply current deletion ledgers and version guards in the test environment.
6. Verify with properly authorized actors; never rely on 404 from a forbidden actor.
7. Check restore workflows, snapshots, and replay ordering.
8. Test that positive records remain valid operationally, avoiding indiscriminate erasure.
9. Record per-copy state and operator approvals/limitations.
10. Update DR runbooks and regression tests.

### 36.8. Runbook H — RAG returns documents from another tenant

1. Halt/restrict affected retrieval/tool routes within scope.
2. Confirm canary B and current actor A are synthetic data.
3. Check source document ACLs, index metadata, chunk indexing, and tenant joins.
4. Inspect retriever results before the model, fake model requests, and outputs.
5. Fix retrieval filtering **before** provider context; test prompt injections cannot bypass tool auth.
6. Review prompt logs, vector stores, provider caches, and vendor data schedules.
7. Test new documents, deleted documents, small-group inference, and auth revocation.
8. If production is affected, evaluate actual disclosure with authority and evidence.
9. Use safe reporting; never attach raw retrieved confidential chunks.
10. Record verified test scope and unknown external copies.

### 36.9. Example scoped conclusion

> Fixed the over-sharing source at the booking summary endpoint and tested using synthetic tenants A/B; field allowlist, HTTP headers, and cross-tenant negative tests passed in isolated integration build X. This test round provides no evidence to conclude that production response caches, APM vendor logs, previously generated export files, or browser downloads were deleted. Out-of-scope items have assigned owners and are tracked separately. **Status: PARTIAL_PENDING_DOWNSTREAM_EVIDENCE.**

## 37. Case study: data leakage testing for a booking platform

**Hypothetical architecture:** Spring Boot booking API, PostgreSQL primary/read replica, Redis, Kafka with retry/DLQ, managed object storage, BI/warehouse, notification vendor, RAG search, and CI/CD creating preview environments.

Data includes:

~~~text
appointments(
    appointment_ref,
    tenant_id,
    customer_ref,
    status,
    start_at,
    contact_email,
    phone_number,
    support_notes,
    source_version
)

customer_preferences(
    customer_ref,
    tenant_id,
    reminder_allowed,
    marketing_allowed,
    policy_version
)

audit_events(
    safe_event_ref,
    policy_ref,
    actor_scope_ref,
    outcome,
    created_at
)
~~~

### 37.1. Three use cases to distinguish

| Use case | Permitted | Forbidden |
|---|---|---|
| Booking summary | `appointmentRef`, `status`, `startDay` for owner/case actor | Email, phone, raw notes |
| Monthly BI | Month/status/count per approved scope | Full customer dump |
| Reminder dispatch | Current approved contact at notification boundary | Marketing history/raw support notes |

### 37.2. Initial simulated flaws

1. Summary DTO exposes `secondaryEmail` after a schema update.
2. Tenant A succeeds in GETting record B due to a missing tenant predicate in a join.
3. Redis cache key omits `tenantRef`.
4. Error handler logs request bodies containing fake contact markers.
5. Kafka event sends full `CustomerDTO` into main topic/DLQ.
6. CSV report includes `customerRef` and phone even though only counts are needed.
7. CI preview environment loads an unapproved full production-derived fixture.
8. RAG retriever returns tenant B support notes to actor A.
9. Signed download link remains usable after role revocation.
10. Backup restore resurrects old records and events.

### 37.3. Test data design

Create:
- Tenant A: `owner-a`, `support-a`, `customer-a-17`, fake email A, and private note canary A.
- Tenant B: `owner-b`, `customer-b-41`, fake email B, and private note canary B.
- Valid record A, valid record B, one deleted A v3, one restricted B.
- Source versions v1/v2/v3 to test stale replays.
- Fake vendor recipient matching purpose and fake unapproved recipient.
- Fake logs, fake broker, safe file artifacts, and fake RAG index.
- Data-owner-approved output contracts for each use case.

### 37.4. End-to-end test workflow

~~~mermaid
sequenceDiagram
    participant QA as Test suite
    participant P as Approved policy oracle
    participant API as Booking API
    participant DB as Synthetic DB
    participant Q as Test broker/DLQ
    participant V as Mock vendor
    participant L as Fake logs/APM
    participant E as Evidence recorder

    QA->>P: Load purpose/field/tenant contract
    QA->>DB: Seed tenant A/B and synthetic canaries
    QA->>API: Authorized owner A summary
    API->>DB: Query approved projection
    DB-->>API: Scoped synthetic data
    API-->>QA: HTTP response
    QA->>E: Assert approved fields only
    QA->>API: Unauthorized tenant A -> record B
    API-->>QA: Deny under security contract
    QA->>Q: Trigger fake error/retry
    QA->>V: Exercise approved mock egress
    QA->>L: Collect safe log signals
    QA->>E: Assert no forbidden canary at inspected sinks
    QA->>E: Record environment/versions/limits
~~~

### 37.5. Flaw-to-test map

| Flaw | Minimum test | Evidence |
|---|---|---|
| DTO extra field | Recursive JSON allowlist | Forbidden path only |
| Cross-tenant JOIN | Positive B control + A negative | Status + safe testRef |
| Cache key | Requests A→B and B→A | No marker crossover |
| Logging raw request | Synthetic error path | Fake sink matched fields |
| Kafka full DTO | Actual envelope contract | Disallowed JSON/header paths |
| CSV raw contact | Final + staging schema tests | Approved column set |
| CI raw fixture | Provenance and artifact scan | Safe source/classification refs |
| RAG context | Retriever + provider mock | No B chunks in A context |
| Stale signed link | Role revocation then download | Deny, not erasure claim |
| Restore | Old snapshot + current ledger | No reappearance within test scope |

### 37.6. Which tests re-run after fixing each flaw?

**DTO:** mapper unit tests, API integration, GraphQL/export routes sharing the entity, logs/error paths, CI scans.

**Tenant filter:** DB RLS/join tests, API/search/cache/batch/export tests, current roles.

**Queue:** serializer, keys/headers, outbox, retries/DLQ, replay after delete, actual broker ACLs.

**RAG:** document source ACLs, retriever, prompts, tool authorization, provider mocks, and deletions.

**CI/staging:** provenance, runner permissions, artifact retention, teardown, backup inventories.

### 37.7. "Bug fixed" does not mean old copies vanished

If an older version emitted emails to CDN/caches, Kafka, or vendors, passing tests on the new release does not remove historical copies. Remediation workstreams must track actual recipients/versions rather than substituting test results for return/deletion agreements.

### 37.8. Final report structure

~~~json
{
  "releaseRef": "booking-build-demo-12",
  "environment": "isolated-integration",
  "httpFieldContract": "PASS_FOR_TESTED_SCOPE",
  "tenantAuthorization": "PASS_FOR_TESTED_SCOPE",
  "mockEgressContract": "PASS_FOR_TESTED_SCOPE",
  "queueEnvelope": "PASS_FOR_TESTED_SCOPE",
  "ciFixtureProvenance": "PASS_SYNTHETIC_ONLY",
  "ragSourceAcl": "PASS_FOR_TESTED_SCOPE",
  "restoreReappearance": "PARTIAL",
  "productionApmCopies": "UNKNOWN",
  "vendorBackups": "UNKNOWN",
  "overallStatus": "PARTIAL",
  "limitations": [
    "No assertion that all production copies were erased",
    "No assertion covering untested client devices"
  ]
}
~~~

## 38. KPIs/SLOs and evidence for a data leakage testing program

| Metric | What it tells you | Caution |
|---|---|---|
| Authorized data-flow coverage | How many edges/sinks have tests | Zero gaps may reflect missing discovery |
| High-risk field contract coverage | PII/secret outputs with allowlists | Contracts fail if runtime diverges |
| Cross-tenant negative pass | Scoped BOLA defenses | Does not replace production monitoring |
| Positive control ratio | Negative tests backed by real fixtures | Missing fixtures cause false PASS |
| Runtime serialized-schema drift | Newly exposed fields | Unit tests may miss middleware |
| Error-path log PII signals | Whether logs/APM hold raw markers | Sampling may skip paths |
| Broker/DLQ envelope coverage | Keys/values/headers/retries | Topic backups remain out of scope |
| CI secret/PII scan findings | Credentials/data in repos/artifacts | Scanner false negatives |
| Unowned fixtures/data copies | Testing data lacking owners | Artifact names do not guarantee contents |
| Prod-derived test-data inventory | Any approved subsets | Pseudonym != anonymous |
| External recipient mock coverage | Egress purposes/fields | Mocks do not prove vendor retention |
| Cache isolation negative tests | Cross-tenant cache reuse | Must test both warm and cold |
| RAG source ACL regression | Chunk/prompt/tool permissions | Clean answer alone is insufficient |
| Delete propagation test coverage | Sinks verified after source delete | Avoid claiming all-copy erasure |
| Restore reappearance incidents | Did old data come back? | Sandbox tests differ from real DR |
| Policy revocation latency | Are revoked rights still served? | Time semantics depend on purpose |
| Leak finding remediation age | How long unfixed flaws persist | Age does not equal severity |
| Test suite blocked/unknown | Coverage lacking evidence | Do not merge BLOCKED into PASS |
| Raw payload in test logs | Test suite multiplying data | Synthetic still requires policy |
| High-risk release gate overrides | Are bypasses governed? | Exceptions require owner/expiry |
| Historical vendor copy backlog | Remediation outside the app | ACK is not verified deletion |
| Test fixture cleanup success | Is temp data cleaned up? | DB volumes/backups can remain |
| Data minimization improvements | Reduced unnecessary data movement | Minimization must preserve business contracts |

### 38.1. SLOs must not reward skipping tests

A build can release faster by skipping database/broker integration tests, yet assurance quality drops. Measure **lead time, coverage, residual risk, blocked tests, and ownership** together; never prioritize CI throughput over privacy policy.

### 38.2. Severity differs from pass percentage

One secret token in a CI artifact can be far graver than ten warnings about synthetic email patterns. Prioritize by **sensitivity, actual exposure, scope, exploitability, recipient, persistence, and remediation options**, not red-line counts.

### 38.3. Report what could not be verified

If vendor backups or user browser downloads are outside the test suite, report UNKNOWN with an owner and evaluation plan. Never hide limitations behind "all data leakage tests passed."

## 39. Mistakes when designing data leakage tests

1. **Testing only HTTP 200 without checking excess response fields.**
2. **Generating expected fields from the very DTO under test.**
3. **Assuming that if the UI hides an email, the backend did not send it.**
4. **Testing that a user is denied when the test record does not actually exist.**
5. **Checking only status codes while ignoring bodies/headers/errors.**
6. **Checking only top-level JSON while ignoring nested fields/arrays.**
7. **Failing to test actual serialized bytes or framework middleware.**
8. **Assuming a read-only role cannot leak data via SELECT.**
9. **Validating only client-sent `tenantId` rather than verified principals.**
10. **Using an always-ALLOW mock authorization and calling it a cross-tenant test.**
11. **Using a superuser principal across all database tests.**
12. **Forgetting view-owners, RLS bypasses, group grants, and function permissions.**
13. **Assuming GraphQL resolvers automatically inherit root query auth.**
14. **Failing to test WebSocket sessions after role revocation.**
15. **Failing to test signed export/download links after permission changes.**
16. **Failing to check tenant cache keys or data freshness.**
17. **Assuming API 404 means data has been deleted.**
18. **Testing only the final CSV while ignoring raw staging files.**
19. **Using `SELECT *` and relying on the final mapper to drop fields.**
20. **Failing to scan XLSX hidden sheets or PDF text layers.**
21. **Failing to inspect ZIP entries, filenames, and file metadata.**
22. **Assuming encrypted objects automatically satisfy data minimization.**
23. **Assuming hashed stable IDs are anonymous.**
24. **Using an email regex as the sole test oracle for all data classes.**
25. **Failing to review small-group aggregate inference.**
26. **Using production dumps as default fixtures.**
27. **Assuming pseudonymized production data is automatically cleared for dev.**
28. **Committing a real secret to prove a scanner works.**
29. **Printing raw responses into assertion failures/JUnit XML.**
30. **Neglecting CI screenshots, videos, reports, and test snapshots.**
31. **Assuming deleting a preview environment deletes all its backups.**
32. **Failing to isolate test runner secrets from untrusted pull requests.**
33. **Sending synthetic canaries to unauthorized public endpoints.**
34. **Lacking a positive traffic control when testing marker absence.**
35. **Treating network timeouts/zero traffic as a DLP PASS.**
36. **Failing to test error paths, exception logs, and APM exporters.**
37. **Ignoring message keys/headers/DLQs just because the body is clean.**
38. **Assuming Kafka offset commits or RabbitMQ ACKs mean erased.**
39. **Assuming SQS visibility timeouts mean message deletion.**
40. **Failing to test source corrections/deletions prior to replay.**
41. **Failing to inventory vendor, support tool, log, RAG, and BI copies.**
42. **Inspecting only the final RAG answer while ignoring retrieved context/prompts.**
43. **Trusting prompt instructions to authorize instead of tool authorization.**
44. **Confusing ML train/test leakage with privacy disclosure leakage.**
45. **Assuming embeddings no longer hold personal data.**
46. **Testing retention by purging production queues without authorization.**
47. **Ignoring legal holds/retention-only states before cleanup.**
48. **Calling a vendor ACK "all copies deleted."**
49. **Reporting 100% pass while BLOCKED/UNKNOWN tests remain.**
50. **Failing to review test oracles after source schemas/recipients change.**

### 39.1. A major flaw often spans multiple layers

For instance, a full `CustomerDTO` enters Kafka while simultaneously getting logged by the error handler, written to the DLQ, forwarded to BI, and backed up. Fixing the producer stops new flows, yet old copies follow separate lifecycles. Code testing and historical copy investigation are related workstreams, not identical ones.

### 39.2. "Less data" must still meet business needs

An API stripping fields needed by an authorized recipient breaks functionality. Minimization is not banning every field; it means **right fields, right actor/record, right purpose, right recipient, and right time**.

## 40. Hands-on exercises: building a data leakage test system

**Context:** A multi-tenant booking platform runs Spring Boot, PostgreSQL, Redis, Kafka, BI, S3-like object storage, an email vendor, RAG, and CI/CD. The QA team wants to add a test suite preventing over-sharing and curbing production record usage in tests.

### Task 1 — Data inventory and trust boundaries

Map source → API → DB → cache → queue/DLQ → export → vendor → AI/RAG → CI/artifacts. List data classes, owners, approved purposes, identity/tenant scopes, storage locations, retention, and recipients.

### Task 2 — Business policy oracle

Define at least three use cases: booking summary, monthly aggregate, and notification. For each, specify approved field paths, authorized actors, recipients, and forbidden fields. Never use the full DTO as the expected template.

### Task 3 — Synthetic test dataset

Create at least two tenants A/B, owners, support roles, disabled users, fake booking/contact notes, one deleted/corrected record, and a synthetic canary per tenant. Document provenance and cleanup.

### Task 4 — Negative BOLA tests

Write tests where actor A accesses record B, backed by a positive owner B control. Extend to batch IDs, nested responses, search snippets, and file downloads.

### Task 5 — Excessive field detection

Add `secondaryEmail` to the entity while keeping the approved three-field output contract. Run actual serialized HTTP tests and demonstrate failure if the serializer auto-expands.

### Task 6 — Mass assignment

Send synthetic requests attempting to set `role`, `tenantId`, or non-writable internal note fields. Test that the server ignores/rejects per policy, rather than checking only UI input forms.

### Task 7 — Recursive JSON path verifier

Write a helper checking nested fields in objects/arrays, allowed types, and content markers. State limitations regarding empty arrays, PII-bearing strings, and non-JSON formats.

### Task 8 — Error/log tests

Trigger synthetic validation exceptions and downstream mock timeouts. Check HTTP errors, application logs, gateway logs, fake APM collectors, safe correlation metadata, and absence of fake token markers.

### Task 9 — Database/RLS integration

Use an isolated PostgreSQL fixture instead of a mock database when evaluating roles/RLS. Test users A/B, view-owners, group grants, pool context, and raw-reporting permissions.

### Task 10 — Cross-tenant cache

Have actor A warm the cache, then have B request the same path/ID pattern. Check cache key scope and response isolation, then revoke roles and test stale cache access.

### Task 11 — Broker envelope

Inspect appointment event payloads/keys/headers on a test broker; ensure no `contactEmail` or out-of-purpose bearer tokens appear. Trigger exceptions to inspect actual DLQ envelopes.

### Task 12 — Retries/replay

Produce event v19 and corrected source v22; verify consumers do not send old fake contacts. Test duplicates, source outages, inbox/outbox crashes, and current-state gates.

### Task 13 — CSV/XLSX/PDF

Design an export containing only monthly aggregates. Inspect final outputs alongside staging, hidden sheets, PDF text layers, safe filenames, and formatted cells with fake inputs.

### Task 14 — CI artifacts

Create a test job producing screenshots, JUnit reports, and fake logs; check that no test bearer markers or production files appear. Review access/retention and preview environment teardown.

### Task 15 — Production-derived test data exception

If a team requests using a production copy with hashed emails, determine required approvals, re-identification risks, source fields, mappings, sandbox ACLs, retention, legal/contract reviews, and synthetic alternatives.

### Task 16 — SaaS egress mock

Build a fake notification/analytics recipient. Check payload field contracts, exact endpoints, and positive traffic; add unauthorized destinations, redirects, and timeouts. Never use real internet services as test sinks.

### Task 17 — RAG source ACL

Have RAG index two synthetic documents A/B. Queries by actor A must exclude B from retrieved context, fake provider prompts, final answers, and caches. Test revoked roles and deleted sources.

### Task 18 — ML leakage

Given an ML model predicting cancellation rates, build separate tests for target leakage, train-only preprocessing fits, temporal/entity splits, and `availableAt`. Explain how ML methodological leakage differs from data disclosure.

### Task 19 — Deletion and restore

Delete a synthetic record at the source, verify replicas/caches/queues/warehouses/RAG within scope, then restore an old snapshot. Only open consumers when current deletion ledgers apply properly; report unknown backup/vendor copies.

### Task 20 — Test coverage matrix

Select 30 of the 100 test cases, mandating actor/tenant/property, logs, message DLQs, bulk exports, CI artifacts, RAG context, vendor mocks, revoked roles, deletion, and restores. Assign severity, owner, environment, evidence, and regression triggers.

### Task 21 — Incident report

Simulate an older release that leaked `contactEmail` into responses and APM. Write a report separating: tested code fix, actual historical exposure evidence, pending copies, vendor handling, current policies, and limitations. Do not close everything with a single endpoint PASS.

### Task 22 — A zero-storage alternative

If BI only needs monthly counts, design an aggregate API or view-only dashboard instead of a raw customer dump. Compare utility, testability, linkability, retention, backups, and performance.

### Task 23 — Negative test quality

Simulate a wrong-tenant record test where the fixture record does not exist. Explain why a 404 PASS gives false confidence and rewrite the test with a positive owner control.

### Task 24 — Canary egress design

Create a synthetic marker, allowed/forbidden sink registry, and collector storing only presence flags. Test both successful egress and denied destinations; if the fake endpoint is never called, what is the test status?

### Task 25 — QA acceptance memo

Draft a memo covering: purpose, covered sources/sinks/identities, app/schema/policy versions, 100-case matrix coverage, HIGH findings, blocked tests, unknown copies, retest plan, and signoff. Avoid claiming system-wide "zero leakage" if only a sandbox was tested.

### Suggested rubric

| Criterion | Indicators of mastery |
|---|---|
| Business purpose | Use-case/recipient contracts independent of DTOs |
| Data classification | Direct, quasi, inferred, secret, nested, metadata |
| Authorization | Horizontal/vertical/property, multi-tenant, and stale rights |
| Synthetic safety | No production PII in CI by default |
| Test quality | Positive controls, negative tests, bounded scope |
| Runtime | Actual serialization, DB roles, queue envelopes, log exporters |
| Egress | Approved mock recipients, no unapproved internet calls |
| Lifecycle | Correction/delete, caches, DLQs, backups/restores |
| AI | Retriever/prompt/tool boundaries, separating ML leakage |
| Evidence | Safe artifacts, `PASS_FOR_SCOPE`/`PARTIAL`/`UNKNOWN` |
| Remediation | Historical copies handled separately from code fixes |
| Utility | Legitimate flows still work properly with minimal data |

## 41. Data leakage testing acceptance checklist

### 41.1. Data map, purpose, and test oracle

- [ ] Data owners, processing purposes, and approved recipients are identified.
- [ ] Data breaches, exposures, over-sharing, and ML data leakage are distinguished.
- [ ] Source/sink inventory covers APIs, DBs, queues, logs, exports, BI, AI, and backups.
- [ ] Every data class has appropriate labels, without missing direct/quasi/inferred identifiers.
- [ ] Approved field/record scopes are defined independently of current code.
- [ ] Field allowlists apply recursively to paths and nested data.
- [ ] Unknown fields/recipients have clear deny/review behavior.
- [ ] Test cases bind actor, tenant, purpose, environment, and policy version.
- [ ] Test plans include positive controls and negative assertions.
- [ ] A regex scanner is not used as the sole test oracle.

### 41.2. Test data and environments

- [ ] Synthetic fixtures are the default for CI and dev/test.
- [ ] No production dumps or real secrets are used as canaries.
- [ ] If production-derived samples are needed, approved purpose/ACLs/retention and risk reviews exist.
- [ ] At least two synthetic tenants, multiple actors, and multiple record states exist.
- [ ] Canary markers contain no real identifiers or usable secrets.
- [ ] Canaries route only to test sinks within authorized scope.
- [ ] Preview/staging environments do not automatically access production data/credentials.
- [ ] Test containers, volumes, CI artifacts, and snapshots have defined lifecycles.
- [ ] Screenshots/JUnit reports/logs do not replicate raw customer payloads.
- [ ] Positive traffic controls ensure collectors actually observe paths.
- [ ] `BLOCKED` is never recorded as `PASS` when tests fail to execute.

### 41.3. API, database, and cache

- [ ] HTTP statuses, response bodies, headers, errors, and redirects are verified.
- [ ] Anonymous, horizontal, vertical, and property-level auth tests are complete.
- [ ] Batches, nested GraphQL, gRPC metadata, and WebSocket subscriptions are reviewed when used.
- [ ] Input mass-assignment fields are denied per policy.
- [ ] Output DTOs do not serialize raw entities/full `CustomerDTO`.
- [ ] Nested/array JSON fields and unknown schema changes are tested.
- [ ] Authorized B positive control precedes negative actor A tests.
- [ ] SQL projections fetch only needed data, without `SELECT *` into unnecessary staging.
- [ ] DB roles/grants, view-owners, and RLS are tested with actual identities.
- [ ] Pool tenant contexts do not leak across requests.
- [ ] Cache/CDN/search keys and source ACLs prevent cross-tenant leaks.
- [ ] Role revocations, corrections, and deletions do not serve stale sensitive data against policy.
- [ ] HTTP 404 from an unauthorized verifier is never used as proof of deletion.

### 41.4. Messaging, logs, exports, and external recipients

- [ ] Message values/keys/headers/trace contexts have minimal contracts.
- [ ] Outboxes/retries/DLQs and CDC before/after images are tested.
- [ ] Replays and duplicates produce no unauthorized side effects.
- [ ] Kafka offsets, RabbitMQ ACKs, and SQS visibility/deletions are properly understood.
- [ ] Error handler/APM/gateway logs do not print raw tokens/PII.
- [ ] Metric labels avoid unnecessary customer emails/IDs.
- [ ] CSV/XLSX/PDF/ZIP/file metadata are checked per format.
- [ ] Staging files and export endpoints enforce field/record scope.
- [ ] Download links recheck recipient/owner/time.
- [ ] Mock vendors capture exact purposes/recipients and payload fields.
- [ ] SaaS provider/region/subprocessor changes trigger reviews.
- [ ] HTTP 200/receipts are not treated as deleted vendor copies.

### 41.5. AI, lifecycle, and assurance

- [ ] RAG retrievers enforce source ACLs before building prompts.
- [ ] Provider prompts and outbound tool calls are tested using mocks.
- [ ] Embeddings and inferred labels receive appropriate classification.
- [ ] ML train/test leakage tests are separated from privacy disclosure tests.
- [ ] Source corrections/deletions include per-sink propagation checks.
- [ ] Retention-only/legal holds are not used or deleted out of scope.
- [ ] Backup restores and broker replays do not resurrect old data against policy.
- [ ] Vendor/backup/browser copies have owners and documented limitations.
- [ ] Evidence records only safe refs, methods, outcomes, scopes, and versions.
- [ ] `PASS_FOR_TESTED_SCOPE` is never overstated as system-wide `ZERO_LEAK`.
- [ ] `PARTIAL/UNKNOWN` items have owners and remediation steps.
- [ ] Test suite coverage is reviewed by data-flow edges and risk.
- [ ] Code fixes do not automatically close historical copy remediation.
- [ ] Subject-matter QA, security, legal, and contractual reviews occur in dedicated steps.

**Remember:** *Data leakage testing* verifies whether data **reaches the right person, for the right purpose, with the right fields/records, in the right environment/recipient, and at the right time**, while controlling copies generated across development, testing, and operations. An API that omits email can still leak data in **headers, errors, logs, caches, queues/DLQs, export staging, CI artifacts, RAG contexts, or vendors**. Start with a **purpose-based test oracle**, use **synthetic tenants/canaries and positive controls**, check **authorization + actual serialized outputs + egress + lifecycle**, and record evidence strictly within the verified scope. A PASS in a sandbox does not prove all copies were deleted or all recipients are safe; anything unverifiable must be reported as **PARTIAL/UNKNOWN** with an owner, rather than masked by a green test pass rate.
