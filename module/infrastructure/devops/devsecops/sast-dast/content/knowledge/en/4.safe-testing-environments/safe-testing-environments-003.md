# Preparing Synthetic Data and Eliminating Real Personal Data

## 1. Why Does Security Testing Need Safe Data?

In DevSecOps, **SAST** (Static Application Security Testing) analyzes code without running the application, whereas **DAST** (Dynamic Application Security Testing) sends requests to a running application to observe behavior. When testing login flows, order lookups, invoice downloads, or multi-user authorization, DAST and integration tests often require a dataset shaped like the live system. However, copying a production database to staging can introduce **real personal data, payment details, access tokens, and sensitive business records** into an environment with broader access.

The **“Safe Testing Environments”** topic requires separating two goals: **being representative enough to verify vulnerabilities** and **avoiding real personal data**. *Synthetic data* achieves both when properly designed, sourced, and verified. It can model relationships among customers, orders, roles, tenants, states, and input boundaries without pulling records from real individuals.

For example, to verify **Broken Object Level Authorization (BOLA/IDOR)**, you need two test accounts A and B with two corresponding orders. If the API lets account A read B’s order, that is an access-control bug that must be fixed, even though both orders are synthetic records. No real customer names, emails, or addresses are needed to detect this flaw.

After this lesson, learners will be able to:

- Distinguish synthetic data, anonymized data, *pseudonymized* data, and partially masked data.
- Design test data that accurately reflects relationships, roles, and edge cases without containing real personal data.
- Prevent production data and real secrets from entering developer workstations, staging, CI, SAST/DAST tools, and scan reports.
- Verify data provenance, schema validity, and leakage across the testing lifecycle.
- Integrate safe-data checks with Semgrep, CodeQL, OWASP ZAP, and CI/CD policies.

## 2. Identifying Data That Requires Protection

**Personal data** is not limited to full names or phone numbers. Depending on context, a single attribute or a combination of attributes can link back to a real individual. Teams must inventory data based on the product, applicable regulations, and cross-system linkability.

| Data Category | Examples to Watch | Risk When Placed in Test Environments |
|---|---|---|
| Direct identifiers | Full name, email, phone number, ID numbers, customer codes tied to real people | Exposes identity or enables contacting real people |
| Indirect identifiers | Date of birth, region, order history, IP, device ID, coordinates | Enables re-identification when combined with other datasets |
| Business-sensitive data | Health records, financial info, shipping addresses, transactions | High impact if exposed or altered |
| Authentication material | Password hashes, session cookies, OAuth tokens, API keys, private keys | Can be reused to access systems or accounts |
| Unstructured content | Order notes, messages, attachments, logs, stack traces | PII or secrets may reside outside standard columns |
| Technical artifacts | Backups, dumps, exports, HTTP traces, DAST artifacts, screenshots | Easily copied and retained even after the main DB is wiped |

An auto-incrementing `customer_id` may not expose an identity on its own, yet still becomes personal data if it links back to a real customer. Likewise, simply changing a name to `User 01` does not make a record safe if real emails, phone numbers, addresses, transaction strings, or production IDs remain.

**Default rule:** develop and test with newly generated data that has no origin in real individuals. If production data enters the pipeline, treat it as an issue to remediate and trace its source, rather than assuming it is safe just because field names look harmless.

## 3. Distinguishing Synthetic Data, Masking, Pseudonymization, and Anonymization

Different data-processing techniques carry different risk levels. Terms like “fake data” and “anonymized” should not be used interchangeably.

| Technique | How It Works | Can Data Still Link to Real People? | What Is It Suitable For? |
|---|---|---|---|
| **Fully synthetic data** | Newly generated from scenarios, business rules, and schemas without real records | Greatly reduces linkability risk if generation neither memorizes nor copies source data | Default for unit tests, integration tests, staging DAST, and demos |
| **Masking / redaction** | Partially hides or replaces values inside real records | **Yes**: other records/fields may still contain identifiers | Limiting display and logs under dedicated governance controls |
| **Pseudonymization** | Replaces identities with alternate codes, possibly via a lookup table or secret key | **Yes**: re-linking remains possible | Reducing data exposure in governed workflows; not equivalent to anonymization |
| **Anonymization** | Processes data so re-identification is no longer feasible at an acceptable risk level | Cannot be assumed from a single simple transformation | Data usage after formal re-identification risk and compliance assessment |
| **Copy and rename** | Copies production and changes a few names/emails | **Yes, high risk** | Must not be treated as safe synthetic data |

