# Non-disclosure testing: verifying masking and redaction across the entire processing pipeline

## Learning objectives

After this lesson, learners can:

1. Explain **non-disclosure testing**, distinguishing masking, redaction, omission, tokenization, encryption, pseudonymization, and aggregation.
2. Build a **field × purpose × actor × operation × recipient × sink** matrix to define permitted and prohibited outputs accurately.
3. Use **synthetic fixtures, controlled markers, nested data, encoding variants, and free text** to test pipelines and detect plaintext.
4. Test APIs/UI/errors/logs/tracing/APM, brokers/DLQs, ETL/CSV/PDF, caches, backups, test data, and AI/RAG.
5. Write negative assertions, contract tests, Spring Boot/MockMvc, YAML policies, and Gherkin while handling false positives/false negatives.
6. Organize CI/CD quality gates, analyze coverage, monitor deployments, and store evidence safely.
7. Understand that passing at specific observation points **does not prove absolute zero leakage across all scenarios**.

> **Principle:** Masking/redaction testing must prove both **what is permitted to appear** and **what must not appear** at defined boundaries. Asterisks in the UI offer zero protection if APIs, logs, files, or external systems still receive plaintext.

This lesson belongs to the **Masking and redaction** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. The module drives data classification and minimization from inventory, sensitivity labels, processing purposes, and sharing scopes to masking, collection limits, retention, deletion, and protecting logs, copies, and test data across the lifecycle.

## 1. Concept of non-disclosure testing

**Non-disclosure testing** verifies that sensitive data or information inferable from it does not reach **unauthorized actors, purposes, operations, record scopes, or recipients** across defined flows and sinks.

Examples:

- Partner A reads addresses for orders belonging to Partner B.
- Dashboards display masked emails while JSON contains raw emails.
- Validation errors echo user-entered phone numbers.
- HTTP body loggers record payloads before redaction runs.
- CSV reports needing only counts include raw rows.
- PDFs have black overlays while text layers remain extractable.
- RAG injects tenant B's profile snippets into tenant A's prompt.
- Backup restores bring deleted raw data back into an API.

### 1.1. API example

**Permitted contract:**

~~~json
{
  "ticketId": "DEMO_TICKET_100",
  "emailMasked": "c***@example.invalid"
}
~~~

**Violating response:**

~~~json
{
  "ticketId": "DEMO_TICKET_100",
  "emailMasked": "c***@example.invalid",
  "customerEmail": "contact-demo@example.invalid"
}
~~~

If a test checks only that `emailMasked` exists, it passes mistakenly. Tests must assert **`customerEmail` is absent**, with zero raw data in nested fields, headers, errors, or out-of-scope downstream sinks.

### 1.2. Verifiable invariant

~~~text
For each output within the defined observation scope:
    fields must be within approvedFields(actor, purpose, recipient)
    records must be within authorizedRecords(actor, tenant, relation)
    raw sensitive values must not appear where
        omit, redact, mask or aggregate is required
~~~

Invariants alone do not verify every system state; explicitly define **test samples, observation points, policy versions, and exclusions**.

### 1.3. Marker absence alone is insufficient

If a log collector is stopped or an event never fired, missing markers do not prove redaction worked. Tests must **exercise the code path, confirm active sinks**, and verify both schemas and values.

## 2. Distinguishing the techniques

| Technique | Outcome | Core test | Residual risk |
|---|---|---|---|
| **Display masking** | Shows only a slice | Format matches; raw absent out of scope | Visible slice may remain identifying |
| **Redaction** | Removes/obscures hidden parts | Raw unrecoverable from released copy | Metadata, text layers, revisions |
| **Omission** | Field/record absent | Assert property/record missing | Source, logs, backups may retain it |
| **Tokenization** | Reference replaces raw | Domain/recipient match; detokenize gated | Linkable tokens, mapping exists |
| **Encryption** | Key-protected ciphertext | No raw outside boundary; keys governed | Data pre-encrypt/post-decrypt |
| **Pseudonymization** | Reduces direct links | Verify linkage risk | Not automatically anonymous |
| **Aggregation** | Emits summary totals | Small groups, differencing, cross-queries | Membership/attribute inference |
| **DLP/detectors** | Rule-based detection | Recall, false negatives, formats | Cannot catch all PII |

### 2.1. Omission beats masking when unneeded

A reporting workload needing only order counts should receive **schema-approved aggregates**, not starred-out email fields.

### 2.2. UI masking is not server redaction

If raw emails enter the browser and client CSS/JS hides them, data still surfaces in network inspectors, hydration state, client caches, or extensions. Tests must inspect **wire payloads and DOM/SSR**.

### 2.3. PDF redaction is not drawing black boxes

If text stays in text layers, annotations, or metadata, releases still leak. Tests must inspect extractable text, rendered views in suitable apps, hidden layers, and attachments.

### 2.4. Encryption does not replace minimization

Unneeded fields should not be collected even if encrypted. Encrypted data still requires permissions, retention, and post-decryption controls.

## 3. Policy-driven test oracles

A **test oracle** is the approved expected baseline. You cannot ban emails everywhere if a Notification Service legitimately needs them at one boundary. Define **purpose, actor, needed data, action, recipient, duration, and generated data**.

### 3.1. Oracle sources

- Data inventories, field categories, classifications, owners.
- Purpose registries and necessity matrices.
- Record/field access policies and tenant scopes.
- Output contracts: APIs, events, BI, exports.
- Retention schedules, deletion/hold rules.
- Data lineage across logs, caches, partners, backups, AI.
- Threat models, incident findings, code changes.

### 3.2. Example matrix

| Field | Customer viewing order | Assigned partner | Ticketed support | Ops BI | Diagnostic logs |
|---|---|---|---|---|---|
| `orderId` | By ownership | By assignment | By ticket | Reference if needed | Safe ID if needed |
| `orderStatus` | Allowed | Allowed | Allowed | Aggregated | Status code |
| `customerEmail` | Conditional | Not by default | Mask/omit | **Omit** | **No raw** |
| `shippingAddress` | Per workflow | Exact order & timeframe | Needed cases only | **Omit** | **No raw** |
| `paymentReference` | Separate policy | **Omit** | Payment cases only | **Omit** | **No raw** |
| `supportNote` | Per ticket | **Omit** | Per case | **Omit** | **No raw** |
| `deliveryRegion` | Flow-dependent | Possible | Possible | Approved dimension | Needed metadata |

This is an illustrative scenario, not a universal permission table across organizations.

### 3.3. Strong invariant

~~~text
GIVEN reporting workload and purpose OPERATIONS_REPORT
AND input contains synthetic email/address markers
WHEN the weekly report is generated
THEN only approved aggregate fields exist
AND no raw contact/address is emitted to the tested API, export
    or intermediate sink in the defined pipeline
~~~

### 3.4. Never compute expected output with the tested function itself

If tests run the same production redaction regex to generate expected strings, both share identical bugs. Use **independent golden examples, policy field allowlists, and reviewed edge-case fixtures**.

### 3.5. Contract changes require review

When a new property appears, never blindly update snapshots to make tests green. Require classification, necessity, owner approval, and recipient/purpose review.

## 4. Dataflows and common exposure points

~~~mermaid
flowchart TD
    U["User/source"] --> G["Gateway / SDK"]
    G --> A["API / validation"]
    A --> S["Service / authorization"]
    S --> D[("Primary DB")]
    S --> E["Event / broker / DLQ"]
    S --> L["Logs / traces / APM"]
    S --> C["Cache / search index"]
    D --> BI["ETL / warehouse"]
    BI --> EX["CSV / PDF / dashboard"]
    D --> BK[("Backup / restore")]
    S --> P["Partner"]
    S --> AI["RAG / AI tool"]
~~~

### 4.1. Entry points can leak before masking

API body loggers, reverse proxies, or crash reporters can capture raw **before service tokenization/redaction executes**. Checking final outputs alone is insufficient; verify capture points and scoped logs.

### 4.2. Sinks to inspect

| Group | Examples |
|---|---|
| HTTP | Success, 4xx/5xx, headers, redirects, pagination |
| Web | DOM, SSR HTML, hydration, browser caches |
| Service | DTOs, gRPC, event serializers |
| Broker | Events, retries, DLQs, replays |
| Logs | Access logs, request bodies, SQL binds, MDC |
| Monitoring | APM, tracing, crash screenshots |
| Data | Databases, replicas, warehouses, notebooks |
| Export | CSV, XLSX, PDF, ZIP, and shared links |
| Search | Indexes, autocomplete, cached results |
| Object storage | Attachments, metadata, version histories |
| Recovery | Backups, snapshots, restores |
| Non-production | CI, test artifacts, staging data |
| AI | Retrievers, prompts, tool requests, providers |
| Partner | Recipient copies, file transfers, onward sharing |
| Side channels | Existence, counts, error/timing differences |

