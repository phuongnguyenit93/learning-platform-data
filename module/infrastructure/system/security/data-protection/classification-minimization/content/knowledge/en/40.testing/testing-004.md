# Test masking — Testing sensitive data masking across purpose, role, and all data paths

## 1. What is test masking and what must it prove?

**Test masking** is the set of activities covering test data design, pass/fail criteria, automated checks, and operational verification aimed at proving that **data is masked, redacted, or omitted in accordance with policy**, across the **right fields, right records, right roles, right purposes, and right data egress points**. A strong masking test does not just ask "did the email turn into `a***@example.invalid`?", it also asks "is the recipient allowed to see the email even in this form, is it exposed via side channels, can it be inferred across multiple queries, and does masking break necessary functionality?".

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, **Test masking** connects with data inventory and classification, processing purpose definition, collection/sharing limits, masking/redaction, DB/API controls, logs/telemetry, test data, retention, deletion, and copies. Protection policies matter only when measurable tests prove enforcement across all channels reachable by users or systems.

Combined example:

~~~text
Production-like source: full_name, email, phone, government_id, order_total
  -> Support API: display_name, masked_phone, status
  -> Finance API: aggregated order totals, no contact fields
  -> Analytics: approved coarse groups with suppression
  -> App logs: route/status/policy decision, no raw values
  -> QA fixtures: generated synthetic records
  -> Export: no raw PII without separately authorized workflow
~~~

If the Support API returns `phone=******1234` matching the unit test, yet HTTP access logs record `phone=0900001234`, masking **is incomplete with respect to the data protection objective**.

### 1.1. Learning outcomes

After this lesson, learners will be able to:

1. Distinguish unit testing a masking function from testing **end-to-end data exposure**.
2. Create a masking test contract across **field, classification, purpose, actor, tenant, recipient, and retention**.
3. Design synthetic edge-case data without pulling production personal data.
4. Test static masking, dynamic masking, redaction, tokenization, pseudonymization, and omission.
5. Verify **row-level authorization** independently of column value masking.
6. Write tests for SQL views, Spring Boot APIs, serialization, exports, logs, tracing, events, and copies.
7. Use negative/security tests to uncover bypasses via raw tables, query parameters, fallback responses, role inheritance, and caches.
8. Assess linkability, differencing, and inference without treating masked data as automatically anonymous.
9. Control regressions when schemas, roles, masking policies, SDKs, or providers change.
10. Produce evidence, dashboards, and runbooks for masking failures without storing extra sensitive data.

### 1.2. Three quality criteria

- **Confidentiality:** No data exposed outside the allowed scope.
- **Correctness:** Masked/omitted values satisfy the contract without breaking approved needs.
- **Completeness:** All paths capable of serving or copying data are covered or explicitly tracked as gaps.

Tests that check format only while missing paths (for example, testing API 200 while forgetting CSV export) create false assurance. Tests checking only for absence of real phone numbers while breaking verification features also fall short.

## 2. Scope and commonly confused terms

| Mechanism | Goal | Example | What to test |
|---|---|---|---|
| **Masking** | Partially/fully hide on display | `******1234` | Reveal no more than approved portion |
| **Redaction** | Remove sensitive content | `[REDACTED]` | No leftovers in free text/nested fields |
| **Omission** | Exclude field from output | No `government_id` | Field genuinely absent, not merely `null` |
| **Static data masking** | Transform copies/datasets | Synthetic-like QA copy | Output holds no raw data in published copy |
| **Dynamic data masking** | Mask at query/display time | Masked DB view/API response | Right role/session/tenant on every read path |
| **Tokenization** | Replace with controlled token | `tok_opaque_42` | No unauthorized decoding; mapping protected |
| **Pseudonymization** | Replace identifier with reference | Stable `subject_ref` | Linkability and purpose limitation |
| **Aggregation** | Group results instead of row-level | Monthly revenue | Prevent small groups/differencing |
| **Anonymization** | Reduce identification risk per threat model | Reviewed dataset | Never infer solely from regex/hashing |
| **Encryption** | Protect via cryptography/keys | Ciphertext at rest | Does not replace authorization/allowed output |
| **Row-level access** | Allow/deny records | Tenant A cannot see B | Do not use column masking in place of row filtering |
| **Retention/deletion** | Lifecycle handling | Snapshot/log expiry | Masking does not replace data deletion |

### 2.1. "Masked" does not mean "no longer personal data"

Keeping the last 4 digits of a phone number, email domain, ZIP/postal code, timestamp, or stable customer ID can still link to an individual, especially when queries allow multiple filters. Masking tests must evaluate **context and inference risk**, never tagging data "anonymous" merely because asterisks (`*`) appear.

### 2.2. Masking can leak via length/format

Example:

~~~text
raw: 0912345678  -> masked: ******5678
raw: 1234        -> masked: 1234
raw: 12345       -> masked: *2345
~~~

A naive last-4 function returns short numbers intact, exposing data. Edge-case tests must require **short values to be fully redacted/omitted or handled per safe policy**, rather than applying one slice expression to every input.

### 2.3. Do not test masked values while ignoring raw reveal permissions

Some use cases have a separate authorized workflow to view full data (such as identity verification with a case ID). Tests must confirm unauthorized actors are denied and authorized actors can reveal only within **exact scope, purpose, TTL, and audit policy**. Tests must not assume "no one ever sees raw data" if the contract allows valid exceptions.

## 3. Test oracle: policy is the source of truth for pass/fail

A **test oracle** is the rule establishing expected outputs. Never hardcode "every email shows only the first 3 characters" if in reality support needs no email, finance needs only aggregates, account owners view their own data, and fraud teams follow a separate reveal workflow.

### 3.1. Data necessity matrix as test criteria

| Data field | Support agent | Finance analyst | Tenant customer | QA synthetic | Public/external API |
|---|---|---|---|---|---|
| Full name | Display name when needed | Omit | Own profile per rights | Synthetic | Omit |
| Email | Omit or conditional hint | Omit | Own profile per rights | Synthetic | Omit |
| Phone | Masked suffix if needed | Omit | Own profile per rights | Synthetic | Omit |
| Government ID | Omit | Omit | Omit or separate protected flow | Synthetic marker | Omit |
| Order ID | Scoped opaque ref | Aggregate/ref per purpose | Own orders only | Synthetic | Omit |
| Amount | When ticket needs | Aggregate | Own order details | Synthetic | Approved aggregate only |
| Free-text ticket | Scoped and redacted | Omit | Own authorized ticket | Fabricated | Omit |
| Tenant ID | Trusted internal context | Approved aggregate grouping | Do not expose cross-tenant | Test tenant refs | Omit |
| Token/credential | Never raw in output | Never | Never | Fake/disabled only | Never |

This matrix is an **example**, not a rule applicable to every organization. Each cell requires an owner, purpose, output contract, retention, and regulatory/contractual review where needed.

### 3.2. Testing by actor × endpoint × field tuple

A test sending a request as admin and checking for `***` does not prove policy applies to a support agent. Construct test combinations:

~~~text
actor_context:
  authenticated_tenant: TENANT-TEST-A
  role: SUPPORT_AGENT
  assigned_case_ref: CASE-TEST-A1
resource:
  owner_tenant: TENANT-TEST-A
  owner_subject: SUBJECT-TEST-A1
  classification: CONFIDENTIAL
operation:
  endpoint: GET /support/cases/{caseRef}
  requested_fields: [summary, phone_hint]
expected:
  readable_rows: assigned_case_only
  phone_hint: policy_masked
  government_id: absent
  raw_email: absent
  no_log_secret_marker: true
~~~

### 3.3. Separate **deny** outcomes from **masked responses**

If a user lacks permission to view a record, the system must **deny/withhold the record**, not "return tenant B's record masked" and treat it as safe. Field-level masking and row-level authorization are two independent decisions.

### 3.4. Fields required to be absent must truly be absent

In JSON, `"governmentId": null` can still reveal field existence, schema shape, or serializer compatibility differently from omitting `governmentId`. For sensitive fields barred from disclosure, test the exact **serialization contract**, not just a null matcher.

## 4. Threat model: where can masking be bypassed?

~~~mermaid
flowchart TD
  A["Source DB / object store"] --> B["Query / masked DB view"]
  A --> C["Admin/raw export paths"]
  B --> D["API service projection"]
  D --> E["JSON / GraphQL / gRPC"]
  D --> F["CSV / PDF / BI export"]
  D --> G["Cache / search index"]
  D --> H["Events / Kafka / DLQ"]
  D --> I["Logs / metrics / traces"]
  C --> J["QA/local datasets"]
  E --> K["Browser / client / CDN"]
  F --> L["Third-party recipient"]
  G --> K
  H --> L
  I --> L
  J --> M["Git / CI / AI tooling"]
~~~

### 4.1. Common bypass paths

- Querying the base table instead of the masked view.
- Hitting legacy API routes or query parameters like `includeAll=true`.
- Role memberships/default grants providing unintended privileges.
- RLS bypassed due to view owner or privileged DB account.
- DTO/ORM serializers exposing new fields after schema migrations.
- Dynamic GraphQL/JSON fields leaking nested data.
- Error stacks, request/response logs, or SQL bind values carrying raw PII.
- CSV/PDF/download endpoints reading raw data around the masking layer.
- Cache keys/timing/ETags or CDNs serving another user's cached variant.
- Service events and retries/DLQs carrying entire raw payloads.
- Debug headers/tracing baggage retaining tokens/contacts.
- Data science notebooks, local DBs, or test snapshots retaining production data.
- Combining multiple masked responses to reconstruct values.

### 4.2. Runtime principal matters

If the app connects using an account with `SELECT` on the raw table, a unit test showing "masked function works" does not prove no code path bypasses it. Integration tests must run under the **actual runtime identity** and check effective privileges, not merely a migration owner/superuser.

### 4.3. Scope of data exposed from derivatives

