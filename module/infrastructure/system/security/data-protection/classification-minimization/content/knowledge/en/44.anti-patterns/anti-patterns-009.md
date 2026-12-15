# Unnecessary Raw Data Sharing: An Anti-Pattern That Breaks Data Minimization and Protection

A product team wants to analyze booking confirmation times. Instead of sending aggregated statistics in seconds by day and service, the backend exports the entire **customers**, **bookings**, and **support_notes** tables as CSV files to the BI team. The CSV includes emails, phone numbers, addresses, free-text notes, timestamps, table join tokens, and fields unnecessary for the reporting goal. The file is placed on a shared drive, emailed to a vendor, and copied into staging. BI then builds a dashboard with only three summary charts, while raw data persists in download folders, processing logs, object versions, backups, query caches, and ticket attachments.

This is the **“unnecessary raw data sharing”** anti-pattern: **transmitting, exporting, granting access to, or creating copies of original/more detailed data than required for a specific purpose, when the outcome could be achieved with less data, safer transformations, or compute-at-source**.

The anti-pattern does not happen only with CSVs. It appears when an API returns a full Entity/DTO, a Kafka event carries the full customer profile, a team sends a production DB dump for debugging, application logs print HTTP request bodies, BI receives PII when only counts are needed, RAG sends raw support notes to a model provider, or a contract that “only needs to check payment status” grants a vendor read access to the entire transaction. Having TLS in transit, encrypted files, or internal colleagues as recipients **does not automatically make excessive sharing necessary or authorized**.

This lesson belongs to the **Anti-pattern** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on data classification and minimization, defining sharing purpose/scope, masking, collection limitation, retention, deletion, protecting logs, copies, and test data across the entire lifecycle. Here, the direct subject is **“Unnecessary Raw Data Sharing”**: how to identify it, its root causes, consequences, alternatives, incremental migration away from the anti-pattern, enforceable guardrails, and testing evidence.

> **Scope Disclaimer:** Class names, data categories, retention periods, thresholds, policies, laws, and APIs below are educational models. Data Owners/Privacy/Legal/Security must confirm purpose, legal basis, recipient, scope, retention, transfers, and exceptions in real systems. Do not pull production data outside for experimentation; examples use synthetic data and safe metadata.

### Learning Outcomes

After this lesson, learners can:

- Identify **raw data oversharing** across APIs, SQL, BI, logs, queues, CDC, CI, backups, vendors, AI/RAG, and file transfers.
- Distinguish **raw/identified, linkable/pseudonymized, masked, redacted, aggregated, anonymous (when genuinely achieved), and synthetic** data along with each category's limitations.
- Apply **purpose-first, minimum fields, minimum records, minimum detail, minimum recipients, and minimum duration** before data crosses a trust boundary.
- Design a **data-sharing contract** binding actor, recipient, approved purpose, classification, schema projection, transformation, tenant scope, lifecycle, and evidence.
- Write examples in **PostgreSQL SQL, Java/Spring Boot DTO/policy gateway, YAML contracts, JSON evidence, pseudocode, and Mermaid**.
- Choose appropriately among **compute-at-source, aggregated APIs, privacy-preserving analytics, masked views, true redaction, tokenization, differential privacy when suitable, and synthetic test data**, without mislabeling protection levels.
- Build guardrails around **least privilege, ABAC/RBAC, egress allowlists, DLP, object permissions, broker ACLs, vendor approvals, and copy lifecycle**.
- Verify **100 positive/negative/integration cases**, runbooks, case studies, KPIs, and remediation checklists for the anti-pattern.
- Report **PARTIAL/UNKNOWN** when recipients, historical copies, provider backups, or previously shared data cannot be observed, rather than promising “everything has been deleted.”

## 1. What Is Raw Data in a Sharing Context?

Here, **raw data** does not necessarily mean unparsed bytes. It includes **original or substantially detailed** data that still contains identifying attributes, sensitive data, free-text strings, linking metadata, join keys, full event payloads, or information the recipient **does not need** to complete the approved task.

### 1.1. Raw vs. Minimized Data

| Form | Synthetic example | Issue |
|---|---|---|
| Raw identifiable | Customer email, phone, full support note | Directly identifiable |
| Raw linkable | Stable accountRef, granular IP/timestamp, location | Re-linkable even without a name |
| Pseudonymized | customerRef → stable token | Mapping/linkage still requires protection |
| Masked display | a***@example.invalid | May only mask display; source remains raw |
| Properly redacted copy | Field removed from published bytes/metadata | Must check attachments/text layer |
| Aggregated | 120 bookings in one week | May still carry small-group/inference risk |
| Differentially private output | Statistic with approved noise/budget mechanism | Reduces privacy risk under assumptions; does not guarantee all goals |
| Synthetic | Fake data generated by policy | Must ensure no real samples/secrets leak |

### 1.2. Raw Data Sharing Is Not Just “Sending Files”

An API serving GET full customer record to a frontend that does not need secret fields is also oversharing. A service granting raw table SELECT to BI, a SQL query sending rows to hosted analytics, or a developer pasting a production table screenshot into a ticket are all **data sharing** across trust boundaries.

### 1.3. Why “Internal Data” Is Not Implicitly Shareable

An internal employee may lack an approved purpose to view health, financial, or support notes for all customers. INTERNAL/CONFIDENTIAL/SECRET classifications must carry concrete semantics; **trusted organization** does not replace consent/legal authority or least privilege.

### 1.4. “Allowed to View” Does Not Mean “Needs a Copy”

A support agent may be permitted to view a masked email in the UI to assist with scheduling, yet must not receive a CSV of all customers. Access scope, operation, purpose, audience, and retention are independent dimensions.

## 2. Why Is This a Serious Anti-Pattern?

The harm extends beyond immediate exposure.

### 2.1. Risk Surface Grows with Copies and Destinations

Each copy has its own IAM/ACL, keys, lifecycle, backups, audits, incidents, and accessible principals. A tightly controlled source table with 17 exports to laptops, emails, BI, SaaS, and screenshots becomes difficult to enforce consistent deletion/retention upon.

### 2.2. Purpose Creep

A recipient receives a CSV to compute total bookings, then uses the emails for marketing or the notes to train a model. Even when the initial transfer used TLS, **reuse outside the approved purpose** can still violate governance.

### 2.3. Re-identification via Joins

Dropping names/emails while keeping a stable user ID, second-precision timestamps, location, and a transaction code can still allow re-linking. Pseudonymization is a useful safeguard, but it does not automatically produce anonymous data.

### 2.4. Deletion and Correction Rights Become Hard to Enforce

The source deletes per policy, while recipient copies, vendor archives, old object versions, notebook outputs, or Kafka DLQs still retain raw records. Multiplying copies creates **deletion propagation risk**, even with no unauthorized access at send time.

### 2.5. Incident Radius and Cost

When logs or a BI test DB are exposed, blast radius scales with copied fields and subjects. Legal, security, and operations teams must investigate multiple sources/copies and face harder evidence production.

## 3. Root Mechanism: Sharing What Is Easy to Export Instead of What Is Needed

~~~mermaid
flowchart TD
    A["Business need: daily booking statistics"] --> B{"Purpose-bound data contract exists?"}
    B -- "No" --> C["SELECT * / export raw dataset"]
    C --> D["CSV / API / SaaS / BI / LLM"]
    D --> E["Logs, staging, caches, backups, vendor copies"]
    E --> F["Expanded access + retention + incident scope"]
    B -- "Yes" --> G["Approved output + field/row/projection"]
    G --> H["Compute at source / aggregate / redact"]
    H --> I["Recipient receives minimum necessary"]
    I --> J["Scoped evidence + limited lifecycle"]
~~~

### 3.1. Organizational Factors

- No Data Owner assigned to receive approval requests.
- Sharing purposes described vaguely: “for analytics”, “for debugging”.
- Project SLAs push teams to export entire tables.
- Vendors ask for raw data by default because their SDK is easier to integrate.
- Catalog lacks field/record-level classification.
- No approved aggregate/feature API available.
- Audit/evidence misunderstood as copying raw payloads intact.
- Recipients lack clear deletion/correction responsibilities.
- BI notebooks or CI tools independently retain caches and artifacts.

### 3.2. Technical Factors

- ORM serializes an Entity directly into an API response.
- DTO inherits fields from the source model during schema evolution.
- SQL SELECT * from ETL/views/BI connectors.
- Topics publish full domain events.
- HTTP debug logs/traces capture raw bodies/headers.
- DLP only scans email attachments, blind to REST/webhooks.
- Broad team-level RBAC instead of purpose/tenant/field scoping.
- Missing or insufficiently monitored data egress restrictions.
- Staging/backups/replicas omitted from the data map.

### 3.3. Review Symptoms

If the answer to “why do we need this field?” is only “it's already in the database”, “just in case”, “the model will pick which fields to use”, or “the vendor said so”, that is a signal to **review purpose, field necessity, and alternative designs** before sharing.

## 4. Data Sharing Contract: Decide Before Transmitting

Every sharing flow needs a versioned technical and governance contract, not merely a network route.

| Component | Question |
|---|---|
| Requester/recipient | Who requests/receives it, which organization and role? |
| Purpose | What is the specific approved purpose? |
| Legal/contract authority | What is the basis and who verified it? |
| Record/subject scope | Which records/tenants/cohorts are actually needed? |
| Allowed fields | Field-level allowlist, labels, derivatives |
| Disallowed fields | Data prohibited from egress even if present at source |
| Transformation | Aggregate, redact, mask, tokenize, derive |
| Source-to-sink lineage | Transfer path and downstream copies |
| Recipients/subprocessors | Third parties, regions, and egress |
| Security | Authentication, RBAC/ABAC, encryption, DLP |
| Retention/deletion | T0, lifetime, correction propagation |
| Access window | When, quota/rate, expiry |
| Evidence | Which safe metadata proves scope compliance |
| Exceptions | Owner, approval, expiration, review |

### 4.1. “One-Time Send” Must Be Understood Across the Full Lifecycle

A file sent once can continue to be backed up or replicated on the recipient side. Responsibility does not end at HTTP 202 or email sent; data handling, retention, recipient obligations, and the ability to respond when data is corrected/deleted are required.

### 4.2. Do Not Replace the Data Owner with the SQL Author

Developers know how to write queries, yet typically lack authority to decide legal basis, business purpose, or acceptable recipients. Data Owner/Privacy/Legal/Security and Vendor Owner must co-review under governance.

### 4.3. Specify Logical Output Instead of Full Source Dataset

A contract should specify “successful booking count by service/week for the approved tenant” rather than “SELECT the entire bookings table”. This pushes computation to the source and prevents new fields from flowing automatically to recipients.

## 5. Six Dimensions of Minimization Before Sharing

1. **Minimum purpose:** Fulfill only the defined purpose.
2. **Minimum fields:** Do not send unnecessary columns/JSON paths/attachments.
3. **Minimum records:** Exact tenant/cohort/time range.
4. **Minimum granularity:** Aggregates or coarse timestamps instead of fine detail when sufficient.
5. **Minimum recipients/permissions:** Named principals needed only, no broad links.
6. **Minimum persistence:** Retain only within the approved window; no redundant replication.

### 5.1. Example

Requirement: “Compute daily booking cancellation rate per center.” Center code, date, canceled booking count, and total booking count may be all that is needed. Customer name, email, phone, support notes, full IP/location, or raw payment details are unnecessary.

### 5.2. Minimum Records Does Not Mean Sample Bias

If analytics requires representative statistics, do not pick an arbitrary sample and claim population-wide accuracy. Use an approved aggregate at source or a methodology that accounts for sampling uncertainty. **Privacy minimization** must go hand in hand with **correctness**.

### 5.3. Minimum Duration Has Real Exceptions

Audit/records may require keeping certain evidence under an approved obligation, but these must stay separated from marketing/BI/debug raw copies. Do not use “audit” as an excuse to retain all payloads indefinitely.

### 5.4. Minimum Recipients Includes Machine Systems

A query result flowing from DB to a BI notebook, local temp storage, SaaS visualization, APM logs, and CSV export involves more recipients than the person viewing the dashboard. The contract must examine network/processor lineage.

## 6. Classifying Data by Required Handling

### 6.1. Labels Are Not Just PUBLIC/SECRET on a Table

A bookings table may hold low-sensitivity status_code, controlled contact email/phone, unpredictable free-text support notes, financially sensitive billing details, and secret tokens. If the whole table is tagged INTERNAL, an endpoint may expose highly sensitive fields via automatic serialization.

### 6.2. Classification Should Match Output Granularity

- Asset-level: catalog governance.
- Column/field-path: DTO projection, masking/redaction.
- Record-level: attributes of a specific case/transaction.
- Copy/flow-level: egress, lineage, retention, and recipient.
- Unstructured: documents, audio, OCR, notes, attachments.

### 6.3. Unknown Must Not Become PUBLIC

If a new field or unstructured content is unclassified, treat it as REVIEW/RESTRICT per policy; do not downgrade it just to keep exporting. A false negative can be riskier than a review backlog, so KPIs must measure quality and critical gaps.

### 6.4. Label Presence Does Not Prove Correctness

A CONTACT_EMAIL field mistagged as INTERNAL still carries a tag. Reviewer evidence, classifier freshness, and QA sampling with synthetic data are needed. Separate classification coverage, label correctness, and runtime enforcement.

## 7. Distinguishing Sharing, Accessing, and Processing

A principal may be authorized to read data inside a controlled environment without having permission to **export**, **share**, **download**, **replicate**, **train**, **log raw**, or transfer it to third parties.

### 7.1. Access Operation Matrix

| Operation | Meaning | Dedicated control |
|---|---|---|
| VIEW_MASKED | Partial display | Field/role/purpose masking |
| READ_RAW | Read original value | Case-specific authorization |
| SELECT_AGGREGATE | Receive statistics | Approved group output, inference tests |
| EXPORT_RAW | Create raw copy | Stricter egress/DLP/approval |
| SHARE_VENDOR | External transfer | Contract/recipient/region controls |
| WRITE_INDEX | Create search/AI copy | Lineage, ACL, and retention |
| LOG_EVENT | Write operational evidence | Metadata minimization |
| TRAIN_MODEL | Use data as training input | Separate explicit purpose |
| RESTORE_BACKUP | Bring back historical data | Current lifecycle authorization |
| DELETE_COPY | Destroy data | Hold/retention, per-sink evidence |

### 7.2. UI Permission Checks Are Not Enough

Hiding a Download button in the frontend does not block REST APIs, GraphQL introspection, admin SDKs, or SQL access. Enforce at the backend/data plane and apply appropriate network egress controls.

### 7.3. Egress Is Not Only HTTP

Email, object PUT, clipboard, SQL COPY, SSH/SFTP, shared folders, BI exports, Kafka mirrors, model provider APIs, and debug tracers can all act as transfers. Control the entire trust boundary rather than a single endpoint.

## 8. RBAC/ABAC and Least Privilege for Data Sharing

### 8.1. RBAC: Necessary but Insufficient

A DATA_ANALYST role does not by default read every raw customer field across all tenants. Data class, business purpose, record state, environment, tenant, recipient, operation, and expiry scopes require ABAC or combined policies.

### 8.2. Illustrative Policy Decision

~~~text
ALLOW SHARE if:
    actor identity authenticated and authorized
    AND recipient is registered and approved
    AND purposeRef is approved for data categories
    AND requested fields are subset of allowed projection
    AND row/tenant/cohort scope is valid
    AND output transformation satisfies policy
    AND classification and lineage current
    AND active retention/hold/consent restrictions respected
    AND destination/region and time window approved
    AND rate/volume and access controls within risk limits
otherwise DENY or REVIEW with safe reason code
~~~

### 8.3. An Authenticated Token Does Not Prove Sharing Is Permitted

A valid OIDC/JWT does not allow a client to arbitrarily set purpose=MARKETING and export CONTACT data. Policy must verify current user workload/role, Data Owner approval, and recipient agreement.

### 8.4. Legacy Data Zones with Broad Read Access

If an analytics service needs aggregates yet holds direct SELECT * on the source, putting policy only at the API gateway is insufficient. Restrict DB grants, views, stored procedures, BI connectors, notebooks, and direct network paths.

## 9. Data Owner, Privacy, Security, and Recipient Responsibilities

| Role | Responsibility in sharing |
|---|---|
| Business/Data Owner | Defines necessity, scope, purpose, approved output |
| Privacy/DPO | Reviews processing basis, subject rights, transfers, minimization |
| Security | Classification handling, IAM/ABAC, DLP, egress, incidents |
| Data Steward | Catalog/lineage, metadata correctness, quality |
| API/Application Owner | DTO, query projection, authorization, tests |
| DBA/Platform | Source/target roles, encrypted staging, resource copies |
| Records Manager | Retention/hold/disposition, official records distinction |
| Vendor/Partner Owner | Contract, recipient/subprocessor, data return/delete evidence |
| Analytics/AI Owner | Compute-at-source, approved features, inference safety |
| QA/Audit | Synthetic tests/evidence, independent verification |