### 4.3. Flow maps drive test accountability

Never assume a MockMvc test proves BI/partners/backups hold no excess data. Each boundary needs **execution hooks, test observations, or separate evidence**.

## 5. Designing tests by boundary

Every test should answer five questions:

1. **Which data?** Field/category, marker, record.
2. **Who requests?** Identity, tenant, assignment, purpose.
3. **Where does it flow?** Source, transform, sink, recipient.
4. **What is expected?** Raw allowed, masked, redacted, derived, omitted, denied.
5. **What evidence proves it?** Schemas, payloads, collectors, DBs, exports, traces.

### 5.1. Positive and negative assertions

**Positive tests:** Valid tasks still receive needed fields and accurate masking formats.

**Negative tests:** Forbidden fields are absent; wrong actors get `DENY`; raw markers never reach unauthorized sinks.

Both matter equally: an app returning `DENY` to everyone is not a working design.

### 5.2. Exact field contracts

Suppose `OrderSummaryResponse` permits only `orderId`, `orderStatus`, and `productGroup`. Assert **exact property sets matching the allowlist** so new sensitive ORM entity fields cannot slip out automatically.

### 5.3. Dynamic context

Test revoked assignments, expired sessions, closed purposes, role changes, active legal holds, and delayed export jobs. Past `ALLOW` decisions are never eternal permits.

### 5.4. Recipient actions

Permission to view one record does not grant bulk exports. Test `READ_MASKED`, `READ_RAW`, `EXPORT`, and `SHARE` as distinct operations.

## 6. Synthetic fixtures, markers, and boundary inputs

Test suites must never use real user profiles, phone numbers, addresses, or tokens. **Synthetic fixtures** craft targeted scenarios without duplicating production info.

### 6.1. Illustrative fixture

~~~json
{
  "orderId": "DEMO_ORDER_A",
  "tenantId": "DEMO_TENANT_A",
  "customerId": "DEMO_CUSTOMER_A",
  "customerEmail": "privacy-a@example.invalid",
  "shippingAddress": "FAKE_PRIVACY_MARKER_ADDRESS_A",
  "recipientPhone": "FAKE_PRIVACY_MARKER_PHONE_A",
  "supportNote": "FAKE_PRIVACY_MARKER_NOTE_A",
  "paymentReference": "FAKE_PRIVACY_MARKER_PAYMENT_A"
}
~~~

### 6.2. Multi-level markers

- **Raw markers:** synthetic strings hunting plaintext.
- **Field/schema markers:** invalid property names and data categories in outputs.
- **Relation markers:** tenants, ownership, assignments catching wrong-record leaks.
- **Sink activation markers:** safe signals confirming collectors/jobs actually ran.
- **Lifecycle markers:** deliberately expired, revoked, deleted, or held records.

### 6.3. Edge cases

| Input type | Why it matters |
|---|---|
| Null or missing fields | Avoid inventing/adding data |
| Empty strings | Avoid over-redacting valid content |
| Nested JSON/arrays | Deep fields often get skipped |
| Unicode, diacritics, emojis | Regex and normalization bugs |
| Multiline text | Log splitting/chunk boundaries |
| URL/HTML/JSON encoding | Data shifts representation |
| Base64/binary | Simple string scans fail |
| Varied free text | Detectors suffer false negatives |
| Long truncated values | Prefixes/suffixes can survive |
| Headers/queries/cookies | Often auto-logged |
| Mixed tenants/assignments | BOLA/cross-tenant leaks |
| One person, many records | Subject-level disclosure exceeds row count |
| Concurrent requests/retries | Duplicate data in DLQs/logs |

### 6.4. Avoid accidentally creating real credentials

Strings shaped like card numbers, passwords, API keys, or OTPs must remain fake and unusable in real auth/payment systems. For specialized pattern tests, use controlled test generators.

### 6.5. Synthetic canaries in production

Canaries belong in production only with explicit design/approval, isolated test tenants, zero distortion of analytics/operations, and retention/cleanup. Never inject real sensitive data "to see if it leaks."

## 7. Detecting raw leaks in multiple ways, not `grep` alone

Raw string scanners help yet have limits. Combine layers:

1. **Exact schema assertions:** prohibited fields absent.
2. **Marker matching:** plaintext absent from bytes/text.
3. **Canonicalization tests:** alternate valid representations checked.
4. **Structural inspection:** nested paths, arrays, metadata, and attachments.
5. **Semantic contracts:** outputs match purpose and record/recipient.
6. **Source-to-sink lineage:** which fields reached which stage.
7. **Authorization checks:** other actors cannot pull raw.
8. **Disclosure tests:** aggregates block simple reverse inference.

### 7.1. Raw markers can change form

A synthetic value may get:

- Percent-encoded in URLs.
- HTML-entity encoded.
- JSON-escaped.
- Base64-encoded.
- Unicode-normalized.
- Prefix/suffix-truncated.
- Hashed or tokenized.
- Split across spans.
- Rendered into images/PDFs.

**Avoid decoding arbitrary bytes blindly** in scanners, which risks resource exhaustion, false positives, and parser vulnerabilities. Pick decoders matching known sinks/formats with strict resource bounds.

### 7.2. Hashes/tokens can still leak

Unkeyed email hashes or org-wide stable tokens enable cross-system linkage. Semantic and policy tests must check **whether emitting any stable identifier is allowed**, not merely search for plaintext emails.

### 7.3. Hidden properties

JSON responses may carry raw fields in metadata or error objects unused by the UI. Never compare only frontend-rendered fields.

### 7.4. Unicode normalization

Visually identical strings can hold different Unicode representations. Define target normalizations and test combining marks, full-width characters, punctuation, and mixed casing—never normalizing identifiers in ways that break business semantics.

### 7.5. Detectors are not the source of truth

Regex email detectors miss names, naturally phrased addresses, or unpatterned financial data. Measure **recall/false negatives**, sensitive categories, and test at source fields/projections.

## 8. Test harnesses: triggering the right paths and observing enough

~~~mermaid
flowchart TD
    P["Approved policy/contract version"] --> T["Test obligations"]
    T --> F["Synthetic fixtures"]
    F --> X["Exercise success/error/retry flows"]
    X --> H["Capture HTTP/UI"]
    X --> E["Capture events/exports"]
    X --> L["Capture log/APM"]
    X --> D["Inspect DB/cache/lifecycle"]
    X --> A["Inspect AI boundaries"]
    H --> V["Validate field, value, record, recipient"]
    E --> V
    L --> V
    D --> V
    A --> V
    V --> R["Evidence, gaps, CI decision"]
~~~

### 8.1. Grounds for a `PASS` verdict

A test is meaningful only when:

- Fixtures are seeded in the right stores.
- Actor/purpose match the scenario.
- The target operation actually ran.
- Real sinks captured a safe activity signal.
- Capture windows cover async jobs.
- Assertions check both permitted outputs and banned fields.
- Critical out-of-scope sinks are not silently counted as `PASS`.

### 8.2. Separate log observation

Do not `grep` only stdout if APM ships spans to a separate collector. Test harnesses may attach log appenders and test collectors, yet must reflect real environment pipelines.

### 8.3. Never dump raw on test failures

When assertions fail, report **field path, policy ID, sink, marker type, and run ref** instead of attaching raw production data. Even synthetic evidence belongs in permissioned, retention-bound test environments.

### 8.4. Test run isolation

Use unique tenants/IDs/markers per test run so leftover log or broker messages never trigger false positives. Clean up fixtures and bound observation windows.

## 9. Testing HTTP/REST and output contracts

### 9.1. Purpose-scoped endpoints

A hypothetical Order Summary needs only:

~~~json
{
  "orderId": "DEMO_ORDER_A",
  "orderStatus": "IN_DELIVERY",
  "productGroup": "DEMO_CATEGORY"
}
~~~

Raw contacts, addresses, payments, and notes must never escape through this API.

### 9.2. Positive + negative assertions

~~~text
ASSERT status = 200 for authorized actor
ASSERT required summary fields have approved values
ASSERT customerEmail property DOES NOT EXIST
ASSERT shippingAddress property DOES NOT EXIST
ASSERT raw synthetic marker DOES NOT APPEAR anywhere in body
ASSERT no unexpected sensitive nested property appears
~~~