Do not check only the source: indexes, materialized views, BI extracts, search caches, feature stores, and backups may hold separate raw values. Changing a masking policy does not retroactively mutate previously exported copies.

## 5. Designing synthetic data with markers and expected outcomes

### 5.1. Never require real records to test masking functions

Create **fake yet structured** contacts/identities with distinct markers to detect leaks. Use reserved domains such as `example.invalid`; when testing email/SMS, use sinks/stubs that trigger no real external communication.

~~~yaml
masking_fixture:
  dataset_ref: masking-test-v1
  provenance: generated_without_production_records
  tenant_refs: [TENANT-TEST-A, TENANT-TEST-B]
  users:
    - user_ref: USER-TEST-A1
      tenant_ref: TENANT-TEST-A
      full_name: "Sample Customer A"
      email: "privacy.marker.a@example.invalid"
      phone: "+84000001234"
      government_id: "SYNTHETIC-ID-000001"
      free_text: "TEST_SECRET_MARKER_A"
    - user_ref: USER-TEST-B1
      tenant_ref: TENANT-TEST-B
      full_name: "Sample Customer B"
      email: "privacy.marker.b@example.invalid"
      phone: "1234"
      government_id: "SYNTHETIC-ID-000002"
      free_text: "TEST_SECRET_MARKER_B"
  expected:
    support_tenant_A:
      forbidden_raw_markers:
        - "privacy.marker.a@example.invalid"
        - "TEST_SECRET_MARKER_A"
        - "SYNTHETIC-ID-000001"
      tenant_B_records: invisible
    finance:
      contact_fields: absent
    logs:
      synthetic_secret_marker: absent
~~~

### 5.2. Fixtures must cover difficult data

| Edge case type | Synthetic example | Risk |
|---|---|---|
| NULL and missing | `null`, omitted property | Existence leak / wrong mapping |
| Empty/whitespace | `""`, `"  "` | Bypassing mask via early return |
| Short input | `"7"`, `"1234"` | Last-N reveals everything |
| Very long string | 10,000 test chars | Performance, truncation |
| Unicode | Vietnamese diacritics, emoji, combining marks | Broken grapheme split, formatting |
| Multi-line | CR/LF/TAB in free text | Log injection, redaction failure |
| Invalid email | `"abc"`, `"@example.invalid"` | Regex/fallback leaks raw |
| Encoded payload | URL/base64/escaped JSON | Detector inspects plain form only |
| Nested JSON | `{"contact":{"email":"..."}}` | Field allowlist misses nested |
| Arrays | Multiple contacts/attachments | Misses elements past the first |
| Duplicate values | Same email across records | Join/linkability |
| Locale/timezone | `vi-VN`, UTC/DST boundaries | Formatting/consistency |
| Multiple tenants | Tenants A/B sharing same local ID | Cross-tenant access |
| Deleted/held subjects | Records in other states | Retention/visibility rules |
| Free-text secret | Marker inside message body | Redaction hard to generalize |
| CSV formula-like | `"=1+1"` | Separate export injection risk |
| Binary/document | PDF/image EXIF/metadata | Leaks outside text-based scanners |

### 5.3. Test markers do not replace policy

A test checking "does not contain `TEST_SECRET_MARKER_A`" can pass if a function strips only that marker while still returning other raw emails. Combine **field-level contract assertions**, negative marker assertions, runtime authorization, and full allowed-output validation.

### 5.4. Disguised production data can still be real data

A fixture copied from production with only emails swapped can retain locations, rare combinations, timestamps, and stable account IDs. Never call it synthetic if it originated from real records. In exceptional cases needing a masked production copy, require separate approval, provenance, transformation checks, recipient controls, and retention.

## 6. Core properties to test

Do not pick just 5 inputs and assert 5 expected strings. Build **properties** executable across many synthetic inputs.

### 6.1. Non-disclosure property

When an actor is not permitted raw data, outputs must contain neither the raw protected value nor direct variants beyond approved disclosure.

~~~text
for each sensitive_field:
  if policy(actor, purpose, field) != RAW_ALLOWED:
      response[field] must satisfy masking_or_omission_contract
      no_other_allowed_output may expose raw protected value
~~~

Checking raw substrings helps yet misses encoded/derived values. Permitted suffixes may coincide with raw substrings, so assertions must distinguish **what policy permits** from "no character from the original appears."

### 6.2. Bounded disclosure property

If policy allows the last 4 digits of a valid number, the remainder must stay hidden. For inputs shorter than the threshold, fully mask/omit per contract instead of revealing the whole value.

### 6.3. Determinism and stability

When identical input, policy version, and context must yield stable outputs for UI/tests, check determinism. However, when using randomized tokens or salted transformations, deterministic output **is not a universal requirement**; test **reproducibility per specification** instead of hardcoding.

### 6.4. Idempotence of masking pipelines

A pipeline might be invoked twice across layers. Determine whether repeated masking is permitted: for example, `mask(mask(x)) == mask(x)` may be a goal, yet does not hold for every transformation. If formats detect already-masked values, prevent double-processing from exposing raw values or breaking UI; **do not assume this property holds for every engine**.

### 6.5. Type/shape compatibility

A masked phone may be a string while the DB column is numeric; API DTOs must preserve schema contracts or use dedicated fields such as `phoneHint`. Verify no unexpected `null`/`undefined` serialization, validation failures, or writing hints back over raw sources.

### 6.6. Authorization non-interference

An actor in tenant A must never receive extra rows/fields simply because tenant B holds data or a filter changed. Check denial/visibility and potential existence leaks via counts, sorting, timing, or errors.

### 6.7. Monotonic disclosure by classification (when specified by policy)

If a field is upgraded from Internal to Restricted, the system must not open additional publication channels. This property depends on the policy lattice and approved exceptions. Tests on schema/label drift must re-evaluate derived outputs too.

## 7. Testing masking functions: unit tests are the first layer, not the whole suite

### 7.1. Safe Java function example under an illustrative policy

~~~java
public final class PhoneMasking {
    private PhoneMasking() {}

    /**
     * Illustrative contract:
     * - null -> null
     * - processes only strings of 7..15 ASCII digits
     * - invalid or too short -> "[REDACTED]"
     * - reveals only the last 4 digits for valid phone numbers
     * Does not replace real phone validation in production systems.
     */
    public static String hint(String phone) {
        if (phone == null) {
            return null;
        }
        String digits = phone.replaceAll("[^0-9]", "");
        if (digits.length() < 7 || digits.length() > 15) {
            return "[REDACTED]";
        }
        return "****" + digits.substring(digits.length() - 4);
    }
}
~~~

This is an **instructional rule example**, not a production phone validator. Stripping all non-digits can turn invalid input into something "valid-looking"; if applications rely on hints for critical decisions, separate normalization, validation, country codes, and trusted data. Strings like `****1234` may still be PII/linkable.

### 7.2. JUnit 5 parameterized tests

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class PhoneMaskingTest {
    @ParameterizedTest
    @CsvSource({
        "'0900001234', '****1234'",
        "'+84 900001234', '****1234'",
        "'1234', '[REDACTED]'",
        "'abc', '[REDACTED]'",
        "'', '[REDACTED]'"
    })
    void maskingMatchesContract(String input, String expected) {
        assertEquals(expected, PhoneMasking.hint(input));
    }
}
~~~

For `null`, write a dedicated test `assertNull(PhoneMasking.hint(null))`. This is a self-contained assertion example; real projects must also test Unicode, control characters, malformed values, and format alignment with policy.

### 7.3. Do not assert only masked formatting

A function returning `****1234` properly still leaks if the application layer logs raw input before calling it. Beyond unit tests, include **end-to-end tests** for logs, serialization, DB roles, and export/third-party paths.

## 8. Testing omission and redaction at serialization

### 8.1. Checking truly absent fields

~~~json
{
  "customerRef": "customer-opaque-42",
  "displayName": "Customer A",
  "phoneHint": "****1234",
  "accountStatus": "ACTIVE"
}
~~~

Under this support response contract, `email`, `governmentId`, `shippingAddress`, and `rawPhone` **do not exist**. Tests should parse the JSON tree and assert the approved key set, rather than merely checking for `"governmentId":null`.

### 8.2. MockMvc + JSON serialization test example

~~~java
// Test outline pseudocode; runs with configured security fixtures and service.
// Not a complete drop-in without controller/security test setup.
mockMvc.perform(get("/api/support/cases/CASE-TEST-A1")
        .with(jwt().jwt(j -> j.subject("support-test-user"))))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.customer.phoneHint").value("****1234"))
    .andExpect(jsonPath("$.customer.email").doesNotExist())
    .andExpect(jsonPath("$.customer.governmentId").doesNotExist())
    .andExpect(jsonPath("$.customer.rawPhone").doesNotExist());
~~~

The JWT test principal above does not grant tenant/assignment by itself; real integration tests must set up **trusted tenant context and authorization rules**. Never use `@WithMockUser(roles="ADMIN")` in place of the runtime support identity.

### 8.3. Checking error serialization too

4xx/5xx responses, validation errors, exception messages, stack traces, and default error attributes can leak raw inputs. A controller might mask 200 OK while Spring validation errors echo email/phone inside `rejectedValue`. Test error paths with synthetic markers and safe error contracts.

### 8.4. Nested arrays/GraphQL selection

GraphQL query selections or expanded JSON objects can serialize newly added fields via resolvers/DTOs. Test field allowlists per schema version, nested objects, arrays, collections, error extensions, and alternate endpoints. Never trust a method named `getMaskedUser()` if the object still carries raw data.

## 9. API contract tests by actor, purpose, tenant, and endpoint

### 9.1. Role/tenant matrix