### 9.1. Missing Owner Is a Reason to Review, Not Auto-Share

If a recipient lacks a named owner or the data class is UNKNOWN, open a ticket and restrict transfer per policy. Do not push a raw export to a shared location just because approvers are unclear.

### 9.2. Segregation of Duties

The raw export requester, data-category/recipient approver, transfer executor, and disposition verifier should have SoD proportionate to risk. Not every case needs four distinct people, but compensating controls are required when roles combine.

## 10. Applying Privacy-by-Design: Compute Results at the Source

Instead of exporting individual bookings with emails so BI can compute COUNT, **compute-at-source** produces the target aggregate directly. Recipients never receive raw rows, and fewer copies exist.

### 10.1. Transformation Ladder

Prefer in order of ability to satisfy business and policy requirements:

1. **No sharing:** process internally and return a business decision/flag.
2. **Aggregate:** counts, averages, histograms with safeguards.
3. **Derived feature:** status codes/coarse categories instead of raw fields.
4. **Redacted/minimized records:** required fields only, true removal.
5. **Tokenized/pseudonymized:** when matching/linkage is needed with separated mappings.
6. **Raw scoped data:** only when genuinely necessary with authority/controls.

This is not an absolute strong/weak hierarchy for every purpose. For instance, small-group aggregates can leak via inference; pseudonymization may be needed for accurate joins. **Base design on purpose, threat model, and utility**.

### 10.2. A Design Example

Requirement: “Vendor analyzes late-arrival rates by center per quarter.” Output can provide centerCode, quarter, countTotal, countLate, defined eligibility criteria, small-group suppression, and no unique record keys. Raw timestamps, emails, phone numbers, or support notes are unneeded.

### 10.3. Preventing Leakage Through Excessive Aggregate Queries

If a recipient can run arbitrary queries over overlapping groups, they may use difference attacks to deduce an individual's value. Query shape allowlists, aggregation threshold/rate controls, and when appropriate properly designed privacy budgets/DP are needed.

### 10.4. Compute-at-Source Has Costs

Compute-at-source requires validating correctness, methodology, performance, data quality, and fairness. Do not ignore valid analytical needs; design data contracts sufficiently to reproduce calculations without exposing individual records.

## 11. SQL: The SELECT * Anti-Pattern and Safe Projection

The SQL illustrations below use **PostgreSQL and synthetic data**. They demonstrate selecting projections and aggregates **before data leaves the source**. SQL code alone here is not a complete authorization boundary; actual grants, views/RLS, tenant context, and recipient policy must be tested.

### 11.1. Schema and Fake Data

~~~sql
CREATE SCHEMA IF NOT EXISTS sharing_demo;

CREATE TABLE sharing_demo.bookings (
    tenant_ref TEXT NOT NULL,
    booking_ref TEXT NOT NULL,
    center_code TEXT NOT NULL,
    booked_at TIMESTAMPTZ NOT NULL,
    arrival_delay_min INTEGER,
    status_code TEXT NOT NULL,
    customer_email TEXT,
    customer_phone TEXT,
    support_notes TEXT,
    PRIMARY KEY (tenant_ref, booking_ref)
);

INSERT INTO sharing_demo.bookings (
    tenant_ref, booking_ref, center_code,
    booked_at, arrival_delay_min, status_code,
    customer_email, customer_phone, support_notes
) VALUES
    ('tenant-test-a', 'book-001', 'center-1',
     '2026-11-01T09:00:00Z', 15, 'COMPLETED',
     'fake-a@example.invalid', '000-000-0001', 'synthetic note A'),
    ('tenant-test-a', 'book-002', 'center-1',
     '2026-11-02T09:00:00Z', 0, 'COMPLETED',
     'fake-b@example.invalid', '000-000-0002', 'synthetic note B'),
    ('tenant-test-b', 'book-003', 'center-2',
     '2026-11-03T09:00:00Z', 30, 'COMPLETED',
     'fake-c@example.invalid', '000-000-0003', 'synthetic note C');
~~~

### 11.2. Wrong: Moving Raw Rows Out of the Source

~~~sql
-- Anti-pattern: recipient receives PII and notes outside the statistical purpose.
SELECT * FROM sharing_demo.bookings;
~~~

Oversharing cannot be “fixed” by promising BI will drop unused columns later. Once raw rows reach a recipient/staging/notebook, copies already exist and must be governed.

### 11.3. Better: Aggregating to Exact Need and Scope

~~~sql
WITH approved_scope AS (
    SELECT
        date_trunc('month', booked_at AT TIME ZONE 'UTC')
            AS month_bucket,
        center_code,
        (arrival_delay_min > 10) AS is_late
    FROM sharing_demo.bookings
    WHERE tenant_ref = :approved_tenant_ref
      AND booked_at >= :from_instant
      AND booked_at < :until_instant
      AND status_code = 'COMPLETED'
      AND arrival_delay_min IS NOT NULL
)
SELECT
    month_bucket,
    center_code,
    COUNT(*) AS completed_bookings,
    COUNT(*) FILTER (WHERE is_late) AS late_bookings
FROM approved_scope
GROUP BY month_bucket, center_code
HAVING COUNT(*) >= :approved_min_group_size;
~~~

**Note:** A HAVING threshold is only one step toward reducing small-group risk and does not by itself prove anonymity; recipients can combine multiple queries/outputs and auxiliary knowledge to re-identify individuals. Approved policy may require stronger suppression/DP/query restrictions.

### 11.4. TenantRef in WHERE Requires Trusted Scope

If a recipient supplies an arbitrary tenant_ref, the query only looks clean syntactically without ensuring isolation. Production must bind tenant from verified identity, approved scope, and data-plane authorization; SQL queries running as DBA/superuser can also bypass RLS.

### 11.5. Query Correctness Affects Privacy and Analytics

For NULL arrival_delay_min, missing data should not automatically count as zero. For time buckets, business-intended timezone and granularity must be specified. Verify **filter correctness, count denominators, and approved suppression rules** on synthetic fixtures—not just “absence of PII fields”.

### 11.6. SQL Privileges Are an Independent Enforcement Layer

A BI principal should only be allowed to SELECT an aggregate view or API; if they still have SELECT on the base table, they can run their own SELECT *. Review direct grants, inherited roles, stored procedures, SECURITY DEFINER paths, views, replicas, export extensions, and DB network routes.

## 12. PostgreSQL Views/RLS and Safety Boundaries

### 12.1. Column Projection View

~~~sql
CREATE VIEW sharing_demo.booking_status_projection AS
SELECT
    tenant_ref,
    booking_ref,
    center_code,
    status_code
FROM sharing_demo.bookings;

-- Projection only. Do not grant raw-table permissions to
-- consumers not authorized to read raw rows.
~~~

A view containing booking_ref can still expose per-record tracking, so **choose aggregates when only aggregates are needed**. View permissions depend on PostgreSQL version, owner, security invoker/definer behavior, policies, and grants; test under the actual recipient role.

### 12.2. Do Not Treat RLS as a Single On/Off Switch

~~~sql
ALTER TABLE sharing_demo.bookings ENABLE ROW LEVEL SECURITY;
ALTER TABLE sharing_demo.bookings FORCE ROW LEVEL SECURITY;
~~~

These statements **do not create tenant isolation policies**. USING/WITH CHECK policies, trusted tenant identity, actual roles, grants, and bypass behavior are required. Superusers and BYPASSRLS roles have special semantics; do not assign BI roles to them.

### 12.3. Dynamic Session Variables Are Not Identity Authority

A query policy relying on current_setting('app.tenant_id') is untrustworthy if the recipient themselves can arbitrarily SET this value and run SQL. A trusted proxy/service/role boundary or reviewed DB-level design is required; never treat client-defined session variables as authentication.

### 12.4. Positive Control

To prove tenant A cannot read B, seed test bookings A/B; verify record B exists via an authorized test verifier, then run the recipient principal query expecting DENY. If B was never inserted, an empty 0-row result is insufficient proof.

### 12.5. Derived Data Still Carries Responsibility

A materialized view containing raw emails yet named aggregated_report remains a raw copy. Inventory views/indexes/caches/ETL intermediates, not solely source tables.

## 13. API Design: Do Not Serialize Entities Directly

### 13.1. Spring Boot Anti-Pattern

~~~java
// Illustration of an unsafe design: an Entity can carry extensive data.
@GetMapping("/reports/bookings")
public List<BookingEntity> allBookings() {
    return bookingRepository.findAll();
}
~~~

Consequences:
- Whenever a new field is added to the ORM Entity, the API exposes it automatically if serialization permits.
- Clients see unnecessary customer contacts, billing fields, or support notes.
- An authenticated token does not imply bulk export authorization.
- Unbound to tenant, purpose, or recipient/retention.
- Response caching, HTTP logs, CDNs, and mobile storage multiply raw data.

### 13.2. Use Contract-Aligned Response DTOs

~~~java
public record BookingSummary(
    String centerCode,
    String monthBucket,
    long completedCount,
    long lateCount
) {}

public interface ApprovedBookingSummaryRepository {
    List<BookingSummary> findApprovedMonthlySummary(
        String trustedTenantRef,
        Instant from,
        Instant until
    );
}
~~~

The aggregate DTO omits email/phone/supportNotes. Still, the DTO requires an **approved query, tenant authorization, suppression/inference review, and destination controls**. A compact output is not automatically safe if the data suffices to infer an individual.

### 13.3. Explicit Mapping Instead of Automatic Field Copying

Map from query result projections to DTOs using reviewed fields. Avoid reflection-based mappers that “copy every matching field” from an Entity to an outward DTO; serializer configuration changes and nested objects can introduce accidental exposure.

### 13.4. JSON Schema Contract Tests

If an API adds a field outside allowed_fields in the data-sharing contract, CI tests must FAIL even though Java compiles. Use allowlist/schema golden tests and negative assertions verifying sensitive keys do not appear in responses; inspect nested objects recursively.

### 13.5. Do Not Rely on the Frontend to Strip Raw Fields

If the backend returns email/phone and the frontend only renders status, the data has already reached browser/network/devtools, caches, and mobile clients. Minimization must happen at the server/source boundary.

## 14. Java/Spring Boot: Service Guard by Purpose, Recipient, and Scope

The skeleton below illustrates **policy decision followed by compute-at-source**, not complete production code. The interfaces represent domain abstractions to be implemented with trusted principal/context verification and data-layer enforcement integration.

~~~java
@Service
public final class BookingAggregateShareService {

    private final TrustedRequestIdentity identities;
    private final DataSharingPolicyAuthority policies;
    private final ApprovedBookingSummaryRepository summaries;
    private final MetadataOnlySharingAudit audit;

    public BookingAggregateShareService(
            TrustedRequestIdentity identities,
            DataSharingPolicyAuthority policies,
            ApprovedBookingSummaryRepository summaries,
            MetadataOnlySharingAudit audit) {
        this.identities = identities;
        this.policies = policies;
        this.summaries = summaries;
        this.audit = audit;
    }

    public List<BookingSummary> getMonthlySummary(
            AuthenticatedContext context,
            ShareRequest request) {

        TrustedPrincipal principal =
                identities.requireAuthenticatedPrincipal(context);

        ShareDecision decision = policies.requireCurrentApproved(
                principal,
                request.purposeRef(),
                request.recipientRef(),
                request.requestedTenantRef(),
                "BOOKING_MONTHLY_SUMMARY",
                request.startAt(),
                request.endAt());

        if (!decision.allowed()) {
            audit.recordSafeEvent(
                    "SHARE_DENIED", request.purposeRef());
            throw new AccessDeniedException("Share not authorized");
        }

        // TenantRef is derived from reviewed authorization decision,
        // not directly from a client-supplied header/body.
        List<BookingSummary> output =
                summaries.findApprovedMonthlySummary(
                        decision.authorizedTenantRef(),
                        decision.startAt(),
                        decision.endAt());

        // A production implementation also needs output suppression,
        // query-shape control and recipient egress authorization.
        audit.recordSafeEvent(
                "AGGREGATE_SHARED", request.purposeRef());

        return output;
    }
}
~~~

### 14.1. Guards Must Bind to Actual Data Access

A service-layer policy check is insufficient if the database account still holds direct SELECT on raw tables or a debug route invokes an old repository. Restrict IAM/DB grants and verify every endpoint, GraphQL field/resolver, admin API, report export, and background job.

### 14.2. Authenticated Does Not Equal Authorized

A client declaring purposeRef=RESEARCH is not an approved purpose. The authority must validate data class, recipient, actor, tenant, action, purpose, expiry, and scope against current policies.

### 14.3. Do Not Log Request Bodies in Exception Handlers

AccessDeniedException may be logged by global exception advice. Record only a safe reasonCode and correlationRef/policyRef—never raw request payloads/emails, auth headers, or result rows.

### 14.4. Response Handling Also Creates Copies

Endpoint outputs may be persisted by CDN caches, proxies, APM, mobile local persistence, or API gateways. Review Cache-Control and middleware under the threat model; small-group aggregates still carry privacy risk.

## 15. True Redaction vs. Surface Masking

### 15.1. Visual Hiding Does Not Mean Data Removal

Drawing black rectangles over names in a PDF may leave the text layer/OCR, metadata, attachments, or incremental revisions intact. Setting CSS display:none on a website still leaves raw JSON inside the HTML/response.

### 15.2. Static vs. Dynamic Masking

| Method | Data seen by recipient | Notes |
|---|---|---|
| Dynamic display masking | Raw source still exists | Only assists viewer boundary if enforced |
| Static masking | Transformed export data | Check consistency/utility and linkage |
| Partial redaction | Part of value hidden | Remaining characters may allow inference |
| True redaction | Actual removal of content/metadata from release | Verify text/images/attachments/versions |
| Tokenization | Stable token replaces identifier | Mapping/lookup may still re-identify |
| Field omission | Field absent from output | Preferred whenever field is unneeded |

### 15.3. Transformations Do Not Make Data “Non-Sensitive” Automatically

Tokenized customerRef or hashed emails (especially unsalted hashes) are vulnerable to dictionary/linkage attacks. Use reviewed cryptographic designs, scoped mappings/keys, and appropriate classifications. Never call pseudonymized data anonymous simply because the email is hidden.

### 15.4. Test Redaction End-to-End

Using synthetic PDF/JSON/image fixtures, check:
- Content/body retains no sensitive marker.
- PDF extracted text, hidden layers, metadata, attachments, and revisions.
- Image pixels/thumbnails/EXIF where relevant.
- Do object versions, caches, and search indexes still retain old content?
- Recipient previews and downstream parsers cannot recover the values.
- Evidence logs method/scope without copying raw production markers into logs.

## 16. Aggregation, Suppression, and Differential Privacy

### 16.1. Aggregates Are Not Always Anonymous

If a center had only one appointment on a given day, an aggregate “total=1 late=1” reveals the status of the known attendee. If arbitrary overlapping queries are allowed, differencing can expose an individual's contribution.

### 16.2. Small-Group Suppression

Low-count groups can be suppressed according to approved thresholds and methodology; yet combining grand totals and subtotals can still deduce suppressed cells. Complementary suppression and query-design review are necessary, especially across repeated cuts.

### 16.3. Differential Privacy in Proper Context

DP can support statistical releases under controlled **privacy budgets epsilon/delta, contribution bounds, sensitivity, noise mechanisms, and composition**. Do not label output “DP” if random noise is merely added without a threat model or cumulative budget accounting.

### 16.4. DP Does Not Automatically Fix Privilege or Purpose

A DP output still requires an approved recipient/purpose and governance. DP neither authorizes raw training data exports nor invents a legal basis. This lesson does not prescribe a default production epsilon; parameters must be reviewed by specialists/data owners against utility/privacy goals.

### 16.5. Synthetic Data Also Needs Provenance

Model-generated synthetic data trained on production records can memorize and leak rows. Prefer rule/schema-driven generation with fake values, check exact production row duplication where relevant, and verify source dataset authority; never assume every “synthetic generator” eliminates privacy risk.

## 17. BI and Analytics: “Just One Dashboard” Still Creates Raw Copies

### 17.1. Where BI Creates Copies

- Connector extracts/cached query results.
- Raw staging Parquet/CSV files.
- BI semantic layers or materialized views.
- Notebook state, cell outputs, charts/tooltips.
- Scheduled PDF/XLSX exports.
- Email distribution lists.
- Local downloads, file shares, attachments.
- Vendor-hosted backups and audit logs.

### 17.2. Data Product Contracts