Example:

```text
Real record (never place in docs or fixtures):
  customer_id = <production-customer-id>
  email       = <real-customer-email>
  address     = <real-shipping-address>

Partial masking only (still linkable):
  customer_id = <unchanged-production-id>
  email       = ****@<unchanged-domain>
  address     = <unchanged-address>

Newly generated for staging:
  customer_id = customer-a
  email       = customer-a@users.example.test
  address     = TEST-ONLY-NO-DELIVERY
```

`example.test` belongs to a reserved testing namespace. Using non-routable addresses prevents accidental real emails. If the system requires validly formatted phone numbers or payment details, use **official provider sandbox values** and ensure connections target the sandbox—never generate realistic-looking numbers and send them to production services.

**Note:** `SHA-256(email)`, encrypting emails, or replacing an email with a unique ID does not automatically make a production record anonymous. Values with small search spaces can be reversed, and remaining fields can enable re-identification. For this documentation and hands-on work, **there is no need to transform real personal records**; generate data from business design and test scenarios instead.

## 4. Scoping Before Generating Data

Do not generate millions of rows and only afterward ask what they test. Start from **security requirements, business flows, and the specific tests to run**.

Example commerce application resources:

| Component | Data to Model | Security Test |
|---|---|---|
| Customer account | User ID, tenant, role, status, test email | Authentication, disabled accounts, login rate limits |
| Order | Order ID, owner ID, status, synthetic total | BOLA/IDOR, state-based authorization, cross-tenant access |
| Cart and product | Synthetic SKU, quantity, total price | Edit permissions, validation, boundary values |
| Login session | **Test-only** session/token with expiration | `401`, `403`, logout, expired token handling |
| Admin API | Test admin role, approve/cancel actions | Role-based access control, audit events |
| Application logs | Correlation ID, synthetic events, error codes | Verify logs exclude tokens, emails, or sensitive payloads |

From this list, build a **role × resource × action matrix**. Core cases:

- Customer A reads order A: **allowed**.
- Customer A reads order B in same tenant: **denied**.
- Customer A reads order of customer C in another tenant: **denied**.
- Unauthenticated user reads order A: **denied**.
- Regular user calls an admin-only endpoint: **denied**.
- Admin attempts to access an order within management scope: outcome depends on system policy.

Each case must have an explicit oracle: HTTP status per API contract, whether data is/isn’t returned, whether data is mutated, and whether an audit event is recorded properly. Synthetic data needs **accurate relationships** to trigger bugs; it does not need production buyer distributions or private details.

## 5. Designing Meaningful Synthetic Datasets

### 5.1. Preserve Business Structure, Remove Real Identifiers

The dataset must satisfy foreign-key, status, and role constraints. For example, `orders.customer_id` points to `customers.id`; an order’s `tenant_id` aligns with system rules; timestamps, totals, and statuses are validly formatted.

```mermaid
erDiagram
    TENANT ||--o{ CUSTOMER : contains
    CUSTOMER ||--o{ ORDER : owns
    TENANT ||--o{ ORDER : scopes
    ORDER ||--|{ ORDER_ITEM : includes

    TENANT {
      string id
      string name
    }
    CUSTOMER {
      string id
      string tenant_id
      string role
      string email
    }
    ORDER {
      string id
      string tenant_id
      string customer_id
      string status
      int total_minor
    }
    ORDER_ITEM {
      string id
      string order_id
      string sku
      int quantity
    }
```

### 5.2. Cover Valid, Invalid, and Boundary Cases

| Fixture Type | Purely Synthetic Example | Purpose |
|---|---|---|
| **Happy path** | `customer-a` has `order-a-001`, status `created` | Verify legitimate flow |
| **Different owner** | `customer-b` has `order-b-001` | Attempt reading another user’s order |
| **Different tenant** | `customer-c` in `tenant-red` | Verify data partitioning |
| **Malformed input** | Non-schema ID, long strings, missing fields | Test validation and error responses |
| **Boundary values** | Quantities `0`, `1`, contract maximum | Test threshold logic |
| **Business states** | Orders `created`, `paid`, `cancelled` | Test state-dependent permissions and transitions |
| **Non-existent** | `order-does-not-exist` | Verify missing-resource behavior |
| **Expired session** | Short-TTL test token in test environment | Verify rejection and session cleanup |