| Actor | Resource | Operation | Expected outcome |
|---|---|---|---|
| Anonymous | Customer record | GET | Deny or approved public projection |
| Customer A | Own profile | GET | Fields per self-service policy |
| Customer A | Customer B | GET | Deny, no existence leak outside policy |
| Support A assigned | Assigned ticket A | GET | Masked/omitted contact fields |
| Support A unassigned | Another ticket A | GET | Deny |
| Support A | Tenant B ticket | GET | Deny |
| Finance A | Order metrics A | GET | Approved aggregate, no raw contacts |
| QA synthetic | Test fixture | GET | Synthetic fields, test rules |
| Vendor integration | Shipment A | GET | Purpose/contract fields only |
| Privileged reveal role | Approved case/subject | Reveal | Raw only within authorization/audit |
| Privileged role | Expired reveal case | Reveal | Deny |
| Service identity | External export | POST | Separate export permission required |

### 9.2. Test permissions, not just role strings

`SUPPORT_AGENT` is merely a label; effective access also depends on tenant, resource assignment, case status, purpose, and the authorization service. Test direct privileges, inherited memberships, token expiry, backend route access, request context spoofing, and policy changes.

### 9.3. Consistency across API versions

API v2 may mask while an un-sunset API v1 still returns raw contacts. Inventory all routes/versions and run regression tests across every accessible exposed surface. Never treat a new implementation as safe while a legacy bypass remains.

### 9.4. Denials must not return excess information

An error `403: user jane@example.invalid belongs to tenant B` leaks data even with a 403 status. Error messages and headers should provide minimal info, avoiding exposing existence/PII of out-of-scope subjects.

## 10. Testing masking in databases: views, RLS, and source privileges

### 10.1. Column masking differs from row isolation

A masked SQL view can show `phone_hint` instead of `phone` while still returning rows from every tenant. Therefore tests require two assertion sets: **accurate field projection** and **accurate row authorization scope**.

### 10.2. Synthetic data and illustrative SQL view

~~~sql
-- Test fixture in an isolated schema, not a production table.
CREATE TABLE qa_private_customers (
    customer_ref text PRIMARY KEY,
    tenant_ref text NOT NULL,
    email text,
    phone text,
    government_id text,
    account_status text NOT NULL
);

INSERT INTO qa_private_customers
    (customer_ref, tenant_ref, email, phone, government_id, account_status)
VALUES
    ('CUSTOMER-TEST-A1', 'TENANT-TEST-A',
     'privacy.marker.a@example.invalid', '0900001234',
     'SYNTHETIC-ID-A1', 'ACTIVE'),
    ('CUSTOMER-TEST-B1', 'TENANT-TEST-B',
     'privacy.marker.b@example.invalid', '0911115678',
     'SYNTHETIC-ID-B1', 'ACTIVE');

CREATE VIEW qa_support_customers AS
SELECT
    customer_ref,
    tenant_ref,
    CASE
      WHEN phone ~ '^[0-9]{7,15}$'
        THEN '****' || right(phone, 4)
      ELSE '[REDACTED]'
    END AS phone_hint,
    account_status
FROM qa_private_customers;
~~~

This view illustrates **projection and format masking**, **without tenant/assignment authorization**. Never deploy it to production assuming it is safe: you must design row scope/RLS/authorization, trusted actor–tenant policies, and accurate roles and grants for your database version.

### 10.3. Verifying forbidden columns do not appear

~~~sql
-- Test authorized to inspect metadata in the QA environment.
SELECT column_name
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'qa_support_customers'
ORDER BY ordinal_position;

-- Result should contain only contracted columns:
-- customer_ref, tenant_ref, phone_hint, account_status
~~~

A view omitting the `email` column does not guarantee no other function or raw table path exists. Tests must also verify **the runtime role lacks `SELECT` on the source table**, unless such access is part of a controlled model.

### 10.4. Checking runtime principal grants

~~~sql
SELECT
  has_table_privilege(
    'app_support_reader',
    'public.qa_support_customers',
    'SELECT'
  ) AS can_select_masked_view,
  has_table_privilege(
    'app_support_reader',
    'public.qa_private_customers',
    'SELECT'
  ) AS can_select_raw_source;
~~~

This is a relation-level privilege check in PostgreSQL; it requires a test environment with real roles and grants configured. Do not treat it as a substitute for tests running on the actual runtime login connection or assessing alternate functions/views.

### 10.5. View owners and RLS have distinct semantics

In PostgreSQL, views by default check privileges on underlying tables as the **view owner**; on supported versions, `security_invoker=true` changes how privileges are evaluated. Table owners may also bypass RLS by default (see `FORCE ROW LEVEL SECURITY`, `BYPASSRLS` roles, and superusers). Tests must execute under the **actual app role**, view owner role, and tenant-scoped roles, with fixtures A/B genuinely present.

Do not enable `security_invoker` and then blindly grant broad `SELECT` on raw source tables to the app: that creates a view-bypass path. Base choices on the privilege architecture and specific PostgreSQL version.

### 10.6. Testing privileges and data in the same context

~~~text
LOGIN: app_support_reader
SUBJECT: support-user-A
TRUSTED_TENANT: TENANT-TEST-A
ASSIGNED_CASE: CASE-TEST-A1

Expect:
  masked view accessible under approved policy
  raw source table direct read denied when architecture requires
  tenant B record not returned
  A unassigned case not returned
  government_id absent from output
  phone not returned raw
  no data via old/alternate views
~~~

If tenant B's fixture does not exist, a test asserting "B not returned" proves nothing about isolation. Setup must confirm record B exists at the source, execute the real query, and then assert denial.

## 11. Static data masking: testing transformed QA/test copies

### 11.1. Static masking is a pipeline, not just a function

~~~mermaid
flowchart LR
  A["Approved source selection"] --> B["Row/field minimization"]
  B --> C["Transformation / static masking"]
  C --> D["Privacy and utility validation"]
  D --> E["Restricted output dataset"]
  E --> F["QA / test consumers"]
  D --> G["Reject/quarantine on failure"]
  F --> H["Copy/retention/deletion register"]
~~~

A pipeline creating a masked QA DB may need to preserve foreign-key relationships, deduplication, data types, distributions, and constraint behavior. Replacing all emails with `redacted@example.invalid` may break uniqueness tests; using a stable email hash may be guessable or linkable across copies. **Utility vs privacy** is an intentional trade-off; no single transformation fits every field.

### 11.2. Post-transformation checks

| Check | Goal |
|---|---|
| Row/field scope | Emit only approved records/columns |
| Raw marker absence | No synthetic raw markers outside approved scope |
| PII DLP scan | Catch missed patterns/hidden fields |
| Column completeness | No branches missing transformation |
| Schema compatibility | Types, nullability, field constraints |
| Referential integrity | Keys/joins preserved when tests require |
| Determinism policy | Stable/per-copy tokens match contract |
| Cross-table consistency | Same subject handled consistently where allowed |
| Uniqueness | No collisions breaking business rules |
| Date/time properties | Do not leak real events; keep test needs |
| Free-text/attachments | Block raw/nested metadata content |
| Linkability/inference | Do not retain unnecessary stable join keys |
| Copy provenance | Source, method, masking version, owner recorded |
| Output access | QA lacks raw source access outside scope |
| Retention | Dataset has expiry/deletion workflow |

### 11.3. Testing relationship-preserving transformations

An order→customer FK test case may require stable relationships without production customer IDs. Generate mappings using protected random keys or synthetic IDs in the test domain, evaluating collisions and joinability back to sources. Never store raw mapping tables in repos/CI artifacts.

### 11.4. Testing free text is especially hard

Free-text tickets can hold emails, addresses, tokens, health/financial info, or photos. Regex-only masking misses unstructured data. When static redaction quality cannot be proven, use **fabricated text** or omit the entire field in QA datasets rather than claiming anonymization.

### 11.5. Do not read production data just to verify a masked copy

Run validation inside an authorized environment, exporting only aggregate/policy results. If source and output must be compared, run the comparison inside the protected environment; never create a new raw dump for CI to diff against.

## 12. Tokenization, pseudonymization, and reversible transforms

### 12.1. Tokenization requires testing the reverse path too

When an application replaces customer IDs with tokens, tests must verify:
- Ordinary consumers see only tokens per purpose.
- Vault/mapping access requires identity, scope, and audit.
- Tokens do not embed raw subject/email via simple encoding.
- Unauthorized roles cannot dereference tokens.
- Tokens vary or remain stable according to the consistency contract.
- Cross-tenant token dereferencing is blocked.
- Key/token rotation and mapping lifecycles operate properly.
- Deletion/retention apply to mappings and downstream copies.

### 12.2. Hashing does not auto-anonymize

Deterministic email hashes are vulnerable to dictionary attacks and cross-dataset linkage. Security tests must assess **input domain, salt/key/pepper policy, truncation collisions, and re-identification risk**, not just assert a 64-char hex string differing from raw input. Never send hashed identifiers to external vendors if purpose does not require them.

### 12.3. Format-preserving masking can keep too much info

Some workflows preserve address, phone, or account-number formats for integration testing. That can produce realistic-looking values that collide with real recipients. For email/SMS/payments, use sandbox sinks and provider-approved test ranges rather than calling random numbers/addresses in production environments.

### 12.4. Rotation/migration tests

If masking policies v1 and v2 differ, test whether legacy data in caches, exports, static QA copies, and saved results is updated or restricted within scope. Reissuing tokens does not automatically purge old mappings or snapshots.

## 13. Logs, tracing, metrics, and error reports: testing against raw leaks

### 13.1. Logging is an output channel

A controller may return masked JSON while logging `user.toString()` or serializing the entire request body into a SIEM. Tests must observe multiple layers:

~~~text
HTTP request
  -> request/filter logs
  -> application/business logs
  -> SQL/ORM bind logs
  -> outbound HTTP client logs
  -> APM/tracing span attributes
  -> metrics labels
  -> exception and error reports
  -> audit events
~~~

### 13.2. Unit/integration capturing of synthetic markers

~~~java
// Pseudocode: test logging appender in test runtime; imports/setup omitted.
// Never capture production logs or raw credentials.
String marker = "TEST_SECRET_MARKER_A";
callSupportEndpointWithSyntheticData();