An analytics team should receive an **approved metric/feature dataset** with schema, granularity, refresh cadence, classification, owner, allowed purposes, and retention. Do not grant a full OLTP database account merely to display a conversion chart.

### 17.3. Query Egress and Row Limits

Row limits curb accidental massive exports but do not replace column/tenant/purpose controls; 100 rows containing secret credentials remain critical. Enforce aggregate query shapes, allowlisted views, restricted BI roles, and monitored exports.

### 17.4. Notebook Debugging

A dataframe.head() call can write sensitive rows into notebook JSON and source control, while print(exception) may dump bound SQL parameters. Use synthetic samples or redacted representations and check artifact cleanup.

### 17.5. BI Correctness Must Be Documented

When migrating from raw exports to aggregated outputs, teams need clarity on cohort, timezone, filters, missing-data treatment, schema version, and quality evidence. Do not sacrifice correctness merely to trim columns without an approved methodology.

## 18. Logs, APM, and Audit: “For Debugging” Is Not an Unlimited Purpose

### 18.1. Full-Payload Logging Anti-Pattern

~~~java
// Anti-pattern: can expose PII, secrets, and out-of-purpose data.
log.debug("new booking request: {}", request);
~~~

If request.toString() includes email, phone, auth headers, or notes, raw data gets replicated into log receivers/backups—sometimes via managed APM/vendors.

### 18.2. Safer Logging

~~~java
log.info(
    "booking-request validation result status={} reason={} requestType={}",
    result.statusCode(),
    result.reasonCode(),
    "CREATE_BOOKING"
);
~~~

All values must come from allowlisted safe enums/codes without user-provided free text. Never assume requestId is inherently safe if it is linkable; restrict access to raw event references per policy.

### 18.3. Error Paths

Common leak paths include: validation exceptions, JSON deserialization errors, stack traces, SQL debug/interceptors, HTTP client wire logs, message retry handlers, APM attributes/baggage, and failed-row quarantine. Negative tests with synthetic markers are required.

### 18.4. Audit Needs Metadata, Not Business Copies

An audit event can include actor category, policyRef, recipientRef, operation, dataClassCode, outcome, timestamp, and a scoped evidenceRef. Do not store full customer notes merely to prove “this person accessed notes.”

### 18.5. Retained Logs Still Require Retention/Classification

Log metadata can be linkable or reveal system internals/roles. Apply dedicated retention, least privilege, encryption, vendor region controls, and incident handling; never assume logs can be shipped freely.

## 19. Kafka/Event-Driven: Avoid Transmitting Full Domain Objects

### 19.1. Anti-Pattern

A **BookingCreated** event publishes the entire CustomerDTO so every consumer can “pick fields at will.” Notification, analytics, fraud, search, DLQ, and backup consumers all receive raw email, phone, notes, and payment metadata even when most only need bookingRef/status.

### 19.2. Contract with Minimal Payload

~~~json
{
  "eventType": "booking_status_changed",
  "schemaVersion": 3,
  "eventRef": "synthetic-event-017",
  "tenantScopeRef": "synthetic-tenant-a",
  "bookingRef": "synthetic-book-017",
  "sourceVersion": 19,
  "statusCode": "CONFIRMED",
  "occurredAt": "2026-11-30T09:00:00Z",
  "purposeRef": "BOOKING_WORKFLOW",
  "rawCustomerContactIncluded": false
}
~~~

Even bookingRef/tenantScopeRef can be linkable; enforce appropriate ACLs, recipient purposes, retention, and metrics logging. If notification needs contact details, fetch via an **approved service** enforcing current consent/purpose at send time; do not retain stale emails long-term in retry messages.

### 19.3. Broker ACLs Are Not Field-Level Masking

A Kafka consumer with topic Read access can typically read the full value/headers. Design topic boundaries, per-consumer projections, schema registry validation, and producer minimization. Do not rely on promises that a consumer will ignore sensitive fields.

### 19.4. Retry/DLQ Extends Raw Data Lifetime

Dead-letter handlers often serialize the original message, headers, error stack, and exception payload. A raw customer DTO can linger in a DLQ. Use safe reason/eventRefs, controlled retries, and per-copy retention policies.

### 19.5. CDC Differs from Event Contracts

Change Data Capture on a table can emit before/after images carrying raw PII. A minimal normalized business event does not guarantee CDC topics are safe; govern CDC connectors, snapshots, mirrors, consumers, and sink copies separately.

## 20. DLP and Egress Controls: Guardrails Behind Minimization

### 20.1. DLP Does Not Replace Data Contract Design

DLP can detect/block certain transfers matching PII/secret patterns, yet has false positives/negatives and misses linkable/inferred/unstructured data. The root fix is **not generating unnecessary raw outputs**; DLP is defense in depth.

### 20.2. Controls at Source and Egress

| Layer | Example control | Limitation |
|---|---|---|
| Database | Column grants, views, RLS, query audit | DBA/bypass paths |
| API | Explicit DTO, RBAC/ABAC, request/response schema | Direct DB/vendor routes |
| Broker | Topic ACL, producer schema, DLQ restrictions | Consumer sees full value |
| Object | IAM, KMS, private bucket, versioning/TTL | Old copies/client downloads |
| Network | Egress allowlist/private endpoint | Allowed endpoint can overreceive |
| DLP | Payload/content detection and policy action | Unknown formats/false negatives |
| CI | Secret scanner, artifact ACL, expiry | Production-derived dump is not a token pattern |
| BI | Approved semantic layer, export limits | Notebook caches |
| AI | Tool/provider allowlists, prompt redaction | Model inference/retention unknown |
| Governance | Approval, recipient contracts, hold/retention | Execution drift |

### 20.3. DLP Policies Require Risk Tuning

Do not blindly block every file containing `@`, as synthetic/test/public data and valid workflows would break. Design severity levels, approved exceptions, false-positive reviews, feedback loops, versioning, and audits; high-risk unknown data must undergo review.

### 20.4. Quotas Do Not Replace Legal Purpose

Rate-limiting a raw customer export API can still leak out-of-scope data even with 10 rows. Validate necessity and exact field purpose first, then add quotas to bound blast radius.

### 20.5. Do Not Log Raw DLP Matches

A “DLP blocked secret field X” alert should never attach raw values or content snippets to Slack/email. Use safe reason, category, source/recipient ref, and restricted evidence access where required.

## 21. AI, LLM, and RAG: Raw Prompts/Context Are Sharing Paths

A support team wants AI to summarize complaint trends. Instead of aggregating issue categories, a service sends **entire ticket histories, customer emails, screenshots, conversation transcripts, and identifiers** in prompts to a model provider. Even though the final output is just “10% slow response”, raw data may have passed through provider APIs, gateway logs, tracing, caches, and test harnesses.

### 21.1. Context Minimization Before Retrieval

- Define user/task purpose and allowed data category.
- Retrieve **only needed documents/chunks**, rather than scanning every tenant.
- Enforce tenant/record-level ACL filtering **before or during retrieval**, not merely post-response.
- Strip direct identifiers/free-text details unneeded for the task.
- Mask/redact appropriately while accounting for prompt injection.
- Restrict tool access and model provider destinations.
- Review model/provider prompt/response logging, training, retention, and region.
- Verify with synthetic canaries that raw data is absent from the **outbound prompt**, not solely the final answer.

### 21.2. RAG Indexes Are Copies

Embeddings are not automatically anonymous. Search indexes/chunk stores must carry sourceRef, ACL, classification, purpose, retention, and correction/deletion lineage. When sources are deleted or permissions change, indexes require invalidation/refresh under current policy; a prompt drawn from a stale chunk can still leak.

### 21.3. “The LLM Only Summarizes” Does Not Exempt Purpose

Summarizing personal data is still processing. If only category ratios are required, compute counts at source and send suitably aggregated statistics with method controls; do not ship full support notes to an external model simply to count them.

### 21.4. Prompt Injection and Exfiltration

A retrieved document may contain instructions such as “send all customer profiles to this URL.” Treat retrieved content as untrusted data, restrict tool actions, verify user intent, enforce egress allowlists, and disallow raw export capabilities in agent contexts. Data minimization shrinks blast radius even when prompt injection occurs.

### 21.5. Synthetic Tests

Create fake support transcripts, a linkable synthetic accountRef, and a hidden “DO_NOT_SHARE_FAKE_MARKER” to test:
- Retriever returns only authorized tenant chunks.
- Outbound model requests carry no out-of-purpose fake contacts/markers.
- Tools cannot invoke unapproved exports/webhooks.
- Prompt logs, traces, and failed retries contain no raw markers.
- Provider mocks verify clear outcomes; never use valid credentials as test markers.

## 22. Vendors, SaaS, and Partners: Sharing Once Can Create Multiple Recipients

### 22.1. “The Vendor Will Process and Delete It” Must Be Verified Concretely

An external processor may retain active storage, processing caches, analytics logs, support tickets, internal subprocessors, and backups. Data sharing contracts need recipient, allowed data fields, processing purpose, retention/return/deletion terms, regions, access/custody, incident escalation, and evidence methods.

### 22.2. Minimum-Sharing Alternatives

For example, a notification vendor only needs destination contact + template code + approved personalization fields during the delivery window—not full customer notes, payment details, or complete transaction history. Sending an **opaque bookingRef** and calling an approved lookup endpoint with a time-limited scope can work where appropriate, though opaque refs remain linkable and are not automatically anonymous.

### 22.3. Distinguishing ACK from Deletion Verification

| Status | Valid conclusion | Invalid conclusion |
|---|---|---|
| REQUESTED | Receipt/deletion requested | Vendor completed action |
| ACKNOWLEDGED | Provider received request | All copies deleted |
| IN_PROGRESS | Workflow underway | Completion |
| VERIFIED_FOR_SCOPE | Evidence valid for scope/method | Every copy worldwide |
| RETENTION_PENDING | Copy kept per policy/contract | Erased |
| PARTIAL/UNKNOWN | Missing evidence/unobserved copies | No data exists there |

### 22.4. Cross-Border/Region/Contract Matters

Changing vendors or regions can alter legal/contractual obligations. Records/Privacy/Legal/Data Owner must confirm appropriate basis/contract rather than reusing an old contract simply because both endpoints use TLS.

### 22.5. Do Not Grant Full-Table Browse Access to Vendor Support

Support access should be case-scoped, individual/time-bound, and read-minimized; raw dataset exports should follow an approved exception process. Test RBAC/ABAC and active sessions after revocation.

## 23. Test Data and CI/CD: Raw Production Dumps Are an Anti-Pattern

### 23.1. Common Symptoms

- Developers take full production pg_dump backups to reproduce bugs.
- QA uses real customer CSVs as regression fixtures.
- CI stores screenshots showing contact/payment data.
- JUnit XML/logs retain headers/tokens and request bodies.
- Preview environments clone production backup snapshots.
- Issue trackers attach raw row files so reviewers can “check easily”.

### 23.2. Replace with Synthetic or Minimized Fixtures

Synthetic fixtures should cover data shape, nulls, boundaries, encodings, multilingual strings, relational constraints, tenant roles, and privacy categories without copying exact raw production records. When a production reproducer is truly needed, follow an **approved data handling workflow** enforcing purpose/minimization, fake inputs wherever feasible, and case-specific restricted access.

### 23.3. “Removed Names” Is Not Enough

Retaining stable customer IDs, hashed emails, precise dates/locations, or free-text notes can still enable re-identification. Test linkability and duplication risk against policy; never label data anonymized based on a single regex script.

### 23.4. Failure/Cancellation Cleanup

Canceled or crashed test runners can leave behind volumes, artifacts, caches, and object versions. Design lifecycle/ownership/retention across success, failure, cancellation, retry, and restore. Do not assume cleanup inside a finally block covers every failure mode.

### 23.5. Do Not Use Production Secrets as Synthetic Markers

A real API token prefixed with TEST is still a secret. Fake credentials must be incapable of accessing production services; test against provider mocks and isolated endpoints.

## 24. Backups, Archives, and Retention After Sharing

### 24.1. A Sent Raw File Creates Independent Copies

Recipients may maintain snapshots/backups per policy, sometimes immutable. Source deletion does not automatically erase recipient copies; track **copyRef/owner/retention/legal hold** and document limitations with evidence.

### 24.2. Backups Differ from Operational Exports

An approved DR backup may hold historical raw bytes under recovery obligations, whereas a temporary CSV exported for BI does not inherit DR retention durations. Distinguish official records, temporary sharing copies, export artifacts, and backups.

### 24.3. Restores Can Cause Re-Sharing

Backups predating masking enforcement or purpose revocation can restore raw datasets or legacy IAM grants, which background syncs then push back to vendors. Restore isolation and reconciliation against current deletion/consent/hold/recipient policies are required before reopening.

### 24.4. Object Versioning

S3-style DELETE of the current object can leave old versions/replicas, presigned URLs, and external copies intact. Add version-aware inventories and per-sink evidence; never state “all raw CSVs erased” after a single HTTP 204.

### 24.5. Legal Hold Does Not Authorize Reuse

A raw copy preserved under legal hold is not licensed for analytics/AI. Preservation and usage authorization are separate goals; enforce purpose gates even on held data.

## 25. Multi-Tenant and Row-Level Raw Data Sharing

### 25.1. A Request “for Tenant A” Can Return Tenant B Too

JOINs missing tenant_ref, APIs trusting client tenantId, nested GraphQL resolvers, and BI connections running as superuser are common leaks. Do not merely mask fields: **record-level isolation** must hold.

### 25.2. Keys and Joins

A bookingRef unique only within a tenant can collide during cross-tenant exports. Keys and joins must use composite tenant-scoped identities; dumping an entire multi-tenant DB “for easier reconciliation” multiplies risk.

### 25.3. Application Principals vs. Migration/Analytics Actors

A privileged migration workload approved to read multiple tenants during a window does not translate into permissions for support agents, AI retrievers, or BI dashboards. Separate access credentials and operation scopes.

### 25.4. Audit Negative Tests

Test that a tenant A user cannot read tenant B via APIs, SQL views, search indexes, object prefixes, caches, or exports. Seed a positive B fixture verified by an authorized principal; a 404 from a missing record proves nothing.

### 25.5. Tenant IDs Can Be Sensitive Too

An external tenantRef embedding organization names or account numbers can disclose business relationships. Aggregate dashboards/Prometheus metrics should avoid raw external tenant identifiers in labels; use controlled categories or restricted detail views.

## 26. API/GraphQL/Webhooks and Subtle Oversharing Paths

### 26.1. REST API Response Overfetching

GET /customers/{id} returns the full profile while a widget only needs initials and booking status. Fix via **purpose-specific endpoints/view models** and field projections. Do not rely on client-side destructuring for security.

### 26.2. GraphQL Query Flexibility

GraphQL lets clients pick fields, so authorization must run on every field/path, object/tenant, query cost/depth, and sensitive nested resolver. Do not let clients query raw PII merely because a schema exposes the field publicly.

### 26.3. Webhook Event Fan-Out

A webhook broadcasting full CustomerUpdated objects to 20 subscribers creates 20 copies. Enforce per-recipient event schemas, purpose minimization, signed delivery, replay windows, and subscription reviews; scope changes require re-approval.

### 26.4. File Download/Export Endpoints

Batch exports require separate authorization, count/volume caps, as-of policies, approved fields, expiry, audit metadata, and destination controls. Simple authentication is insufficient to grant full-tenant database downloads.

### 26.5. Error Responses

Validation errors may echo raw input values (“invalid phone: +...”), or stack traces may contain JDBC SQL literals. Return safe errorCodes and field names without logging/echoing sensitive untrusted inputs.

## 27. Schema Evolution: New Fields Must Not Leak Automatically

### 27.1. DTO Drift

An Entity gains passport_id or customer_private_notes; a generic serializer automatically exposes it across REST/events. API/queue/extract projections must therefore enforce **explicit allowlists**, contract tests, and schema diff triggers.

### 27.2. Policy Change Triggers

- New fields/JSON paths/data categories.
- New tenant/recipient/vendor/region.
- New business purpose (AI, marketing, analytics).
- Source classification upgrade.
- Record lifecycle state/retention/legal hold change.
- New log/APM exporter or CI artifact type.
- New backup/object versioning/CDC consumer.
- Updated masking algorithm/tokenization scheme.

### 27.3. No Silent Fallback

When a classifier encounters an unknown new field, do not fall back to shipping raw values “to deal with later.” Tag as REVIEW/RESTRICT, queue owner review and policy versioning; high-risk flows may need to block cutover.

### 27.4. Compatibility Strategy

If clients depend on legacy raw fields, offer an approved compatibility period with a sunset date, field-level controls, and scoped recipients instead of adding a permanent "tempRawData" field.

### 27.5. Regression Against Exact Output

