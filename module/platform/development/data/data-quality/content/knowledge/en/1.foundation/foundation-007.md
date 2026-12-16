# Units of Evaluation: Field, Record, Entity, and Dataset

> **Chapter:** Foundation  
> **Scope:** Data Quality (DATA_QUALITY) — evaluating data across completeness, validity, accuracy, consistency, uniqueness, and timeliness using data profiling, rules, metrics, and quality controls in SQL/Java pipelines.

## 1. Why Must the Unit of Evaluation Be Defined?

A system can have **99% validly formatted email values** and still fail to contact customers due to missing identifiers; it can also have **100% valid records** yet duplicate customers when merging CRM and app sources. The reason is that each measurement answers a different question and uses a different **counting unit**.

In data quality control, you must state simultaneously:

1. **What is being evaluated?** A single field value, a data row, a business entity, or an entire dataset.
2. **Which rule applies?** For example: non-empty, valid format, logical cross-field relationship, identifier key match, distribution threshold.
3. **What is the denominator?** All cells, eligible records, distinct entities, or partitions/runs.
4. **What action follows the result?** Alert, quarantine record, fix at source, pick representative record, or halt data publishing.

Without defining the unit of evaluation, a metric like “98% pass rate” is nearly meaningless because we do not know 98% *of what*.

| Unit | Measurement Target | Typical Question | Rule Example | Common Denominator |
|---|---|---|---|---|
| **Field / cell** | Value of one attribute in one row | Is email filled and valid? | `email` non-empty, matches pattern, within domain | Mandatory cells or present cells to check |
| **Record / row** | One row with logically linked fields | Does an active customer have at least one contact channel? | Cross-field rules, required keys, timestamp ordering | Rows within evaluation scope |
| **Entity** | A business object represented by one or more rows | How many real customers exist? Do their details conflict? | Group by identifier, reconcile sources, detect duplicate profiles | Identified distinct entities |
| **Dataset** | Table, partition, load batch, or data product | Does today's batch have all sources, expected volume, and meet SLA? | Distributions, coverage, freshness, referential integrity | Rows, partitions, batches, or time windows per metric |

**Relationship across the four levels:** multiple field values belong to one record; multiple records can describe one entity; multiple entities and records compose a dataset. They are related, yet **a rate at one level cannot substitute for another**.

## 2. Running Illustrative Dataset

Suppose the system receives customer profiles from `crm` and `app`. Each row is an **observation** of a profile from one source; `customer_id` is expected to identify the customer in the consolidated system.

| Source / Row | `customer_id` | `email` | `phone` | `status` | Initial Observation |
|---|---|---|---|---|---|
| crm / S1 | C001 | an@example.com | 0901111111 | active | Older observation of C001 |
| app / S2 | C001 | an.new@example.com | 0901111111 | active | Newer observation of C001 |
| crm / S3 | C002 | *(NULL)* | 0912222222 | active | Has phone, missing email |
| crm / S4 | C003 | bad-email | 0923333333 | active | Invalid email format |
| crm / S5 | C004 | binh@example.com | *(NULL)* | inactive | Inactive profile |
| app / S6 | *(NULL)* | chinh@example.com | 0934444444 | active | Missing customer ID |

To reproduce the example in **PostgreSQL**, create an unconstrained temporary staging table. Intentionally allow bad data into staging so errors can be measured and quarantined before publishing:

~~~sql
CREATE TEMP TABLE dq_customer_stage (
    source_system TEXT,
    source_row_id TEXT,
    customer_id TEXT,
    email TEXT,
    phone TEXT,
    status TEXT,
    country_code TEXT,
    updated_at TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ
);

INSERT INTO dq_customer_stage VALUES
('crm', 'S1', 'C001', 'an@example.com',     '0901111111',
 'active',   'VN', '2026-12-01 08:00:00+07', '2026-12-01 09:00:00+07'),