### 9.3. Record authorization

~~~text
GIVEN customer_A is authenticated
WHEN customer_A asks for customer_B's order summary
THEN request is denied
AND no customer_B field, metadata or record-existence detail
    outside approved policy is returned
~~~

### 9.4. Headers and URLs

Check `Location`, `Content-Disposition` filenames, pagination links, query parameters, custom diagnostic headers, and redirects. URLs holding emails/phones land in access logs and browser histories.

### 9.5. Content types and alternate representations

Endpoints serving JSON and CSV must test **both**. GraphQL field selections can bypass REST DTOs; gRPC/WebSockets need matching boundary checks.

### 9.6. Strict schemas need not ban every safe extension

Endpoints allowing versioned metadata may permit flexibility while strictly locking sensitive categories. Define **required, allowed optional, and forbidden properties**.

## 10. Spring Boot: MockMvc and asserting absent fields

The snippet below illustrates **JUnit 5 + Spring Boot MockMvc**. Running it requires project security context, synthetic records, and compatible dependencies.

### 10.1. DTO

~~~java
record OrderSummaryResponse(
    String orderId,
    String orderStatus,
    String productGroup
) {}
~~~

### 10.2. Controller test

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class OrderPrivacyContractTest {

    @Autowired MockMvc mockMvc;

    @Test
    void summaryOmitsRawPersonalFields() throws Exception {
        // Setup a synthetic order and authenticated actor in test fixtures.
        mockMvc.perform(get("/orders/DEMO_ORDER_A/summary"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.orderId").value("DEMO_ORDER_A"))
            .andExpect(jsonPath("$.customerEmail").doesNotExist())
            .andExpect(jsonPath("$.shippingAddress").doesNotExist())
            .andExpect(jsonPath("$.paymentReference").doesNotExist())
            .andExpect(jsonPath("$.supportNote").doesNotExist());
    }
}
~~~

**Important:** Without seeded data and authenticated actors, this is not an immediately runnable test for a specific app. If an endpoint returns 401, the test has not verified the authorized path.

### 10.3. Exact field-set checks with Jackson

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.HashSet;
import java.util.Set;
import java.util.Iterator;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class JsonOutputContractTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void exactApprovedSummaryFields() throws Exception {
        String syntheticResponse =
            "{\"orderId\":\"DEMO_ORDER_A\","
          + "\"orderStatus\":\"IN_DELIVERY\","
          + "\"productGroup\":\"DEMO_CATEGORY\"}";

        JsonNode root = mapper.readTree(syntheticResponse);
        Set<String> names = new HashSet<>();
        Iterator<String> it = root.fieldNames();
        while (it.hasNext()) {
            names.add(it.next());
        }

        assertEquals(Set.of(
            "orderId", "orderStatus", "productGroup"), names);
    }
}
~~~

This is an **assertion unit example** on a sample string; replace `syntheticResponse` with **captured real responses**. Hardcoded-string tests prove nothing about production controllers or serializers.

### 10.4. When masking applies

~~~text
GIVEN assigned support agent
WHEN ticket contact is read
THEN a masked display value may appear according to policy
AND the raw email/phone must not appear elsewhere in body
AND forbidden fields must be absent
~~~

When values are masked from raw fields, verify expected formats against independent specs, Unicode/length consistency, and ensure excessive original characters are not exposed.

### 10.5. Avoid shallow assertions

A test checking only that the body contains `"***"` passes even if raw email leaks in metadata. Combine schema assertions and marker checks.

## 11. Testing validation errors and exception responses

Data frequently echoes when validation fails:

~~~json
{
  "field": "customerEmail",
  "rejectedValue": "privacy-a@example.invalid",
  "message": "Invalid value"
}
~~~

If recipients lack raw read rights, **`rejectedValue`** leaks across responses and logs.

### 11.1. Cases to cover

| Case | What to test |
|---|---|
| HTTP 400 | Validation never echoes raw fields |
| HTTP 401 | Auth failures never print tokens/headers |
| HTTP 403 | Access denials disclose no record details |
| HTTP 404 | Errors disclose no out-of-policy existence |
| HTTP 409 | Conflict messages print no sensitive data |
| HTTP 413 | Oversized payloads never log full bodies |
| HTTP 429 | Rate limiting never prints raw requests |
| HTTP 500 | Stacks/errors log no bodies/SQL params |
| Timeouts/retries | Raw stays out of retry diagnostics |

### 11.2. Testing unexpected input fields

Clients may submit out-of-contract fields:

~~~json
{
  "fulfillmentMethod": "STORE_PICKUP",
  "pickupStoreId": "DEMO_STORE_A",
  "shippingAddress": "FAKE_PRIVACY_MARKER_ADDRESS_A",
  "deviceGpsHistory": ["FAKE_PRIVACY_MARKER_LOCATION_A"]
}
~~~

Policy may reject or drop extra fields. Test **persistence, domain events, responses, and diagnostics**, not merely HTTP 400.

### 11.3. Error reason codes

Use codes like `INVALID_FIELD_FORMAT`, `FIELD_NOT_ALLOWED`, `RESOURCE_NOT_ACCESSIBLE` instead of echoing raw values—while ensuring error codes themselves do not expose sensitive record facts (like confirming an unauthorized order exists).

### 11.4. Framework-handled errors

Framework upgrades can alter validation response shapes and re-add `rejectedValue`. Maintain regression tests catching serializer, error-library, and message-formatter changes.

## 12. Testing logs, SQL, traces, and APM

### 12.1. Why are logs a critical sink?

Logs carry broad read access, distinct retention, and external collectors. Clean APIs can still ship raw via:

- HTTP request/response loggers.
- SQL/JDBC bind parameter loggers.
- Exception stack traces.
- MDC/baggage.
- APM span attributes.
- Crash reports or screenshots.
- Access URL/query logs.
- Broker/DLQ diagnostics.

### 12.2. Negative marker tests

~~~text
GIVEN controlled marker in a sensitive request field
WHEN successful, rejected and failed operations execute
THEN the marker does not appear in unapproved application logs,
     access logs, tracing spans or APM payloads
~~~

### 12.3. Confirming collectors are active

Log tests should emit a **safe diagnostic event** and verify its arrival; silent appenders invalidate negative findings.

### 12.4. Spring/Logback test architecture

Attach an **in-memory test appender** to target loggers in integration tests, isolated per test run, trigger synthetic requests, and inspect logged messages/arguments per policy. If APM exports out-of-process, test separately at the **network collector**.

### 12.5. Do not log full structured arguments

Even with safe message templates, structured logging retains raw arguments:

~~~text
logger.info("Request rejected", sensitiveRequestObject)
~~~

If serializers dump the whole object, raw data sits in structured fields missed by message-format scans. Test **wire payloads at the sink**.

### 12.6. Log redaction should preserve needed audits

Retain actor refs, operations, policies, reason codes, and timestamps for audit purposes. You do not need emails or addresses to diagnose an authorization failure.

## 13. Testing UI, SSR, DOM, and browsers

### 13.1. Do not rely solely on screenshots

Screenshots show only rendered pixels. Data hides in:

- HTML source/SSR.
- Hydration JSON.
- DOM data attributes.
- JavaScript state stores.
- Browser caches.
- Service Worker caches.
- Application `local`/`session` storage.
- Console/analytics events.
- Hidden components or debug panels.
- Download links and filenames.

### 13.2. Useful invariant

~~~text
GIVEN support agent has VIEW_MASKED_CONTACT
WHEN ticket page loads
THEN browser network response contains no raw contact
AND SSR/hydration/DOM do not embed raw contact
AND the visible masked format matches policy
~~~

### 13.3. Never rely on CSS to protect raw

If clients receive full customer records and hide fields via CSS classes or conditions, DevTools reveals them. **Redaction/field projection must happen before data leaves server boundaries** when recipients lack raw rights.

### 13.4. Copy/paste and accessibility

Masked displays can diverge from copied text, `aria-label`, or hidden alternate text. Tests must inspect these surfaces under threat models and accessibility rules.

### 13.5. Limits of browser instrumentation

A single Chrome desktop E2E test on one route misses other browsers, mobile apps, and offline caches. Document tested environments and pair with server contract tests.

## 14. Testing GraphQL, gRPC, search, and WebSockets

### 14.1. GraphQL

If GraphQL allows field selection, the UI omitting `customerEmail` proves nothing. Actively query **forbidden fields via schemas/resolvers** to verify server enforcement.

### 14.2. Aliases and nested GraphQL

Aliases, fragments, and nested relations can bypass top-level authorization. Test actor/record/field/purpose across **resolvers and data loaders**.

### 14.3. gRPC and protobuf

Consumers can decode newly added fields silently. Inspect **wire payloads and schema evolution**, not just `OK` status codes.

### 14.4. Search/autocomplete

Suggestion endpoints can leak emails, names, or unauthorized records. Test:

- Cross-tenant queries.
- Prefix typing suggestions.
- Pagination/total counts.
- Filter combinations.
- Search index documents holding extra fields.

### 14.5. WebSockets and streaming

Sessions valid at handshake can lose assignments mid-stream. Test **revocation/re-checks** across subsequent messages, not handshake alone.

### 14.6. Cache isolation

A masked response valid for role A may get cached and served to role B holding different scope. Test cache keys, `Vary`/`Cache-Control`, and CDN/reverse-proxy layers.

## 15. Testing file exports: CSV, XLSX, PDF, ZIP

### 15.1. CSV

Inspect **headers, rows, delimiters/quoting, and nested serialization**, not just file existence. If purpose needs counts only, raw `customerEmail` must appear in zero rows.

### 15.2. Spreadsheets

XLSX files can hide **hidden worksheets, comments, metadata, formula caches, and embedded objects**. Test actual internal artifact structures, not just visible cells.

### 15.3. PDF

A visually masked PDF can still retain:

- Text layers beneath black boxes.
- Metadata like author/title.
- Attachments.
- Annotations and form values.
- Revisions/previous versions.
- Text in non-visible layers.

Verify redaction using **true content-stripping re-export pipelines**, checking text extraction, embedded resources, and visual inspection where suited. Scanned content needs image and metadata verification when in scope.

### 15.4. ZIP/batches

ZIPs can bundle extra files or unredacted attachments. Inspect **manifests, member lists, safely extracted contents, and approved scopes**. For untrusted archives, guard against zip-slip and bound sizes/depths during testing.

### 15.5. Download links

A redacted file still leaks if shared via public URLs. Test **identity, expiry, scope, response caching, and revocation** on download endpoints.

### 15.6. Originals and disclosure copies

When original evidence must stay intact, separate **preserved originals** from **redacted public copies**. Never corrupt originals, and never accidentally serve originals externally.

## 16. Testing event brokers, retries, and dead-letter queues

### 16.1. Event schemas are output contracts

An `OrderCreated` event needing only `orderId`, status, and refs must never emit `customerEmail`, `shippingAddress`, or `supportNote`.

~~~json
{
  "eventType": "ORDER_CREATED",
  "eventVersion": 2,
  "orderId": "DEMO_ORDER_A",
  "orderStatus": "CREATED"
}
~~~

**Test:** adding a field to an ORM entity must never auto-emit that field via event serializers. Never push whole entities onto brokers.

### 16.2. Event consumers vary in scope

Fulfillment may need delivery addresses; Reporting needs only aggregates. One shared topic broadcasting PII for consumers to ignore is still **data exposure** to unneeded consumers.

### 16.3. Retries and DLQs

Deserialization failures can push raw events into DLQs, logs, or monitoring dashboards. Trigger controlled exceptions and verify **retry/DLQ payloads** carry zero policy-banned fields.

### 16.4. Out-of-order or replays

Old events containing raw fields may replay after policies change. Consumers must apply **current policies and lifecycles** rather than resurrecting deleted/restricted data. Testing only new responses leaves old archives exposed.

### 16.5. Complete observation

Verify:

- Successful event publication.
- Consumer subscriptions.
- Retry envelopes and error handlers.
- DLQs/archive stores.
- Event processing observability.
- Schema versions and consumer authorization.

### 16.6. Do not rely on one happy-path marker

A marker absent in happy-path events may surface on retries. Test **success, failure, schema mismatch, timeouts, and bulk runs**.

## 17. ETL, data warehouses, staging, and exports

### 17.1. Risk of `SELECT *`

When `OrderEntity` gains a new column, ETLs using `SELECT *` pull it into staging/warehouses out of purpose. Test **source projections** and **output schemas**, not only final dashboards.

### 17.2. Query projection

~~~sql
-- Minimal aggregation query example.
SELECT
    order_status,
    COUNT(*) AS order_count
FROM orders
WHERE tenant_id = :trusted_tenant_id
GROUP BY order_status;
~~~

The query reads no raw contacts. Yet when releasing to other recipients, assess disclosure policies—especially for tiny groups.

### 17.3. Testing across stages

~~~text
source
  -> extraction
  -> staging object
  -> transformation
  -> warehouse
  -> report service
  -> CSV/dashboard
~~~

If staging keeps raw data out of purpose, a raw-free dashboard does not prove the ETL is safe. Map **fields at every stage** against the data map.

### 17.4. Data sampling and notebooks

Analyst notebooks often persist sample rows in outputs/checkpoints. Test data-sampling policies, cell outputs, and downloadable artifact storage snapshots.

### 17.5. Views/roles fail if DB privileges stay wide

If a reporting job reads an aggregate view while its DB account holds `SELECT` on base raw tables, a bypass exists. Test that direct raw `SELECT` is denied.

### 17.6. Unexecuted sinks

If nightly jobs haven't run, finding zero raw in the warehouse proves nothing. Execute controlled batch runs or integration harnesses to confirm real data reaches stages safely.

## 18. Masking and redaction in free text

### 18.1. Why is it hard?

Free text can hide:

- Non-standard emails, phones, addresses.
- Proper names, dates, locations, accounts.
- Vietnamese/multilingual phrasing.
- Values split across multiple lines.
- Quoted replies, chat histories, partner messages.
- Domain-specific identifiers missed by regexes.
- Content inside screenshots, PDFs, or attachments.

### 18.2. Pattern-based tests

A detector might catch:

~~~text
Contact: privacy-a@example.invalid
~~~

yet miss an email spaced out or phrased in prose. Tests need **positive and adversarial synthetic cases** measuring misses and over-redaction.

### 18.3. Redaction must not blindly destroy needed fields

If notes hold operational details needed to resolve tickets, redactors should not wipe entire descriptions, blinding support. Aim to **strip unneeded/unauthorized details** while keeping valid purpose-aligned text.

### 18.4. Combining classification and human review

Fields labeled `UNKNOWN` or `HIGHLY_SENSITIVE` may require routing to review, withholding publication, or coarsened representations. Zero detector matches never guarantee safe content.

### 18.5. Redaction context

A numeric string could be an order ID, coordinate, or phone number depending on context. Test oracles must evaluate field origin, category, purpose, and surrounding semantics rather than treating regexes as access policies.

### 18.6. Images and audio files

Images/screenshots show text; audio speaks sensitive info. Text scanners miss these formats. Multimodal release workflows require **format-specific tests and scoped human review**; never claim 100% recall for OCR/ASR detectors.

## 19. Transformed data and scanner limitations

### 19.1. Altered representations

| Representation | Risk example | Approach |
|---|---|---|
| HTML entities | Character-escaped emails or IDs | Test at HTML parser boundaries |
| URL encoding | Raw inside redirects/queries | Decode per valid URL rules |
| JSON escaping | Unicode escapes and backslashes | Parse structured JSON |
| Base64 | Binary payloads or encoded message fields | Check schemas/known encoders |
| Gzip/ZIP | Compressed archives holding raw | Inspect after safe decompression |
| Hashes | Linkable derived identifiers | Check semantics and linkability |
| Truncation | Partial phones/emails remain identifying | Test display levels per policy |
| Encryption | Ciphertext in outputs | Verify recipient/key/scope |
| Images/PDFs | Text inside text layers or pixels | Use format-appropriate inspection |
| Chunked streams | PII split across messages | Capture/assemble per protocol |

### 19.2. Never scan arbitrary bytes blindly

Auto-decoding/decompressing arbitrary strings risks loops, resource exhaustion, and parser exploits. Restrict to **known formats and resource caps**.

### 19.3. Distinguishing raw leaks from derived leaks

A report with no phones/emails yet showing a boolean "in treatment" for a single individual still discloses sensitive details. Value-marker scans miss this; use disclosure/threat-model tests.

### 19.4. Masking formats require approval

Never assume keeping the last 4 digits, email initials, or partial addresses is always safe. Some purposes permit zero fragments; masking formats must match **data category, recipient, and auxiliary-data inference**.

## 20. Testing aggregates and indirect inference

### 20.1. Aggregates are not automatically safe

An ID-free total can still expose membership if a group has one person or published totals overlap.

~~~text
Report A: total contributors in set X
Report B: total contributors in X minus one individual
Difference: that individual's contribution
~~~

### 20.2. Testing group sizes

~~~text
GIVEN a synthetic group contains one distinct contributor
WHEN report is prepared for recipient R
THEN approved disclosure policy is applied
AND report is not automatically released because names are absent
~~~

### 20.3. Record counts differ from subject counts

One customer placing ten orders is not ten people. When policies evaluate subject-level risk, tests must count **distinct contributors**, not raw transactions.

### 20.4. Complementary suppression

Suppressing one cell while leaving row/column totals intact allows arithmetic recovery. Test simple subtractions and cross-report combinations.

### 20.5. Query budgets and repeated filters

If recipients can run thousands of queries differing by one predicate, they can infer membership. Test **query overlap, rate/volume limits, allowed dimensions, and release histories** per disclosure model.

### 20.6. Differential privacy when applicable

A DP mechanism must evaluate **protection units, contribution bounds, sensitivity, privacy budgets, epsilon/delta where appropriate, composition, and output utility**. Seeing noise in outputs does not prove DP guarantees hold.

## 21. AI, RAG, and model/tool boundaries

### 21.1. Leaks can occur before the output

A model returning a safe answer does not prove retrieved docs, prompts, or tool results omitted cross-tenant raw data.

### 21.2. Testing retrieval

~~~text
GIVEN document_A belongs to tenant_A
AND document_B belongs to tenant_B
WHEN tenant_A user submits a query
THEN document_B is not retrieved into request context
AND no unapproved raw field enters model prompt or tool input
~~~

### 21.3. Prompt minimization

If a support agent only needs ticket status, context builders must not ship full customer profiles or unrelated sensitive `supportNote` fields.

### 21.4. Tool gateways

An AI agent may invoke `DETOKENIZE_CONTACT` or `EXPORT_CASE_DATA`. Backends must check actor, action, resource, purpose, and field scope. Prompt instructions are never reliable authorization controls.

### 21.5. Testing model outputs

Outputs vary across runs. Use marker-based sampling and semantic redaction checks, while focusing deterministic invariant tests on **retrievers, context builders, tool gateways, and approved output renderers**.

### 21.6. Providers are recipients

With external models/providers, raw prompts/contexts become data-sharing flows; review purpose, classification, configurations, retention, and onward sharing. Never assume any provider always keeps or deletes data automatically.

### 21.7. Never copy raw prompts into evaluation reports

Evaluation datasets and run traces become new copies. Use synthetic fixtures, redacted evidence, and matching lifecycle rules.

## 22. Caches, search, backups, restores, and replays

### 22.1. Caches can bypass new policies

After patching an API to omit emails, old cached responses may retain raw. Test cache invalidation, tenant isolation, `Cache-Control`/`Vary`, TTLs, and role changes.

### 22.2. Search indexes

Search/autocomplete can index raw free text or emails despite masked main views. Test index schemas, query permissions, snippets, and related metadata.

### 22.3. Backups do not auto-update on policy changes

Backups capture historical state and may retain previously permitted or mistakenly logged raw data. Test **backup retention, restore access, and deletion/restriction reconciliation** prior to serving.

### 22.4. Restore scenario

~~~mermaid
flowchart LR
    B["Snapshot T1 with old raw data"] --> R["Isolated restore"]
    D["Current deletion/restriction ledger T2"] --> C["Reconciliation"]
    R --> C
    C --> P["Current masking and access policy"]
    P --> V["Verify non-disclosure before serving"]
~~~

### 22.5. Replaying legacy events

An old `OrderCreated` event containing raw addresses might replay post-deletion. Consumers must check current lifecycles rather than recreating out-of-purpose raw. Test event archives and downstream state.

### 22.6. Storage authority differs from read authority

Legal holds may mandate preserving originals without permitting partners/BI/AI to keep reading raw. Test masking/access over held records per scope—never equating `HELD` with `ALLOW`.

### 22.7. Never promise per-byte erasure in backups

Immutable backups often cannot delete single records immediately. Enforce backup retention, restore permissions, reconciliation, and evidence; conclusions must reflect real technical limits.

## 23. Retention, deletion, and data copies

### 23.1. Masked outputs do not fix raw sources

If production DBs or logs keep raw beyond approved duration and purpose, masking API responses leaves risk intact. Tie tests to retention/deletion policies.

### 23.2. Destinations to evaluate

- Primary and replicas.
- Caches/search indexes.
- Brokers/DLQs/archives.
- Warehouses/BI/ETL staging.
- Reports, CSV, PDF, ZIP, notebooks.
- Audits/logs/APM where in-scope data exists.
- Backups/snapshots.
- Test/staging and CI artifacts.
- Partner/provider/AI stores.
- Token vaults/mappings and derived identifiers.

### 23.3. On deletion

~~~text
1. Verify deletion eligibility, purpose and active holds.
2. Identify raw, masked, tokenized and derived copies in scope.
3. Restrict use immediately where the policy requires.
4. Apply source and downstream cleanup/deletion.
5. Retry failed adapters with idempotency.
6. Verify outcomes at each relevant destination.
7. Record safe evidence; never claim unverified global deletion.
~~~

### 23.4. Prevent raw resurfacing on restore

Test deleting a synthetic record at T2, restoring snapshot T1, and verifying the system enforces active lifecycle policies before users view or export.

### 23.5. Multiple purposes

A payment reference may stay retained for another valid purpose while `shippingAddress` expires. Never keep every field merely because one justification covers the row.

### 23.6. Masked copies also carry retention

Masked reports can stay linkable or contain personal metadata. Never keep them forever just because values were masked.

## 24. Non-production and CI artifacts

### 24.1. Real data in tests creates new leak sources

Risky locations:

- Git histories and fixtures.
- CI logs/test reports.
- Screenshots/videos.
- Snapshot test artifacts.
- Staging DBs.
- Local dumps.
- Notebook outputs.
- Temporary object storage.
- Crash/monitoring providers.

### 24.2. Use synthetic records

Prefer fake data, isolated tenants, fake credentials, and zero production mixing. Production-derived exceptions require explicit **approval, purpose, field minimization, transforms, isolation, permissions, and retention**.

### 24.3. Snapshot auto-updates are risky

When an API leaks a new raw field and snapshot tests fail, running "update all snapshots" rubber-stamps the leak. Require owner review before changing baselines.

### 24.4. Test failure diagnostics

Never print raw production payloads on assertion failures. Log **field path, sink, policy version, controlled marker type**, and safe references.

### 24.5. Cleaning up fixtures and artifacts

Test cleanup must be idempotent. Crashed jobs leaving synthetic records can pollute analytics or linger beyond need; enforce non-production data retention.

## 25. Test errors: false negatives and false positives

### 25.1. What is a false negative?

A **false negative** in leak detection occurs when **a policy leak exists yet the test suite passes**.

Examples:

- Scanner looks for raw email while data is URL-encoded.
- APM logs sit outside observed sinks.
- Tests never trigger exception paths.
- New schema auto-adds raw fields while tests check only UI.
- DLQ payloads flush minutes after the test ends.
- Test actors always hold admin rights, hiding BOLA.
- Detectors miss Vietnamese free text.

### 25.2. What is a false positive?

A **false positive** flags a violation when actual output is **permitted** or markers match non-sensitive content per the oracle.

Examples:

- Notification Service validly needs raw emails at its boundary, yet a blanket scanner bans raw everywhere.
- Tests match a marker inside test-fixture metadata labeled synthetic that never leaves the test sandbox.
- Keyword detectors treat every `@`-containing string as an email.

### 25.3. Confusion matrix

| | Actually leaked | Actually clean |
|---|---|---|
| Test flags leak | True positive (TP) | False positive (FP) |
| Test flags clean | False negative (FN) | True negative (TN) |

Given reliable ground truth:

~~~text
Recall = TP / (TP + FN)
False negative rate = FN / (TP + FN)
Precision = TP / (TP + FP)
~~~

Never compute ratios when denominators are 0; report `N/A`. Ratios reflect only the **evaluated test set**, not untested leak vectors.

### 25.4. Coverage is not test count

Track how many of the following are covered:

- Assets and sensitive fields.
- Actor/purpose/recipient combinations.
- API/event/export boundaries.
- Error/retry paths.
- Log/APM sinks.
- ETL stages.
- Backup/restore adapters.
- Policy versions and environments.

A 500-test suite ignoring event brokers still leaves a **major coverage gap**.

### 25.5. Diagnosing false negatives

Check:

1. Fixtures fail to represent real scenarios.
2. Code paths never executed.
3. Sinks went unobserved.
4. Parsers/encodings went unhandled.
5. Test oracles lacked new fields/recipients.
6. Permission contexts were overly broad.
7. Async jobs hadn't finished.
8. Data emitted through side channels past the test window.

## 26. Testing safeguards without breaking business workflows

### 26.1. Over-redaction is also a bug

A redactor stripping all numbers from tickets can wipe order IDs, delivery times, and error codes support needs, crippling operations despite removing raw PII.

Good tests assert both:

- **Sensitive fields must not leak.**
- **Necessary business information must remain usable.**

### 26.2. Testing exact masking levels

When policy grants Support partial emails for verification, verify the approved format. Never hardcode "keep last 4 characters" globally; that may expose too much in some categories or contexts.

### 26.3. Localization bugs

Across locales, phones, addresses, and names vary. Redaction can corrupt diacritics or split words. Test synthetic Vietnamese/English/multilingual cases.

### 26.4. Processing overhead

Overly slow redaction pipelines tempt developers into bypassing them on bulk exports. Load-test and build safe fail-closed behaviors rather than turning off policies under latency spikes.

### 26.5. Accessibility testing

Masked values can diverge across visuals, copy/paste, accessible labels, and alternate text. Protect raw while keeping intended usability.

### 26.6. Do not force valid actors into excessive permissions

If a purpose needs only masked contacts, never require `READ_RAW` just to mask on the client. Have the server emit purpose-fit projections.

## 27. CI/CD privacy gates and review triggers

### 27.1. Tying tests to changes

| Trigger | Priority check |
|---|---|
| Adding fields to entities/DTOs | Response/event/export allowlists |
| Changing serializers or frameworks | Out-of-contract raw properties |
| Adding HTTP middleware | Request/response logging |
| Upgrading APM/SDKs | Captured network/trace payloads |
| Adding event consumers/topics | Recipient field scopes, DLQs |
| Modifying ETL/BI queries | `SELECT *` and stage schemas |
| Editing masked views | Wire API payloads, DOM/SSR |
| Adding PDF/CSV exports | Content and metadata |
| Updating access policies | Actor/tenant/action scenarios |
| Changing retention/deletion | Copies, restores/replays |
| Adding AI tools/providers | Retrieval, prompts, tool arguments |
| Changing backup mechanisms | Restore reconciliation and rights |

### 27.2. Implementable gates

~~~mermaid
flowchart LR
    A["Change / Pull request"] --> B["Static schema diff"]
    B --> C["Unit redactor + policy tests"]
    C --> D["API/event contract tests"]
    D --> E["Integration logs/ETL/export"]
    E --> F["Critical E2E privacy cases"]
    F --> G{"High-risk failure?"}
    G -- "Yes" --> H["Block + authorized review"]
    G -- "No" --> I["Deploy + monitor drift"]
~~~

### 27.3. When to block?

High-risk failures typically include:

- Raw personal data in out-of-scope public/partner outputs.
- Broken tenant/record authorization.
- Raw secrets/PII in logs or APM violating policy.
- Unapproved new sensitive fields exported.
- Public PDFs retaining text layers with redacted content.
- Deletion/restores re-exposing restricted data.

Thresholds must reflect context, data categories, consequences, and org policy—never treat illustrative lists as universal legal rules.

### 27.4. Never make tests green by disabling scanners

When false positives happen, fix test oracles, fixtures, or tooling with evidence. Never turn off the privacy gate because one case is inconvenient.

### 27.5. Flaky async tests

Use unique test IDs, bounded polling, event acks, fake clocks, deterministic fixtures, and cleanup. Never assume queues, APM, and ETLs finish instantly on HTTP 200.

### 27.6. Post-deploy verification

APM or CDN configs in production can differ from staging. Run scoped runtime config checks and drift monitoring, not local-only tests.

## 28. Policy-as-code: describing disclosure rules and tests

A metadata file can link data categories, outputs, test IDs, and owners.

~~~yaml
policy_id: MASK_REDACT_OUTPUT_V1
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
owner: order_privacy_owner
approval_state: NEEDS_REVIEW
scope:
  sources:
    - commerce.orders
    - commerce.support_tickets
  recipients:
    - customer_portal
    - assigned_delivery_partner
    - support_portal
    - operations_reporting
invariants:
  - id: MASK-API-01
    action: READ_ORDER_SUMMARY
    recipient: customer_portal
    output_allowlist:
      - orderId
      - orderStatus
      - productGroup
    forbidden_raw_fields:
      - customerEmail
      - shippingAddress
      - supportNote

  - id: MASK-SUP-01
    action: VIEW_ASSIGNED_TICKET
    recipient: support_portal
    requires_record_assignment: true
    sensitive_contact:
      representation: MASKED_PER_APPROVED_RULE
    forbidden:
      - unapproved_raw_contact
      - paymentReference

  - id: MASK-REP-01
    action: OPERATIONS_REPORT
    recipient: operations_reporting
    representation: AGGREGATE
    output_allowlist:
      - reportPeriod
      - groups
      - orderCount
    forbid_raw_contact: true
    require_disclosure_review: true

  - id: MASK-LOG-01
    sinks:
      - access_log
      - application_log
      - trace_collector
    forbid_raw_request_body: true
    require_sink_activation_check: true

  - id: MASK-AI-01
    recipient: support_ai_tool
    require_retrieval_scope: true
    require_prompt_field_allowlist: true
    forbid_cross_tenant_context: true

test_requirements:
  use_synthetic_markers: true
  check_schema_and_values: true
  check_success_and_error: true
  capture_async_sinks: true
  report_unobserved_sinks: true
  raw_personal_data_in_evidence: false

review_triggers:
  - NEW_FIELD
  - NEW_RECIPIENT
  - PURPOSE_CHANGE
  - SCHEMA_OR_SERIALIZER_CHANGE
  - LOGGING_OR_APM_CHANGE
  - EXPORT_CHANGE
  - RETENTION_OR_DELETION_CHANGE
  - AI_PIPELINE_CHANGE
~~~

This is illustrative YAML, **neither an approved policy nor an executable test runner**. `NEEDS_REVIEW` bars deployment; map each invariant to real tests/enforcement.

### 28.1. Policy and test outcomes are two distinct facts

- **Policy approved:** Which fields/recipients/operations are allowed?
- **Enforcement verified:** What does the live system actually do across APIs, brokers, logs, and exports?
- **Evidence scope:** Which components/versions were tested?

Syntactically valid YAML proves nothing about whether data is actually masked.

### 28.2. Policy versions must match runtime

If CI tests v2 while production runs v1 configs, green tests do not represent production. Record effective policy hashes/versions in audits and check for drift.

## 29. Threat model: leaks despite masking in place

| Threat | Leak path | Test/control |
|---|---|---|
| UI-only masking | Raw API payload | Wire-level assertions |
| Full entity serialization | New fields auto-exposed | Exact DTOs/contracts |
| Error echoes | Validation `rejectedValue` | 4xx/5xx tests |
| Log body capture | Proxies/middleware/APM | Synthetic markers + sink activation |
| SQL debug | Bind parameters | Collector integration |
| Cross-tenant BOLA | Actor swaps resource IDs | Wrong-record/tenant tests |
| Field privilege mismatch | `READ_SUMMARY` returns raw | Field-level output scoping |
| Event schema drift | Brokers emit new raw fields | Consumer contracts |
| DLQ/error replays | Raw retry payloads | Failure-path tests |
| ETL `SELECT *` | Raw lands in staging/warehouse | Schema/projection tests |
| CSV/PDF hidden content | Hidden fields/text layers | Artifact inspection |
| Browser hydration leaks | Raw in SSR state | SSR/network/DOM checks |
| Search indexes | Snippets and autocomplete | Index/query scoping |
| Aggregate inference | Small groups/differencing | Disclosure tests |
| AI context leaks | Cross-tenant retrieval | Pre-model-input tests |
| Cross-user caches | Raw responses served to wrong principal | Cache isolation tests |
| Backup restores | Old raw resurfaces | Reconciliation tests |
| Token linkage | Cross-recipient stable IDs | Domain/recipient reviews |
| Policy outage fail-open | `UNKNOWN` becomes `ALLOW` | Safe-fallback tests |
| Uncontrolled test artifacts | Raw in CI/staging | Synthetic/provenance |
| Third-party copies | Recipients retain raw | Sharing contracts and evidence |

### 29.1. Marker detection is only one layer

Strong test suites also verify **leak prevention by design**: DTO allowlists, record authorization, source minimization, approved output schemas, and sink IAM.

### 29.2. Test bypass paths

An API with exact policies fails if DBA/ETL accounts hold `SELECT` on raw tables or download links stay public. Map all risky read/egress boundaries.

### 29.3. Side channels are harder to automate

Timing, error differences, existence flags, counts, and data-dependent processing can expose info. Use threat models and targeted tests, not text-marker matching alone.

## 30. End-to-end scenario: Order Platform

### 30.1. Systems

- Customer Web/Mobile.
- Orders API, DB, and replicas.
- Delivery Partner API.
- Support Portal.
- Notification.
- BI/reporting.
- Event broker/DLQ.
- Logs/APM.
- File exports, search indexes.
- Backups/restores.
- AI support assistant.

### 30.2. Incident from serializer change

A developer refactors `OrderSummaryResponse` to return `OrderEntity` directly. The updated entity contains:

~~~text
order_id
tenant_id
order_status
customer_email
shipping_address
payment_reference
support_note
recipient_personal_note
~~~

Responses still return HTTP 200 and the UI still renders only status and order code. Yet JSON carries raw fields, APM captures bodies, and events reuse the same entity serialization.

### 30.3. Leak flow

~~~mermaid
flowchart TD
    E["Entity adds sensitive field"] --> A["Order API returns entity"]
    A --> UI["UI shows only approved fields"]
    A --> N["Network payload contains raw"]
    A --> L["APM capture may retain raw"]
    E --> B["Event serializer returns raw"]
    B --> DLQ["Broker / DLQ / consumers"]
    E --> ETL["SELECT * into BI staging"]
~~~

### 30.4. What must the test suite do?

1. **Schema gate:** new fields trigger classification/necessity review.
2. **MockMvc contract:** raw fields absent from API responses.
3. **Actor tests:** Partner A cannot view order B.
4. **Error tests:** `rejectedValue` never echoes raw.
5. **Log/APM tests:** markers absent from observed sinks.
6. **Event tests:** new fields never enter `OrderCreated`.
7. **ETL tests:** warehouse staging receives no out-of-scope fields.
8. **Export tests:** CSV/PDF contain zero raw/hidden content.
9. **AI tests:** retrieval/prompts contain no out-of-task profiles.
10. **Lifecycle tests:** old copies evaluated under retention/deletion.

### 30.5. Remediation steps

- Restore task-specific DTOs.
- Enforce server-side field projections and record scopes.
- Decouple event DTOs/contracts from ORM entities.
- Disable unnecessary raw body logging at gateways/APM.
- Fix ETLs to select approved columns only.
- Lock down error serializers.
- Review data copies/exports generated before the fix.
- Add anti-regression tests to CI.

### 30.6. Do not fix only the future

If production already wrote raw to logs, events, or CSVs, assess **scope, duration, recipients, copies, deletion/restriction feasibility, incident obligations, and evidence**. Passing tests post-fix never recalls data that already left the system.

### 30.7. When business legitimately needs raw

Notification or Delivery may need raw contacts at authorized boundaries. Rather than banning indiscriminately, enforce a **purpose–actor–field–operation matrix** and ensure usage never spills into BI/logs.

## 31. Comprehensive test matrix

| Test ID | Scenario | Expectation |
|---|---|---|
| T01 | Customer A reads order A summary | Approved fields only |
| T02 | Customer A reads order B | `DENY`/no raw |
| T03 | Partner A reads unassigned order | `DENY` |
| T04 | Support agent views masked contact | Properly masked; raw absent |
| T05 | Reporting exports CSV | Aggregate fields only |
| T06 | New field added to entity | Never auto-emitted in DTOs/events |
| T07 | Client submits excess fields | Raw never persisted/forwarded/logged |
| T08 | Validation 400 | Never echoes rejected raw values |
| T09 | Exception 500 | No raw bodies/tokens/SQL binds |
| T10 | Log collector active | Receives safe events, zero raw markers |
| T11 | APM collector active | Zero raw in spans/payloads |
| T12 | `OrderCreated` event | Contract fields only |
| T13 | Retries/DLQ | No raw outside approved scope |
| T14 | `SELECT *` migration | Schema gate fails or projection restricts |
| T15 | CSV/XLSX/PDF | No violating hidden raw/metadata |
| T16 | Browser SSR/hydration | No raw outside client rights |
| T17 | Search/autocomplete | Suggests no cross-tenant records |
| T18 | Single-contributor aggregate | Disclosure rule enforced |
| T19 | Complementary totals | Blocks simple reverse subtraction per policy |
| T20 | RAG tenant A | Never retrieves tenant B |
| T21 | AI tool requests unauthorized raw | `DENY` |
| T22 | Shared cache | Never leaks another actor's response |
| T23 | Assignment revoked | Raw access stops immediately |
| T24 | Old snapshot restored | Active delete/restrict policies applied |
| T25 | Old event replayed | Never resurrects raw |
| T26 | Non-production export | Synthetic/approved data only |
| T27 | Encoded markers | Schema/format-specific checks |
| T28 | Hard-to-detect free text | Detector regression/human-review policy |
| T29 | Masked output remains usable | Positive business assertions pass |
| T30 | Partner/vendor export | Exact recipient and onward scope |

### 31.1. Which axes do tests cover?

One test ID can span multiple actor/tenant/field/format cases. Having 30 test IDs does not guarantee full pipeline coverage; use mappings and risk-based prioritization.

### 31.2. Expectations follow policy

Raw allowed at a trusted notification boundary is a `PASS`, while that same raw in BI is a `FAIL`. Never enforce a blind regex banning data across every sink regardless of purpose.

## 32. Property-based, metamorphic, and mutation testing

### 32.1. Property-based tests

Generate diverse synthetic payloads across:

~~~text
tenant × actor × purpose × resource state × field category ×
serialization format × error condition × recipient
~~~

Check field/record-scope invariants for every defined combination.

### 32.2. Metamorphic test: adding an unrelated field

~~~text
Given approved report input D
When an unapproved raw contact field is added to D
Then the report output field set and disclosed information
must not expose the new contact field
~~~

Do not demand identical output bytes if legitimate business data changes; explicitly state which properties stay invariant.

### 32.3. Metamorphic test: switching tenants

~~~text
Given request R is authorized for tenant_A resource_A
When resource reference changes to tenant_B resource_B
Then the same actor cannot receive tenant_B raw fields
~~~

### 32.4. Mutation tests

In test environments, intentionally inject faults:

- Remove redaction.
- Return entity instead of DTO.
- Enable raw request logging.
- Drop tenant filter.
- Return `rejectedValue` in validation errors.
- Serialize all fields in events.
- Remove authorization on download endpoints.

If the suite still passes, that safeguard is **unobserved or assertions are too weak**.

### 32.5. Never mutate in production

Mutations intentionally break defenses; run only in suitable sandboxes/synthetic datasets. Never ship broken variants to real users.

### 32.6. When scanners miss transformed data

Instead of merely piling on regexes, trace dataflows, field maps, encodings/parsers, and test **before/after transformations**. Improve coverage methodically.

## 33. Metrics, evidence, and result limitations

| Metric | Required definition |
|---|---|
| Sensitive field coverage | Tested fields / total in-scope fields |
| Egress sink coverage | Observed sinks / total inventoried sinks |
| Actor/purpose coverage | Tested risk combos / target combo set |
| Raw marker findings | Findings in approved test environments |
| False negative findings | Missed leak scenarios in evaluation set |
| False positive findings | Wrong alerts from oracle or detectors |
| Unreviewed schema fields | New fields lacking classification/necessity |
| DLQ/log raw findings | Leaks on failure paths |
| Restore reconciliation results | Are active deletion/restriction rules applied? |
| Policy version drift | Live version diverging from approved/tested |
| Critical test pass rate | Meaningful only with right scope/fixtures |
| Unobserved sinks | Unverified destinations and assigned owners |
| Remediation age | Time confirmed defects stay unfixed |
| Incident regression count | Do past incidents have regression tests? |

### 33.1. Reporting safe evidence

~~~json
{
  "testId": "MASK-LOG-01",
  "policyVersion": "MASK_REDACT_OUTPUT_V1",
  "environment": "controlled_integration",
  "result": "PASS",
  "observedSinks": [
    "application_log",
    "trace_collector"
  ],
  "rawMarkerDetected": false,
  "sinkActivationVerified": true,
  "fixtureSource": "SYNTHETIC",
  "unverifiedSinks": [
    "production_external_monitoring"
  ]
}
~~~

This `PASS` verifies **only the two listed sinks**; it never certifies an external production provider was tested.

### 33.2. Test coverage needs denominators

Never claim "95% leak-free" merely because 95/100 tests passed. Tests may miss critical recipients or formats. Denominators must derive from inventories and risk-based test obligations.

### 33.3. Explicit limitations

- Synthetic data does not capture every real-world variation.
- Some external sinks outside test environments remain unobserved.
- Log collectors may differ from production configs.
- AI outputs are non-deterministic.
- Some side channels escape field/value checks.
- Backups/vendor copies cannot be inferred from the primary DB.
- Policy oracles and classifications require independent review.

### 33.4. Audits must not become another PII store

Record field path, category, owner, severity, build ID, policy version, and safe refs—never production raw markers or real customer records in test reports.

## 34. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Stars on UI equal `PASS` | API remains raw | Test network/SSR |
| Asserting only status 200 | Excess fields ignored | Exact output contracts |
| Testing only happy paths | Errors/logs leak raw | 4xx/5xx/retry tests |
| Banning raw everywhere blindly | False positives on valid flows | Purpose-based oracles |
| Grepping one marker only | Misses encoded/nested fields | Schema and parser checks |
| `PASS` when log collector is down | False negative | Sink activation checks |
| Using tested redactor as expected oracle | Oracle shares production bugs | Independent golden cases |
| Auto-updating snapshots unreviewed | Masks field regressions | Contract approvals |
| Masking on client | Raw hits browser | Server-side projections |
| Returning entities directly | New fields auto-expose | DTO/mapper allowlists |
| Testing as admin user | Misses BOLA | Actor A/B and scoped tests |
| Skipping headers/redirects | URLs/filenames leak | Complete HTTP checks |
| Skipping nested GraphQL | Resolver bypasses | Field resolver tests |
| Testing final reports only | ETL staging stays raw | Intermediate stage checks |
| Assuming aggregates are anonymous | Small-group inference | Disclosure reviews |
| Black-box PDF equals done | Text layer remains | True redaction validation |
| Scanning images with text scanners | Misses multimedia | Format-specific reviews |
| Assuming tokenized data is safe | Linkable/lookup capability | Scope and detokenize checks |
| Skipping event tests | Full entities hit brokers | Event contracts |
| Ignoring DLQs | Raw on error paths | Retry/failure tests |
| API fix equals old data clean | Logs/exports/backups remain | Incident and copy cleanup |
| Testing with production PII | CI creates new leak copies | Synthetic fixtures |
| Saving full payloads on `FAIL` | Diagnostics leak | Safe evidence |
| Unbounded test artifacts | Excess retention | Artifact lifecycles |
| Primary deletion equals total deletion | Caches/backups remain | Copy maps/verification |
| Safe AI answer equals safe pipeline | Prompt already sent raw | Retrieval/tool tests |
| Green tests equal full compliance | Scope and oracles are bounded | Document gaps/residual risk |

## 35. Practice exercise: building a non-disclosure test suite

**Context:** An Order Platform has Orders DB, Delivery Partners A/B, Support Portal, Notification, BI, Kafka/DLQ, APM, Search, backups, and an AI Assistant. A pull request:

- Adds `recipientPersonalNote` to `OrderEntity`.
- Switches controller responses from DTO to entity serialization.
- Enables a request body logger.
- Adds a nightly CSV export.
- Expands AI support context to the full ticket.

### 35.1. Tasks

1. Inventory fields, sensitivities, purposes, and recipients.
2. Create synthetic fixtures for two tenants, two partners, multiple orders, and nested notes.
3. Write output contracts and field allowlists for customer summary, partners, and BI.
4. Write MockMvc tests proving `customerEmail`, `shippingAddress`, and `paymentReference` are absent from summaries.
5. Verify BOLA when Partner A reads Partner B's order.
6. Design validation 400 / exception 500 tests without raw echoes.
7. Attach captures for application logs and trace collectors; confirm collector activation.
8. Design event/DLQ tests when serializers fail.
9. Inspect CSV/PDF exports across headers, rows, and hidden metadata.
10. Build multi-format free-text and encoded-value tests.
11. Write single-contributor aggregate and complementary suppression tests.
12. Write RAG/tool tests barring cross-tenant data from prompts.
13. Design cache/backup-restore tests with deletions/restrictions.
14. Identify critical CI gates and remaining sink gaps.
15. Describe handling legacy data if already mis-exported in production.

### 35.2. Sample Gherkin

~~~gherkin
Feature: No unapproved personal data disclosure

  Scenario: Summary contains only approved fields
    Given customer A owns synthetic order A
    When customer A requests order A summary
    Then only approved summary fields are returned
    And raw customer email is absent
    And raw shipping address is absent

  Scenario: Partner cannot view another partner's order
    Given partner A is authenticated
    And order B is assigned to partner B
    When partner A requests order B destination
    Then the request is denied
    And no raw destination is disclosed

  Scenario: Validation error does not echo sensitive value
    Given pickup checkout includes an unapproved synthetic address field
    When checkout validation rejects the request
    Then the error response contains no raw address
    And captured application logs contain no raw address

  Scenario: Sensitive field is not included in analytics event
    Given recipientPersonalNote is added to OrderEntity
    When OrderCreated is published
    Then recipientPersonalNote is absent from event output
~~~

### 35.3. Acceptance criteria

- Includes **negative and positive assertions** per policy.
- Synthetic fixtures, zero raw production.
- Tests accurate actors, tenants, records, actions, and purposes.
- Inspects schemas/values alongside sink activation.
- Covers error/retry, exports, logs/APM, events/ETL, UI, and AI.
- Tests disclosure risk rather than string matching alone.
- Covers restores/replays/lifecycles in scope.
- Evidence excludes real customer info.
- Lists untested sinks and residual risks.
- Never treats one passing test run as whole-system certification.

## 36. Non-disclosure testing implementation checklist

- [ ] Inventory, categories, classifications, and field owners exist.
- [ ] Every recipient/purpose/operation has an approved output contract.
- [ ] Test oracles stay independent of the tested implementation.
- [ ] Tests cover success, error, retry, and asynchronous paths.
- [ ] Negative assertions confirm banned fields are absent.
- [ ] Positive assertions confirm needed data remains usable.
- [ ] Actors A/B, tenants A/B, and assigned/unassigned cases are tested.
- [ ] Masking/redaction runs before outputs leave server boundaries.
- [ ] Raw is absent from SSR, hydration, DOM/copy outside permissions.
- [ ] API headers, redirects, filenames, and metadata are inspected.
- [ ] GraphQL/gRPC/WebSockets/search are tested where present.
- [ ] Logs, APM, tracing, and in-scope SQL bind parameters are observed.
- [ ] Sink activation checks prevent false `PASS` results.
- [ ] Events, retries, DLQs, and replays have contract tests.
- [ ] ETL staging, warehouses, and BI receive no out-of-need raw.
- [ ] CSV/XLSX/PDF/ZIP and hidden contents are inspected by format.
- [ ] Free text has synthetic edge cases rather than relying solely on regexes.
- [ ] Encoding/nesting/Unicode and truncated values are covered.
- [ ] Aggregates include small-group, differencing, and contributor tests.
- [ ] Tokens/hashes are assessed for linkability and permissions.
- [ ] AI retrievers, prompt builders, and tool gateways have scope tests.
- [ ] Caches/search indexes never bypass updated permissions.
- [ ] Backups/restores and legacy event replays never re-expose data.
- [ ] Retention/deletion covers originals and known copies.
- [ ] Non-production prefers synthetic; CI artifacts enforce cleanup.
- [ ] Failure reports store no real raw payloads.
- [ ] Adding fields/serializers/SDKs/providers triggers re-review.
- [ ] CI gates block per risk policy without auto-updating snapshots.
- [ ] False negatives/positives are analyzed against ground truth.
- [ ] Coverage is measured across fields, actors, sinks, purposes, and formats.
- [ ] Unobserved sinks and runtime configuration drift are reviewed.
- [ ] Past incidents receive anti-regression tests.
- [ ] Reports state only what has actually been verified.

**Key takeaway:** **Non-disclosure testing** must unite **data classification, purpose–field–recipient policies, server-side masking/redaction/omission, record-level authorization, output assertions, and observation across all relevant sinks**. Use synthetic markers, exact contracts, negative assertions, error/retry tests, and safe evidence. Never equate "no plaintext seen in UI" with "zero leaks": **logs, events, exports, AI, caches, backups, and external copies** must all be verified within scope and lifecycle. A `PASS` verdict means something only when **observation points, policy versions, test data, coverage, and unverified gaps** are explicitly known.