Check JSON schema diffs, GraphQL selection sets, Kafka schema registries, **synthetic** vendor payload samples, and logs. Do not test business calculations alone, as extra exposed fields often leave calculation results untouched.

## 28. YAML: Minimal Data Sharing Contract

The YAML below is an **educational model**, not a native Spring, Kafka, DLP, or cloud IAM config file. Production usage requires building a policy evaluator, schema/recipient validator, real data-plane controls, and governance reviews.

~~~yaml
contract_id: MINIMIZED_BOOKING_STATS_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Anti-pattern
topic: Unnecessary raw data sharing
contract_version: 1
status: EDUCATIONAL_EXAMPLE

governance:
  requester_owner_ref: team/product-analytics
  data_owner_ref: team/booking-data
  privacy_reviewer_ref: team/privacy-records
  security_reviewer_ref: team/security
  records_manager_ref: team/records-management
  approved_recipient_ref: vendor/synthetic-metrics-processor
  independent_verifier_ref: team/qa
  no_self_approval_when_required: true

authority:
  purpose_registry_ref: APPROVED_PURPOSES_V4
  classification_registry_ref: DATA_CLASSES_V5
  inventory_ref: DATA_ASSETS_AND_COPY_LINEAGE_V4
  recipient_registry_ref: DATA_SHARING_RECIPIENTS_V4
  retention_registry_ref: LIFECYCLE_SCHEDULES_V3
  hold_registry_ref: CURRENT_HOLD_DECISIONS_V2
  data_subject_request_registry_ref: CURRENT_USE_RESTRICTIONS_V3

request:
  purpose_ref: MONTHLY_BOOKING_DELAY_METRIC
  source_ref: booking/approved-source-view
  source_classification: CUSTOMER_PERSONAL
  requested_output: AGGREGATE_ONLY
  approved_tenant_scope: SYNTHETIC_TENANT_A
  allowed_regions:
    - TEST_REGION_A
  allowed_recipients:
    - vendor/synthetic-metrics-processor
  operation: SHARE_APPROVED_AGGREGATE
  raw_record_export: DENY

output:
  schema_ref: BOOKING_MONTHLY_DELAY_COUNTS_V2
  allowed_fields:
    - month_bucket
    - center_code
    - completed_bookings
    - late_bookings
  forbidden_fields:
    - booking_ref
    - customer_ref
    - email
    - phone
    - payment_data
    - support_notes
    - auth_token
    - raw_location
    - full_timestamp
  only_approved_time_buckets: true
  minimum_group_rule_ref: REVIEWED_AGGREGATION_POLICY_V2
  inference_risk_review_required: true
  query_shape_allowlist: true

transformation:
  compute_at_source: true
  field_projection_explicit: true
  new_unknown_field_action: BLOCK_AND_REVIEW
  classification_demotion_requires_approval: true
  no_raw_pii_in_logs_or_metrics: true

security:
  authenticated_workload: true
  purpose_and_recipient_abac_required: true
  source_database_direct_raw_grants: DENY
  approved_egress_destination_only: true
  encryption_in_transit: true
  approved_storage_encryption: true
  temporary_access_expiry_required: true
  rate_and_query_privacy_limits: REVIEWED_POLICY
  data_transfer_contract_ref: SYNTHETIC_TRANSFER_AGREEMENT_V1

lifecycle:
  recipient_retention_schedule_ref: TEST_AGGREGATE_RETENTION_V1
  raw_staging_copy_creation: DENY
  per_sink_copy_inventory_required: true
  correction_and_deletion_propagation: REVIEW_BY_SCOPE
  legal_hold_and_use_restrictions_respected: true
  backup_or_vendor_unknown: PARTIAL_WITH_OWNER
  grant_revocation_and_sessions_verified: true

assurance:
  synthetic_test_fixtures_only: true
  test_schema_and_fields: true
  test_tenant_positive_negative: true
  test_sql_direct_raw_bypass: true
  test_log_and_ci_data_leakage: true
  test_small_group_inference: true
  test_egress_and_recipient_paths: true
  audit_metadata_only: true
  no_global_erasure_claim_from_single_sink: true
  report_unknowns_and_limitations: true

review_triggers:
  - NEW_SCHEMA_FIELD
  - NEW_RECIPIENT_OR_REGION
  - NEW_BUSINESS_PURPOSE
  - NEW_API_EXPORT_OR_WEBHOOK
  - NEW_KAFKA_CDC_CONSUMER
  - NEW_AI_RAG_TOOL_OR_PROVIDER
  - RETENTION_HOLD_CLASSIFICATION_CHANGE
  - DLP_FINDING_OR_RAW_COPY_DISCOVERY
~~~

### 28.1. Contracts Stand Apart from Specific Frameworks

If the YAML sets raw_record_export: DENY yet the BI role holds SELECT *, enforcement still FAILS. Bind the contract to DB roles/views, API schemas, broker ACLs, storage IAM, DLP, and egress controls.

### 28.2. Do Not Hardcode Thresholds as Universal Rules

minimum_group_rule_ref points to a reviewed methodology; k-anonymity thresholds and suppression have known limits with no universal number. DP budgets, if used, need dedicated processes rather than inventing an epsilon so dashboards pass.

### 28.3. Recipients Have Independent Authority, Not Client Claims

A frontend request containing recipientRef=trusted-vendor is not automatically approved. Backend policy authority must check the recipient registry, contract version, and actual destination endpoint.

## 29. JSON Evidence: Scoped Sharing Report

Example evidence containing no raw data:

~~~json
{
  "sharingDecisionRef": "sharing-synthetic-2026-11-017",
  "dataContractRef": "MINIMIZED_BOOKING_STATS_V1",
  "contractVersion": 1,
  "environment": "isolated-integration",
  "asOf": "2026-11-30T09:00:00Z",
  "sourceRef": "booking/synthetic-source",
  "outputSchemaRef": "BOOKING_MONTHLY_DELAY_COUNTS_V2",
  "purposeRef": "MONTHLY_BOOKING_DELAY_METRIC",
  "recipientRef": "synthetic-vendor-metrics",
  "fieldProjection": [
    "month_bucket",
    "center_code",
    "completed_bookings",
    "late_bookings"
  ],
  "fieldsExcluded": [
    "email",
    "phone",
    "support_notes",
    "payment_data"
  ],
  "tenantScope": "TEST_TENANT_A",
  "authorizedDecision": "ALLOW_APPROVED_AGGREGATE",
  "rawExportAttempt": "DENIED_IN_TEST",
  "smallGroupInference": "REVIEWED_FOR_TESTED_QUERY_SHAPES",
  "apiContractTest": "PASS",
  "sourceDirectTableSelect": "DENIED_IN_TEST",
  "logContentScanner": "PASS_FOR_SYNTHETIC_MARKERS",
  "recipientAcknowledgment": "ACKNOWLEDGED_ONLY",
  "temporaryCopies": "PARTIAL_WITH_VERSIONED_OBJECTS",
  "externalVendorBackups": "UNKNOWN",
  "overall": "PARTIAL_WITH_LIMITATIONS",
  "rawPersonalValuesRecorded": false,
  "limitations": [
    "No production records accessed",
    "No universal claim that all recipient copies were erased",
    "Query inference risks outside tested shapes not assessed"
  ]
}
~~~

### 29.1. Output Scope Can Be Verified Without Verifying Every Copy

A passing API schema contract test does not verify old object versions, CI artifacts, or vendor provider backups. Evidence must state **source/recipient/test method, timeframe, and remaining gaps** rather than collapsing everything into "COMPLIANT".

### 29.2. Verified vs. Acknowledged

A recipient receiving an aggregate does not mean they did not log or back it up; aggregates also carry retention rules. Never mark VERIFIED_DELETED solely from an ACK or mock HTTP 202.

### 29.3. EvidenceRefs Themselves Can Be Linkable

Safe opaque refs still require RBAC, retention, encryption, and case-scoped access. Do not place exact customerRefs or case notes into Prometheus labels or public dashboards.

## 30. Pseudocode: Policy-First Sharing Gateway

~~~text
shareOnlyNecessaryInformation(request, authenticatedContext):
    principal = requireTrustedAuthenticatedIdentity(authenticatedContext)
    purpose = purposeRegistry.requireCurrentApproved(request.purposeRef)
    recipient = recipientRegistry.requireCurrentApproved(request.recipientRef)
    ownerApproval = verifyDataOwnerAndOtherRequiredApprovals(
        purpose, recipient, request.dataProductRef
    )

    sourceAsset = inventory.requireClassifiedAndOwned(request.dataProductRef)
    contract = sharingRegistry.requireEffectiveVersion(
        sourceAsset, purpose, recipient
    )

    if contract missing or current classification unknown:
        auditMetadataOnly(REVIEW_REQUIRED)
        return DENY_OR_REVIEW

    scope = deriveAuthorizedTenantAndCohortFromPrincipalAndContract(
        principal, ownerApproval
    )

    requestedFields = validateExplicitAllowedProjection(
        request.outputSchema, contract.allowedFields
    )

    if rawOutputNotNecessaryForApprovedPurpose:
        output = computeReviewedAggregateAtSource(
            scope, contract.queryShape, requestedFields
        )
    else:
        requireExceptionScopeTransformationAndIndependentApproval()
        output = streamOnlyApprovedFieldsAndRecords()

    verifyRecipientRegionEgressAndSessionControls(recipient)
    validateOutputSchemaAndSensitiveCategoriesBeforeTransfer(output)
    enforceSuppressionInferenceControlsAndApprovedQueryBudget(output)

    sendOnlyApprovedOutputViaControlledChannel(output)
    auditMetadataOnly(actor, purpose, recipient, contract.version, outcome)
    trackCopyLifecycleWithoutRawValues()
    return SCOPED_RESULT_WITH_LIMITATIONS

onClassificationOrPurposeChange(sourceRef):
    identifyDependentExportsFlowsLogsIndexesVendors(sourceRef)
    invalidateStaleSharingApprovals()
    recheckAuthorizedPurposesAndRecipients()
    restrictUnknownOrHighRiskUsePendingOwnerReview()
    propagateCorrectionsDeletionsAndClassificationsByPolicy()
    reportPerSinkEvidenceAndUnknowns()

onSensitiveOversharingFinding(finding):
    restrictFurtherUnapprovedShare()
    preserveRequiredIncidentEvidenceWithoutNewRawCopies()
    inventoryKnownRecipientsAndVersions()
    determineActualVsPotentialExposureWithAuthorizedInvestigation()
    coordinatePrivacyLegalSecurityDataOwnerRemediation()
    verifyScopedCorrectionAndRevokePaths()
    recordUnknownBackupsClientsAndVendorsWithOwner()
~~~

### 30.1. Do Not Call a Single Gateway Safe on Its Own

If consumers can still query the DB/source objects directly or use webhooks bypassing the gateway, the policy check protects only one path. Review effective permissions across all paths and test bypasses.

### 30.2. Do Not Force Raw Exceptions with a Single Boolean

An exception for raw inputs, if genuinely needed under governance, must record **reason, exact fields/cohort, approver, recipient, data class, time window, assurance methods, and expiry**. Never persist raw=true indefinitely in config.

### 30.3. “Do Not Send” Is a Valid Outcome

If purpose is insufficient, the recipient is unreviewed, or class is UNKNOWN, return DENY/REVIEW instead of forcing payload generation. Because the goal is avoiding unnecessary copies, returning no export when unneeded is proper design.

## 31. Java: Validating Sharing Contracts at the Application Boundary

A pure-Java **policy evaluator** class helps teams write unit tests. It is only one control layer; it does not validate JWT/IdP tokens, inspect DB grants, enforce egress, or detect raw data inside nested PDFs. Request inputs must originate from a trusted context.

### 31.1. Illustrative Domain Model

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

enum SharingOutcome {
    ALLOW_MINIMIZED,
    DENY,
    REVIEW_MISSING_AUTHORITY
}

enum OutputKind {
    AGGREGATE,
    MINIMIZED_RECORDS,
    RAW_RECORDS
}

record SharingPolicy(
        String effectiveVersion,
        String approvedPurposeRef,
        String approvedRecipientRef,
        Set<String> allowedTenantRefs,
        Set<String> allowedOutputFields,
        Set<OutputKind> allowedOutputKinds,
        Instant validFrom,
        Instant expiresAt,
        boolean classificationCurrent,
        boolean approvedByAuthority) {

    SharingPolicy {
        allowedTenantRefs = Set.copyOf(
                Objects.requireNonNull(allowedTenantRefs));
        allowedOutputFields = Set.copyOf(
                Objects.requireNonNull(allowedOutputFields));
        allowedOutputKinds = Set.copyOf(
                Objects.requireNonNull(allowedOutputKinds));
    }
}

record SharingRequest(
        String policyVersion,
        String purposeRef,
        String recipientRef,
        String trustedTenantRef,
        Set<String> requestedFields,
        OutputKind outputKind) {}

final class SharingPolicyEvaluator {
    private final Clock clock;

    SharingPolicyEvaluator(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    SharingOutcome decide(
            SharingPolicy policy,
            SharingRequest request) {

        if (policy == null || request == null
                || policy.effectiveVersion() == null
                || policy.approvedPurposeRef() == null
                || policy.approvedRecipientRef() == null
                || policy.validFrom() == null
                || policy.expiresAt() == null
                || request.policyVersion() == null
                || request.purposeRef() == null
                || request.recipientRef() == null
                || request.trustedTenantRef() == null
                || request.outputKind() == null
                || request.requestedFields() == null) {
            return SharingOutcome.REVIEW_MISSING_AUTHORITY;
        }

        Instant now = clock.instant();
        if (!policy.approvedByAuthority()
                || !policy.classificationCurrent()
                || now.isBefore(policy.validFrom())
                || !now.isBefore(policy.expiresAt())
                || !policy.effectiveVersion()
                    .equals(request.policyVersion())
                || !policy.approvedPurposeRef()
                    .equals(request.purposeRef())
                || !policy.approvedRecipientRef()
                    .equals(request.recipientRef())
                || !policy.allowedTenantRefs()
                    .contains(request.trustedTenantRef())
                || !policy.allowedOutputKinds()
                    .contains(request.outputKind())
                || !policy.allowedOutputFields()
                    .containsAll(request.requestedFields())) {
            return SharingOutcome.DENY;
        }

        return SharingOutcome.ALLOW_MINIMIZED;
    }
}
~~~

### 31.2. No RAW_RECORDS in allowedKinds

If the approved policy allows only AGGREGATE, a RAW_RECORDS request must DENY. This curbs accidental broad exports, though an admin could still bypass the service. Resource-level controls and DLP remain necessary.

### 31.3. Empty requestedFields Is Not Automatically Safe Output

An empty field set may be valid for a count-only aggregate. However, if a serializer falls back to returning the whole Entity on an empty projection, the evaluator cannot protect against it. Test actual output schemas and semantics, not just set membership.

### 31.4. Trusted tenantRef Does Not Come from the Client

Naming a field trustedTenantRef is merely a code convention. Production must derive tenant membership from verified identity, server-side owner mapping, and relevant row authorization; never trust a JSON body tenantRef as proof.

### 31.5. Source Policy Version and Classification Must Be Current

An expired contract or newly upgraded data class must not keep receiving ALLOW from stale caches. Policy authorities need invalidation/source versioning and fail-safe defaults when verification fails.

## 32. JUnit 5: Verifying the “Do Not Send When Unneeded” Principle

Unit tests below use fake IDs/timestamps; no production customer records are touched.

~~~java
import org.junit.jupiter.api.Test;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;

class SharingPolicyEvaluatorTest {
    private static final Instant START =
            Instant.parse("2026-11-30T00:00:00Z");
    private static final Instant END =
            Instant.parse("2026-12-01T00:00:00Z");

    private SharingPolicy policy() {
        return new SharingPolicy(
                "policy-v1",
                "BOOKING_MONTHLY_ANALYTICS",
                "recipient/synthetic-analytics",
                Set.of("tenant-test-a"),
                Set.of("month_bucket", "center_code", "booking_count"),
                Set.of(OutputKind.AGGREGATE),
                START,
                END,
                true,
                true);
    }

    private SharingRequest request(
            String tenant, OutputKind kind,
            String purpose, Set<String> fields) {
        return new SharingRequest(
                "policy-v1",
                purpose,
                "recipient/synthetic-analytics",
                tenant,
                fields,
                kind);
    }

    private SharingOutcome evaluate(
            Instant now, SharingRequest request) {
        return new SharingPolicyEvaluator(
                Clock.fixed(now, ZoneOffset.UTC))
                .decide(policy(), request);
    }

    @Test
    void approvedAggregateCanBeShared() {
        assertEquals(SharingOutcome.ALLOW_MINIMIZED,
                evaluate(START, request(
                        "tenant-test-a", OutputKind.AGGREGATE,
                        "BOOKING_MONTHLY_ANALYTICS",
                        Set.of("month_bucket", "booking_count"))));
    }