Real personal records are unnecessary to reproduce business bugs. When format validators require specific shapes, prefer **test-environment fixtures, synthetic delivery paths, and reserved test namespaces**. For fields unneeded by the test, **omit them or set valid nulls** instead of fabricating realistic-looking personal identities.

### 5.3. Prefer Deterministic Data Over Purely Random Data

**Deterministic** data (yielding identical outputs across reruns) is ideal for regression tests and SAST/DAST triage. Stable IDs help testers distinguish a logic bug from shifting dataset state.

Conversely, seeded pseudo-random data can help broaden structural coverage while remaining reproducible if you store the seed, generator version, and configuration. Never commit generated test secrets into Git or reports.

## 6. Hands-On: Generating Customer and Order Fixtures in Python

The example below uses the **Python standard library** to create a purely synthetic JSON file. All IDs and emails are defined by the exercise; it reads no CSVs, dumps, or production databases. Run the command in an authorized project environment with a dedicated output directory for test fixtures.

```python
import json
from pathlib import Path


customers = [
    {
        "id": "customer-a",
        "tenant_id": "tenant-blue",
        "role": "customer",
        "email": "customer-a@users.example.test",
    },
    {
        "id": "customer-b",
        "tenant_id": "tenant-blue",
        "role": "customer",
        "email": "customer-b@users.example.test",
    },
    {
        "id": "customer-c",
        "tenant_id": "tenant-red",
        "role": "customer",
        "email": "customer-c@users.example.test",
    },
]

orders = [
    {"id": "order-a-001", "customer_id": "customer-a",
     "tenant_id": "tenant-blue", "status": "created", "total_minor": 120000},
    {"id": "order-b-001", "customer_id": "customer-b",
     "tenant_id": "tenant-blue", "status": "paid", "total_minor": 250000},
    {"id": "order-c-001", "customer_id": "customer-c",
     "tenant_id": "tenant-red", "status": "cancelled", "total_minor": 60000},
]

data = {"fixture_kind": "SYNTHETIC_ONLY", "customers": customers, "orders": orders}

# Validate relationships before writing the fixture.
by_id = {customer["id"]: customer for customer in customers}
assert len(by_id) == len(customers)
assert all(customer["email"].endswith("@users.example.test")
           for customer in customers)
assert all(order["customer_id"] in by_id for order in orders)
assert all(order["tenant_id"] == by_id[order["customer_id"]]["tenant_id"]
           for order in orders)

destination = Path("fixtures/synthetic-orders.json")
destination.parent.mkdir(parents=True, exist_ok=True)
destination.write_text(json.dumps(data, ensure_ascii=False, indent=2),
                       encoding="utf-8")
```

The generated file can **seed a staging database** if the application supports the matching schema. A real application will need required fields, constraints, and appropriate import scripts. The snippet intentionally **does not generate passwords, tokens, card numbers, phone numbers, or shipping addresses**, since they are unnecessary for testing order ownership in this example.

Type and relationship assertions in code **do not replace a thorough PII scan**. They ensure defined fields match expected values; additional fields could still carry real data if the generator is expanded carelessly. Maintain a **schema allowlist**, review fixture changes, and run a dedicated sensitive-data check in CI.

### 6.1. How Should Test Accounts and Sessions Be Created?

Test accounts must be **created through the authentication system’s proper provisioning flow** or via a seed/test identity provider with intended roles. Test passwords and sessions must be **environment-specific credentials** with least privilege, supplied via the CI secrets manager, and revoked upon completion. Even for “test credentials,” avoid storing usable passwords or tokens in the repository.

Example authorization test:

```python
# Pseudocode: client and identity_fixture provided by the test harness.
token_a = identity_fixture.token_for("customer-a")
order_b = "order-b-001"

response = api_client.get(
    f"/api/orders/{order_b}",
    headers={"Authorization": f"Bearer {token_a}"},
)

assert response.status_code == 404  # Illustrative API contract
assert "order-b-001" not in response.text
```

In a real deployment, verify **none of B’s fields leak** and **order state remains unchanged**. `404` is just an example if the API uses an existence-hiding policy; another contract might return `403`. The fixture’s two accounts are sufficient to confirm BOLA/IDOR without any real customer accounts.