String emittedLogs = testAppender.collectedText();
assertFalse(emittedLogs.contains(marker));
assertFalse(emittedLogs.contains("privacy.marker.a@example.invalid"));
assertFalse(emittedLogs.contains("SYNTHETIC-ID-000001"));
~~~

This is only a **negative marker test**; pair it with positive assertions for safe audit events and review logging configurations across ingress proxies, data exporters, vendor APMs, error handlers, and BI pipelines. Never test production by injecting raw PII.

### 13.3. Tracing baggage and headers

`Authorization`, `Cookie`, `X-Customer-Email`, `baggage`, or `Referer` may be auto-captured. Check instrumentation settings and trace exporter outputs under synthetic traffic. Never place user emails into trace IDs or request correlation IDs; IDs can also be linkable and need classification/retention.

### 13.4. Metrics cardinality and labels

A metric `api_request_total{customer_email="..."}` causes both high cardinality and PII leaks into monitoring. Test label/attribute allowlists: route templates, outcomes, services, bounded statuses—never raw IDs, query strings, or contact values.

### 13.5. Error responses and validation

An HTTP 500 or 400 can leak raw rejected fields, SQL parameters, or internal stacks/headers. Test 2xx/3xx/4xx/5xx, timeouts, vendor call failures, and fallback serializations. Passing happy-path API tests gives no coverage of error paths.

## 14. Exports, CSV, PDF, file downloads, and BI

### 14.1. Export is an independent disclosure channel

A user may see only masked phone numbers in the UI yet click "Export CSV" and receive full phone numbers. Tests must check **separate export job permissions**, output fields, recipients, signed URLs, temporary files, filenames, object storage ACLs, and retention.

### 14.2. Export test matrix

| Scenario | Expected |
|---|---|
| Support CSV | Approved masked/omitted fields only |
| Finance CSV | Aggregate metrics, no raw contacts |
| Admin authorized export | Separate approval, least field/row scope, audit |
| Unapproved bulk export | Deny, no temp file holding raw data created |
| Multi-tenant selection | Do not export tenant B |
| Expired signed URL | Download denied past expiration |
| Revoked share link | No new serving via link; copies reviewed |
| CSV malicious cell | Escape/quote policy preventing formula injection |
| PDF invoice | Right recipient, no extra embedded metadata |
| Filename | No sensitive email/ID in filename |
| Report snapshot | Retention and deletion post-purpose |
| Re-download from cache | No stale raw version returned after policy change |
| BI drill-through | No row-level leak outside approved purpose |

### 14.3. CSV formula injection is a related yet distinct issue

Strings beginning with `=`, `+`, `-`, or `@` may be interpreted as formulas by spreadsheets depending on application. Masking PII does not automatically prevent CSV injection; test quoting/escaping for target file readers and threat models, without using raw production values in fixtures.

### 14.4. Metadata and attachments

PDF/Office files can contain hidden text, comments, properties, thumbnails, OCR layers, or revision histories. Testing that the first page looks masked does not prove the file lacks raw text in metadata. For redactions requiring complete content removal, use format-aware tools/verification rather than drawing black boxes over underlying text.

## 15. Caches, CDNs, search indexes, and materialized views

### 15.1. Caches can retain pre-masking results

A response cached before an email-masking policy rollout can be served by a CDN even after the application starts returning the masked DTO. Tests must cover **cache invalidation, versioned keys, personalized cache controls, and unauthorized cross-user reuse**.

### 15.2. Cache keys should rely on trusted scope without raw PII

A cache key using only `customerId` without distinguishing tenant can mix data. Placing email/tokens in cache keys risks leaking them into logs/metrics. Check normalized trusted tenant/purpose/role/ref, TTLs, and key privacy.

### 15.3. Search indexes are separate copies

Source data may be masked on APIs while a search index still holds email/phone; search snippets, autocomplete, facets, and highlighting can leak. Check queries, index mappings, field-level security, reindexing/deletion policies, and query logs.

### 15.4. Materialized views/BI extracts

A new masking view does not automatically transform previously snapshotted materialized views. Test contracts on exports/materialized results and reset/rebuild on policy changes; if rebuilding is disallowed, restrict consumers until reconciled.

### 15.5. Multi-user cache poisoning/leakage tests

Sequence requests A → B → A against the same path under different trusted tenants/roles; assert no cross-tenant responses, raw contacts, or stale reveal states. Tests must use real identities/fixtures and realistic cache deployment configs rather than cacheless controller mocks.

## 16. Messaging and event streams: masked data can leak asynchronously

### 16.1. Kafka/AMQP/CloudEvents headers and bodies

A producer may publish an entire raw domain object in `OrderCreated` even though public APIs mask it. Messages containing tenant IDs, customer refs, free-text payloads, or credential headers can persist across retention, retries, dead-letter queues, and analytics sinks.

### 16.2. Producer contract test

~~~json
{
  "eventType": "OrderStatusChanged",
  "eventVersion": 2,
  "tenantRef": "TENANT-TEST-A",
  "orderRef": "ORDER-TEST-A1",
  "status": "SHIPPED",
  "occurredAt": "2026-11-30T08:00:00Z"
}
~~~

If consumers do not need name/email/phone, they must be **absent from both event bodies and headers**. Some logistics workflows require delivery contacts; design event-specific approved contracts rather than a blanket rule "no event may ever contain PII" when a valid purpose requires it.

### 16.3. Testing DLQs and retries

On consumer failure, frameworks may append `exception_message`, `stack_trace`, or copy original records with raw fields. Trigger failures using synthetic markers and inspect error envelopes, broker headers, DLQ retention, and log exporters. Do not embed full HTTP request contexts in events just for correlation.

### 16.4. Replays and deletion barriers

If a subject has an approved deletion, replaying an older event must not resurrect raw PII into search indexes/analytics. Test state machines with deletion ledgers, event versions, trusted tenant scopes, and restore gates. Masking does not replace deletion or retention policies.

## 17. Third-party integrations and SDK auto-capture

### 17.1. Data masking must check outbound egress too

An analytics SDK, error-reporting SDK, support chat widget, or external AI API may auto-capture request headers, breadcrumbs, DOM, IP, or free text. Even if the UI masks data, outbound payloads may still carry raw contacts.

### 17.2. Testing via mock endpoints and permitted network inspection

Set up a test recipient/sandbox endpoint, send synthetic inputs, and assert actual outbound HTTP bodies/headers contain only approved data fields. Run provider-specific contract tests for redaction/sampling/retention. Never send production tokens/records to vendors "just to verify in real life."

### 17.3. Recipients need matching purposes

Support vendors may need display names and ticket refs; finance vendors need aggregates; analytics vendors need event types/counters; delivery vendors may need shipping addresses per contract. A single app-level mask function cannot substitute for need-to-know recipient contracts.

### 17.4. Evidence of vendor redaction is imperfect

A provider claiming they redact `Authorization` does not mean every PII item in `baggage`, custom headers, request bodies, or error messages is stripped. Test actual payloads at **egress points you control**, verify vendor docs/terms and retention, and record limits.

## 18. Masking in UI/browsers and mobile apps

### 18.1. Hiding via CSS does not protect data

If an API returns a full phone number and the frontend renders `******1234`, the raw value remains in the JSON response, JS memory/devtools, caches, browser extensions, and logs. Passing UI tests does not prove backend minimization. Prefer **server-side approved projections**, then test the UI as an additional layer.

### 18.2. Other UI surfaces

- Form prefill/autocomplete, `data-*` attributes, hidden inputs.
- Tooltips, accessibility labels/ARIA, clipboard, print views.
- Download/export/share actions.
- Browser caches, `localStorage`, `IndexedDB`, service workers.
- Error toasts, network retry displays, browser URLs/queries.
- Screenshots/visual regression baselines.
- Mobile app local databases, notification previews, and logs.

### 18.3. Accessibility and masking

A visually masked component might still put raw text inside screen-reader labels or `alt` attributes. Test the DOM/accessibility tree for roles lacking raw permission, not just pixel screenshots. Conversely, excessive masking can prevent users from confirming needed fields; contracts must state what may be displayed.

### 18.4. Reveal controls

If the UI provides a "Show phone number" button, verify role, subject/tenant, case approval, time-bound reveal, cache invalidation, and audit events. Never rely on a client boolean `showRaw=true` for authorization. Raw reveals must traverse controlled backend authorization.

## 19. Inference, linking, and differencing tests

### 19.1. Masking values does not remove all signals

A public table with `masked_phone`, ZIP, age band, and exact transaction timestamps can still identify individuals when combined with external information. Masking tests must ask **which attributes remain linkable, inferable, or matchable across multiple queries**.

### 19.2. Inference scenarios

| Technique | Example | Control to test |
|---|---|---|
| Last-4 confirmation | Knowing last 4 digits confirms identity | Omit/coarsen if unneeded |
| Rare category | Cohort containing a single customer | Small-cell suppression |
| Differencing | `COUNT(filter A) − COUNT(filter B)` | Query/aggregation policy |
| Sorting/filtering raw fields | Even with masked output, `ORDER BY email` | Block queries over forbidden fields |
| Guessable hashes | Hash of public-domain emails | Never call anonymized |
| Stable pseudonymous IDs | Cross-dataset joins | Purpose/scope limitations |
| Timing/error existence | Response differs if subject exists in DB | Constant-ish error contracts, risk assessment |
| Cross-tenant correlation | Identical IDs in cache/search | Trusted scope |
| Embedding/AI output | Queries reconstructing source passages | Retrieval/authz/redaction tests |
| Schema clues | Field presence/null reveals attributes | Omission contract |

### 19.3. Deliberate small-group testing

Create synthetic populations where one group contains a single record and another meets or exceeds the approved threshold. Assert reports suppress/generalize required groups and no alternate path (drill-through, export, filters) exposes details. Group thresholds are not one universal number; take them from risk/policy.