('app', 'S2', 'C001', 'an.new@example.com', '0901111111',
 'active',   'VN', '2026-12-02 07:00:00+07', '2026-12-02 07:05:00+07'),
('crm', 'S3', 'C002', NULL,                 '0912222222',
 'active',   'VN', '2026-12-01 10:00:00+07', '2026-12-01 10:05:00+07'),
('crm', 'S4', 'C003', 'bad-email',          '0923333333',
 'active',   'VN', '2026-12-01 11:00:00+07', '2026-12-01 11:15:00+07'),
('crm', 'S5', 'C004', 'binh@example.com',  NULL,
 'inactive', 'VN', '2026-12-01 12:00:00+07', '2026-12-01 12:05:00+07'),
('app', 'S6', NULL,   'chinh@example.com', '0934444444',
 'active',   'VN', '2026-12-02 08:00:00+07', '2026-12-02 08:10:00+07');
~~~

Addresses and IDs in this lesson are simulated data. Fixed dates and times serve calculation purposes only; do not use current wall-clock time to evaluate SLAs on this historical sample.

## 3. Field Level: Is a Single Value Usable?

At the field level, we evaluate **the value of one attribute on one row**. Common rules include:

- **Completeness:** has the required value been provided? Watch out for `NULL`, empty strings, and whitespace-only strings.
- **Validity:** does the value match its type, format, allowed domain, and constraints? For instance, `country_code` is in the supported code set.
- **Accuracy:** does the value reflect reality? An email can match a pattern yet be the wrong real address; verification requires reconciling against a trusted source, confirmation flow, or reference data.
- **Timeliness of the value:** is the information still valid at the time of use? For example, a customer status overdue for update.

### Denominator Must Be Defined

For the `email` field across the six sample rows:

- **Email fill rate across all rows:** 5/6 = **83.33%**.
- **Pattern match rate among filled emails:** 4/5 = **80%**.
- **Rate of both filled and pattern-matching across all rows:** 4/6 = **66.67%**.

All three rates are mathematically correct, yet they answer three different questions. Specifically, never report 80% as the “passing email rate” if readers assume the denominator includes missing emails.

~~~sql
WITH stats AS (
    SELECT
        COUNT(*) AS total_rows,
        COUNT(*) FILTER (
            WHERE NULLIF(BTRIM(email), '') IS NOT NULL
        ) AS filled_email,
        COUNT(*) FILTER (
            WHERE NULLIF(BTRIM(email), '') IS NOT NULL
              AND email ~* '^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$'
        ) AS valid_filled_email
    FROM dq_customer_stage
)
SELECT
    total_rows,
    filled_email,
    valid_filled_email,
    ROUND(100.0 * filled_email / NULLIF(total_rows, 0), 2)
        AS completeness_pct,
    ROUND(100.0 * valid_filled_email / NULLIF(filled_email, 0), 2)
        AS validity_among_filled_pct,
    ROUND(100.0 * valid_filled_email / NULLIF(total_rows, 0), 2)
        AS usable_email_pct
FROM stats;
~~~

The regular expression above merely illustrates common format filtering and **does not** verify that the email exists or can receive messages. In production systems, use a product-appropriate email validator and avoid treating regex as proof of accuracy.

A field can also be **conditionally required**: for example, `email` is optional if an active customer has a valid phone number. In that case, a “missing email” metric should be presented alongside a “no contact channel available” rule rather than automatically flagging every `email = NULL` as a failing record.

## 4. Record Level: Are Fields Mutually Consistent?

The unit of evaluation here is **a single row**. A record passes when it satisfies all essential row-level conditions, including relationships between fields. Example:

1. `customer_id` must be present to link back to the customer.
2. `country_code` is in `VN`, `TH`, or `SG`; `status` is `active` or `inactive`.
3. If `email` has a value, it must match the pattern; empty emails may be handled separately.
4. `active` customers must have an email or phone number for contact.
5. `updated_at` and `ingested_at` are both present and `updated_at <= ingested_at` per the example policy (real systems may tolerate small clock skew).