## 7. Eliminating Real Personal Data from the Testing Pipeline

### 7.1. Finding and Blocking Channels Carrying Real Data

In a DevSecOps workflow, PII can enter systems through many paths beyond the database:

| Entry Point | Risk Scenario | Recommended Control |
|---|---|---|
| Seed data | Copying customer tables from production | Use only governed generators or fixtures; verify provenance |
| Files in Git | Accidentally committing customer CSVs, `.env` files, logs | Secret scanning, PII checks, PR review, upload blocking rules |
| CI artifacts | Exporting JSON reports with request/response cookies | Redaction, artifact download permissions, retention limits |
| SAST tools | Scanning repositories containing real sample payloads | Clean data before scanning; control report access |
| DAST tools | Sending requests to production APIs or real accounts | Staging host allowlists, synthetic accounts, egress controls |
| Logs and APM | Logging `Authorization`, cookies, PII-bearing bodies | Minimal log schemas, filtering/redaction at source and storage |
| External services | Real emails/SMS/payments triggered by test data | Sandboxes or fake adapters; block connections to production endpoints |
| Backups/snapshots | Staging snapshots mixing real and test data | Tag provenance, verify before restoring, enforce clear deletion lifecycles |

**Do not import a production copy into staging and merely mask values in the UI.** Original data can persist in databases, snapshots, caches, logs, and artifacts. Display masking does not remove real data from the testing environment.

### 7.2. Procedure for Preventing and Handling Accidental Real Data

1. **Verify provenance:** was the data generated from schemas and purely synthetic fixtures, or did it originate from production/customers/real individuals?
2. **Classify and quarantine:** if real or unknown-provenance data is found, stop using the dataset and related jobs; restrict read access and prevent further spread via reports or logs.
3. **Regenerate safe data:** prefer wiping the affected test environment via authorized procedures and rebuilding from synthetic generators rather than manually patching individual real rows.
4. **Inspect copies:** check exports, snapshots, caches, object storage, CI artifacts, logs, and developer copies; follow organizational deletion/retention policies.
5. **Handle secrets:** if real tokens or keys are exposed, revoke/rotate per credential management policy; deleting files alone does not invalidate leaked credentials.
6. **Document and prevent recurrence:** notify security/data owners per organizational process, identify the entry path, and add automated checks.

If exceptional circumstances require processing real records for legal or business reasons, that falls under a **separate data governance process**: valid legal basis, minimal scope, access controls, safeguards, and re-identification assessments. It does not automatically satisfy this lesson’s goal of **“eliminating real personal data from testing environments.”**

## 8. Checking Fixtures and Reports for PII Leakage

### 8.1. Schema and Allowlist Validation

Searching for email regexes alone is insufficient. Records with fake emails can still hold real names, addresses, or notes in other columns. **Define an allowed schema for each fixture type** and reject unexpected attributes.

Example additional validation for the fixture created in section 6:

```python
import json
from pathlib import Path

payload = json.loads(Path("fixtures/synthetic-orders.json").read_text(
    encoding="utf-8"
))

assert set(payload) == {"fixture_kind", "customers", "orders"}
assert payload["fixture_kind"] == "SYNTHETIC_ONLY"

allowed_customer_fields = {"id", "tenant_id", "role", "email"}
allowed_order_fields = {"id", "customer_id", "tenant_id", "status", "total_minor"}

for customer in payload["customers"]:
    assert set(customer) == allowed_customer_fields
    assert customer["email"].endswith("@users.example.test")

for order in payload["orders"]:
    assert set(order) == allowed_order_fields
    assert isinstance(order["total_minor"], int)
    assert order["total_minor"] >= 0
```

This is a **data boundary check**, not a certification that the entire fixture is PII-free. When schemas contain free-form fields like `notes`, `address`, or `attachment`, enforce specific rules, bounded sample values, and additional checks. The `SYNTHETIC_ONLY` label is a **validation signal**, not trustworthy proof of origin if anyone can attach that label arbitrarily.

### 8.2. Detecting Sensitive Data Patterns Carefully

**PII scanning / secret scanning** tools can spot suspicious patterns across fixtures, commits, and artifacts: emails outside test domains, ID document or payment structures, token-like strings, private keys, and passwords. However:

- **False positives:** a synthetic string used to test validation might match a document ID or email regex; inspect context and origin.
- **False negatives:** real data in free text, attachments, images, or encoded/transformed fields can be missed.
- **Do not print sensitive values on failure:** reports should state field name, rule, and safe location; avoid logging full matched values.
- **Do not auto-certify “anonymized”:** a clean regex scan does not prove re-identification is impossible.

Combining **blocking real sources upfront**, schema allowlists, targeted scanning, provenance checks, and review is far more reliable than any single regex.

### 8.3. Using Synthetic Canaries to Detect Leak Paths

A **synthetic canary** is a fake marker string, such as `TEST-ONLY-NO-PII-CANARY-001`, placed in predictable test fields. If the application outputs this string into logs, error responses, or DAST reports outside expected places, the team detects an **output path needing review**. Because a canary is not a real secret, it works well for checking redaction and egress flows. However, **never conclude** that blocking a canary means all PII types are filtered; test each data type and output channel separately.

## 9. Protecting DAST Environments Using Synthetic Data

DAST tools such as **OWASP ZAP** interact with a running application. Testing login, search, order creation/deletion, or forms can create or mutate records. Design an **isolated staging/preview environment**, restrict connected systems, and define data reset procedures.

```mermaid
flowchart TD
    A[Reviewed source code and schema] --> B[Generator: synthetic fixtures]
    B --> C[Validate schema, PII, and secrets]
    C --> D{Data safe?}
    D -- No --> E[Block pipeline and fix data source]
    D -- Yes --> F[Seed isolated staging environment]
    F --> G[Integration tests and authorized DAST]
    G --> H[Redacted report + triage results]
    H --> I[Reset fixtures, destroy environment and artifacts per policy]
```

### 9.1. Pre-Scan Environment Checklist

| Requirement | Verification Method | Consequence If Failed |
|---|---|---|
| **Correct target** | URL/DNS confirmed as staging, not pointing to production | Stop job, send no requests |
| **Purely synthetic data** | Source manifest, seed script, schema validation, and PII policy | Block seeding and DAST |
| **Dedicated accounts** | Roles and tokens valid only in the test environment | Never use real user accounts |
| **Sandboxed dependencies** | Email/SMS/payment/storage point to mocks or test endpoints | Do not run if external actions could trigger |
| **Restricted network access** | Egress allowlist and hosts the DAST tool may call | Block out-of-scope access |
| **Load and state management** | Rate limits, timeouts, schedule, excluded endpoints | Do not run active scans outside bounds |
| **Resettable state** | Idempotent seeding, isolated data, post-job cleanup | Cannot guarantee safe repeatability |
| **Result protection** | Redacted reports stored in access-controlled artifact store | Risk of data leaks via logs/reports |

An **illustrative** ZAP Baseline command for an authorized staging application, run from a Docker host connected to the target:

```bash
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test -r zap-report.html
```

`staging.example.test` is an illustrative URL only. Baseline focuses on discovery and passive analysis and does not replace multi-role authorization testing. For **active scans**, obtain owner-approved scope, timeouts/rate limits, test accounts, and data cleanup procedures; do not run active scans directly against production because requests can alter state or generate load.

### 9.2. Protecting Requests, Responses, and Logs

Even with a purely synthetic database, traces can inadvertently capture **tokens, cookies, `Authorization` headers, URLs containing secrets, stack traces, and internal config**. Before saving or sharing reports:

1. Remove or redact credential and session ID fields in both requests and responses.
2. Prefer correlation IDs and test status over full bodies when full bodies are unnecessary for triage.
3. Restrict artifact access, encrypt storage per organizational infrastructure, and enforce retention periods.
4. For alerts requiring HTTP evidence, store a **sanitized** version alongside test ID, endpoint, and build.
5. Check sidecar logs, reverse proxies, tracing systems, and CI output—not only the ZAP report file.

If raw HTTP traces must be kept for special triage cases, store them in an access-controlled location with an approved deletion schedule. Never post raw traces directly into issues or public chat channels.

## 10. Role of SAST on Test Data and PII-Handling Code

SAST from **Semgrep** and **CodeQL** primarily analyzes code, yet still plays a vital role in protecting test data. Patterns to configure include:

- Code logging passwords, tokens, cookies, or sensitive request contents directly.
- Hard-coded secrets, production URLs, or credentials unsuitable for staging.
- Unsanitized data flows from untrusted input to SQL, logs, files, or HTTP clients.
- Disabling authentication or using privileged accounts assumed “for testing only” without environment guards.
- Generator scripts reading from production dumps or unknown data files.

Example Semgrep command when the CLI is installed with appropriate rule configs:

```bash
semgrep scan --config auto --json --output semgrep-report.json .
```

This command **does not guarantee** detection of all PII or credentials. Supplement it with **secret scanning, sensitive-file controls, framework-specific rules, and test-fixture rules**. CodeQL supports dataflow queries across supported languages; coverage depends on query suites, versions, and libraries. Because SAST does not observe all runtime data, seed datasets and DAST reports must still be scanned separately.

### 10.1. Anti-Pattern Example to Review

```js
// Unsafe: logs entire request headers and body.
app.post('/api/orders', (req, res) => {
  console.log('Incoming request', req.headers, req.body);
  // ...
});
```

This code can log `Authorization` headers, cookies, and payloads containing customer data. A safer approach is to **log only approved fields**:

```js
app.post('/api/orders', (req, res) => {
  logger.info('orders.request', {
    requestId: req.id,
    route: '/api/orders',
    method: req.method,
    event: 'order_create_attempt',
  });
  // ... authentication, authorization checks, and business logic.
});
```

The second example assumes `req.id` is generated as a correlation ID containing no personal data, and `logger` is securely configured. Beyond selecting log fields, check whether middleware, error handlers, and telemetry capture raw requests or exceptions containing secrets.

## 11. Integrating Safe-Data Controls into CI/CD

CI/CD can **block invalid fixtures early** before deploying to staging or running DAST, rather than concentrating every check at the end.

| Stage | Check | Expected Outcome |
|---|---|---|
| Pull request | Review schema/generator changes; secret scanning; SAST on code and config | No real personal data or new secrets enter the repository |
| Generate fixture | Generate from synthetic sources, record version/seed manifest | Deterministic dataset with valid relationships |
| Validate fixture | Schema allowlist, test email domain checks, PII/secret rules, unexpected fields | Reject unknown-origin data or sensitive columns |
| Deploy staging | Create fresh test DB, seed synthetic data, verify correct URLs and sandbox services | Cannot target production or use real credentials |
| Integration test | Test BOLA/IDOR, roles, tenants, sessions, and validation with multiple synthetic accounts | API behavior meets security criteria |
| DAST | ZAP and HTTP scenarios within authorized scope and load limits | Produces reports without mutating external systems |
| Publish results | Redact credentials/PII, restrict access and retention | Safe artifacts traceable to commit and build |
| Cleanup | Revoke test credentials, purge data per policy, destroy preview environment | Leaves no test endpoints or accounts open indefinitely |

Conceptual flow:

```text
PR / commit
  → SAST + secret scan
  → generate synthetic fixtures
  → validate schema + PII/secret policy
  → deploy isolated staging + seed data
  → auth/authz integration tests
  → approved DAST scan
  → redact + evaluate findings
  → cleanup data, tokens, artifacts
```

Blocking criteria can be written as **security acceptance criteria**:

| ID | Verification Condition | Action on Failure |
|---|---|---|
| `DATA-01` | All test-env fixtures come from reviewed generators with provenance tags/manifests, no production imports | Block seed/deploy, investigate source |
| `DATA-02` | Schema contains only permitted fields; fake emails use test domains; no unlisted secrets/PII | Block job and log rule/location safely |
| `DATA-03` | Staging has no connections to production databases, email, SMS, or payment systems | Block DAST, fix infrastructure/routes |
| `DATA-04` | Test tokens work only in the test environment, have TTLs, and are revoked after the job | Block PASS status and remediate credentials |
| `DATA-05` | SAST/DAST/HTTP reports do not record raw passwords, cookies, tokens, or sensitive data | Block publish, fix redaction |
| `DATA-06` | Each test run can reset to its defined fixture state and purge artifacts per policy | Block state-mutating tests or recover environment |

Verification outcomes should attach `criterion_id`, `commit`, `environment`, `fixture_version`, `tool_version`, status `PASS/FAIL/BLOCKED/NEEDS_REVIEW`, and a protected artifact path. If a provenance check cannot run due to missing tools/permissions, its status must be **BLOCKED**, never PASS. A regex alert matching a synthetic test string may be a **false positive**, but preserve evidence of its origin and closure rationale.