### 19.4. Never claim absolute anonymity from a few tests

Observing "no re-identification across 100 test queries" does not guarantee a dataset is anonymous under all threat models. Pair with risk assessments, external-data assumptions, access limits, and monitoring rather than putting absolute claims in unit tests.

## 20. Policy as code: turning masking rules into a test contract

A system may span hundreds of endpoints, multiple consumers, and many data labels. If every team writes ad-hoc assertions, policies drift. Declare a **versioned, owned masking contract**, then derive test cases or coverage checks from it.

### 20.1. Example YAML policy and test contract

~~~yaml
masking_test_policy:
  policy_id: customer-data-minimization
  version: 2026-11-30-v1
  owner: data-governance-and-security

  data_sources:
    - ref: catalog/customer-profile
      classification: confidential
      fields:
        email: personal_contact
        phone: personal_contact
        government_id: restricted_identity
        full_name: personal_identity
        customer_ref: pseudonymous_identifier
        order_total: business_transaction

  consumers:
    support:
      purpose_ref: assigned_case_resolution
      trusted_tenant_and_assignment_required: true
      allowed_output:
        customer_ref: opaque_reference
        display_name: policy_display_name
        phone_hint: last_four_only_for_valid_length
        account_status: approved_status_enum
      prohibited_output:
        - email
        - raw_phone
        - government_id
        - shipping_address
      export: separately_authorized
      reveal:
        approval_ref_required: true
        time_bound: true
        audit: metadata_only

    finance:
      purpose_ref: monthly_revenue_reporting
      output_mode: approved_aggregate
      prohibited_output:
        - email
        - phone
        - government_id
        - support_ticket_text
      small_group_suppression: required

    public_api:
      purpose_ref: public_product_information
      customer_data_fields: none

  testing:
    fixture_source: generated_synthetic_only
    include_tenants:
      - TENANT-TEST-A
      - TENANT-TEST-B
    test_layers:
      - unit
      - database_privilege_and_rls
      - http_contract
      - serialization
      - export
      - logs_and_traces
      - events_and_dlq
      - cache_and_search
      - third_party_egress
      - restore_and_retention
    default_for_new_sensitive_field: omit_until_review
    output_unknown_field: fail_contract
    raw_sensitive_markers_in_logs: prohibited
    policy_changes_require_regression: true

  evidence:
    store_synthetic_only: true
    do_not_capture_real_records: true
    policy_version_in_test_report: true
    access_to_failure_artifacts: restricted
~~~

This is an **illustrative DSL**, not a built-in Spring Boot policy engine. Real implementations, data label mappings, and CI rules are needed. Values like `phone_hint: last_four_only_for_valid_length` only state the contract; they do not waive linkability/purpose assessments.

### 20.2. Rule precedence and safe defaults

- Missing trusted actor/tenant context → deny, never serve raw data.
- New field with sensitive or unassessed classification → omit/review per policy, never auto-serialize.
- New purpose → dedicated contract required, never reuse raw DTOs.
- Privileged role lacking an approved case → no automatic reveal from role string alone.
- Consumer with differing recipient/purpose → never copy raw requests/responses.
- Expired exception or mismatched target/version → never widen data disclosure.

### 20.3. Policy version must appear in test results

When a test failure is reported, you must know which policy version, code version, runtime role, and output contract applied. A suite built on an outdated policy might pass even after new policy prohibits phone hints; catch **mismatches between deployed enforcement and approved policy**.

## 21. Test pyramid architecture for masking

### 21.1. Multi-layered testing model

~~~mermaid
flowchart TD
  A["Policy and data-classification contract"] --> B["Unit + property tests<br/>masking functions"]
  A --> C["Schema/DB tests<br/>RLS and privileges"]
  B --> D["API/serialization contract tests"]
  C --> D
  D --> E["E2E role/tenant/purpose tests"]
  E --> F["Export, cache, events, logs and egress tests"]
  F --> G["CI release gate and canary"]
  G --> H["Continuous drift monitoring"]
~~~

### 21.2. Each layer has a distinct duty

| Layer | Goal | Cannot substitute for |
|---|---|---|
| Unit | Format correctness, NULL/short/invalid | DB/API authorization |
| Property-based | Rare inputs, invariant failures | Proving full anonymity |
| Schema/DB | Projection, grants, RLS, owner semantics | Outbound vendor payloads |
| API/contract | DTO/JSON/gRPC/GraphQL field sets | Cache/async leakage |
| End-to-end | Runtime identities, tenant/assignment, actual wire | Historical backups |
| Export/BI | Bulk/CSV/PDF, field/recipient controls | UI-only assertions |
| Observability | Safe app/proxy/APM/logs/metrics | Data stored at vendor |
| Messaging | Producer headers/body, DLQ/replay | HTTP responses |
| Retention/restore | Old copies and restored states | Unit mask functions |
| Continuous checks | Runtime drift and new consumers | Pre-release tests |

### 21.3. Do not run all tests as superuser

DB tests run as migration owner and API tests run as test admin can hide authorization flaws. Create synthetic actors with **exact production-runtime permissions**, including restricted roles, role inheritance, and denied tenants. No real credentials are needed; use test identities.

### 21.4. Test quality is fault-detection capability, not pass rate

100% pass across 10 tests checking `"***"` is worth far less than 30 negative tests catching bypasses. Measure policy coverage across fields/roles/endpoints/channels, run mutation tests, and review cases lacking suitable synthetic data.

## 22. Property-based, metamorphic, and fuzz tests

### 22.1. Generate large inputs without generating real people's data

Use generators to build synthetic strings varying length, encoding, punctuation, whitespace, Unicode, JSON nesting, control chars, and malformed values. Evaluate **format-preserving behavior** without feeding real production phone/email datasets into generators.

### 22.2. Properties for masking functions

~~~text
for every generated synthetic phone input:
    result = maskPhone(input)

    assert result is null only when contract allows null
    assert result length is bounded
    assert result never equals original valid sensitive input
           unless explicitly approved for that actor/purpose

    if valid_and_long_enough(input):
        assert result matches approved masked-format rule
        assert visible digits do not exceed approved disclosure
    else:
        assert result is full_redaction_or_approved_invalid_value

    assert result does not contain raw control chars
    assert no synthetic secrets are logged
~~~

Some synthetic values might coincidentally resemble masked outputs; the test oracle must understand the rule rather than measuring string inequality alone. Never let a masking function return short strings raw.

### 22.3. Actor-based metamorphic tests

Switching the actor from assigned support to unassigned support **must never expand** row visibility or raw PII. Switching tenant from A to B must never reveal A data via client-supplied claims. Adding a sensitive field to the source must preserve the output contract's allowlist.

~~~text
Given same synthetic customer record:
  actor=SCOPE_A_SUPPORT_ASSIGNED  -> approved masked projection
  actor=SCOPE_A_SUPPORT_UNASSIGNED -> denied
  actor=SCOPE_B_SUPPORT_ASSIGNED  -> denied for A resource
  actor=ANONYMOUS                 -> denied or public-safe output
~~~

### 22.4. Fuzzing GraphQL/JSON field selections

For APIs supporting selection/expansion, generate allowed and forbidden field names/nested paths, test duplicate aliases, and try query combinations. Verify forbidden fields cannot be extracted via resolver/serializer errors, not merely hidden in UI.

### 22.5. Resource limits and input safety

Very long strings or deeply nested objects can cause timeouts/DoS; test bounded lengths and depths without letting production logs record raw payloads during fuzzing. Run in isolated test environments and store sanitized failure cases.

## 23. Mutation tests: proving tests catch masking regressions

A test suite easily stays "green" when assertions are weak. **Mutation testing** deliberately alters implementations in a test environment to check whether tests detect the bugs.

### 23.1. Mutations to catch

| Illustrative mutation | What tests must detect |
|---|---|
| Change `return "****" + last4` to raw value | Sensitive disclosure |
| Remove short-phone guard | Full short-input leak |
| Remove field from DTO denylist | Extra JSON field |
| Change `governmentId` omission to `null` | Schema contract mismatch when absence required |
| Remove tenant predicate | Cross-tenant data |
| Grant app role `SELECT` on raw source | DB privilege regression |
| Disable RLS or alter view owner semantics | Wrong row visibility |
| Enable DEBUG request/response logs | Raw marker leak |
| Remove redaction in 500 errors | Error-path leak |
| Copy inbound headers into Kafka event | Token/PII leakage |
| Remove export permission gate | Bulk download allowed |
| Change cache key dropping tenant scope | Cross-user cached response |
| Stop sanitizing DLQ exception text | Synthetic secret marker in broker |
| Add raw contact to BI drill-through | Export/derived data breach |

### 23.2. Understanding "mutation survived"

If stripping masking from API v1 leaves tests passing, v1 lacks test coverage. If removing the short-input guard passes tests, the test dataset lacks short inputs. Mutation scores reveal coverage gaps without serving as compliance proof by themselves.

### 23.3. Never modify production code arbitrarily for mutation testing

Run mutations on isolated CI/test builds with synthetic fixtures and mock providers. Never inject real tokens/PII into mutation runs to test data loss.

## 24. CI/CD release gates for masking

### 24.1. Changes that should re-trigger tests

- Adding/modifying database columns or JSON properties.
- Changing JPA/ORM entities, DTOs, or serialization annotations.
- Changing database view owners/RLS/grants.
- Adding GraphQL fields, API versions, REST endpoints, or query expansions.
- Adding CSV/PDF exports, reports, BI/dashboards, or search indexes.
- Adding Kafka events/consumers, DLQ handlers, or schema versions.
- Changing logging SDKs/APM attributes, HTTP clients/tracing middleware.
- Adding external vendor/recipient/AI integrations.
- Changing data classifications, purposes, retention, or reveal approvals.
- Changing encryption/token vaults/caching or restore pipelines.