### Enforcing Record Rules

~~~sql
WITH checks AS (
    SELECT
        source_system,
        source_row_id,
        (NULLIF(BTRIM(customer_id), '') IS NOT NULL) AS id_ok,
        COALESCE(country_code IN ('VN', 'TH', 'SG'), FALSE)
            AS country_ok,
        COALESCE(status IN ('active', 'inactive'), FALSE)
            AS status_ok,
        (
            NULLIF(BTRIM(email), '') IS NULL
            OR email ~* '^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$'
        ) AS email_ok,
        COALESCE(
            status <> 'active'
            OR NULLIF(BTRIM(email), '') IS NOT NULL
            OR NULLIF(BTRIM(phone), '') IS NOT NULL,
            FALSE
        ) AS contact_ok,
        COALESCE(
            updated_at IS NOT NULL
            AND ingested_at IS NOT NULL
            AND updated_at <= ingested_at,
            FALSE
        ) AS time_ok
    FROM dq_customer_stage
),
assessed AS (
    SELECT
        *,
        (id_ok AND country_ok AND status_ok
         AND email_ok AND contact_ok AND time_ok) AS record_ok
    FROM checks
)
SELECT
    COUNT(*) AS total_records,
    COUNT(*) FILTER (WHERE record_ok) AS passed_records,
    COUNT(*) FILTER (WHERE NOT record_ok) AS failed_records,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE record_ok)
        / NULLIF(COUNT(*), 0),
        2
    ) AS record_pass_pct
FROM assessed;
~~~

Result: **4/6 records pass (66.67%)**. `S4` fails due to an invalid email format; `S6` fails due to missing customer ID. `S3` passes because it has a phone number despite lacking email. `S5` passes despite lacking phone because it has email and `inactive` does not require a contact channel under the illustrative rule.

**Note on denominators:** if the pipeline only checks active records, the denominator must explicitly state it is the count of rows with `status = 'active'`, not a generic label “record pass rate.” When one row violates multiple rules, it is counted **once** in `failed_records`, yet can generate multiple distinct error events for remediation.

In operations, store `source_system`, `source_row_id`, `rule_id`, `detected_at`, handling status, and error codes. Do not log raw emails or phone numbers unnecessarily.

## 5. Entity Level: Do Multiple Rows Describe the Same Object?

An **entity** is a business object that exists independently of how many physical rows represent it: a customer, an order, a product, or an account. One customer can have multiple rows due to multi-source syncing, change history (SCD), or consecutive updates.

In the sample set:

- There are **6 physical rows**.
- There are **5 rows** carrying a non-empty `customer_id`.
- There are only **4 distinct customer IDs**: C001, C002, C003, C004.
- C001 appears **twice**, which can represent two valid versions over time. **Two rows with the same ID are not automatically duplicate entities**.
- S6 lacks an ID; it must be separated into an **unidentified entity** group rather than merging all keyless rows into one “NULL customer.”

### Measuring Quality at the Entity Level

For instance, an entity has a “usable email” if **at least one** observation of that entity has a pattern-valid email:

~~~sql
WITH per_entity AS (
    SELECT
        customer_id,
        COUNT(*) AS observation_count,
        COUNT(*) FILTER (
            WHERE email ~* '^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$'
        ) AS valid_email_observations,
        COUNT(DISTINCT LOWER(BTRIM(email))) FILTER (
            WHERE NULLIF(BTRIM(email), '') IS NOT NULL
        ) AS distinct_nonempty_emails
    FROM dq_customer_stage
    WHERE NULLIF(BTRIM(customer_id), '') IS NOT NULL
    GROUP BY customer_id
)
SELECT
    customer_id,
    observation_count,
    valid_email_observations > 0 AS entity_has_valid_email,
    distinct_nonempty_emails,
    distinct_nonempty_emails > 1 AS needs_conflict_review