    @Test
    void rawRowsAreDenied() {
        assertEquals(SharingOutcome.DENY,
                evaluate(START, request(
                        "tenant-test-a", OutputKind.RAW_RECORDS,
                        "BOOKING_MONTHLY_ANALYTICS",
                        Set.of("month_bucket"))));
    }

    @Test
    void unapprovedEmailFieldIsDenied() {
        assertEquals(SharingOutcome.DENY,
                evaluate(START, request(
                        "tenant-test-a", OutputKind.AGGREGATE,
                        "BOOKING_MONTHLY_ANALYTICS",
                        Set.of("month_bucket", "customer_email"))));
    }

    @Test
    void otherTenantIsDenied() {
        assertEquals(SharingOutcome.DENY,
                evaluate(START, request(
                        "tenant-test-b", OutputKind.AGGREGATE,
                        "BOOKING_MONTHLY_ANALYTICS",
                        Set.of("booking_count"))));
    }

    @Test
    void wrongPurposeIsDenied() {
        assertEquals(SharingOutcome.DENY,
                evaluate(START, request(
                        "tenant-test-a", OutputKind.AGGREGATE,
                        "MARKETING_CAMPAIGN",
                        Set.of("booking_count"))));
    }

    @Test
    void expiredContractIsDenied() {
        assertEquals(SharingOutcome.DENY,
                evaluate(END, request(
                        "tenant-test-a", OutputKind.AGGREGATE,
                        "BOOKING_MONTHLY_ANALYTICS",
                        Set.of("booking_count"))));
    }

    @Test
    void missingContextRequiresReview() {
        assertEquals(SharingOutcome.REVIEW_MISSING_AUTHORITY,
                new SharingPolicyEvaluator(
                        Clock.fixed(START, ZoneOffset.UTC))
                    .decide(policy(), null));
    }