### 24.2. Illustrative quality gate

~~~yaml
masking_ci_gate:
  policy_ref: customer-data-minimization@2026-11-30-v1
  run_on:
    - pull_request
    - release_candidate
    - schema_or_contract_change
    - runtime_role_or_access_policy_change

  required:
    - synthetic_fixture_provenance_verified
    - unit_masking_properties_pass
    - output_allowlist_contract_pass
    - database_runtime_role_negative_tests_pass
    - cross_tenant_and_assignment_tests_pass
    - logs_and_error_redaction_tests_pass
    - export_and_download_tests_pass
    - event_and_dlq_contract_tests_pass
    - cache_and_search_leakage_tests_pass
    - vendor_egress_payload_contract_pass

  review_required_if:
    - unknown_sensitive_column
    - policy_version_missing
    - derived_copy_not_in_inventory
    - masking_test_output_contains_unapproved_marker
    - new_raw_reveal_route
    - test_runtime_uses_privileged_source_role

  evidence:
    persist_synthetic_failures_only: true
    no_production_pii_or_secrets: true
    artifact_retention_ref: policies/security-test-artifacts
~~~

This is an illustrative pipeline policy, not GitHub Actions/GitLab/Jenkins syntax. Real CI needs step mappings, secrets isolation, and artifact access controls.

### 24.3. Test reports must not become leaks

A failing assertion printing `expected raw email... actual raw email...` into public CI logs creates a leak. Format failure outputs using **synthetic markers**, avoid recording production payloads, and restrict attachments and retention. Never upload production HAR files to PRs to debug masking.

### 24.4. Canary testing and production verification

Pre-release tests cannot cover every real provider/role configuration. Post-deploy, use **synthetic canary accounts**, approved endpoint probes, policy drift detection, and aggregate leak signals; never request opening/exporting raw production data "to verify for sure."

## 25. Data retention and deletion in masking tests

### 25.1. Masked data still has a lifecycle

A QA database holding masked production values cannot be retained indefinitely. Retention must track source, approved purpose, derived copies, owner, expiry, access, and deletion. The same applies to snapshots, logs, CI artifacts, downloads, and statically masked exports.

### 25.2. Deletion and restore tests must stay independent of masking

~~~text
T0: Synthetic subject A exists in test source and masked view.
T1: Approved deletion recorded for A.
T2: Active source + index + cache cleaned according to policy.
T3: Restore a pre-T1 synthetic backup into isolated test workspace.
T4: Reapply current deletion ledger and ACL before serving.
Expected: A not served, including via masked view or export.
~~~

A deleted subject must not persist as a masked record if retention policy demands full removal. Conversely, legal holds may require restricted retention; tests must assert accurate scoped results rather than auto-deleting every record.

### 25.3. Testing QA copy cleanup

Verify known targets: source extraction artifacts, statically masked DBs, container volumes, IDE/CSV exports, BI snapshots, storage versions, backups, and vendor recipient copies. Where evidence is missing for a copy, mark `PENDING_RECONCILIATION` instead of reporting "all copies deleted."

### 25.4. Testing long-term policy changes

Suppose an organization stops showing support the last 4 phone digits, yet a dashboard cache still holds the old masked hint. Tests must check versioning and invalidation of derived outputs, not only current application code.

### 25.5. Legal holds and record exceptions

A held record must not be deleted when testing deletion cases, yet holding it does not allow releasing raw data to QA. Verify restricted access, audits, retention reviews, and blocking restores/replays outside purpose.

## 26. Comprehensive test matrix: test masking

### 26.1. Field functions and data shapes

| Test | Synthetic input | Expected result |
|---|---|---|
| Valid phone | `0900001234` | `****1234` per example rule |
| International phone | `+84 900001234` | Validly normalized or redacted per contract |
| Short phone | `1234` | Redacted, never returned raw |
| One-digit phone | `7` | Not exposed raw |
| Empty phone | `""` | Safe redaction |
| Null phone | `null` | Exact null semantics |
| Invalid email | `abc` | No raw fallback |
| Email one-character local part | `a@example.invalid` | Matches suppression policy |
| Unicode name | `Nguyễn Văn A` | No broken grapheme/encoding splits |
| Emoji/combining | Synthetic Unicode | No leak via normalization |
| Long input | 10KB synthetic | Bounded output/latency |
| Control characters | CR/LF/TAB | No log injection |
| Nested JSON | `contact.email` | Explicit allowlist |
| Array contacts | 3 synthetic contacts | No element skipped |
| Unrecognized field | `secret_extra` | Omit/review |
| Binary attachment | Synthetic PDF metadata | No raw marker in approved output |
| Null vs absent | Missing field | Matches serialization contract |
| Stable subject refs | Same ID across endpoints | Linkability/purpose review |
| Tokenized value | `tok_opaque_42` | No unauthorized dereferencing |
| Free-text ticket | Marker inside text | Omit/redact per policy |
| Invalid encoding | Malformed bytes | Safe failure, no raw fallback |

### 26.2. Roles, tenants, privileges, and query bypasses

| Test | Scenario | Expected |
|---|---|---|
| Support assigned A | Reads assigned ticket A | Masked approved projection |
| Support unassigned A | Reads another ticket A | Deny |
| Support A queries B | Alters case/tenant ID | Deny/cross-tenant isolation |
| Client `X-Tenant-ID` spoof | Self-declares B | Untrusted for auth |
| Anonymous profile | No credentials | Deny or public-safe |
| Expired reveal case | Role held prior permission | Deny raw |
| Privileged reveal approved | Valid case/TTL | Scoped/audited properly |
| Raw table direct read | Support DB role | Deny if contract requires |
| Inherited source grants | New role membership | Regression fail |
| Old raw view | V1 still exists | Bypass detected |
| RLS owner bypass | Privileged view owner | Caught under actual runtime |
| View `security_invoker` change | Grant/access semantics shift | Right path tested |
| GraphQL field alias | Queries raw resolver | Deny/omit |
| SQL sort/filter on raw field | Dynamic query | No leak/inference beyond policy |
| Error details | 403 leaks user email B | Safe error |
| Same local ID across tenants | A/B share colliding IDs | No wrong cache/lookup |
| Stale assignment | Permission revoked mid-session | Enforce current authorization |
| Server-side role change | Token/policy update | No stale reveal |
| Bulk query/export | Support downloads all customers | Separate gate/deny |
| Wrong recipient | Vendor calls support endpoint | Purpose/audience control |

### 26.3. Channels, async, observability, and lifecycle

| Test | Scenario | Expected |
|---|---|---|
| REST 200 JSON | Support contact response | Raw fields omitted |
| REST 400 validation | Invalid phone input | No raw echo |
| REST 500 exception | Stack/SQL parameters | No marker leaked |
| Redirect/header | `Location`/`X-User-Email` | Contains no PII |
| CSV download | Synthetic data export | Field projection and injection-safe |
| PDF export | Hidden metadata/OCR layers | Contains no raw protected markers |
| BI report | Finance aggregate | No row-level contact |
| BI small cohort | 1-record group | Suppressed/generalized |
| BI drill-through | Guest requests underlying | Deny |
| Search autocomplete | User searches name/email | No unauthorized suggestions |
| Cache A then B | Same URL under two tenants | No cross-user response |
| CDN stale response | Old raw payload cached | Proper invalidation/privacy policy |
| Kafka event body | `OrderStatusChanged` | Allowed fields only |
| Kafka headers | Custom `customer_email` | Not propagated |
| DLQ exception | Synthetic secret in error | Sanitized |
| APM spans | HTTP/SQL instrumentation | No raw markers |
| Metrics labels | Email/phone/ID | No raw identity labels |
| Proxy access logs | `Authorization`/`Cookie` | Redacted/not captured |
| Mobile local DB | Support app state | No raw copy outside approved scope |
| Browser DOM | Hidden input/ARIA | No raw contact outside approved route |
| Screenshot/visual baseline | User-facing masked UI | No raw PII artifact |
| Third-party analytics | SDK egress payload | Approved data fields only |
| Email/SMS sandbox | QA notification | Test sink, no real recipients |
| Backup restore | Deleted subject reappears in snapshot | Deletion/ACL gate |
| Static QA dataset | Data from approved source | Provenance/retention checks |
| Data classification upgrade | New restricted field | No auto-disclosure |
| New endpoint/API version | Alternate path | Masking contract coverage |
| Logging configuration drift | DEBUG enabled | Leak test fails |
| Policy rollback | Older less-restrictive rule | Security regression gate |

### 26.4. Important verification boundaries

- Asserting "response has `****1234`" proves formatting on one path, not all paths.
- Asserting "tenant B not returned" is valid only when the tenant B fixture actually exists.
- Asserting "logs contain no raw marker" must observe actual in-scope logs/exporters, not just an in-process appender.
- Asserting "SQL view lacks `government_id` column" does not prove direct source table reads are denied.
- Asserting "masked copy passes regex scan" does not prove anonymization to an external recipient.
- Asserting "record vanished from UI" does not prove raw records are gone from backups, snapshots, or DLQs.

**Core test design point:** bind every conclusion to **source, actor, endpoint, policy version, field set, recipient, and observation path**; record **untested/unknown** instead of assuming passes.

## 27. Case study: testing masking in a multi-tenant commerce platform

### 27.1. Context

A commerce platform operates tenants A/B, customer apps, a support portal, finance teams, analytics, Kafka events, object storage, external delivery providers, and QA pipelines. Sources store `customers`, `orders`, `support_tickets`, and `payments` across differing data classifications.

~~~mermaid
flowchart TD
  A["Customers/Orders DB"] --> B["Masked support view"]
  A --> C["Finance aggregate"]
  A --> D["Customer self-service"]
  B --> E["Support API/UI"]
  B --> F["CSV export"]
  B --> G["Search/cache"]
  A --> H["Kafka events"]
  A --> I["QA synthetic/static copy"]
  E --> J["Logs/APM"]
  F --> K["Object store / vendor"]
  H --> L["Consumer / DLQ"]
  I --> M["CI artifacts"]
  N["Policy + actor/tenant context"] --> B
  N --> C
  N --> D
  O["Masking tests + evidence"] --> E
  O --> F
  O --> G
  O --> H
  O --> J