FROM per_entity
ORDER BY customer_id;
~~~

Under the definition **“at least one pattern-valid email in observation history”**, C001 and C004 pass; C002 lacks email; C003 has only an invalid email. Thus **2/4 entities = 50%** have at least one usable email. This differs from 4/6 pattern-valid email cells because the counting unit shifted from row to customer.

This metric only shows whether the entity **ever** had a valid email. If the goal is **current** contactability, evaluate the current active record or effective timestamp rather than any historical value. `needs_conflict_review` merely flags that C001 has multiple distinct emails; an email change between Dec 01 and Dec 02 can be a normal update, insufficient evidence to conclude inconsistency.

### Selecting the Current Record Requires a Business Policy

Example policy: “prefer latest `updated_at`, then prefer CRM on ties”:

~~~sql
WITH ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY
                updated_at DESC NULLS LAST,
                CASE source_system
                    WHEN 'crm' THEN 1
                    WHEN 'app' THEN 2
                    ELSE 3
                END,
                ingested_at DESC NULLS LAST,
                source_row_id
        ) AS rn
    FROM dq_customer_stage
    WHERE NULLIF(BTRIM(customer_id), '') IS NOT NULL
)
SELECT customer_id, email, source_system, updated_at
FROM ranked
WHERE rn = 1;
~~~

This source-priority rule is **illustrative only** and must be approved by the data owner. It does not solve cases where `customer_id` spaces differ across systems, IDs are reused, or multiple customers share contact details. When identifiers are unreliable, mapping/crosswalk rules, source reconciliation, and match confidence management are required.

Entity-level checks also include:

- **Uniqueness:** a business entity does not have multiple “active” profiles violating rules; business keys are genuinely unique within the defined scope.
- **Consistency:** attributes defined as invariant (e.g., verified birth date) do not conflict across sources when compared at the same effective timestamp.
- **Profile completeness:** minimum attributes needed to identify and serve business operations are complete after consolidation.
- **Accuracy:** consolidated attributes match verified sources or real-world facts.

Do not use `COUNT(DISTINCT customer_id) / COUNT(*)` as a “non-duplicate rate” if the table stores history. That metric is meaningful only after defining that each entity may appear only once **within the same current snapshot**.

## 6. Dataset Level: Is the Whole Batch Complete and Ready for Use?

At this level, we treat **a table, dataset, partition, load batch, or time window** as the control object. A dataset can have very few cell/row errors yet still be unusable if an entire source is missing, a day of data is absent, the schema is wrong, or data arrives too late.

Typical measurements:

| Aspect | Dataset-Level Control Example | Prerequisite for Proper Interpretation |
|---|---|---|
| Volume and coverage | Row count per day/source vs. expected; are all regions/channels present? | Load schedules, holidays, and suitable baselines |
| Timeliness | Lag `ingested_at - updated_at`; time since last successful load | Distinguish event latency from whole-dataset freshness |
| Consistency | Schema/data types, status distributions, control totals between source and target | Compare same version and same data scope |
| Referential integrity | Does `customer_id` in orders exist in the customer table? | Align snapshot or effective-time definitions |
| Uniqueness | Event key `(source_system, source_row_id)` does not repeat within a batch | Distinguish retries/idempotency from valid history |
| Statistical anomalies | Sharp swings in `NULL` rates, country distributions, or field lengths | Thresholds and historical baselines |

Example profiling by **load day and source**, converted to Vietnam time to avoid date shifts from SQL session settings:

~~~sql
SELECT
    (ingested_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS load_day,
    source_system,
    COUNT(*) AS row_count,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(customer_id), '') IS NULL
    ) AS unidentified_rows,
    COUNT(*) FILTER (
        WHERE updated_at IS NULL
           OR ingested_at IS NULL
           OR ingested_at < updated_at
           OR ingested_at - updated_at > INTERVAL '2 hours'
    ) AS outside_lag_policy_rows