## 12. Comprehensive Scenario: Staging Environment for an Order Service

A team is developing an order API. Initially, they want to restore a production dump into staging because it already has rich customer–order relationships. At the same time, they need to run SAST on pull requests, two-account authorization tests, and periodic DAST scans.

A safer plan is:

1. **Describe schema and risks**: list customer, order, tenant, session, admin API resources, and sensitive fields.
2. **Generate fresh fixtures**: create `customer-a`, `customer-b`, `customer-c`, and three orders with explicit relationships; use no CSVs or production dumps.
3. **Use a test identity provider**: issue roles/sessions valid only on staging, without hard-coding passwords or tokens in source code.
4. **Isolate services**: independent staging API and database; email/SMS/payments routed to mocks/sandboxes; production endpoints excluded from egress.
5. **Run SAST + secret scans**: catch code flaws and credential leaks in the repository prior to deployment.
6. **Run integration tests and DAST**: verify A cannot read B’s order, missing tokens are rejected, malformed input does not expose SQL/stack traces, and scan permitted URLs.
7. **Protect evidence**: redact tokens/cookies, record build versions, and control report download access.
8. **Clean up state**: revoke credentials, reset or destroy the test environment, purge expired artifacts, and retain needed triage records.

If a DAST log exposes a real customer’s email—even a **single** record—do not continue using that environment as if it were “safe enough because most data is fake.” Flag affected evidence, halt new report exports, restrict access, trace the source, handle copies, and rebuild the environment using verified synthetic fixtures.

### 12.1. Self-Check Exercise

Identify which option is **sufficient to begin** an authenticated DAST session:

| Option | Assessment | Reason |
|---|---|---|
| Copy production to staging and rename customer names | Unsuitable | IDs, addresses, history, tokens, and copies may still link to real people |
| Use synthetic data but allow real emails to be sent from staging | Unsuitable | Test environment can still impact real people or leak data |
| Generate synthetic data, use test accounts, verify hosts, isolate external services, and restrict reports | Suitable to proceed to preflight checks | Still must confirm health, DAST scope, permissions, and cleanup capability |
| SAST reports “0 findings” so skip PII checks | Unsuitable | SAST does not prove the entire dataset or logs are synthetic |
| Use fake emails but store full session cookies in CI artifacts | Unsuitable | Even test-environment credentials can be abused and expose info |

## 13. Handover Checklist for a Safe Testing Environment

- [ ] Data is **newly generated from schemas and scenarios**, without sourcing real customers.
- [ ] Generator manifest, fixture version, and permitted fields are documented.
- [ ] Test accounts and roles exist to test **ownership, permissions, tenants, and states**.
- [ ] Safe test domains/addresses are used; contact and payment flows go through sandboxes or mocks.
- [ ] Staging/preview is separated from production across databases, credentials, and supporting services.
- [ ] No active passwords, API keys, tokens, or cookies are committed to repositories or static fixtures.
- [ ] Secret scans, PII checks, and schema allowlists run before deploy/DAST.
- [ ] DAST calls only permitted hosts, with load, schedule, and state-mutation bounds.
- [ ] SAST/DAST reports, logs, traces, and screenshots are sanitized and access-restricted.
- [ ] Reset, account cleanup, and artifact retention scripts are in place.
- [ ] If real data appears, provenance and copy remediation triggers; alerts are never closed on masking alone.
- [ ] Pipeline outputs report `PASS/FAIL/BLOCKED/NEEDS_REVIEW` tied to specific criteria and builds.

## 14. Conclusion

**Synthetic data** does not reduce security testing value when it accurately reflects business relationships, roles, and edge cases. On the contrary, well-designed data reproduces authorization, validation, and state-transition flaws without placing real individuals inside environments exposed to scanners, shared accounts, or HTTP reports.

In the **DEVSECOPS_SAST_DAST** module, **Semgrep/CodeQL** help detect issues in code and configuration, **ZAP** observes application behavior in authorized environments, and **data-provenance, schema, PII/secret, and cleanup checks** safeguard the testing process itself. Only when all of these layers are verified together does a development team have a reliable foundation to scale SAST/DAST in CI/CD without introducing new risks to real personal data.