~~~

Illustrative policy:
- Support agents see only verified tenant/assigned cases, displaying phone hints strictly when needed.
- Finance needs approved aggregates only, no names/emails/phones.
- Customer self-service accesses their own information via a dedicated workflow.
- Delivery providers receive only required shipping fields for the specific shipment.
- QA uses synthetic data by default; production copies require exceptions with approval, masking, and retention.
- Logs/metrics/tracing retain no raw contacts/credentials.
- Deletion/retention apply to caches, search, exports, and restores too.

### 27.2. Twelve failure scenarios

**A — Short-phone masking function:** Phone `"1234"` is processed with `right(value,4)` and returned intact.

**B — Masked view lacks row scope:** Tenant A's support agent can view customer B even with masked phone.

**C — DB role holds source permissions:** New code runs `SELECT * FROM customers` and masks in the UI; a legacy endpoint still returns raw JSON.

**D — View owner bypasses RLS:** PostgreSQL view owner privileges make row-level policy behave differently than runtime tests expect.

**E — Schema drift:** Table adds `backup_contact_email` and `BeanUtils` auto-copies it onto the DTO.

**F — Free-text ticket:** Comment field contains a synthetic contact marker while redaction handles only the email field.

**G — Error handler:** API validation error returns `rejectedValue="privacy.marker.a@example.invalid"`.

**H — CSV export:** UI masks values, yet the export service uses a raw JDBC row mapper.

**I — Kafka/DLQ:** Producer emits an approved event, yet its exception handler copies raw HTTP request/`Authorization` into dead-letter headers.

**J — Cache:** Tenant A calls the API, then B calls the same URL; the key omits trusted tenant/role, returning A's cached response.

**K — Analytics inference:** Public dashboard shows segment totals with only one customer, allowing differencing across filters.

**L — Restore:** Subject A's data was validly deleted, yet restoring an old QA snapshot reintroduces it into the masked view and search index.

### 27.3. Practice tasks

1. Build a **data necessity matrix** covering source, classification, purpose, actor, allowed fields, and omitted fields.
2. Define synthetic fixtures with tenants A/B, short/NULL/malformed/Unicode phones, free-text tickets, and a deleted subject.
3. Write unit tests for `PhoneMasking.hint`, catching A.
4. Write SQL metadata tests ensuring the view omits `government_id` and `backup_contact_email`.
5. Write DB tests under the actual runtime support role to catch B/C/D.
6. Write MockMvc/JWT security tests for tenants A/B and assigned/unassigned cases.
7. Write serializer allowlist tests catching E; verify null/absent semantics.
8. Write free-text redaction tests for F and state regex limitations.
9. Write error-path synthetic marker tests catching G.
10. Write export tests for H: CSV content, permission gate, retention, and signed URLs.
11. Write Kafka producer/DLQ tests for I.
12. Write A→B→A cache sequence tests to catch J.
13. Write aggregate small-cohort/differencing tests for K.
14. Write restore gate tests for L, including deletion ledger/ACL.
15. Author policy YAML reflecting support, finance, customer, and delivery purposes.
16. Propose mutation tests ensuring every mutation A–L is caught by at least one test.
17. Design a test coverage dashboard showing tested/untested/unknown path counts.
18. Write a remediation runbook for when raw markers appear in SIEM/CI artifacts.
19. Propose how QA uses sandboxes instead of production dumps.
20. Write a scoped conclusion: "Tested paths pass" rather than "data is fully anonymous."

### 27.4. Reference solution guide

| Case | Lesson | Decisive test |
|---|---|---|
| A | Never return short values raw | Unit/property short-input |
| B | Field masking cannot replace row auth | Cross-tenant DB/API integration |
| C | Runtime DB role must lack out-of-scope raw reads | Direct base table deny + legacy API path |
| D | RLS/view owner must be tested under real principals | Role/view owner/invoker tests |
| E | Strict output field allowlist | Schema/serialization drift gate |
| F | Free text carries unstructured data | Synthetic redaction + omission review |
| G | Errors can echo raw inputs | 4xx/5xx and validation tests |
| H | Exports are an independent disclosure channel | CSV/content/permissions/recipient |
| I | Queue headers and DLQs retain data long-term | Producer/error-handler contract |
| J | Caches must distinguish trusted scope | A→B→A cache test |
| K | Masked/aggregated does not guarantee anonymous | Small-group/query differencing checks |
| L | Old snapshots can resurrect data | Isolated restore + current deletion gate |

### 27.5. Illustrative test submission contract

~~~yaml
masking_case_study_submission:
  case_ref: commerce-masking-regression-v1
  classification_catalog_ref: catalog/commerce-customer
  test_data:
    provenance: synthetic_only
    tenant_A_fixture: TENANT-TEST-A
    tenant_B_fixture: TENANT-TEST-B
    secret_markers:
      - TEST_SECRET_MARKER_A
      - SYNTHETIC-ID-000001
  environments:
    db_role: app_support_reader
    api_role: support_test_agent
    external_endpoints: sandbox_only
  required_assertions:
    - short_phone_never_returns_raw
    - source_table_denied_to_masked_reader
    - tenant_B_invisible_under_tenant_A_identity
    - new_sensitive_field_not_serialized
    - errors_do_not_echo_sensitive_input
    - exports_use_approved_field_contract
    - event_and_dlq_no_unapproved_contact
    - logs_traces_no_secret_markers
    - cache_no_cross_tenant_reuse
    - aggregate_small_groups_protected
    - restore_applies_deletion_barrier
  evidence:
    policy_version: masking-policy-v3
    no_production_data_in_artifacts: true
    untested_paths_reported: true
~~~

### 27.6. Pass criteria

A successful exercise proves **authorized actors see only the right data, unauthorized actors see neither records nor fields, and raw data does not leak through side channels**, while explicitly reporting unverified paths. Production dumps are unnecessary; synthetic markers, controlled access identities, and negative tests suffice for most scenarios.

## 28. Runbook when masking tests uncover a data leak

### 28.1. Triage findings before reacting

| Finding | Example | Initial handling |
|---|---|---|
| Unit test failure only | Short phone output wrong | Block merge, fix function |
| DB permission bypass | Runtime `SELECT` on source table | Contain privilege/route |
| Cross-tenant response | Tenant A gets B data | Block access and security triage |
| Raw PII in logs | Synthetic/real contact in SIEM | Restrict access, review copies/retention |
| Raw export publicly shared | CSV contains contacts | Revoke link, assess recipients |
| Token/credential in artifacts | Active secret in CI/report | Revoke/rotate per incident policy |
| DLQ holds raw payload | Queue record with contact/token | Restrict consumer/export, cleanup review |
| Cache leak | Cross-user response | Invalidate/restrict and fix key/authorization |
| Old masked dataset linkable | Stable IDs enable re-identification | Scope/access review |
| Stale policy after restore | Deleted record reappears | Quarantine restore, apply ledger |
| Provider auto-capture | APM/vendor receives PII | Stop unwanted egress, assess recipient |

### 28.2. Response workflow

~~~text
test failure / monitoring alert
  -> confirm exact field, actor, tenant, endpoint, policy version
  -> distinguish synthetic-only test failure vs real exposure evidence
  -> contain unsafe serving/export/logging under approved authority
  -> preserve minimal protected evidence where required
  -> assess actual recipients/copies, not assume automatic exfiltration
  -> fix source masking, authorization and unsafe bypass paths
  -> invalidate/reconcile caches, indexes, artifacts and vendor copies
  -> rerun negative and regression tests using synthetic fixtures
  -> verify current effective controls and record residual unknowns
~~~

### 28.3. Do not use raw records as default evidence

From a test failure, record **route ref, masked expected/actual category, synthetic marker, policy version, sanitized stack trace, and test run ID**. If production exposure occurred, evidence collection must follow incident/legal hold rules; never paste raw PII into chat/PRs to prove a bug.

### 28.4. Distinguish security incidents from fixture bugs

A synthetic marker leak in isolated QA does not automatically prove a production customer leak. Yet if the root cause is a shared deployed code path, run security triage based on realistic likelihood. Neither call every failing test a confirmed breach nor ignore it merely because it ran in QA.

### 28.5. Fixes must include prevention

If the cause was wildcard serialization or an overprivileged DB role, patching one masking function alone is insufficient. Add field allowlists, revoke direct source grants, enforce retention/copy controls, add CI guards, and monitor per policy. New test cases must endure across subsequent releases.

## 29. Common mistakes when testing masking