FROM dq_customer_stage
GROUP BY 1, 2
ORDER BY 1, 2;
~~~

In the sample data, Dec 01 has four rows from CRM and Dec 02 has two rows from app. **You cannot yet conclude a source is missing** without knowing the expected load schedule and scope. A source may run on a different cadence, skip holidays, or not yet be onboarded. Real checks must compare against a **manifest / mandatory source list and expected partition schedule**, rather than looking only at sources present in the table.

For **freshness**, you can check `NOW() - MAX(ingested_at)` on an actively updated operational table. For **latency**, measure `ingested_at - updated_at` per event. These two differ: a freshly loaded dataset can hold very old events; an event arriving quickly does not prove the dataset received all sources.

### Dataset Quality Is Not Just Row Averages

Suppose 1 million rows are all validly formatted, yet an entire branch's data is missing: field-level validity may remain near 100%, while branch **coverage** fails. Conversely, a batch with one bad record does not necessarily halt the entire pipeline if valid data can be safely published alongside quarantine and error lineage. Decisions depend on **critical rules and intended consumption**, not a single aggregate score.

## 7. Mapping the Six Dimensions to the Right Evaluation Unit

The six dimensions commonly used in DATA_QUALITY do not correspond rigidly to six SQL queries; the same dimension can appear at multiple levels.

| Quality Dimension | Field | Record | Entity | Dataset |
|---|---|---|---|---|
| **Completeness** | Email non-empty when required | Row has all essential fields | Consolidated profile has enough attributes | Expected days/sources/partitions present |
| **Validity** | Country code in allowed domain | Satisfies cross-field rules | Consolidated status is valid | Matches schema and data contract |
| **Accuracy** | Value matches verified source | Figures match original receipts | Details match real customer | Control totals match source system |
| **Consistency** | Units and formats standardized | `start_at <= end_at` | Sources do not conflict at same effective time | Partitions share synchronized rules/schema |
| **Uniqueness** | Unique value when acting as a key | No duplicate event keys | One current entity per policy | No duplicate batches or rows from retries |
| **Timeliness** | Attribute still effective | Event has acceptable latency | Current profile reflects recent updates | Dataset arrives on schedule and meets SLA |

Remember to distinguish **validity** and **accuracy**: `bad-email` is easily proven invalid; `an@example.com` matches the pattern yet does not prove the address belongs to the right customer. Accuracy usually requires cross-checking outside the dataset itself.

## 8. Specifying Rules and Metrics for Consistent Implementation

Each rule should be a governable artifact rather than an ad-hoc `WHERE` clause. A minimal specification includes: rule ID, unit, scope, condition, denominator, threshold, severity, owner, remediation action, and version.

| Rule ID | Unit | Condition / Metric | Denominator | Example Action |
|---|---|---|---|---|
| `F_EMAIL_FILLED` | Field | Email has value after whitespace trimming | All rows required to provide email | Alert on missing rate |
| `F_EMAIL_FORMAT` | Field | Filled email matches format rule | Rows with filled email | Flag invalid field |
| `R_CUSTOMER_CONTACT` | Record | `active` customer has email or phone | `active` rows | Quarantine if uncontactable |
| `R_REQUIRED_ID` | Record | Has `customer_id` | All rows requiring consolidation | Exclude from customer-facing serving table |
| `E_CURRENT_PROFILE` | Entity | At most one current profile per policy | Identified entities | Review record selection rules |
| `D_SOURCE_COVERAGE` | Dataset | Expected sources/partitions arrive on schedule | Expected sources/partitions | Alert or block publishing |
| `D_INGESTION_SLA` | Dataset | Ingested on time | Expected batches or load periods | Report pipeline error and trace source |

For example, the metric definition for `F_EMAIL_FORMAT` can be written explicitly:

~~~text
metric_id       = F_EMAIL_FORMAT
unit            = field
scope           = customer profiles ingested in the selected window
eligible        = TRIM(email) is not empty and email is not NULL
passed          = eligible and email matches the approved format
numerator       = count(passed field instances)
denominator     = count(eligible field instances)
null_denominator= NOT_EVALUABLE (never force to 100%)
aggregation     = by load_day, source_system
owner           = CRM data steward
action          = flag invalid value; retain source lineage
~~~

Thresholds should reflect risk and service agreements (SLA/SLO). For instance, reference data for a dashboard might warn when completeness drops below a threshold, whereas payment data or reconciliation keys may require **zero violating records**. Never prescribe a threshold like 95% or 99% as universally right for every organization.

When errors occur, record enough context to fix and re-measure: `run_id`, time window, `rule_id` and version, source, row identifier (or safe token), unit of evaluation, checked/passed/failed counts, detection time, and remediation status. Units and denominators must stay attached to metrics so dashboards never add incompatible rates.

## 9. Connecting SQL Profiling with Java Record Checks

SQL excels at counting, grouping, reconciling, and spotting distribution anomalies; Java is useful for checking individual records at ingestion time. The Java 17 example below returns a **list of error codes**, allowing one row with multiple defects to still count as **one failing record**:

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.regex.Pattern;

public final class CustomerQuality {
    private static final Pattern EMAIL = Pattern.compile(
        "^[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}$",
        Pattern.CASE_INSENSITIVE
    );
    private static final Set<String> COUNTRIES = Set.of("VN", "TH", "SG");
    private static final Set<String> STATUSES = Set.of("active", "inactive");

    public record CustomerRow(
        String customerId,
        String email,
        String phone,
        String status,
        String countryCode,
        Instant updatedAt,
        Instant ingestedAt
    ) {}

    private static boolean blank(String text) {
        return text == null || text.isBlank();
    }

    public static List<String> validateRecord(CustomerRow row) {
        List<String> issues = new ArrayList<>();
        if (blank(row.customerId())) issues.add("MISSING_CUSTOMER_ID");
        if (row.countryCode() == null
                || !COUNTRIES.contains(row.countryCode())) {
            issues.add("INVALID_COUNTRY");
        }
        if (row.status() == null || !STATUSES.contains(row.status())) {
            issues.add("INVALID_STATUS");
        }
        if (!blank(row.email())
                && !EMAIL.matcher(row.email().trim()).matches()) {
            issues.add("INVALID_EMAIL_FORMAT");
        }
        if ("active".equals(row.status())
                && blank(row.email()) && blank(row.phone())) {
            issues.add("NO_CONTACT_FOR_ACTIVE_CUSTOMER");
        }
        if (row.updatedAt() == null || row.ingestedAt() == null
                || row.ingestedAt().isBefore(row.updatedAt())) {
            issues.add("INVALID_EVENT_TIME");
        }
        return issues;
    }

    public static boolean recordPasses(CustomerRow row) {
        return validateRecord(row).isEmpty();
    }
}
~~~

To keep metrics consistent between SQL and Java, both must use the same rule version, input normalization, and status/domain sets. The example above **does not yet** check actual phone validity, email accuracy, or entity relationships; those checks require dedicated rules and reference sources. If input data contains unparseable date strings, log a read/parse error immediately at ingestion rather than silently dropping the row from the denominator.

## 10. Quality Control Workflow from Data Entry to Monitoring

A workflow can share evaluation units while making decisions at multiple gates:

~~~mermaid
flowchart TD
    A[CRM / app sources] --> B[Staging and raw source storage]
    B --> C[Field and record profiling]
    C --> D{Critical rules pass?}
    D -->|No| E[Log error event / quarantine]
    D -->|Yes| F[Entity matching and reconciliation]
    F --> G[Check dataset / partition / SLA]
    G --> H{Ready to publish?}
    H -->|Yes| I[Data mart / API / reports]
    H -->|No| J[Hold batch and alert]
    E --> K[Verify, fix at source, replay]
    J --> K
    K --> B