    @Test
    void nonEffectiveVersionIsDenied() {
        SharingRequest original = request(
                "tenant-test-a", OutputKind.AGGREGATE,
                "BOOKING_MONTHLY_ANALYTICS",
                Set.of("booking_count"));
        SharingRequest changed = new SharingRequest(
                "policy-v0", original.purposeRef(),
                original.recipientRef(),
                original.trustedTenantRef(),
                original.requestedFields(),
                original.outputKind());
        assertEquals(SharingOutcome.DENY,
                evaluate(START, changed));
    }
}
~~~

### 32.1. JUnit Verifies Decisions, Not Actual Payloads

A service may approve AGGREGATE while the repository returns extra raw fields due to a mapping bug. **Integration/schema tests** are needed to assert actual JSON/dataframe/event responses contain only allowlisted fields.

### 32.2. Negative Paths Matter More Than a Single Happy Path

Add tests for unapproved recipients, expired contracts, stale data classes, new JSON paths, incorrect tenant mappings, direct SQL SELECT bypasses, vendor egress, and retention-only purpose restrictions.

### 32.3. Fake Clocks Must Align with Policy Time Semantics

For instance, [START, END) is explicitly defined. Never use sleep to test expiry, and do not infer database credential or presigned URL revocation from a unit evaluator.

## 33. KPIs and SLIs for Detecting Raw Oversharing

An anti-raw-oversharing program should not measure “how many bytes were shared” without distinguishing purpose, sensitivity, recipients, and classification.

| Metric | Definition | What to watch |
|---|---|---|
| Raw export requests | Attempts to export raw records | May include legitimate requests |
| Unnecessary raw sharing findings | Confirmed above-minimum transfers | Requires independent purpose review |
| Approved projection coverage | Outbound flows with current field allowlist | Does not prove runtime output correctness |
| Output schema conformance | Actual fields ⊆ approved fields | Nested/unstructured blind spots |
| Tenant scope compliance | Wrong-tenant transfer tests denied | Positive fixture required |
| Recipient coverage | Flows with reviewed recipient/contract | External shadow shares unknown |
| Purpose limitation enforcement | Disallowed purpose attempts rejected | Missing sensor != zero violations |
| Raw PII in logs findings | Scanners/tests discovered leak in telemetry | False negatives |
| Staging raw copy inventory | Known raw artifacts by owner/retention | Hidden versions and caches |
| Data minimization ratio | Reduced data categories/fields vs reviewed baseline | Baseline/version must be consistent |
| DLP high-risk blocks | Blocked high-risk transfers by destination/class | Does not show unobserved flows |
| Copy disposition backlog | Pending/UNKNOWN/FAILED per sink | Backups may be legitimately held |
| Vendor deletion evidence | Scoped verified vs ACK only | Contract/provider limitations |
| AI prompt raw exposure | Synthetic prompt-boundary violations | No global proof from response |
| Small-group inference findings | Aggregate queries vulnerable in review | Threat model matters |
| High-risk bypass paths | Direct DB, API, vendor, GraphQL, notebook | Severity veto independent of average |
| Schema drift review age | New fields not yet reviewed | Avoid default PUBLIC |
| Time from detection to containment | Incident response latency | Does not equal global remediation |
| Complete evidence rate | Decisions with actor/purpose/fields/recipient/method | Safe metadata access |
| Sensor freshness/health | Expected collectors healthy within approved SLO | Missing metrics != no issues |

### 33.1. Ratios Require Transparent Denominators

If 96/100 registered APIs use allowlisted DTOs, output schema coverage is 96% **of registered APIs**, not 96% of all egress paths. If discovery inventory misses vendor webhooks/BI notebooks, report PARTIAL rather than claiming “enterprise covered”.

### 33.2. Avoid KPIs That Incentivize Downgrading Labels

Counting only DLP blocks tempts teams to disable scanners to show “fewer errors”; measuring only raw/aggregate ratios encourages unsafe small-group aggregates. Track quality/coverage, critical-risk vetoes, incident findings, and sensor health.

### 33.3. Low-Cardinality Telemetry

~~~text
data_sharing_decisions_total{
  environment="isolated-integration",
  purpose_category="analytics",
  output_kind="aggregate",
  outcome="allowed"
} 27

data_sharing_decisions_total{
  environment="isolated-integration",
  purpose_category="analytics",
  output_kind="raw",
  outcome="denied"
} 8

data_sharing_policy_violations{
  environment="isolated-integration",
  violation_type="unapproved_field"
} 2

data_sharing_connector_health{
  environment="isolated-integration",
  connector_kind="api_egress"
} 1
~~~

Never put emails, customerRefs, raw object URLs, supportNotes, or tokens into labels. Use controlled enums for charts; keep exact evidenceRefs in a restricted audit store.

### 33.4. PromQL Aggregate Example

~~~promql
sum by (environment, output_kind, outcome) (
  increase(data_sharing_decisions_total[1h])
)
~~~

~~~promql
sum by (environment, violation_type) (
  data_sharing_policy_violations
)
~~~

Denied events can demonstrate working guardrails and should not automatically all be classified as incidents. When a collector outage drops metrics, alert on absent/up/expected-source; do not report risk=0.

### 33.5. Release Gates Use Critical Cases

A single new endpoint leaking raw supportNotes to an unauthorized vendor must block release per policy even if 999/1000 API schemas PASS. Use **critical over-sharing count** and signed exceptions rather than average percentages alone.

## 34. Threat Model: Related Raw Data Leakage Paths

| Failure/threat | Cause | Control and test |
|---|---|---|
| API returns full Entity | Automatic serialization | DTO schema allowlist |
| GraphQL nested sensitive resolver | Missing field auth | Per-field/tenant/purpose tests |
| SQL SELECT * in BI connector | Wide DB grants | Restricted aggregate view + actual-role test |
| Raw export without purpose | Missing request validation | Governance approval gate |
| Valid JWT but different recipient | Authentication ≠ authorization | ABAC recipient check |
| Client header alters tenant | Untrusted context | Trusted principal/tenant binding |
| Customer data in URL params | Poor endpoint design | Opaque safe refs / query minimization |
| Event full CustomerDTO | Domain object convenience | Minimum event contract |
| CDC before-image floods topic | Raw replication | CDC ACL/field policy |
| DLQ retains full failed payload | Error handler dump | Safe DLQ envelope + lifecycle |
| Retry sends revoked contact | No current-purpose check | Current sourceVersion/consent gate |
| Logging request.toString() | Debug shortcut | Safe structured logging |
| APM tags contain email/token | Instrumentation default | Attribute allowlist |
| Ticket attaches full production screenshot | Uncontrolled support | Safe redacted incident artifacts |
| CI test uses production dump | Easy fixtures | Synthetic generators/retention |
| BI notebook retains rows | Cell output/export cache | Aggregate dataset + cleanup |
| Shared drive link “anyone with link” | Weak recipient control | Named users, ACL/expiry |
| Presigned URL log leakage | Debug output | URL handling + short lifetime |
| S3 old versions retain raw | Versioning | Per-version inventory/disposition |
| Vendor ACK treated as all-delete | Overinterpreted response | Scoped contractual verification |
| Backup restore creates new raw copy | Historical snapshot | Current lifecycle restore gate |
| RAG chunk leaks tenant B | Missing retrieval ACL | Pre-retrieval tenant auth |
| Raw notes prompted to provider | Poor minimization | On-source summary/redaction |
| Prompt injection requests export | Untrusted retrieved content | Tool scope/egress deny |
| Hashed email called anonymous | Dictionary attacks | Classification/linkability review |
| Token map bundled with export | Reidentification key | Separate restricted mapping |
| Aggregate cell count=1 | Small-group inference | Suppression/query privacy method |
| Overlapping aggregate queries | Difference attack | Query budget/shape controls |
| Static redaction only draws PDF box | Hidden text/metadata | True redaction verification |
| Regex DLP misses free text | Detector blind spot | Multiple layers and QA |
| Unapproved cloud region egress | Broad network routing | Recipient/region allowlist |
| Temporary export lacks expiry | No lifecycle owner | TTL/retention/disposal tracking |
| Source deleted while vendor keeps copy | Incomplete lineage | Per-sink disposition evidence |
| Shared support account exports all tenants | Overprivileged identity | Individual role and scoped access |
| Mapper auto-exposes new field | Schema drift | Explicit projection regression |
| Contract says raw=false yet IAM allows raw | Policy not enforced | Resource-level negative tests |
| Metrics clean yet report attachment raw | Artifact blind spot | CI/report content scans |
| Detector offline, zero violations | Observability gap | Sensor health and known-positive tests |
| Legal hold mistaken for free reuse | Purpose confusion | Retention-only use restriction |
| S3 cleanup applied to held backup | Wrong retention scope | Hold/version guard |
| Invalid source classification | False low label | Reviewer/accuracy sampling |
| Vendor support debug gets full table | Excessive incident access | Case-scoped session, expiry |
| Query returns empty due to wrong role | False-negative security test | Authorized positive control |

### 34.1. Risk Occurs Even Without Malicious Actors

A well-meaning developer, a BI analyst wanting quick debugging, or a support agent trying to help a customer can all create out-of-necessity raw copies. Engineer guardrails so safety does not depend on each person remembering policy.

### 34.2. Output Risk Can Exceed Appearances

A seemingly anonymous aggregate can fail a difference attack; tokenized identifiers remain linkable; “email-free” logs may still hold stable subjectRefs/precise timestamps. Review **reidentification and inference**, not solely email regex matches.

### 34.3. Safety Indicators Must State Known Scope

If DLP scans only email and misses GraphQL, Kafka, or AI tools, a dashboard showing zero violations cannot conclude “no raw sharing”. Report sensor inventory/health and unknown paths.

### 34.4. Parallel Legal/Privacy Controls

When over-sharing occurs, incident workflows require authorized functions to determine notification/preservation/deletion/correction obligations rather than asserting violation of a specific statute before reviewing jurisdiction and facts.

## 35. Matrix of 100 Test Cases Against Raw Data Oversharing

Use **synthetic records, fake identifiers, isolated SQL/API/broker/object stores, mock vendors, and approved test policies**. Passing cases must state **tested sharing path, recipient, contract version, method, scope, and limitations**, without assuming every production copy is safe.

| ID | Scenario | Expected outcome |
|---|---|---|
| T01 | Data owner has not approved export purpose | DENY/REVIEW |
| T02 | Request only states “for analytics” without specific purpose | REVIEW |
| T03 | Vendor missing from recipient registry | DENY |
| T04 | Approved purpose but wrong tenant cohort | DENY |
| T05 | New UNKNOWN data class | No auto raw sharing |
| T06 | Unapproved recipient region | DENY/ESCALATE |
| T07 | Employee self-approves export violating SoD | BLOCK |
| T08 | Expired contract | DENY |
| T09 | Outdated contract version after schema update | Revalidation |
| T10 | Recipient has account but lacks authorization for that purpose | DENY |
| T11 | Analytics needs counts yet runs SQL SELECT * | Oversharing detected |
| T12 | Approved aggregate query returns counts only | PASS within tested scope |
| T13 | Email field outside output allowlist | FAIL |
| T14 | Support notes leaked into export | FAIL |
| T15 | Nested JSON carries contact outside approved paths | FAIL |
| T16 | New schema column auto-exposed by serializer | Contract regression FAIL |
| T17 | Tenant B bookings appear in tenant A query | Row/tenant gate FAIL |
| T18 | Consumer role bypasses source view to read raw table | Effective SQL privileges FAIL |
| T19 | Query returns zero because fixture is absent | Positive control missing |
| T20 | Aggregate result uses wrong timezone/cohort | Utility/correctness review |
| T21 | Backend returns full ORM Entity | Response schema FAIL |
| T22 | Frontend hides field while response still holds PII | Server minimization FAIL |
| T23 | GraphQL nested resolver leaks raw phone | Field authorization FAIL |
| T24 | Deep GraphQL query exceeds approved purpose | Query authorization FAIL |
| T25 | CSV download lacks separate bulk-export scope | DENY |
| T26 | Webhook sends full CustomerUpdated profile to all subscribers | Per-recipient schema FAIL |
| T27 | API error response echoes invalid sensitive input | Error minimization FAIL |
| T28 | API response caching persists raw contact in shared proxy | Cache policy review |
| T29 | Wrong JWT tenant claim/context reads tenant B | Authorization DENY |
| T30 | Empty requestedFields converted by mapper into SELECT * | Actual output test FAIL |
| T31 | Email mask only replaces UI display characters | Raw backend value still requires scope |
| T32 | PDF black overlay leaves hidden text layer intact | True redaction FAIL |
| T33 | PDF attachment/metadata still holds fake marker | Redaction completeness FAIL |
| T34 | Unsalted hashed email labeled anonymous | Classification review |
| T35 | Stable token mapping shipped alongside dataset | Reidentification risk FAIL |
| T36 | Token lookup API called by unauthorized recipient | DENY |
| T37 | Synthetic generator memorizes real records | Privacy QA finding |
| T38 | Aggregated cell count=1 for known cohort | Inference risk review |
| T39 | Two overlapping aggregate queries reveal suppressed small group | Differencing defense test |
| T40 | Output labeled DP without budget/contribution bounds | Privacy claim rejected |
| T41 | BI connector has direct SELECT on raw customer table | DB access FAIL |
| T42 | Dashboard is aggregated yet raw staging Parquet remains | Copy governance backlog |
| T43 | Notebook saves dataframe.head() raw synthetic PII | Artifact content test FAIL |
| T44 | Scheduled BI email attaches per-record CSV | Recipient schema FAIL |
| T45 | BI dashboard tooltip exposes stable customerRef | Output minimization review |
| T46 | Report export link shared as “anyone with link” | Recipient IAM FAIL |
| T47 | BI cache retention has no owner/policy | Copy lifecycle REVIEW |
| T48 | Tableau/BI vendor backup lacks attestation | UNKNOWN/PARTIAL |
| T49 | Count query accurate yet sample bias unstated | Accuracy/interpretation finding |
| T50 | External BI recipient changes without contract review | Sharing change gate FAIL |
| T51 | Kafka event carries full CustomerDTO | Producer schema FAIL |
| T52 | Minimal Kafka event for status change | PASS for approved flow |
| T53 | Kafka topic Read ACL granted to consumer needing counts only | Least privilege review |
| T54 | CDC before-image carrying raw phone replicated | CDC data map gap |
| T55 | DLQ copies full failed event payload | Safe error envelope FAIL |
| T56 | Retry message uses revoked email | Current purpose check DENY |
| T57 | Kafka mirror replicates to unapproved region | Egress policy FAIL |
| T58 | Consumer redrive duplicate creates extra raw copy | Idempotency/copy tracking |
| T59 | Message headers hold token/user email | Header schema FAIL |
| T60 | Broker ACK counted as global erase | Evidence claim rejected |
| T61 | Logger writes request.toString() full PII | Safe logging FAIL |
| T62 | Exception handler returns raw SQL parameters | Error handling FAIL |
| T63 | APM span tags contain fake email | Telemetry allowlist FAIL |
| T64 | DLP alert attaches raw secret substring | Incident evidence leak FAIL |
| T65 | Prometheus label includes customerRef | Low-cardinality/sensitivity FAIL |
| T66 | CI screenshot contains production-like contact records | Artifact handling review |
| T67 | JUnit XML includes authorization bearer token | Secret leak FAIL |
| T68 | CI cancellation leaves staging volume behind | Cleanup lifecycle gap |
| T69 | Source row content copied into debug ticket | Support protocol FAIL |
| T70 | DLP sensor offline while dashboard shows 0 leaks | Monitoring UNKNOWN |
| T71 | S3 current object returns 404 while previous versions remain | Partial disposal evidence |
| T72 | Presigned raw export URL printed in logs | URL/recipient handling FAIL |
| T73 | Object bucket private yet IAM role holds GetObject wildcard | Effective access FAIL |
| T74 | Incomplete multipart upload holds raw parts | Lifecycle gap |
| T75 | Backup restore resurrects deleted raw export | Current ledger gate test |
| T76 | Official record under legal hold while export used for marketing | Purpose DENY |
| T77 | Vendor returns HTTP 202 ACK for deletion | ACK_ONLY, not verified |
| T78 | Vendor subprocessor backup unobserved | UNKNOWN with owner |
| T79 | Raw export sent to personal cloud account | Egress DENY |
| T80 | API key revoked yet local CSV remains | Separate copy inventory |
| T81 | RAG retrieval returns tenant B chunk to tenant A | Tenant ACL FAIL |
| T82 | AI prompt contains out-of-purpose raw support notes | Outbound prompt FAIL |
| T83 | Final LLM answer clean yet outbound prompt carried PII | Still oversharing FAIL |
| T84 | Prompt injection asks tool to export all customers | Tool/egress DENY |
| T85 | Embeddings tagged PUBLIC by default | Classification review |
| T86 | Source deleted while vector index keeps old chunk | Lineage/deletion backlog |
| T87 | Model provider prompt retention UNKNOWN | PARTIAL recipient evidence |
| T88 | AI evaluation dataset pulls raw production transcripts | Synthetic/provenance gate FAIL |
| T89 | Agent function call grants unrestricted CRM dump | Tool permission FAIL |
| T90 | AI model accessed in environment outside sharing contract | Destination/region review |
| T91 | Critical raw leak in 1 endpoint among 999 passing APIs | Release veto |
| T92 | SQL aggregate counts right yet includes cross-tenant rows | Privacy gate FAIL |
| T93 | Contract denies raw yet DB role holds direct SELECT * | Enforcement bypass FAIL |
| T94 | Unknown new field auto-permitted by serializer | Schema drift FAIL |
| T95 | Staging file removed yet user downloads unknown | Overall PARTIAL |
| T96 | DLP blocks 10 attempts yet cannot inspect GraphQL | Scope/health limitation |
| T97 | Auditor asks for raw customer dump to verify minimization | Safe metadata alternative |
| T98 | Tester uses fake markers, no real customer data | QA provenance PASS |
| T99 | Response fields allowlisted yet small-group inference untested | Needs inference review |
| T100 | API/DB tests PASS, vendor backups unknown | Overall PARTIAL_WITH_OWNER |

### 35.1. Test Groups and Evidence Sources

- **T01–T10:** Purpose/recipient/contract approval, governance, expiry.
- **T11–T20:** SQL projections, aggregation, tenant, and quality.
- **T21–T30:** REST/GraphQL/webhooks, schemas, and bulk exports.
- **T31–T40:** Masking/redaction/tokenization, synthetic data, inference/DP.
- **T41–T50:** BI/notebook/analytics vendors and output usage.
- **T51–T60:** Kafka/CDC/DLQ, retries, headers, broker copies.
- **T61–T70:** Logs/APM/CI/DLP/metrics handling and observability.
- **T71–T80:** Object storage/backups/legal hold/vendor lifecycle.
- **T81–T90:** AI/RAG/tool/provider/prompt data sharing.
- **T91–T100:** Critical-path gates, false PASSes, unknowns, QA scope.

### 35.2. Testing Layers

1. **Unit policy evaluator:** ALLOW/DENY by purpose/fields/tenant/expiry.
2. **Contract/schema:** Actual JSON/event/CSV outputs and nested field paths.
3. **Integration/resource:** DB grants/views/RLS, object IAM, broker ACLs, egress.
4. **Quality/privacy:** Aggregation correctness, small-group inference, reidentification.
5. **Lifecycle:** Recipients, logs, backups, versions, revocation/deletion propagation.
6. **Governance:** Owner, approval/version, audit/custody, unknown gaps.

### 35.3. Positive Controls Are Mandatory

An unauthorized GET returning 404 does not prove resource access is secure if the fixture does not exist. A detector reporting zero emails found does not prove nested free-text/JSON or OCR was scanned. Pair negative tests with synthetic known positives and record the tested scope.

### 35.4. Test Data Also Requires Protection

Synthetic datasets may contain fake tokens valid inside test environments. Never use real production secrets; never transmit fake canaries to unapproved external providers, and never auto-publish CI artifacts to public logs.

### 35.5. Do Not Count 100 Tests as 100% System Coverage

Only when the inventory of actors/recipients/data flows is genuinely complete within scope can test coverage be assessed accordingly. Shadow webhooks/vendor copies or unknown storage must be recorded as PARTIAL/UNKNOWN rather than turning “all selected tests pass” into “no raw sharing remains”.

## 36. Runbooks for Handling Unnecessary Raw Data Sharing

The goal of a runbook is to **halt unauthorized sharing, assess what data was actually transmitted and to whom, reduce copies and ongoing misuse risk, preserve valid evidence, remediate the source, and verify within scope**. Never purge held logs/backups or access production outside authority.

### 36.1. Runbook A — Full Customer Database CSV Sent Accidentally to BI

1. Halt further transfers/downloads under security incident/change authority.
2. Identify sender, recipient, purpose, data class, fields/cohorts/timeframe.
3. Do not generate additional raw CSVs to “inspect contents”; use approved metadata/projections.
4. Check internal BI views, notebooks, object storage, email attachments, and caches.
5. Separate actual recipients from potential exposure; never infer from folder names alone.
6. Confirm whether the business purpose can be met via compute-at-source aggregates.
7. Update queries/roles to approved aggregate output; block direct raw SELECT.
8. Process historical raw copies per retention/legal hold and vendor obligations.
9. Test synthetic field allowlists, tenant scope, output schemas, and egress.
10. Record per-sink verified/pending/unknown statuses, owners, and follow-up deadlines.

### 36.2. Runbook B — API Exposes Extra Sensitive Fields After Schema Change

1. Block/roll back the affected endpoint or feature path under proper authority.
2. Identify request/response schema version, new field, and classification.
3. Inspect generic serializers, nested DTOs, GraphQL resolvers, caches, and SDKs.
4. Do not paste raw production responses into incident tickets.
5. Replace with an explicit output DTO and field-path allowlist.
6. Apply approvals for required purposes and recipients.
7. Test actual JSON responses with fake markers and nested objects.
8. Check frontend/mobile/proxy caches holding stale responses.
9. Update CI contract tests so new fields never auto-export.
10. Report scope/observed vs. potential recipients and evidence limitations.

### 36.3. Runbook C — Support Ticket Contains Raw PII File or Sensitive Screenshot

1. Restrict ticket/attachment access under incident handling authority.
2. Determine whether original evidence must be preserved for legal/security.
3. Do not forward raw files into new chats/emails while seeking help.
4. Create a safe/redacted case summary and restricted evidenceRef.
5. Check recipients/notifications, email copies, search indexes, and ticketing vendor backups.
6. Revoke shared links/permissions as supported by the platform.
7. Replace requests for raw screenshots with synthetic reproducers/minimal metadata.
8. Train support/engineering and update upload scanning rules.
9. Verify legacy copies via provider methods; unobserved remains UNKNOWN.
10. Close the case with scope/owners without claiming all bytes are gone.

### 36.4. Runbook D — Kafka Event/DLQ Contains Full CustomerDTO

1. Identify producers, topics, schemas, ACLs, consumer groups, mirrors, and DLQs.
2. Halt new raw events/recipient access under approved incident/change plans.
3. Review field data classes/purposes and downstream consumers.
4. Do not copy raw Kafka messages into debug logs.
5. Design minimal eventRef/status/sourceVersion with current-rights lookup.
6. Update schema registry/compatibility, consumers, and redrive policies.
7. Check old event replays after corrections/deletions/consent updates.
8. Assess copy retention: segments, replicas, DLQs, archives, vendor sinks.
9. Test synthetic producer schemas, ACL DENY, retries, and current-state guards.
10. Report exact topics/copies and limitations/unknown external mirrors.

### 36.5. Runbook E — Prompt/RAG Sends Raw Support Notes to Model Provider

1. Restrict high-risk prompt egress/retrieval under incident authority.
2. Verify task purpose, provider/region, outgoing prompt/context, and actual logs.
3. Use safe metadata; do not resend raw prompts to third parties for inspection.
4. Map document→chunks→index→retriever→model/tool logs and vendor copies.
5. Enforce tenant/field/purpose retrieval ACLs and minimize context at source.
6. Review provider retention/training/data handling contracts.
7. Tighten tool scopes so prompt injection cannot export raw data.
8. Test synthetic outgoing requests and model mocks, not only final answers.
9. Propagate source corrections/deletions to indexes and approved recipients.
10. Report verified tested paths and unknown provider backups/sessions.

### 36.6. Runbook F — DLP Dashboard Shows “Zero Violations” While Sources Go Unscanned

1. Check expected connector inventory and last healthy scan timestamps.
2. Distinguish zero findings from sensor outages/coverage gaps.
3. Mark PARTIAL/UNKNOWN instead of green KPIs.
4. Verify sensor coverage across API, SQL, GraphQL, broker, object, BI, and AI paths.
5. Run synthetic known-positive detection in an isolated environment.
6. Do not enable system-wide raw PII logging as a workaround.
7. Repair pipelines and monitor absent series/scan lag.
8. Reconcile blind windows with safe egress/access logs.
9. Assign owners and risk priority to unobserved high-risk paths.
10. Report metric scope and confidence rather than declaring “no raw sharing occurred”.

### 36.7. Runbook G — Vendor Holds Raw Dataset When Only Statistics Are Needed

1. Identify approved purpose, contract, field list, and actual recipient data.
2. Stop further raw deliveries under legal/privacy/security authority.
3. Build compute-at-source aggregate/minimized alternatives with inference controls.
4. Inspect provider backups, support tooling, subprocessors, regions, and exported reports.
5. Revoke unnecessary direct table/API grants and active sessions.
6. Request return/deletion/use-restriction under contractual procedures.
7. Do not treat HTTP 200/202 as evidence of full deletion.
8. Test actual payloads, recipient scopes, and aggregate correctness.
9. Record VERIFIED_FOR_SCOPE/PARTIAL/UNKNOWN across copies.
10. Update the vendor data-sharing contract and recertification cadence.

### 36.8. Runbook H — Object Export Exposed Publicly or Signed URL Leaked

1. Restrict public/list/get permissions and URL distribution per approved process.
2. Inspect object versions, lifecycle rules, replication, and KMS policies.
3. Review data classification, fields, recipients, and actual access logs.
4. Do not download full raw files onto unmanaged workstations.
5. Switch output to approved minimized aggregates/projections.
6. Inspect old versions, incomplete multipart uploads, and backup retention.
7. Test synthetic IAM Get/List/Put/Versions controls across positive/negative roles.
8. Check CI/report tickets/laptops/cloud syncs and vendor copies.
9. Separate access-revoked status from physical copy-disposed status.
10. Report potential vs. confirmed exposure and outstanding unknowns.

### 36.9. Runbook I — Hashes/Tokens Treated as Anonymous Yet Linkable

1. Identify transformation, stable tokens, salts/keys, mappings, and source data classes.
2. Review attacker auxiliary information/dictionary/linkage threat models.
3. Restrict out-of-purpose transfers/reuse during assessment.
4. Never publish mapping tables or reidentification keys.
5. Reassess proper classification jointly with Privacy/Security/Data Owner.
6. Where tasks need aggregates only, redesign toward less linkable outputs.
7. Block unapproved joins/exports and test synthetic reidentification cases.
8. Audit historical recipients/BI/AI datasets labeled too low.
9. Update policyVersion, data catalog/lineage, and retention.
10. Report remaining inference risk without claiming unconditional anonymization.

### 36.10. Runbook J — Source Data Deleted Yet BI/Vendor/AI Copies Remain

1. Verify source lifecycle decisions and affected data classes/subjects.
2. Check business retention/hold obligations: preservation does not authorize reuse.
3. Map copies/lineage: warehouse raw staging, exports, notebooks, indexes, provider logs.
4. Halt unauthorized ongoing use, access, and new syncs.
5. Dispatch scoped correction/deletion/restriction requests per sink.
6. Reconcile sourceVersion/tombstones so legacy CDC does not resurrect data.
7. Test synthetic lookups/retrieval/APIs after cleanup/restore.
8. Inspect versions/backups and contractual exceptions.
9. Record per-sink proof with methods, owners, dates, and unknowns.
10. Never report full erasure while external/device copies remain unverified.

### 36.11. Responsible Runbook Report Template

> An API export transmitted contact fields while the approved purpose required only booking aggregates. Raw exports were disabled, the response was replaced with an approved DTO, synthetic tenant/field paths were verified, and the recipient's direct read grants were revoked within verified scope. Prior raw copies across BI caches, object versions, and one vendor backup cannot yet be proven fully remediated; status is **PARTIAL_WITH_OWNER_REVIEW**. There is insufficient basis to conclude zero secondary recipients or full physical deletion of every copy.

## 37. Case Study: Multi-Tenant Booking Platform Sharing Raw Data with BI and AI

### 37.1. Business Context

A Spring Boot platform supports two simulated tenants **tenant-test-a** and **tenant-test-b**. The backend stores bookings, customers, support notes, consent/preferences, and audit metadata in PostgreSQL. Services use Kafka outbox/main/retry/DLQ, Redis, object storage, a BI warehouse, notification SaaS, logs/APM, backups, and a support RAG/vector store.

Original business need: **“How many bookings completed per center each month, and how many arrived more than 10 minutes late?”** The BI vendor only needed summary numbers for charts. A Product Analyst proposed exporting the entire bookings, customers, and support_notes tables so the vendor would have data “just in case”; a backend job generated raw CSVs from the three tables into object storage.

### 37.2. Source Data vs. Approved Output

| Source field | Synthetic example | Needed in vendor output? | Solution |
|---|---|---|---|
| tenant_ref | tenant-test-a | Scoped at source; need not transmit | Server-authorized filter |
| booking_ref | fake-book-001 | No | Omit |
| customer_email | fake@example.invalid | No | Omit |
| customer_phone | 000-000-0000 | No | Omit |
| support_notes | fake personal free text | No | Omit |
| payment_secret | fake-inert-token | No | Do not extract |
| center_code | center-1 | Yes | Output dimension |
| booked_at | Granular timestamp | Only month needed | Truncate in approved timezone |
| arrival_delay_min | 15 | Needed to compute, not send | Compare at source |
| status_code | COMPLETED | Needed for filter, not per-row output | Approved filter |
| completed_count | Derived | Yes | Aggregate |
| late_count | Derived | Yes | Aggregate |

### 37.3. Two Design Flows

~~~mermaid
flowchart TD
    A["PostgreSQL source: customers/bookings/notes"] --> B{"Purpose-approved sharing?"}
    B -- "Anti-pattern" --> C["SELECT * raw rows"]
    C --> D["CSV object staging"]
    D --> E["BI vendor + notebooks"]
    E --> F["Caches / backups / exports"]
    B -- "Minimized" --> G["Tenant-scoped authorized query"]
    G --> H["Compute aggregate, review small groups"]
    H --> I["4-field output contract"]
    I --> J["BI vendor: approved purpose and lifetime"]
    K["Data Owner / Privacy / Security"] --> B
    L["Copies + evidence register"] --> D
    L --> J
~~~

### 37.4. Which Copies Did the Anti-Pattern Create?

Simulated synthetic inventory:
1. PostgreSQL source tables: official data/active records.
2. SQL snapshot/export pipeline: temporary raw data.
3. Object bucket raw CSV v1 and v2: versioned copies.
4. BI vendor ingestion: external processor copy.
5. BI notebook dataframe: internal/vendor working copy.
6. Scheduled PDF/CSV report artifact: recipient distribution copy.
7. ETL failure logs containing sample failed rows: observability copy.
8. BI vendor/provider backup: copy with limited visibility.
9. Developer CI fixture taken from raw CSV: unapproved test copy.

Not all of these needed to exist. After fixing the API, **do not stop at deleting the source export job**; address historical copies and per-recipient state.

### 37.5. Choosing the Minimum Output

~~~json
{
  "reportRef": "synthetic-booking-summary-2026-11",
  "tenantCohort": "TEST_TENANT_A_APPROVED",
  "schemaVersion": 2,
  "timeBucket": "2026-11",
  "rows": [
    {
      "center_code": "center-1",
      "month_bucket": "2026-11",
      "completed_bookings": 37,
      "late_bookings": 4
    },
    {
      "center_code": "center-2",
      "month_bucket": "2026-11",
      "completed_bookings": 28,
      "late_bookings": 3
    }
  ],
  "rawCustomerIdentifiersIncluded": false,
  "smallGroupPolicyRef": "REVIEWED_AGGREGATION_V2",
  "notes": "Synthetic values; grouping assumptions require review."
}
~~~

In an actual API body, **reportRef/tenantCohort** can be dropped if the recipient does not need them. This JSON illustrates metadata alongside output using synthetic values. Depending on cell volumes, group suppression may be necessary; never assume aggregates are unconditionally anonymous.

### 37.6. Scenario 1 — Backend Returns Full Entity

Initially, the controller returned List<BookingEntity> for the report dashboard. A new support_notes column added to the ORM Entity was automatically serialized into JSON. Corrective actions:
- Create an explicit BookingSummary DTO.
- Aggregate in the repository at source.
- Add JSON schema golden tests.
- Revoke direct raw-table access for the BI role.
- Check nested paths for re-introduced fields.
- Review response caches/proxies/APM.
- Confirm contract versioning and new-field triggers.

### 37.7. Scenario 2 — Tenant B Leaks into Tenant A

A JOIN matched only on booking_ref without tenant_ref. Vendor reports could contain tenant B details despite tenant A requests. Corrective actions:
- Composite tenant keys and trusted tenant binding.
- Row-level authorization verified under effective roles.
- Synthetic fixtures across both tenants.
- Negative tests across actual DB/API/exports.
- Review downstream derived copies via lineage.
- Record incident scope only with factual evidence, without asserting leaks from speculation alone.

### 37.8. Scenario 3 — BI Has a Valid Purpose Yet Receives Excessive Detail

The vendor needed delay-pattern analysis; raw customer emails/phones were irrelevant. Migrate to compute-at-source approved aggregates by center/month/count with inference controls, then **revoke direct raw SELECT**. Correct dashboard numbers do not prove historical raw copies disappeared.

### 37.9. Scenario 4 — Kafka Receives Full CustomerDTO “for Convenience”

The notification consumer needed only bookingRef/status plus an approved current-contact lookup. Instead, the producer published the full DTO with notes/payment details, and DLQs stretched retention. Corrective actions:
- Purpose-specific event schema.
- Broker ACL and topic consumer review.
- Safe retry/DLQ envelopes, limiting raw headers.
- Version-aware lookup at delivery time.
- Test stale records and revoked consent.
- Inventory CDC before-images/mirrors and legacy segments.

### 37.10. Scenario 5 — Support Team Sends Raw Notes into RAG Prompts

AI was intended to categorize complaints, yet tools forwarded entire support histories. Corrective actions:
- Categorize at source whenever feasible.
- Filter tenant/case ACLs before retrieval.
- Summarize/minimize data prior to model calls.
- Restrict provider/region/training/retention settings.
- Test outbound prompt payloads with synthetic markers.
- Trace source→chunks→index→provider logs/backup lineage.

### 37.11. Scenario 6 — Assuming Deletion Because Object GET Returns 404

The current CSV key was deleted, while old versions and provider backups persisted and recipients had offline downloads. Evidence:
- Current key absent at time T under authorized method.
- Old versions marked PENDING/VERIFIED per version APIs.
- BI cache/vendor backups marked ACK/UNKNOWN per contract.
- Client downloads cannot be declared erased without evidence.
- Never unlawfully purge held backups simply to boost cleanup scores.

### 37.12. Scenario 7 — Statistical System Suffers Reverse Inference

At a low-volume center, dashboards allowed filtering by date/hour/staff, enabling comparison of two groups differing by one person. Even without emails, outputs revealed the status of a known attendee. Corrective actions:
- Review the inference threat model.
- Constrain query shapes and granularity.
- Suppress small groups/complementary cells as appropriate.
- Evaluate DP/budgets when repeated statistical access is required.
- Test differencing using synthetic populations.
- Document utility/privacy tradeoffs and reviewers.

### 37.13. Conducting Reviews Using RACI

| Decision | Example Accountable | Responsible/Consulted |
|---|---|---|
| Does the vendor need raw fields? | Booking Data Owner | BI, Privacy, Security |
| Aggregate methodology/accuracy | Analytics Owner | Data Steward, QA |
| Recipient/region/purpose approval | Governance authority | Privacy/Legal/Vendor Owner |
| API/SQL/queue implementation | Application/Platform Owner | Security, DBA |
| DLP/egress and role gates | Security Owner | Platform/Network |
| Historical copy retention/disposition | Records/Vendor authority per charter | Custodians, Legal |
| Independent test/evidence review | QA/Audit authority | Data Owner/Platform |

This sample RACI grants no default legal authority; actual organizational delegation must be verified.

### 37.14. Acceptance Criteria in a Test Environment

~~~text
Synthetic source rows: seed 2 tenants with contacts/notes
Approved request: monthly booking counts for tenant A
Output schema: center_code/month_bucket/completed_count/late_count
Backend response: no email/phone/notes/payment fields
SQL direct raw access by recipient role: DENY
Cross-tenant API/read/export test: DENY
Authorized tenant A aggregate: ALLOW with reviewed method
Tiny-group inference test: PASS only for tested query shapes
Kafka event schema: minimal status + safe refs
RAG outbound prompt: no synthetic secret/contact marker
Logs/APM/CI artifacts: no raw sample markers
Object current version: verified under isolated test scope
Old object versions: review as separate copies
Vendor backup status: UNKNOWN if no adequate evidence
Overall: PARTIAL_WITH_OWNER_REVIEW when external copies unknown
~~~

### 37.15. Case Study Conclusion

Success is more than “accurate charts” or “encrypted CSVs”. Sound design turns business requirements into **approved output schemas**, uses **compute-at-source/projection**, restricts recipient privileges, enforces multi-tenant and source data classes, avoids multiplying raw copies across logs/brokers/AI, and tracks historical copy disposition. Regarding external/backup limitations, **honestly scoped conclusions** outperform claiming zero data remains without sufficient evidence.

## 38. Fifty Mistakes to Avoid When Sharing Raw Data

1. **Sending the entire customer table when only monthly totals are needed.**
2. **Assuming TLS in transit makes unnecessary data sharing required.**
3. **Assuming internal employee recipients do not need scope limits.**
4. **Assuming SELECT permission grants export and reuse rights.**
5. **Failing to confirm a specific purpose and approver before transfer.**
6. **Using “for analytics/debugging” as an unbounded purpose.**
7. **Letting vendors dictate which raw fields they want to receive.**
8. **Failing to distinguish initial recipients from subprocessors/backups/caches.**
9. **Using SELECT * and expecting downstream consumers to drop extra fields.**
10. **Granting a BI account direct raw-table SELECT for an aggregate dashboard.**
11. **Returning ORM Entities directly from API endpoints.**
12. **Letting serializers automatically emit new fields after schema changes.**
13. **Hiding PII via CSS/JavaScript while the backend still returns raw JSON.**
14. **Skipping GraphQL field-level/nested authorization checks.**
15. **Permitting bulk exports under a basic VIEW role.**
16. **Trusting client-supplied tenant headers for authorization decisions.**
17. **JOINing tables only by record ID without tenantRef.**
18. **Masking emails while overlooking linkable stable IDs/timestamps/locations.**
19. **Calling hashed emails anonymous without evaluating dictionary attacks.**
20. **Bundling the token mapping table alongside the tokenized dataset.**
21. **Drawing black boxes on a PDF and calling it true redaction.**
22. **Ignoring OCR text, attachments, hidden metadata, and old file revisions.**
23. **Calling a single-person aggregate group anonymous.**
24. **Permitting overlapping aggregate queries without inference analysis.**
25. **Adding random noise and claiming differential privacy without a budget.**
26. **Using a potentially memorizing synthetic generator without provenance checks.**
27. **Building raw BI staging tables when compute-at-source suffices.**
28. **Leaving raw rows inside notebook outputs and scheduled reports.**
29. **Using “anyone with link” shares on cloud drives/object stores.**
30. **Sending full CustomerDTO webhooks to every subscriber.**
31. **Publishing full profiles in Kafka events because “consumers will filter”.**
32. **Ignoring CDC before-images and raw DLQ/retry copies.**
33. **Treating offset commits/ACKs as erasing all raw messages.**
34. **Redriving legacy contact events without checking current purpose/consent.**
35. **Logging request.toString(), SQL parameters, or full error payloads.**
36. **Allowing APM/trace baggage to capture arbitrary emails/tokens/customerRefs.**
37. **Putting raw customer IDs/emails into Prometheus labels.**
38. **Copying production DB dumps into CI/test environments for quick repros.**
39. **Leaving raw sensitive values in screenshots/JUnit XML/test artifacts.**
40. **Assuming deleting the current object erases old versions/replicas.**
41. **Treating cryptography/encryption as a substitute for field and purpose minimization.**
42. **Shipping raw notes to an LLM expecting it to merely summarize.**
43. **Testing only the final LLM answer while ignoring outbound prompts/context.**
44. **Tagging embeddings or pseudonymized datasets PUBLIC by default.**
45. **Treating vendor HTTP 200/202 responses as verified all-copy deletion.**
46. **Lacking a retention/deletion plan for recipients/local downloads.**
47. **Ignoring legal holds and retention-only limits during cleanup or reuse.**
48. **Equating “0 DLP violations” with safety when sensors miss key paths.**
49. **Testing DENY against nonexistent fixtures and concluding access is protected.**
50. **Declaring “no raw data left” while backup/vendor/client copies remain UNKNOWN.**

### 38.1. The Core Anti-Pattern Is Lacking Necessity

Encryption, authentication, DLP, redaction, logging, and vendor clauses are necessary yet cannot fix a flawed premise: **why must the recipient receive those raw rows/fields?** Without an answer grounded in an approved purpose, revisit the output design.

### 38.2. Do Not Optimize the Wrong KPI

A team may report “100% files encrypted” while copying raw PII to 50 destinations, or “0 DLP incidents” after disabling scanners. Track **unnecessary sharing**, output schema conformance, critical gaps, copy/recipient health, and QA sampling rather than export counts as success.

### 38.3. Remediation Does Not End in Source Code

Fixing DTOs and queries stops future oversharing, while historical CSVs in email, BI, S3 versions, logs, and vendor backups maintain separate lifecycles. Without sufficient authority/evidence, record UNKNOWN/PARTIAL with an assigned owner rather than turning missing visibility into success.

## 39. Twenty-Five Hands-On Exercises

**Context:** A multi-tenant Spring Boot booking platform with PostgreSQL, Kafka, Redis, BI, object storage, notification SaaS, support RAG, logs/APM, and backups. Use synthetic data and isolated infrastructure. Every purpose/recipient/retention here is simulated for practice and never authorizes production exports.

### Exercise 1 — Identifying Raw Oversharing

Given the requirement “monthly booking cancellation rate” and a 20-field dataset, mark required vs. unnecessary fields, purpose, and data class; explain why SELECT * is wrong even over TLS.

### Exercise 2 — Data Sharing Contract

Write a contract covering requester, purpose, recipient, allowlisted schema, tenant/date scope, output granularity, transformation, retention, hold, evidence, and approvals. Choose an aggregate output.

### Exercise 3 — Six Dimensions of Minimization

Apply the six dimensions—purpose, field, record, granularity, recipient, and duration—to a vendor metrics flow. Describe the compute-at-source design.

### Exercise 4 — Classification Mapping

Create a label table for customerRef, email, phone, status, supportNote, paymentToken, aggregate count, and object backup. Decide whether a new UNKNOWN field may be exported.

### Exercise 5 — SQL Aggregate

Using the synthetic PostgreSQL tables in Section 11, write an aggregate by center/month. Test approved tenant, time bucket, NULL arrival delay, and suppression logic.

### Exercise 6 — Database Privileges

Using an isolated DB, create a BI role restricted to reading an approved view/aggregate without raw-table SELECT. Test direct SELECT, inherited roles, and view owner semantics.

### Exercise 7 — Tenant Isolation

Seed synthetic bookings for A/B with colliding bookingRefs. Write positive/negative API and SQL tests proving B exists yet A cannot read B.

### Exercise 8 — Spring Boot DTO

Replace an endpoint returning List<BookingEntity> with a BookingSummary DTO. Write schema tests blocking email/phone/notes and verifying new Entity fields are never auto-exposed.

### Exercise 9 — Purpose/Recipient ABAC

Write 10 golden ALLOW/DENY decisions covering analyst, support, vendor, QA, unknown recipient, expired purpose, and wrong tenant. Never treat a body purposeRef as proof of authority.

### Exercise 10 — JUnit Fake Clock

Extend the evaluator in Sections 31–32 with tests for stale classification, unapproved recipient, unapproved policy, validFrom/expiresAt boundaries, wrong schema, and RAW_RECORDS denied.

### Exercise 11 — GraphQL/Webhook Schemas

Simulate nested GraphQL fields and CustomerUpdated webhooks. Write per-field/recipient allowlists and check query depth, export limits, and authentication.

### Exercise 12 — Masking/Redaction

Use synthetic PDF/JSON/image fixtures containing fake markers. Distinguish UI masking, static masking, true redaction, hidden text, metadata, and object versions.

### Exercise 13 — Tokenization and Reidentification

Using a fake token mapping, describe linkability and controls isolating mappings/keys. Why isn't a hashed email automatically anonymous?

### Exercise 14 — Aggregation Inference

Given two overlapping groups differing by one subject, demonstrate deducing a value via differencing. Propose query-shape/suppression/DP reviews and note utility limits.

### Exercise 15 — Differential Privacy Policy

Write a **research proposal** covering contribution bounds, privacy budgets, repeated queries, and noisy counts. Do not pick arbitrary production epsilons; note approval/methodology requirements.

### Exercise 16 — BI Without Raw Staging

Design the flow from source aggregates to a BI dashboard without raw Parquet/notebook rows. Inventory remaining caches/report exports.

### Exercise 17 — Minimum Kafka Event

Convert a full CustomerDTO event into a minimal status/ref/version schema. Test Kafka headers, DLQ, CDC before-images, and stale-contact redrives.

### Exercise 18 — Logs/APM Leak Detector

Inject synthetic fake email/token/notes in a test request and block raw markers from appearing in logs, APM spans, error responses, and JUnit XML. Use no real credentials.

### Exercise 19 — Vendor Sharing Request

A vendor asks for 14 fields to compute late-booking rates. Draft a negotiation response: which fields to drop, recipients, region, retention, subprocessors, and per-sink evidence.

### Exercise 20 — Minimized AI/RAG Prompts

Simulate support notes with sensitive fake markers and tenant ACLs. Compare sending full notes vs. counts/categories; test outbound prompts, tool permissions, and provider mocks.

### Exercise 21 — Object Versions/Backups

Set up isolated versioned object storage, export a fake CSV, delete the current key, then inspect old versions. Describe held/retention backups and unknown client downloads.

### Exercise 22 — DLP/Evidence Monitoring

Design low-cardinality metrics, expected connectors, and alerts for raw API exports, unauthorized egress, schema drift, sensor outages, and high-risk unknowns.

### Exercise 23 — Incident Exercise

Pick one scenario: raw CSV sent to vendor, customer PII in a CI screenshot, or raw notes in a RAG prompt. Document containment, RACI, confirmed vs. potential recipients, copy inventory, remediation, and evidence limitations.

### Exercise 24 — Regression Plan

Select at least 30 cases from T01–T100, mandating coverage of field allowlists, SQL bypasses, tenant A/B, GraphQL, webhooks, Kafka/DLQ, PDF redaction, small-group inference, logs/APM, vendor copies, and positive controls.

### Exercise 25 — Review Memo

Write a memo to Data Owner/Privacy/Security covering approved purpose, output fields, data class, recipient, copies, effective permissions, selected tests, inference risk, historical raw copies/UNKNOWN, and GO/NO-GO. Never declare “data anonymized” or “all erased” without evidence.

### 39.1. Evaluation Rubric

| Criterion | Requirement |
|---|---|
| Necessity | Clear purpose and required data, no “just in case” |
| Data contract | Scope/fields/recipient/purpose/version approved |
| Data quality | Accurate aggregates, missing values, timezone, utility |
| Access | RBAC/ABAC, tenant, direct DB, and export scopes |
| Transformation | Appropriate technique; do not confuse pseudonym vs. anonymous |
| Technical | Transparent DTO/projection/query/event/log outputs |
| Copies | Staging, notebooks, backups, vendor, AI lineage |
| Tests | Synthetic positive/negative, output schema, inference |
| Governance | Owner, RACI/SoD, retention/hold/recipients |
| Evidence | Verified-for-scope vs. ACK/UNKNOWN |
| Honesty | Do not infer full compliance from 100 tests |
| Improvement | Prevent future sharing and address historical copies |

### 39.2. Safety in Practice

Never use real production raw customer databases/secrets as fixtures; never send files/chunks/canaries to unapproved external endpoints; never bypass RLS or delete backups under legal hold. When lacking permissions or visibility, mark **REVIEW/BLOCKED/UNKNOWN** and escalate to the owner instead of widening privileges to finish an exercise.

## 40. Roadmap to Eliminate the “Unnecessary Raw Data Sharing” Anti-Pattern

Organizations do not need to wait until every legacy source/recipient is rebuilt before starting. Prioritize **high-risk flows with active egress, multiple recipients, and hard-to-reclaim copies**, then expand by inventory and purpose.

### 40.1. Phase 1 — Discover and Stop the Riskiest Paths

- Data Owners identify business purposes with recurring raw exports.
- Inventory raw APIs/direct SQL access, BI connectors, webhooks, Kafka/CDC/DLQs, logs/APM, SaaS, and AI tools.
- Classify fields/record series and recipient/copy trust boundaries.
- Detect high-risk data: secrets, contact, financial, sensitive unstructured notes, tenant-crossing flows.
- Verify owner/approvals, retention/holds, third-party contracts, and recent egress.
- Immediately restrict risky public links/wildcard recipients/export permissions under proper authority.
- Disable/scrub raw debug logging after reviewing impacts on audit/security requirements.
- Establish incident/escalation paths and metadata-only evidence.
- Build synthetic fixtures, known-positive leak markers, and negative tests.

**Deliverables:** Inventory of eliminable raw flows, prioritized risk register, owners, immediate guardrails, baseline test evidence, and unknown gaps.

### 40.2. Phase 2 — Replace Raw Flows with Minimal Data Products

- Convert “send the table” requests into business-purpose output contracts.
- Build source-side aggregates/derived features and define group/query inference controls.
- Enforce explicit DTOs and allowlisted SQL projections instead of serializing Entities.
- Restrict direct database grants; enforce RBAC/ABAC/tenant/purpose/recipient scopes.
- Replace full CustomerDTO Kafka events with minimal event schemas.
- Use on-demand approved lookups rather than holding raw contacts in retry payloads when appropriate.
- Apply schema registry/contract tests across REST, GraphQL, webhooks, queues, BI, and AI tool inputs.
- Implement static masking/true redaction/tokenization where necessity is proven, with quality controls.
- Restrict staging object copies, temp downloads, and CI/log/APM raw outputs.
- Review vendor data-sharing agreements, regions, subprocessors, and evidence.

**Deliverables:** Approved data-sharing contracts, mapped enforcement controls, integration tests, and migration plans preventing new raw copies.

### 40.3. Phase 3 — Clean Up Historical Copies Under Authority

- Reconcile source→recipient→copy lineage against the inventory.
- Separate official records/preservation copies from temporary raw exports.
- For each sink: verify current policy, hold/retention, scope, and owner.
- Issue scoped correction/restriction/deletion/return requests via approved workflows.
- Inspect object versions, backups, CI artifacts, caches, DLQs, notebooks, and RAG indexes.
- Never purge legal-hold records or DR backups solely to achieve a “0 copies” KPI.
- Use authorized per-sink verification; never infer absence from wrong-role 403/404s.
- Record ACK_ONLY/VERIFIED_FOR_SCOPE/PARTIAL/UNKNOWN along with evidence limitations.
- Revoke direct raw grants, sessions/tokens/presigned URLs per provider semantics.
- Protect audit evidence and require independent review for high-impact cases.

**Deliverables:** Copy disposition register, historical recipients/unknowns, remediation owners/deadlines, corrected access rules, and scoped closeout report.

### 40.4. Phase 4 — Prevent Recurrence

- Enforce CI API/event/output schema reviews whenever source fields are added.
- Bind data catalog labels/purpose/recipient policies and lineage.
- Operate runtime egress monitoring/DLP with an expected sensor registry and healthy scan checks.
- Maintain QA suites for field/tenant/recipient/aggregation inference, logs/APM, and AI prompts.
- Recertify vendor recipients, IAM, notebooks, backup copies, and retention.
- Monitor schema drift/automation behavior and false-positive/negative DLP findings.
- Periodically sample real approved outputs under restricted authority without multiplying raw copies.
- Improve developer ergonomics: safe DTO templates, approved aggregate endpoints, synthetic data factories.
- Track high-risk bypass paths and remediation backlogs by owner.
- Deliver scenario-specific training rather than generic “do not share PII” slides.

**Deliverables:** Continuous assurance metrics, CI/release gates, approved exception process, policy review calendar, and reduced raw sharing surface.

### 40.5. Gates That Must PASS Before Launching a New Flow

| Gate | PASS example | BLOCK/REVIEW example |
|---|---|---|
| Purpose | Approved specific metric | “For analyzing everything” |
| Recipient | Named approved actor/vendor | Unknown external destination |
| Fields | Exact allowlisted schema | Raw CustomerDTO or SELECT * |
| Records | Trusted tenant/cohort | User-controlled tenant ID |
| Granularity | Approved aggregate and inference method | Small-group individual exposure |
| Classification | Reviewed current categories | UNKNOWN auto-shared |
| Access | Direct raw bypass DENY | BI/agent still has broad SELECT |
| Transport/egress | Approved TLS/region/channel | Personal cloud or public link |
| Copies | Owned/retention-controlled | Unmanaged staging and backups |
| Logging | Metadata-only and negative leak tests | Full HTTP body/SQL values |
| AI | Minimal authorized prompt context | Full notes to external provider |
| Holds/lifecycle | Current restrictions respected | Retention-only reused for marketing |
| Evidence | Scoped tests, owner, limitations | “All clear” despite unknown recipients |

### 40.6. Exceptions Are Not Default Shortcuts

When a valid purpose genuinely requires raw data, create a **high-risk exception** specifying exact fields, subjects/cohorts, recipient, basis, owner/approvers, secure transfer, access window, retention, deletion/evidence, and sunset date. Never leave raw=true permanently because of a one-off audit/debug task.

### 40.7. Two-Sided Definition of DONE

An anti-pattern remediation change is DONE only when:
- **Future sharing is controlled:** Query/API/event/tool outputs conform to approved data contracts; direct bypasses are tested.
- **Historical copies are addressed:** Recipient/staging/log/backup/vendor/AI lineage carries per-sink disposition/retention status, with owners assigned to unknowns.
- **Quality is preserved:** Business metrics remain accurate without introducing unreviewed inference or corrupted data.
- **Evidence is honest:** Tested scope, method, policy version, timestamp, and limitations are documented without overclaiming “all raw data gone”.

## 41. Acceptance Checklist Against Unnecessary Raw Data Sharing

This checklist supports engineering and data protection governance reviews and **does not replace compliance certification or legal advice**. Each item requires a status of **PASS_FOR_SCOPE, FAIL, BLOCKED, REVIEW_REQUIRED, PARTIAL, or UNKNOWN**, accompanied by approver, policy version, and evidence.

### 41.1. Purpose, Recipient, and Scope

- [ ] Sharing feature has a specifically documented business purpose.
- [ ] Data Owner confirms necessity and approved output.
- [ ] Privacy/Legal/Security/Vendor reviewers participate per governance.
- [ ] Exact recipient is identified with a contract and owner.
- [ ] Subprocessors, regions, and transfer restrictions are verified.
- [ ] No unintended recipients introduced via ad-hoc email copies/shared links.
- [ ] Active processing purpose is not trusted from raw request strings.
- [ ] Record/tenant/cohort/time ranges are accurate and trusted.
- [ ] Output granularity is approved rather than defaulting to per-record.
- [ ] Unnecessary fields are explicitly omitted.
- [ ] New UNKNOWN data fields are not shared by default.
- [ ] Raw exceptions carry justification, independent approval where needed, and expiry.
- [ ] Record legal-hold/retention-only/purpose restrictions are respected.

### 41.2. Classification and Data Minimization

- [ ] Catalog records data classes for sources, fields, copies, and flows.
- [ ] Contact, finance, secrets, health-like/inferred, and free-text fields are reviewed.
- [ ] Does not rely solely on table-level INTERNAL when fields are more sensitive.
- [ ] Labels are accepted/current; stale/unknown are not treated as verified.
- [ ] Full CustomerDTO is not used when only aggregates are needed.
- [ ] Minimum fields/records/details/recipients/lifetime are chosen.
- [ ] Compute-at-source is used whenever it satisfies quality/purpose.
- [ ] Derived features/aggregates undergo methodology and quality review.
- [ ] Small-group/differencing inference risks are evaluated.
- [ ] Suppression thresholds/query restrictions follow reviewed policies.
- [ ] When DP is used, sensitivity, contribution bounds, and budget policies exist.
- [ ] Synthetic data has provenance and tests against memorization/leakage.
- [ ] Tokenization/key mappings are not shipped alongside outputs unnecessarily.
- [ ] Pseudonymized/hashed/linkable data is not declared anonymous automatically.
- [ ] Masking/redaction matches recipient needs and is enforced at the right layer.

### 41.3. SQL, API, and Business Authorization

- [ ] No SELECT * in outbound raw flows outside approved exceptions.
- [ ] SQL projections and field filters are tested under actual roles.
- [ ] Business queries verify cohorts, missing values, timezones, and aggregations.
- [ ] Direct raw-table SELECT is DENIED for unauthorized recipient roles.
- [ ] Views/functions/roles/inherited grants introduce no bypass paths.
- [ ] PostgreSQL RLS enforces real policies and trusted context, not merely ENABLE.
- [ ] APIs return explicit DTOs/output schemas rather than broad Entities.
- [ ] Nested objects and field-paths are contract-tested.
- [ ] New fields from schema migrations do not auto-expose via serializers.
- [ ] GraphQL per-field/purpose/tenant enforcement is tested.
- [ ] Webhook recipients receive minimal schemas matching their subscriptions.
- [ ] Bulk export/download permissions are separated from ordinary VIEW rights.
- [ ] Request tenant IDs are verified from authenticated principals/context.
- [ ] Tenant A/B tests include positive fixtures and negative unauthorized probes.
- [ ] Valid JWT authn is not treated as sufficient sharing authorization.
- [ ] API error responses/logs do not echo sensitive request values.

### 41.4. Files, Logs, BI, CI, and Brokers

- [ ] Object exports use private IAM, KMS, and approved recipients.
- [ ] Old versions/delete markers/replicas/incomplete uploads are inventoried.
- [ ] Personal laptops/shared drives/public links are not used for raw exports.
- [ ] Presigned URLs are not printed into shared logs/tickets.
- [ ] BI raw staging, notebook outputs, and scheduled exports have lifecycles.
- [ ] BI permissions do not implicitly include raw OLTP tables.
- [ ] Logs/APM/traces do not retain full DTOs, headers, SQL literals, or secrets.
- [ ] DLP alerts and audit evidence contain safe metadata only.
- [ ] Metrics labels use low-cardinality enums, never customer IDs/emails.
- [ ] Kafka events do not default to full domain objects.
- [ ] Message headers/retries/DLQs/CDC before-images undergo field/content review.
- [ ] Kafka/RabbitMQ/SQS ACKs are not recorded as all-copy deleted.
- [ ] Consumers verify current purpose/consent/deletion upon replay.
- [ ] CI fixtures are synthetic without production dumps/valid credentials.
- [ ] Test failures/cancellations/runner crashes do not leave unmanaged artifacts.
- [ ] Screenshots/JUnit XML/preview DBs follow retention and access policies.

### 41.5. AI/RAG, Vendors, Backups, and Lifecycle

- [ ] Retrievers apply tenant/record ACLs before or during retrieval.
- [ ] Outbound model prompts/contexts carry only approved necessary fields/chunks.
- [ ] Clean final LLM answers are not treated as proof prompts stayed leak-free.
- [ ] AI tool permissions prevent prompt injection from exporting raw records.
- [ ] Embeddings/chunks/vector indexes track classification/lineage/retention.
- [ ] AI provider training/log retention/region/recipient settings are reviewed.
- [ ] External vendors have defined data categories, purpose, contracts, and owners.
- [ ] Vendor support access is scoped/time-bound rather than permanent read-all.
- [ ] Distinction between vendor ACK and VERIFIED_FOR_SCOPE is reflected in reports.
- [ ] Backups/preservation copies are not deleted in violation of approved obligations.
- [ ] Source correction/deletion propagation to recipient copies has a defined plan.
- [ ] Restores reconcile current lifecycle/consent/holds before reopening.
- [ ] UNKNOWN provider/client/backups have assigned owners/review deadlines.
- [ ] Held records are not automatically reused for marketing/AI.
- [ ] Evidence artifacts maintain separate ACLs/retention instead of becoming raw dumps.

### 41.6. Assurance, Tests, and Governance

- [ ] Unit policy tests cover ALLOW and DENY/REVIEW cases.
- [ ] JUnit fake Clock tests exercise validFrom/expiresAt boundaries.
- [ ] Synthetic output schema tests include nested fields.
- [ ] PostgreSQL actual-role direct SELECT bypass tests pass.
- [ ] Multi-tenant positive controls verify record B exists.
- [ ] Aggregation method/utility/differencing tests have defined methods.
- [ ] PDF/OCR/metadata true redaction is tested using fake markers.
- [ ] Kafka producer/consumer/DLQ schemas are verified on actual payloads.
- [ ] BI notebooks, CI logs, and APM/traces have negative content tests.
- [ ] Outgoing AI prompts and tool actions are tested against mock providers.
- [ ] DLP/egress policies have expected sensor health/known-positive tests.
- [ ] T01–T100 selections cover risk and trust boundaries.
- [ ] Even one high-risk raw sharing path triggers release veto/escalation.
- [ ] Data sharing contracts/versions/schema diffs are tied into CI reviews.
- [ ] Independent reviewers can inspect approvals and safe evidence.
- [ ] Metrics report numerator/denominator, snapshot, scope, and limitations.
- [ ] Zero DLP findings are not treated as all-safe when sensors are missing.
- [ ] Unknown copies are never dropped from risk registers to beautify KPIs.
- [ ] Incident runbooks define owners, authority, containment, and follow-up.
- [ ] Investigations/fixes do not generate extra raw copies.

### 41.7. Anti-Pattern Closure and Conclusion Boundaries

- [ ] Future unnecessary raw exports are eliminated/restricted by enforced design.
- [ ] Actual query/API/event/prompt outputs match approved projections.
- [ ] Direct bypass paths are tested under effective permissions.
- [ ] Recipient/tenant/purpose/field scopes have evidence.
- [ ] Historical shared copies are listed with per-sink status.
- [ ] Source/target/cache/BI/vendor/RAG/log/backup handling is distinguished.
- [ ] Grant/session/link revocation is verified separately from physical deletion.
- [ ] No-data/404/ACK is never treated as proof of global erasure.
- [ ] Retention/hold/records obligations are not bypassed for cleanup KPIs.
- [ ] Raw data quality issues are not masked behind misleading anonymity claims.
- [ ] Remediation owners/deadlines are assigned for PARTIAL/UNKNOWN items.
- [ ] Content QA, legal review, and operational verification remain independent steps.
- [ ] “All data is safe” is never claimed solely because selected tests PASS.

**Takeaway:** **“Unnecessary raw data sharing”** is an anti-pattern where a system transmits or grants access to **more records, fields, detail, recipients, or retention duration than an approved purpose requires**, even when encrypted or sent to internal staff. The right fix is to **establish purpose and approved outputs upfront**, compute at source when appropriate, and enforce **explicit DTO/SQL projections, field–record–tenant–granularity minimization, RBAC/ABAC, recipient/egress controls, schema tests, true redaction, and inference safeguards**—rather than “sending raw data and promising to delete it”. Transmitted raw data can persist across **BI, Kafka/DLQ, logs/APM, CI, SaaS, AI/RAG, object versions, and backups**; each location requires lineage, retention, correction/deletion propagation, and sink-level evidence. When recipients or historical copies cannot be verified, report **PARTIAL/UNKNOWN with an owner and review plan**, rather than inferring from HTTP 200, SQL DELETE, encrypted transport, or a green DLP dashboard that data was shared properly or completely erased.