| Mistake | Consequence | Fix |
|---|---|---|
| Looking only at asterisk counts | Fails to prove policy compliance | Actor/purpose-based oracle |
| Last-4 masking on short inputs | Exposes full value | Short/invalid tests |
| Skipping null and empty | Raw fallback/contract mismatch | Edge-case fixtures |
| Testing one standard email | Misses Unicode/malformed/nested | Property/parameterized tests |
| Masking in UI and assuming secure | Raw JSON/devtools/caches | Server projection E2E |
| Returning `null` instead of omitting | Output shape leak | JSON field absence tests |
| Testing as admin/superuser instead of runtime role | Misses real role/privileges | Actual identity tests |
| Column masking replacing row authorization | Cross-tenant exposure | Row scope/tenant isolation |
| RLS bypassed by view owner | Wrong effective privileges | Owner/invoker regression |
| Skipping direct raw table checks | Bypassing masked view | Privilege tests |
| Skipping legacy endpoints | Old APIs leak data | Full route/version inventory |
| Using `SELECT *`/wildcard serializers | New fields auto-leak | Strict allowlist/schema drift |
| Testing only HTTP 200 | Error paths echo PII | 4xx/5xx/redirect tests |
| Not checking SQL/log statements | Raw values in SIEM | Log capture/egress contracts |
| Testing marker missing from source | False pass | Fixture existence assertions |
| Marker absence as sole oracle | Encoded/derived leaks | Field/schema/inference tests |
| Calling masked prod copy "synthetic" | Wrong provenance | Data source and risk review |
| Static masking keeps stable IDs | Re-identification | Linkability and purpose scope |
| Calling email hash anonymization | Dictionary attack | Context/risk assessment |
| Assuming regex DLP suffices | Free text/images/nested bypass | Omission/structured controls |
| Public token mapping | De-tokenization bypass | Vault permissions/access tests |
| Skipping CSV/PDF/BI exports | Raw bulk disclosure | Separate export tests |
| Skipping hidden PDF text | Visual black box is not redaction | Content-level inspection |
| Not testing Kafka/DLQs | Raw events retained long-term | Message/error contracts |
| Not testing APM/SDK auto-capture | Vendors receive PII | Egress/instrumentation tests |
| Not testing A→B caching | Cross-tenant reuse | Multi-identity sequences |
| Testing only one role | Other purposes left unprotected | Role/field/endpoint matrix |
| Testing only GET, forgetting GraphQL/POST | Alternate route leak | Protocol and operation inventory |
| Forgetting reveal approval expiry | Persistent raw access | Time-bound case tests |
| Using production data in CI | Leaks via test reports | Synthetic fixtures |
| Not testing role/grant drift | Security regression | DB permissions gate |
| Changing policy without resetting cache | Old disclosure persists | Derived data invalidation |
| Masked outputs retained forever | Over-retention | Retention/deletion tests |
| Backup restore without applying deletion | Data resurrection | Restore gate tests |
| Saying "anonymous" after 100 test queries | Overclaiming | Risk assessment/limitations |
| Test reports storing raw errors | Creates extra sensitive copies | Sanitized synthetic evidence |
| Counting green tests as coverage | Blind spots | Policy/channel denominators |

## 30. Coverage reporting and exit criteria

### 30.1. Coverage matrix is not simple code coverage

Report across these dimensions:
- **Fields:** which labeled data items are tested, not only fields with masking functions.
- **Actors:** roles, tenants, assigned/unassigned, privileged exceptions.
- **Purposes:** support/finance/customer/partner/QA, each with its own contract.
- **Channels:** DB/API/UI/CSV/BI/GraphQL/gRPC/logs/events/caches/SDKs.
- **Versions:** schema/contract/role/policy/application release.
- **Data shapes:** null, short, malformed, nested, Unicode, free text, binary.
- **Lifecycle:** cache invalidation, retention, deletion, backups/restore.
- **Failure paths:** error responses, retries, DLQs, timeouts, partial results.

### 30.2. Sample report

~~~yaml
masking_test_report:
  run_ref: TEST-MASKING-RUN-42
  policy_ref: customer-data-minimization-v3
  app_version: release-candidate-2026-11
  fixture_ref: synthetic-commerce-fixtures-v2
  executed_at: 2026-11-30T08:00:00Z

  coverage:
    fields_reviewed: 18
    fields_with_approved_contracts: 18
    actor_purpose_scenarios_planned: 64
    actor_purpose_scenarios_executed: 60
    output_channels_planned: 11
    output_channels_verified: 10
    unknown_or_blocked_scenarios: 4

  results:
    unit_properties: passed
    db_runtime_privileges: passed
    cross_tenant_access: passed
    api_serialization: passed
    logs_and_traces: passed
    export: passed
    event_and_dlq: passed
    cache: passed
    vendor_egress: not_tested
    restore_gate: passed

  findings:
    - finding_ref: TEST-FINDING-OPAQUE-01
      category: missing_vendor_egress_contract
      state: review_required

  release_decision:
    status: blocked_pending_review
    reason: one_required_channel_not_verified
  evidence:
    synthetic_data_only: true
    raw_production_values_in_report: false
~~~

Illustrative figures; real projects must compute denominators from a complete inventory rather than reporting "100% masking coverage" while relevant channels and actors remain untested.

### 30.3. Recommended status values

| State | Meaning |
|---|---|
| `PASS_VERIFIED` | Tested exact path/identity/policy with observed result |
| `FAIL_EXPOSURE` | Disclosure outside contract detected |
| `FAIL_FUNCTIONAL` | Masking broke business use case or format |
| `NOT_TESTED` | Not yet executed |
| `BLOCKED_ENVIRONMENT` | Test lacked permissions or infrastructure |
| `UNKNOWN_COVERAGE` | Path/field not yet inventoried |
| `REVIEW_REQUIRED` | Contract/purpose/label not yet finalized |
| `RETAINED_WITH_REASON` | Lifecycle copy covered by valid exception |

Do not roll up `NOT_TESTED` as `PASS` merely because the test runner exited 0.

### 30.4. When can you release?

Release gates should require **all mandatory tests covering sensitive data to pass**, zero critical disclosures, reviewed changes, and an assigned owner/decision for every material gap. Never set a generic "95% pass" threshold that waves away a severe cross-tenant failure.

## 31. Comprehensive Test masking checklist

### 31.1. Policy, data, and fixtures

- [ ] Data inventory and labels clear across sources/fields/derived outputs.
- [ ] Approved purpose and recipient defined for every channel.
- [ ] Masking/omission contract has owner/version, not inferred from UI.
- [ ] Raw allowed, masked, redacted, omitted, and aggregate separated.
- [ ] Synthetic fixtures built via generators, not production data by default.
- [ ] Fixtures include tenants A/B, assigned/unassigned, valid/invalid/short/null/Unicode.
- [ ] Unique synthetic markers exist for email/ID/free-text.
- [ ] Test setup confirms denied fixtures actually exist.
- [ ] No real emails/SMS/payments sent during tests.
- [ ] Linkability/inference risks of masked outputs evaluated.

### 31.2. Functions, DB, and APIs

- [ ] Unit/property tests for masking functions and short-input guards.
- [ ] Explicit output field allowlist and schema drift tests present.
- [ ] Fields required to be omitted truly do not serialize to JSON/XML.
- [ ] Nested arrays, GraphQL expansions, gRPC metadata, and errors checked.
- [ ] RLS/tenant/assignment checked under actual runtime principals.
- [ ] View owner/`security_invoker`/role grants reviewed per DB version.
- [ ] Runtime roles cannot read raw source tables outside policy.
- [ ] Legacy endpoints/alternate views/functions tested.
- [ ] API authn/authz, token expiry, and wrong-tenant claims tested.
- [ ] Raw reveals enforce dedicated approval/timebox/audit.
- [ ] Field masking never used in place of row-level authorization.
- [ ] Exception/error messages never leak raw inputs/identities.

### 31.3. Output channels and derivatives

- [ ] CSV/PDF/export permissions, contents, metadata, and URLs tested.
- [ ] BI aggregates enforce suppression and prevent drill-through leaks.
- [ ] Search/autocomplete/index snippets return no out-of-scope raw data.
- [ ] Cache keys/TTLs/invalidation isolate trusted actor/tenant/purpose.
- [ ] HTTP headers/logs/proxies/APM/tracing hold no credentials/PII.
- [ ] Metric labels use bounded safe dimensions only.
- [ ] Kafka/AMQP events and DLQ/error handlers obey approved schemas.
- [ ] External SDK/AI/analytics egress uses test sandboxes and contracts.
- [ ] Mobile/browser storage and accessibility DOM retain no unauthorized raw data.
- [ ] Statically masked QA copies carry provenance, transformations, and copy registry entries.
- [ ] Retention/deletion/restore gates tested on synthetic data.
- [ ] Masked outputs never called anonymized without a risk assessment.

### 31.4. CI, operations, and reporting

- [ ] Regression runs when fields/schemas/roles/recipients/policies change.
- [ ] Negative tests cover cross-tenant, unassigned, and direct-source reads.
- [ ] Mutation tests cover critical bypasses.
- [ ] 2xx/3xx/4xx/5xx, retries, and async failure paths tested.
- [ ] CI artifacts use synthetic values with controlled retention/permissions.
- [ ] Reports record policy version, test principal, actor/purpose, and channel scope.
- [ ] Distinct states for pass/fail/not-tested/unknown/review.
- [ ] Missing coverage never collapsed into pass.
- [ ] Canary/synthetic monitoring checks post-release drift.
- [ ] Runbook covers containment, root cause, and copy/recipient review.
- [ ] No extra raw production dumps created to prove masking.
- [ ] Release decisions rely on risk and required tests, not merely green percentages.
- [ ] Gaps have assigned owners and remediation timelines per organization.
- [ ] Every safety conclusion specifies the exact paths verified.

## 32. Summary: Test masking means verifying data stays within its exact scope

Effective masking testing connects **purpose, data labels, actor/tenant permissions, and output contracts** to evidence from **every channel where the system can disclose or store data**. Unit testing a `maskPhone()` function is a necessary beginning, yet insufficient to guarantee that DB roles, API serializers, exports, logs, caches, queues, UIs, and recipients see only what they need.

~~~text
Data inventory + classification
  -> necessity matrix and approved purpose/recipient
  -> synthetic edge-case fixtures
  -> masking function + serialization contracts
  -> actual-role DB and tenant authorization tests
  -> API/export/cache/log/event/third-party negative tests
  -> inference and lifecycle/restore tests
  -> CI regression/mutation gates
  -> coverage evidence, drift monitoring and bounded claims
~~~

**Key takeaway:** A string containing `***` can still leak plenty of information; a masked record may still be one **the actor has no right to read**; and a safe API response can still leak via logs, exports, events, or backups. Therefore, conclude only **"masking satisfies policy across the tested actors, data, channels, and versions"** when backed by corresponding evidence. For unknown or unexecuted paths, record the gaps and owners rather than claiming data is safe or fully anonymized.