~~~

Operate in steps:

1. **Define data intended use:** analytics, customer outreach, billing, or regulatory reporting will require different control levels.
2. **Profile before setting thresholds:** measure `NULL`s, distinct values, distributions, suspicious keys, latency, and coverage across all four levels.
3. **Register rules and owners:** specify conditions, units, denominators, date/source scope, severity, and version.
4. **Apply rules in pipeline:** keep raw data with lineage, isolate failing records, reconcile entities, and verify batches before publishing.
5. **Track trends:** display violation counts **and** rates per time window, source, and rule version; alert on threshold breaches.
6. **Fix at source and re-measure:** distinguish data bugs, rule bugs, mapping bugs, and late arrivals; replays must be idempotent to avoid self-inflicting duplicates.

Do not silently turn bad emails into `NULL`, merge records with unclear identities, or delete history to make metrics look prettier. Doing so hides root causes and skews entity/dataset-level measurements.

## 11. Practice Exercises and Self-Check

**Exercise 1 — Choose the right denominator.** Run the field-level query in Section 3. Explain the difference between “filled emails,” “valid emails among filled emails,” and “usable emails across all rows.” Try changing the email requirement to apply only when `status = 'active'` and record the new denominator.

**Exercise 2 — Record-level checks.** Run the query in Section 4 and find which `source_row_id` values fail each condition in CTE `checks`. If S4 has both an invalid email and a missing customer ID, does `failed_records` increase by one or two? Explain how to store multiple error codes without double-counting one row.

**Exercise 3 — Entity-level checks.** Run the query in Section 5; explain why C001 has two observations yet is not necessarily a duplicate-profile bug. Choose a rule to determine the **current** email and compare it with the rule “ever had a valid email.”

**Exercise 4 — Pipeline monitoring.** Write an additional query counting rows by `load_day` and source. Suppose on Dec 02 both CRM and app **were** agreed to send data: which source is missing in the sample set? Why can't `GROUP BY source_system` alone reveal day/source combinations that **did not appear**? Hint: you need a schedule/expected-partition table and a `LEFT JOIN` against observed batches.

**Reference Results for the Sample Data:**

| Measurement | Result | Explanation |
|---|---|---|
| Filled email / rows | **5/6 = 83.33%** | S3 has no email |
| Pattern-valid email / filled email | **4/5 = 80%** | S4 has invalid format |
| Passing records / all records | **4/6 = 66.67%** | S4 and S6 fail |
| Entities with at least one valid email | **2/4 = 50%** | C001, C004 |
| Identified rows / all rows | **5/6 = 83.33%** | S6 cannot yet be linked to an entity |
| Identified entities | **4** | C001 appears twice |

### Self-Assessment Questions

- Does a table with 100% type-valid phone numbers guarantee 100% **accurate** phone numbers? **No**: reconciliation or verification is required.
- Are two rows sharing `customer_id` always a **uniqueness** error? **No**: you must know whether it is an event table, history table, or current snapshot.
- If a load day has 0 format errors, is the dataset necessarily high quality? **Inconclusive**: data from an entire source might be missing or the load period delayed.
- When the denominator is 0, should we report “100% pass”? **No**: return `NOT_EVALUABLE` or follow a dedicated convention and alert when expected data is absent.

## 12. Key Principles to Remember

**Field** measures a value; **record** measures row compliance and cross-field relationships; **entity** measures a business object that may span multiple rows; **dataset** measures readiness and integrity of an entire data scope. Each level requires its own rules, denominators, time windows, and remediation actions.

For DATA_QUALITY systems, do not check syntax alone. Use SQL/Java to gather evidence, explain error rates, spot anomalies, maintain lineage, handle erroneous records, and monitor quality at the exact level data consumers care about.
