# Column Selection

## 1. Context: Processing More Columns Than Needed Is Excess Collection and Copying

An online learning platform stores a `learner_profiles` table containing email, phone number, date of birth, identity document codes, verification details, and account status. The `assessment_results` table stores scores, courses, completion times, and instructor feedback. The analytics team wants to build a **report of learner completion counts by course and term**.

Legacy ETL code reads both tables in full, loads all columns into worker memory, joins them on `learner_id`, writes a temporary file to the data lake, and finally selects only `course_id`, `period`, and `completed_count` to render a chart. The dashboard does not display emails, yet emails, phone numbers, and document references have passed through the worker, temporary files, error traces, and intermediate storage.

The system may achieve the right business output while still creating a **broader data processing footprint than necessary**.

**Column selection** in **processing minimization** is designing queries and pipelines so that each processing step accesses, retains, and forwards only the attributes genuinely required for the specified purpose. Here, a "column" can be a SQL column, a DataFrame field, a JSON property, a message/event field, or a feature in a data-processing job. The name "column selection" originates from table field selection, though the principle extends to other data structures.

The difference from merely **hiding fields in a response** is that column selection should occur **as early as reasonably possible in the processing flow**. Once a pipeline has loaded entire profiles into memory or copied them to another store, dropping excess columns at the final step does not undo earlier accesses and copies.

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, **Column selection** belongs to the **Processing Minimization** chapter, linking **inventorying – sensitivity labeling – purpose and sharing scope – reducing data during processing – masking – retention/deletion – protecting logs, copies, and test data**.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **returned columns**, **authorized columns**, **columns serving as computation inputs**, and **columns actually read by the processing engine**.
2. Establish a **purpose–column contract** for a query or pipeline, including columns depended upon in `WHERE`, `JOIN`, `GROUP BY`, and quality checks.
3. Explain **projection**, **projection pushdown**, **column pruning**, **predicate pushdown**, and engine/storage-format limitations.
4. Refactor `SELECT *` queries, "read whole table" ETL jobs, and full-entity serializers into minimal data selection.
5. Combine column selection with **row-level authorization**, **field-level policies**, masking/redaction, and aggregated data.
6. Design control points across SQL, Spring Data JPA/JDBC, Spark/DataFrames, APIs, events, and output artifacts.
7. Evaluate how sensitive data can still be read indirectly via filter predicates, joins, derived attributes, or intermediate tables.
8. Test column boundaries across sources, intermediates, sinks, logs, caches, backups, and test data.

## 2. Four Column Sets to Distinguish

### 2.1. Not Every Column Appearing in a Flow Plays the Same Role

Consider a business query:

```sql
SELECT course_id, COUNT(*) AS completed_count
FROM assessment_results
WHERE completed = TRUE
  AND term_id = :term_id
GROUP BY course_id;
```

The result has only two columns: `course_id` and `completed_count`. Yet the computation **must evaluate** `completed` and `term_id`. Depending on data layout and execution plan, the engine may read those predicate columns even though it does not return them in the output.

For accurate analysis, separate:

| Column set | Meaning | Example |
| --- | --- | --- |
| **Output columns** | Columns in the final table/artifact | `course_id`, `completed_count` |
| **Computation/dependency columns** | Columns needed to filter, join, group, compute, authorize, or ensure correctness | `completed`, `term_id`, potentially `learner_id` for distinct counts |
| **Policy-authorized columns** | Columns permitted for processing for the actor/purpose/action per authoritative source | Set approved for the statistics job |
| **Physically read/materialized columns** | Columns the runtime actually reads, decrypts, buffers in memory, or forwards | Depends on execution plan and source format |

**Never conclude "only two columns are processed" simply from a `SELECT` returning two columns.** More accurately, "the output has two columns"; determining actual processing requires inspecting the query, dependencies, and execution plan.

### 2.2. Notation Model

For task `J`, define:

- `O(J)`: set of output columns.
- `D(J)`: set of computational dependency columns, including filters, joins, groupings, and authorization checks.
- `A(J)`: set of columns authorized for processing by purpose/policy.
- `R(J)`: set of columns physically read/loaded across processing layers, where observable.

The set of columns **needed for logic** is:

\[
N(J)=O(J)\cup D(J)
\]

A valid design must ensure `N(J)` falls within authorized scope `A(J)`, or uses a **separately permitted transformation/capability** that does not leak source values into unauthorized environments. Even when `N(J)` is small, `R(J)` may be broader due to the engine, SDK, or format. Inspect and narrow that gap whenever protection goals require it.

Do not treat these sets as automatic access control mechanisms; they are a model for reviewing designs.

### 2.3. Three Independent Aspects of Minimization

| Aspect | Question | Example |
| --- | --- | --- |
| **Collection** | Is storing email needed from course registration onward? | Do not require date of birth if unneeded |
| **Processing** | Does the reporting job need to read and pass emails through workers? | Use only completion status, course, and term |
| **Access/sharing** | Which columns may the recipient view? | Auditors receive group figures only |

A pipeline outputting two columns may still over-process in the middle; a minimally processing pipeline still requires **authorization** so unauthorized callers cannot invoke broad-scope queries.

## 3. Purpose–Column Contract: Selecting Columns from Job Goals

### 3.1. Start from the Output Question

Instead of asking "what columns does the table have?", ask:

1. What **business outcome** does the task produce?
2. What precision and granularity suffice for that outcome?
3. Which conditions must filter rows, and which keys must join?
4. Which columns are needed for **permissions and scope**?
5. Which columns must appear in output and which are used only transiently?
6. Which columns serve the purpose not at all?
7. Which people/systems are allowed to see **transient input values**?
8. How long do intermediates, job logs, artifacts, and outputs live?

For example, "completed learner counts by course and term" does not default to needing `email`, `phone`, `birth_date`, `identity_document_ref`, or `support_notes`.

### 3.2. Use-Case Matrix

| Use case | Output columns | Processing columns | Columns to exclude from job |
| --- | --- | --- | --- |
| Course completion rate | `course_id`, `period`, `completed_count` | `completed`, `term_id`, deduplication key if needed | Email, phone, ID docs, payment details |
| Class average score | `course_id`, `average_score` | `score`, `finalized`, `term_id`, course permissions | Passwords, support notes, contact details |
| Send submission error notice | `delivery_status` or safe event | `account_ref` inside sender service, `notification_channel` | Raw submissions, full learner profile |
| Support payment error lookup | `transaction_ref`, `safe_error_code`, `status` | Transaction status, ticket scope | Payment tokens, secrets, full request body |
| Verify certificate | `verification_status`, `certificate_ref` | Minimal evidence in restricted zone | Full documents sent to any caller |
| API performance dashboard | Route template, status class, latency histogram | Request duration, status code | Email, user ID, HTTP body |
| Course dropout analysis | Grouped by course/term | Purpose-evaluated signals | Granular behaviors or unneeded profiles |

Each row is a **design requiring evaluation**, not a blanket permission for any actor. A purpose may be valid while a caller is unauthorized to execute it.

### 3.3. Sample YAML Contract

```yaml
processing_column_contract:
  id: course-completion-aggregation-v1
  owner: learning-analytics
  purpose_id: compute_course_completion_counts
  source:
    dataset_id: assessment_results
    label: CONFIDENTIAL
    categories: [personal_data, assessment_result]
    schema_version: assessment-results-v4
  actor:
    service: approved-reporting-job
    authorized_scope: assigned_reporting_period_and_courses
  allowed_processing_columns:
    - learner_id
    - course_id
    - term_id
    - completed
    - finalized
  output_columns:
    - course_id
    - period
    - completed_count
  prohibited_columns:
    - email
    - phone
    - identity_document_ref
    - authentication_secret
    - support_notes
  transforms:
    - filter_authorized_scope
    - select_required_columns
    - aggregate_distinct_learners
    - review_small_groups
  destination: approved-summary-store
  output_label_review: required
  retention_policy_ref: derived-report-lifecycle
  change_triggers:
    - source_schema_changed
    - purpose_changed
    - destination_changed
    - query_or_job_changed
```

This example intentionally permits `learner_id` inside the **trusted processing zone** for deduplication, while **prohibiting** its export in the summary. Label and policy names are illustrative; real projects require approvals per applicable laws, contracts, and policies.

### 3.4. "Transient-Only" Columns Are Still Processed Data

A column omitted from output yet read to identify users, filter, or join still constitutes processing. Therefore:

- Read it only with an appropriate purpose/authorization.
- Never write transient values to logs.
- Do not carry the column into subsequent steps unnecessarily.
- Do not use a broad analytics environment to read secrets and drop them later.
- Classify and govern paths/retention of intermediate locations.

A requirement "do not expose `learner_id` in output" does not automatically ban internal use of that key when needed and authorized; maintain separate rules for **processing permission** and **disclosure permission**.

## 4. SQL Projection: Basics and the SELECT * Mistake

### 4.1. Unminimized Query

```sql
-- Anti-pattern: reads every column even though the dashboard only needs counts.
SELECT *
FROM learner_profiles AS l
JOIN assessment_results AS r
  ON l.learner_id = r.learner_id
WHERE r.completed = TRUE
  AND r.term_id = :term_id;
```

Risks of this pattern:

- Pulls email, phone, documents, and newly added profile fields.
- Widens intermediate tables and data transmitted between components.
- Makes logging, caching, or serializing full records likely.
- Introduces unintended schema and serializer dependencies.
- Grants data access broader than the purpose.

`SELECT *` does not always mean the engine scans every physical byte, yet when the query output includes every column, controlling data entering downstream layers becomes substantially harder.

### 4.2. Selecting Exact Columns in a Computation

```sql
SELECT r.course_id,
       COUNT(DISTINCT r.learner_id) AS completed_count
FROM assessment_results AS r
WHERE r.term_id = :term_id
  AND r.completed = TRUE
  AND r.finalized = TRUE
  AND r.course_id IN (:authorized_course_ids)
GROUP BY r.course_id;
```

Here `learner_id` remains a dependency column to count **unique learners**. If the business needs completed record counts and data guarantees one row per learner/course/term, `COUNT(*)` may suffice; align on metric definitions to avoid counting resubmissions.

`authorized_course_ids` must be verified server-side from the job's permissions and report scope, never taken raw from the client. For an empty scope set, deny or return empty—**never omit the filter condition**.

### 4.3. Do Not Join Profile Tables Just for Learning Metrics

If `assessment_results` already holds the required keys/criteria, the job need not join `learner_profiles`. Eliminating the join reduces:

- Source assets touched.
- Extra read permissions on the profile table.
- Columns/keys moving through the pipeline.
- Risk of row multiplication from mismatched join cardinality.

This is **minimizing both sources and dependencies**, not merely editing the `SELECT` clause.

### 4.4. COUNT(*) Is Not SELECT *

`COUNT(*)` counts rows under SQL semantics; it **does not request returning all columns** like `SELECT *`. Engines may use indexes or different execution paths depending on the plan. Do not blindly ban `COUNT(*)` with a naive lint rule matching `*`.

### 4.5. Columns in WHERE and JOIN Are Implicit Dependencies

Consider:

```sql
SELECT r.course_id, COUNT(*) AS total
FROM assessment_results AS r
JOIN learner_profiles AS l
  ON l.learner_id = r.learner_id
WHERE l.country_code = :country_code
GROUP BY r.course_id;
```

The query returns only `course_id` and `total`, yet processes `learner_id` and `country_code`; these attributes can link to learners. Filtering by `country_code` can also yield very small group results. **Reducing output columns does not automatically make a computation anonymous.**

## 5. Projection Pushdown and Column Pruning

### 5.1. What Is Projection?

In the relational model, **projection** selects a subset of columns from a relation; SQL `SELECT colA, colB` typically expresses output projection. In data-processing engines, **column pruning** is an optimization eliminating unneeded columns from the plan; **projection pushdown** pushes column-selection requests as close to the data source/reader as supported by the engine and connector.

Logical example:

```mermaid
flowchart LR
    RAW[("Source: 40 columns")] --> READ["Reader fetches only 4 needed columns"]
    READ --> FILTER["Filter / join within scope"]
    FILTER --> AGG["Aggregate"]
    AGG --> OUTPUT[("Output: 2 columns")]
```

The key point is that **the reader does not necessarily transfer 40 columns to the worker**. In many columnar formats or projection-capable connectors, requesting fewer columns reduces I/O, memory, and accessible data surface.

### 5.2. Logical Projection Does Not Guarantee Physical Pushdown

Factors affecting physical behavior:

| Factor | Impact |
| --- | --- |
| Parquet/ORC with pruning-capable readers | May read only needed column chunks, though still reads metadata and dependency data |
| Row-oriented CSV/JSON | Readers typically read/parse bytes or full record structures to locate desired columns |
| JDBC/warehouse connectors | Can push projection into source queries; inspect actual queries executed |
| Views or CTEs | Optimizers may inline/prune or materialize depending on engine/plan |
| Opaque UDFs or full-object serialization | Can force reading more columns than expected |
| Nested fields | Some readers support nested pruning; never assume all formats do |
| `SELECT *` in an upstream branch before projection | Can inflate intermediate data if engine cannot prune it away |
| Early caching/persisting | Can store wide schemas even if final output is narrow |

**Verification goal:** inspect SQL sent to sources, execution plans, columns read at scan nodes, bytes scanned, and intermediate schemas. Do not inspect only the final `.select(...)` line.

### 5.3. Predicate Pushdown Is Not Projection Pushdown

- **Projection pushdown:** requests only needed columns.
- **Predicate pushdown:** pushes row filters (`WHERE`) down to source/reader.

The two techniques complement each other. For example, selecting `course_id` and `score` while filtering `term_id` may require the reader to inspect `term_id` even though it is absent from output. Pushing predicates down reduces rows sent across the network, yet **predicate columns may still be read at the source**.

### 5.4. Sample Execution Plan and Questions to Ask

An illustrative plan:

```text
Scan assessment_results
  Required columns: course_id, learner_id, term_id, completed, finalized
  Filter: term_id = ... AND completed = true
Aggregate by course_id
  Aggregate: count(distinct learner_id)
Output: course_id, completed_count
```

These lines are not exact output from a specific DBMS. When reviewing real plans, ask:

1. Which columns does the scan node require?
2. Is an unneeded profile table scanned or joined?
3. Is a wide table materialized before filtering/aggregating?
4. Which records/bytes move between workers?
5. Do operations touch sensitive columns inside UDFs or partitioning?
6. Might the plan change when data sizes, indexes, or engine versions change?

Execution plans verify efficiency; **they do not verify that access policies are correct**.

## 6. Pushing Column Selection to the Earliest Safe Point

### 6.1. Filter, Select Columns, Then Transform — Without Breaking Dependencies

A pipeline may need these steps:

1. Identify dataset, owner, purpose, and row scope.
2. Access only approved sources.
3. Select columns required for computation and permission checks.
4. Filter rows by term, course, status, and tenant.
5. Join/compute using only necessary keys.
6. Drop temporary columns immediately after the last step needing them.
7. Aggregate/mask according to output content.
8. Validate output/schema before storing or sharing.

Physical order depends on the optimizer. **Do not drop `term_id` before running the filter that needs it**, nor drop `learner_id` before deduplication. The goal is **reducing the presence and access scope of data**, not altering business outcomes unintentionally.

### 6.2. Defining Step-by-Step Dependencies

| Step | Columns needed | Columns retained for next step |
| --- | --- | --- |
| Scope check | `tenant_id`, `course_id`, job permissions | `course_id` and needed compute columns |
| Term filter | `term_id` | No need to keep `term_id` if period comes from validated parameter |
| Completion filter | `completed`, `finalized` | Can drop both columns after filtering |
| Deduplication | `learner_id`, `course_id` | Needed only through distinct operation |
| Aggregate | `course_id`, authorized learner key | `course_id`, `completed_count` |
| Output validation | `course_id`, `completed_count`, group-size policy | Policy-compliant summary |

This is **data-flow reasoning**, not a physical plan prescription for each engine. An operation may hold hash/group keys in temporary memory; govern buffers, spills, and artifacts if they hold sensitive columns.

### 6.3. Materialization and Spill

Even without writing an intermediate table via `INSERT`, engines can create shuffle spills, executor caches, temporary files, or checkpoints. If those steps hold source identifiers, they are data requiring protection.

Reduce columns **before caching/checkpointing/writing** whenever logic permits. For sensitive data, protect temp storage with encryption, read permissions, retention, and failure cleanup.

## 7. SQL with CTEs, JOINs, Subqueries, and Views

### 7.1. Anti-Pattern: Wide CTE, Late Projection

```sql
-- Risks reading or passing excess data through intermediates.
WITH joined_all AS (
    SELECT *
    FROM learner_profiles AS l
    JOIN assessment_results AS r
      ON l.learner_id = r.learner_id
)
SELECT course_id, COUNT(*) AS total
FROM joined_all
WHERE completed = TRUE
GROUP BY course_id;
```

Beyond `SELECT *`, this query introduces duplicate column names across tables, lacks scope, and risks duplicate counting. Some optimizers prune well, yet **relying on optimizer self-correction does not replace purpose/authorization review**.

### 7.2. CTE with Explicit Column Contract

```sql
WITH scoped_results AS (
    SELECT r.course_id,
           r.learner_id
    FROM assessment_results AS r
    WHERE r.tenant_id = :verified_tenant_id
      AND r.term_id = :approved_term_id
      AND r.course_id IN (:server_authorized_course_ids)
      AND r.completed = TRUE
      AND r.finalized = TRUE
)
SELECT course_id,
       COUNT(DISTINCT learner_id) AS completed_count
FROM scoped_results
GROUP BY course_id;
```

The CTE retains only `course_id` and `learner_id` in the logical output of the filter step; predicates still use `tenant_id`, `term_id`, `completed`, and `finalized` at the source. The query does not touch `learner_profiles`. **Further optimization is possible** by clarifying unique keys and predicates while preserving exact results.

### 7.3. JOINs Must Control Both Data and Row Counts

When joining is required:

```sql
SELECT r.course_id,
       r.learner_id,
       c.course_category
FROM assessment_results AS r
JOIN courses AS c
  ON c.tenant_id = r.tenant_id
 AND c.course_id = r.course_id
WHERE r.tenant_id = :verified_tenant_id
  AND c.course_id IN (:server_authorized_course_ids)
  AND r.term_id = :approved_term_id;
```

`tenant_id` and join keys participate in processing without being returned externally. Verify uniqueness and tenant isolation to avoid row multiplication or cross-tenant joins.

### 7.4. SQL Views Are Not Automatic Security Boundaries

A view exposing a subset of columns can aid minimization:

```sql
CREATE VIEW course_completion_source AS
SELECT tenant_id,
       course_id,
       learner_id,
       term_id,
       completed,
       finalized
FROM assessment_results;
```

This example limits only the logical schema; **it does not ensure view users cannot access all tenants**. Configure DB privileges/RLS or appropriate scope predicates. Also check who holds direct `SELECT` on the base table, what security semantics views use in your DBMS, and invoker/definer rights.

### 7.5. Query Planners Do Not Replace Threat Models

An engine optimizing `SELECT *` down to fewer columns in some situations is a performance win, yet:

- Overly broad DB grants can still be abused by different queries.
- Raw SQL logs or UDFs may still touch unneeded columns.
- Views and nested queries may behave differently across optimizer upgrades.
- Workers may still materialize full temp tables before returning results.

Sustainable minimization requires **contracts, access controls, explicit column selection, and tests**, not trusting that "the optimizer will do the right thing."

## 8. Interaction with Row-Level Authorization, Labels, and Masking

### 8.1. Do Not Select Few Columns from the Wrong Records

A query outputting only `learner_id` and `score` still violates policy if instructor A fetches class B's grades. Row scope and column scope are two decisions that must be checked **together**.

```text
Processing permission =
  authorized actor + valid purpose + permitted action
  + authorized rows + authorized source/columns
  + destination + context/obligations
```

This is a conceptual model, not a single boolean expression replacing all controls.

### 8.2. Classify Columns Before Allowing Processing

| Column | Reference category/label | Needed in completion count report? |
| --- | --- | --- |
| `tenant_id` | business_scope | Needed for scope enforcement |
| `course_id` | course_metadata | Needed |
| `term_id` | course_metadata | Needed for term filtering |
| `learner_id` | pseudonymous_identifier / personal_data if linkable | Needed only if metric requires unique learners |
| `completed` | learner_assessment | Needed for condition |
| `email` | personal_data | No |
| `phone` | personal_data | No |
| `identity_document_ref` | sensitive_verification_ref | No |
| `authentication_secret` | authentication_data | No |
| `support_notes` | potentially_sensitive_free_text | No |

Do not treat learner IDs as anonymous merely because names are absent; they can link back to real profiles.

### 8.3. Masking Is a Transformation, Not a License to Process Any Column

If a report only needs `completed_count`, there is no reason to read `email` and mask it. **Not reading email** is generally better than reading it and replacing characters with asterisks. If a business task truly requires matching/deduplication via an identifying attribute, evaluate whether another key or restricted-zone computation suffices.

Masking in the UI after ETL has already copied the data does not remediate prior processing.

### 8.4. Derived Fields Can Also Be Sensitive

An `eligible_for_support` column derived from financial status or a `verified_sensitive_document` boolean can disclose facts the recipient is unauthorized to know. **Selecting only one derived column** does not inherently lower risk to public levels. Label based on meaning, granularity, and inference potential.

## 9. Java/Spring Boot: Repository-Level Projections

### 9.1. Anti-Pattern: Load Full Entity Then Extract a Few Fields

```java
// Should NOT be the default for tables holding sensitive data.
List<LearnerEntity> learners = learnerRepository.findAll();
List<String> codes = learners.stream()
        .map(LearnerEntity::getLearnerCode)
        .toList();
```

This example lets entities carrying email, phone, document references, or new fields enter the persistence context, application memory, debug/tracing, or mapping logic even though the output contains only learner codes. `findAll()` also easily exceeds row/tenant scope if unconstrained.

### 9.2. DTO Projection with Spring Data JPA

```java
package com.example.learning.reporting;

public record CourseCompletionInput(
        String courseId,
        String learnerId,
        boolean completed
) {}
```

```java
package com.example.learning.reporting;

import java.util.List;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface CompletionProjectionRepository
        extends Repository<AssessmentResultEntity, Long> {

    @Query("""
        select new com.example.learning.reporting.CourseCompletionInput(
            r.courseId,
            r.learnerId,
            r.completed
        )
        from AssessmentResultEntity r
        where r.tenantId = :tenantId
          and r.termId = :termId
          and r.courseId in :courseIds
          and r.finalized = true
        """)
    List<CourseCompletionInput> fetchForApprovedScope(
            @Param("tenantId") String verifiedTenantId,
            @Param("termId") String approvedTermId,
            @Param("courseIds") List<String> serverAuthorizedCourseIds);
}
```

**Practical note:** this is only an application fragment requiring entity mappings, packages, dependencies, and service authorization. Never pass client-supplied `serverAuthorizedCourseIds` without verification. If the job only needs aggregates, usually **aggregate directly in SQL** instead of transferring individual `learnerId` values to the application.

### 9.3. Aggregate Directly in the DB When Appropriate

An aggregate repository projection can return:

```java
package com.example.learning.reporting;

public record CourseCompletionSummary(
        String courseId,
        long completedCount
) {}
```

```java
@Query("""
    select new com.example.learning.reporting.CourseCompletionSummary(
        r.courseId,
        count(distinct r.learnerId)
    )
    from AssessmentResultEntity r
    where r.tenantId = :tenantId
      and r.termId = :termId
      and r.courseId in :courseIds
      and r.completed = true
      and r.finalized = true
    group by r.courseId
    """)
List<CourseCompletionSummary> countForAuthorizedScope(
        @Param("tenantId") String tenantId,
        @Param("termId") String termId,
        @Param("courseIds") List<String> courseIds);
```

This snippet is a **fragment inside an appropriate repository interface**, not a standalone Java file. `count(distinct r.learnerId)` returns `long` in JPQL matching the constructor; verify **unique-learner semantics**, small groups, and display permissions. Individual records are read/processed inside the DB under authorization without needing to travel to the Java worker.

### 9.4. Curbing N+1 and Over-Fetch in ORMs

An entity with eager-fetch associations or interceptors auto-loading related profiles can read extra columns/tables despite a narrow target query. DTO projections reduce risk, yet require inspecting real ORM SQL and query plans, especially with nested properties or complex mappings.

**Test against generated queries**, not merely method names or response types. Never enable production SQL parameter logging containing PII to prove query behavior; test with synthetic data, sanitized query templates, and appropriate tools.

## 10. Direct JDBC/SQL: Explicit Contracts in the Query

When using Spring JDBC, explicitly query allowed fields and map to DTOs:

```java
package com.example.learning.reporting;

import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;

public final class CompletionJdbcRepository {
    private final NamedParameterJdbcTemplate jdbc;

    public CompletionJdbcRepository(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<CourseCompletionSummary> summarize(
            String verifiedTenantId,
            String approvedTermId,
            List<String> serverAuthorizedCourseIds) {
        if (serverAuthorizedCourseIds.isEmpty()) {
            return List.of();
        }

        String sql = """
                SELECT course_id,
                       COUNT(DISTINCT learner_id) AS completed_count
                FROM assessment_results
                WHERE tenant_id = :tenantId
                  AND term_id = :termId
                  AND course_id IN (:courseIds)
                  AND completed = TRUE
                  AND finalized = TRUE
                GROUP BY course_id
                """;

        return jdbc.query(
                sql,
                Map.of(
                        "tenantId", verifiedTenantId,
                        "termId", approvedTermId,
                        "courseIds", serverAuthorizedCourseIds
                ),
                (rs, rowNum) -> new CourseCompletionSummary(
                        rs.getString("course_id"),
                        rs.getLong("completed_count")
                )
        );
    }
}
```

This example omits the authorization service. Callers **must verify** tenant, term, and course scope prior to invocation; never treat raw request variables as trusted. `IN (:courseIds)` uses `NamedParameterJdbcTemplate` collection binding, with empty sets handled explicitly to avoid invalid SQL or accidentally dropping scope.

If the job needs an additional output column, the change must go through purpose–column contract review and tests before editing `SELECT`.

## 11. Spark/DataFrames: Select Early, Filter Properly, and Inspect Plans

### 11.1. PySpark Example Explaining the Flow

```python
from pyspark.sql import functions as F

source = spark.read.parquet("approved://assessment-results")

scoped = source.where(
    (F.col("tenant_id") == verified_tenant_id)
    & (F.col("term_id") == approved_term_id)
    & (F.col("course_id").isin(server_authorized_course_ids))
    & (F.col("completed") == True)
    & (F.col("finalized") == True)
)

minimal = scoped.select("course_id", "learner_id")

summary = (
    minimal.groupBy("course_id")
    .agg(F.countDistinct("learner_id").alias("completed_count"))
)

approved_output = summary.select("course_id", "completed_count")
```

This is a **syntax example** for Spark SQL DataFrames where scope variables are computed externally by a trusted system; `approved://` is a conceptual placeholder, not a real connector. Real Spark runs require configuring sources, security, partitioning, job permissions, schemas, execution plans, and sinks.

### 11.2. `select` Does Not Reflect All Read Columns

`minimal = scoped.select(...)` keeps only two columns in that DataFrame's output schema. Yet `where` referenced `tenant_id`, `term_id`, `completed`, and `finalized`; Spark may read those columns at the source to filter. Use `explain(...)` and runtime metrics to inspect pruning and pushdown rather than assuming every connector supports them.

### 11.3. Avoid Caching the Entire Source

Anti-pattern:

```python
# Avoid caching a wide table if the job only needs two columns after filtering.
source = spark.read.parquet("approved://assessment-results").cache()
summary = source.filter(...).select("course_id", "learner_id")
```

The `...` snippet illustrates an anti-pattern, not runnable Python. Caching a wide source stores unneeded sensitive fields; if caching is necessary, cache the filtered, column-selected DataFrame **aligned with purpose, permissions, and plan**. Also protect shuffle spills, checkpoints, temporary tables, and executor storage.

### 11.4. Nested Fields and Schema Evolution

A `profile` struct column contains `email`, `phone`, and `locale`. If only `locale` is needed, select that specific property and verify the reader performs nested pruning:

```python
locale_only = profiles.select(F.col("profile.locale").alias("locale"))
```

With row-based JSON, parsing may require reading the entire blob; "selecting a nested field" does not mean the engine never sees other bytes. Schema evolution can also add sensitive fields inside structs; guard JSON serialization or `struct(*)` expansions to avoid emitting whole objects.

## 12. Data Formats Affect Physical Minimization

### 12.1. Columnar vs. Row-Based

| Source | Benefits or limits of column selection |
| --- | --- |
| **Parquet/ORC** | Columnar layout; commonly supports selective column reads with compatible engines/connectors |
| **CSV** | Readers usually read rows and parse delimiters; output can still hold only needed columns |
| **JSON/NDJSON** | Often must parse objects/lines with many fields before selecting |
| **Relational DB** | Query optimizer/indexes/engine determine plan; SQL projection expresses intent |
| **Document DB** | Projection can restrict returned fields; physical access details depend on engine/indexes |
| **Upstream API** | If upstream only returns full objects, downstream selection does not prevent excess transfer |
| **Message broker** | Messages already hold full payloads before consumers pick fields; reduce at producer/schema |
| **Object file** | Reading an entire file to extract a region may require source-content access; consider safe pre-processing |

**Never equate I/O optimization with privacy policy.** Reading fewer bytes is helpful, yet if a worker still holds permissions to query all columns, tighten permissions; if a reader must parse raw JSON, protect the parsing zone or fix the upstream data contract.

### 12.2. Columnar Formats Do Not Create Permissions

Parquet may store emails in separate column chunks, yet anyone permitted to read the underlying object can still read that column unless catalog/engine/storage authorization enforces restrictions. Column pruning reduces processing for **this query**, not another query reading forbidden data.

### 12.3. Exports Should Not Copy Entire Source Files

If the goal is a three-column report, do not copy an 80-column CSV file to a shared store and tell the recipient to open only the first three columns. Produce a **new derived artifact** with minimal schema and managed labels, purpose, recipient, and retention.

## 13. Policy Models and Column Control Mechanisms

### 13.1. Decisions Based on Purpose, Subject, and Action

Conditions to evaluate:

- Is the actor/job permitted to process the dataset?
- Does the row scope cover that record?
- Which fields does the purpose require?
- Do field categories and labels prohibit processing in this environment/job?
- Is a column transient-only or forwarded downstream?
- Is approval, masking, or aggregation required for output?

**Prohibiting output** and **prohibiting read/processing** are distinct permissions. A verification service may read ID documents inside a protected zone to return `VERIFIED`, while callers must not receive scans or internal metadata.

### 13.2. Illustrative Permission Matrix

| Role/job | Read for computation | Return/copy externally | Conditions |
| --- | --- | --- | --- |
| Learner viewing progress | Own profile fields needed for screen | Self-service DTO only | Authentication, ownership |
| Instructor viewing grades | Assigned class results | Display ID, score, status | Course assignment and action |
| Summary reporting job | Course, term, status, unique-count key | Aggregates only | Approved scope, small-group checks |
| Verification unit | Documents needing review in dedicated zone | Verification status or minimal approved record | Purpose/recipient/retention |
| SRE debugging | Error codes, request ref, processing state | Safe event metadata | Ticket scope and audit |
| External auditor | Per specific data agreement | Approved, data-reduced export | Verified recipient, channel, expiry |

Never use `ADMIN` as a blanket exception letting jobs read all columns. Over-privileged jobs still over-process even when final output drops fields.

### 13.3. Dynamic Column Selection Must Use Server-Side Allowlists

An API allowing column selection:

```text
POST /api/reports/query
{
  "purpose": "completion_summary",
  "requestedColumns": ["course_id", "completed_count", "email"]
}
```

The server must verify the caller's purpose and intersect requested columns with policy and schema contracts. Never concatenate request column names directly into SQL; **query parameters do not parameterize SQL identifiers**, so column names must be resolved from a trusted registry/allowlist explicitly mapped to server-controlled expressions.

### 13.4. Column Selection Pseudocode

```text
function planProcessing(actor, source, purpose, requestedAction):
    if not authorized(actor, source, requestedAction, purpose):
        return DENY

    contract = loadApprovedPurposeColumnContract(source, purpose)
    if contract missing or source.schemaVersion unsupported:
        return REQUIRE_REVIEW

    permitted = policy.allowedProcessingColumns(actor, source, purpose)
    dependencies = plan.requiredColumnsFor(
        contract.outputColumns,
        contract.filters,
        contract.joins,
        contract.aggregations,
        contract.qualityChecks,
        contract.rowAuthorization
    )

    if not dependencies subsetOf permitted:
        return DENY_OR_APPROVED_SPECIALIZED_WORKFLOW

    query = buildFromAllowlistedExpressions(
        rows=verifiedRowScope(actor, source),
        columns=dependencies,
        transformations=contract.transforms
    )

    outputContract = contract.authorizedOutputFor(
        actor, requestedAction
    )
    return EXECUTE_WITH_CHECKS(query, outputContract)
```

This is a conceptual framework; a few lines of code cannot infer dependencies of arbitrary UDFs. Use schema registries, plan analyzers, reviews, and live testing. If indirect column access cannot be verified, do not fall back to broad permissions.

## 14. Data Quality and Correctness of Column Selection

### 14.1. Reducing Columns Must Not Corrupt Results

For example, a course completion report must decide:

- Do learners complete based on the latest record or any submission?
- How many duplicate records exist from retries?
- Should dropped enrollments be excluded?
- How is one learner enrolled in multiple courses counted?
- Which status is `FINALIZED` and which result is effective?

Dropping `finalized` or deduplication keys to "save columns" breaks report accuracy. Proper minimization **keeps sufficient columns for justified logic**, rather than cutting blindly.

### 14.2. Technical Fields Also Require Evaluation

`tenant_id`, `term_id`, `record_version`, `event_time`, and `source_system` may be needed for integrity or authorization. They do not necessarily need to be emitted to recipients, yet may be essential inside trusted computation.

| Column | When potentially needed | When removable |
| --- | --- | --- |
| `tenant_id` | Multi-tenant isolation checks | After partitioning output properly to authorized scope |
| `event_time` | Selecting latest version or assigning period | After window/dedup if output uses verified period |
| `record_version` | Selecting effective state | After version/lineage resolution |
| `source_system` | Deduplicating records, quality checks | After source reconciliation |
| `learner_id` | `COUNT DISTINCT` or deduplication | Before emitting summary |

### 14.3. Aggregates Can Still Cause Inference

Outputting `completed_count` by class is unsafe when a class has one learner. Comparing two reporting periods can also infer an individual's change. Apply **disclosure controls** for small groups, query scope, and report combinability rather than relying solely on fewer columns.

## 15. Processing Minimization with Events and Data Products

### 15.1. Consumers Need Only Part of an Event

A `learner_updated` event holding the entire profile reaches notification, analytics, search, queues, and DLQs even when each consumer needs only a few fields. Consumer-side `select` runs **after the full payload has already spread**.

Design **business-need-driven events**:

```json
{
  "eventType": "assessment_finalized",
  "schemaVersion": 2,
  "assessmentRef": "A-718",
  "courseRef": "C-07",
  "outcome": "FINALIZED"
}
```

A notification service can use the reference to call an authorized API to send messages instead of carrying emails and full profiles in every message.

### 15.2. Producer-Side Minimization

When an event bus must carry a payload, trim fields at the producer and define clear schemas/owners:

- Which purpose does the event type serve?
- Which consumers are authorized to receive it?
- Which fields do consumers actually need to act?
- Does a new schema version carry out-of-contract sensitive data?
- Do keys, headers, or metadata contain emails, session IDs, or tokens?
- How long do retries, DLQs, archives, and message logs retain payloads?

This reduces **data transmission scope**, not merely per-consumer field usage.

### 15.3. Data Products and Feature Pipelines

A dashboard data product should publish a purpose-scoped schema rather than building a "golden full profile" table with shared access. ML pipelines should use only features with valid purpose, basis, and controls; labels/targets can be sensitive attributes, and derived features can re-identify individuals.

Never assume converting data into embeddings/feature vectors removes privacy sensitivity. Check lineage, sources, inference potential, recipients, and retention for both feature stores and model inputs.

## 16. Worker Permissions, Temp Tables, and Processing "Blind Spots"

### 16.1. Selecting Columns While the Service Account Has Overly Broad Privileges

Suppose a job uses a service account with `SELECT` on all profile tables, though current code queries only a few columns. This **reduces data used in the current run**, yet the service account remains capable of reading far more than needed if code changes, queries are abused, or credentials are compromised.

Therefore, pair column selection with:

- Read privileges limited to job-appropriate tables/views/datasets.
- Column-level grants or column-reduced views where appropriately supported by the DBMS.
- Source-side tenant/row-level policies or equivalent enforcement layers.
- Time-limited access or managed job identities.
- Auditing of sensitive source queries and privilege changes.

**Never treat a code-level allowlist as the sole barrier** when the runtime identity is permitted to read all columns.

### 16.2. Temp Tables Are Real Data

Operations generating intermediate data include:

- `CREATE TEMP TABLE AS SELECT ...`.
- `cache()`, `persist()`, or checkpoints in Spark.
- Worker disk shuffle spills.
- Temporary Parquet/CSV files in buckets.
- Pipeline snapshots and retry artifacts.
- Query result caches, notebook outputs, BI extracts.
- Debug dumps and crash/core dumps.

If a temp table contains `learner_id`, it remains personal data or a linkable reference. Once aggregation finishes, do not keep temp tables holding per-learner data beyond the purpose.

### 16.3. Enforce Permission Boundaries Stage by Stage

```mermaid
flowchart TD
    RAW[("Source: profiles and results<br/>with many sensitive columns")]
    SCOPE["Stage 1: authorized rows + required columns"]
    TEMP[("Stage 2: transient keys for dedup<br/>restricted processing zone")]
    AGG["Stage 3: aggregate + quality check"]
    OUTPUT[("Stage 4: label-reviewed summary")]
    SHARE["Stage 5: recipient-specific delivery"]
    RAW --> SCOPE --> TEMP --> AGG --> OUTPUT --> SHARE
    TEMP -.-> RET["Delete/expire temp, spill, cache"]
    OUTPUT -.-> POLICY["Output retention and permissions"]
```

Key boundary rule: never send Stage 2 transient data to a BI warehouse or distribution service that only needs Stage 4 output. Separate compute workers from delivery workers whenever that narrows privileges.

### 16.4. Reconcile Column Scans Against Runtime Reality

A narrow SQL view does not guarantee ETL temp tables are narrow. A DataFrame `select(...)` does not prove Spark spills never held earlier fields. Verify **what data paths actually exist at runtime**, especially on retries, failure paths, and backups.

## 17. APIs, Dashboards, and Exports: Processed Columns Must Match Destinations

### 17.1. Do Not Let the Dashboard Dictate All Column Policies

A dashboard displays 3 columns, yet the BI connector reads a 50-column source table and "Export underlying data" downloads everything. A narrow display does not mean a narrow processing pipeline.

Design should:

1. Create dashboard data products/views with minimal schemas.
2. Restrict connector privileges by purpose.
3. Disable raw data export for audiences needing only visualization.
4. Inspect filters, drill-downs, tooltips, autocomplete, and caches.
5. Evaluate output labels, small groups, and inferable subjects.

### 17.2. REST/GraphQL Are Not Computation Boundaries

An API may return:

```json
{
  "courseId": "C-07",
  "period": "2026-Q4",
  "completedCount": 138
}
```

This is a good output contract for a statistics use case, **yet you must still inspect what the backend read**. If the backend calls `findAll()` to load thousands of PII-laden entities and counts in Java, processing minimization is not achieved.

GraphQL selection sets letting clients pick few fields likewise do not reduce database reads if resolvers over-fetch or DataLoaders cache full entities. Evaluate query planners, service/repository projections, and field resolver authorization separately.

### 17.3. Export Field Selection Differs from Export Permission

Suppose an instructor can view `score`, `submission_status`, and learner codes for their class. That does not grant `EXPORT_BULK` across all classes. Exports must evaluate simultaneously:

- Row/course/tenant scope.
- Field/output schema set.
- `READ_ONLINE` vs. `EXPORT_SELECTED/BULK` actions.
- Purpose and recipient.
- Necessity of a local download.
- Artifact labels, links, TTL, audits, and copy handling.

Apply **post-serialization schema validation** to catch fields injected by export tools, such as hidden XLSX sheets, PDF metadata, or nested JSON data.

### 17.4. Principle: "Do Not Export the Source and Tell the Recipient to Filter"

Sending a CSV containing email, phone, and scores to a partner with instructions to "only use `course_id`" is not minimization. Generate an output containing only authorized fields **before data leaves the trust boundary**.

## 18. Logs, Traces, SQL Diagnostics, and Duplicated Data

### 18.1. Correct Processing Code, Broken Logging

A query selects only `course_id` and `learner_id` to aggregate, yet middleware logs the entire request or dumps rows on error. Transient values still enter logging systems, which often have different access controls, retention, and vendors than the source.

Avoid:

```java
// Do NOT do this with results containing personal data or linkable identifiers.
log.debug("records={} request={}", rawAssessmentRows, requestDto);
```

Better practice:

```java
log.info(
    "event=completion_job_finished reportType={} termRef={} rowCount={} outcome={}",
    "course_completion",
    safeTermRef,
    outputRowCount,
    "SUCCESS"
);
```

`safeTermRef` must be a validated reference containing no sensitive data. Logs still need classification, permissions, and purpose-based retention.

### 18.2. Bind Parameters and Query Plans

SQL diagnostics can capture:

- Raw SQL alongside sensitive parameter values.
- Filter values like email, account ID, or document numbers.
- Query samples or input rows.
- Parse/serialization errors containing documents.

Never enable `show SQL parameters` or full bind-value tracing in production by default. Monitor query templates, duration, row counts, bytes scanned, schema/column names, and safe error codes. Sensitive column names can themselves be metadata requiring governance if they reveal protected attributes.

### 18.3. Correlation for Purpose

In some investigations, job IDs, trace IDs, or request IDs are needed for tracing. These identifiers **are not credentials** and should not embed emails or case numbers directly in the string. Access to logs linked by those IDs still needs governance, as they can trace back to individuals in other systems.

### 18.4. Job Telemetry Minimization

A job event might look like:

```json
{
  "eventType": "report_job_completed",
  "jobRef": "JOB-018",
  "sourceSchemaRef": "assessment-results-v4",
  "purposeRef": "compute_course_completion_counts",
  "selectedColumnCount": 5,
  "outputColumnCount": 3,
  "outputRows": 12,
  "result": "SUCCESS"
}
```

Even output counts and IDs can leak info in small-group contexts; check telemetry recipient permissions. Column counts alone do not always suffice for investigations: security audits may need actor, action, source, and timestamp, yet **never need copies of every column value**.

## 19. Column-Level Data Lineage and Transformation Controls

### 19.1. Recording Source – Dependency Column – Output Relationships

A `completed_count` output may depend on:

```text
assessment_results.course_id  ──────────────┐
assessment_results.term_id    ── filter ────┤
assessment_results.completed  ── filter ────┤
assessment_results.finalized  ── filter ────┤
assessment_results.learner_id ── distinct ──┤
                                            v
                              course_completion_summary
                              course_id, period, completed_count
```

Not every dependency column **appears directly** in the output expression, yet it can determine which rows contribute to output. Lineage recording only `completed_count <- learner_id` while omitting `completed`, `term_id`, and `finalized` misses vital impact context.

### 19.2. Metadata to Record

```yaml
column_lineage:
  job_id: JOB-018
  purpose_id: compute_course_completion_counts
  source_ref: assessment-results-v4
  output_ref: course-completion-summary-v2
  dependencies:
    - source_column: assessment_results.course_id
      role: group_key
    - source_column: assessment_results.learner_id
      role: distinct_key
    - source_column: assessment_results.term_id
      role: filter
    - source_column: assessment_results.completed
      role: filter
    - source_column: assessment_results.finalized
      role: filter
  output_columns:
    - course_id
    - period
    - completed_count
  transformations:
    - authorized_filter
    - distinct_aggregation
  source_label: CONFIDENTIAL
  output_label: REVIEW_REQUIRED
  owner: learning-analytics
  policy_ref: course-completion-aggregation-v1
```

This is a directional schema. Never store actual sensitive column values in lineage metadata; govern access to metadata itself since it reveals schemas and data paths.

### 19.3. Labels Are Not Simply "Max of All Sources" in Every Case

For verbatim copies, source protection obligations must remain active. For verified aggregated outputs, a different label may be proposed, **based on derived content, inference risk, recipients, and policy**. Never auto-mark `PUBLIC` simply because the output omits `learner_id`.

### 19.4. Column Changes Alter Lineage and Policy

If a developer adds `email` to a query "for debugging," that alters the data flow even if the final output stays unchanged. Review must check:

- Who/what will be permitted to read `email`?
- Does `email` traverse caches, UDFs, serializers, logs, or temporary artifacts?
- Is there a lower-data way to debug?
- Must privacy/security impact assessments or vendor contracts be updated?
- Which tests must change?

Never treat "the API response didn't change" as a sign of a harmless edit.

## 20. Retention and Deletion of Intermediates and Derived Data

### 20.1. Places to Account For

| Storage location | What might it contain? | What to check |
| --- | --- | --- |
| Database source | All business columns | Table/column/record permissions, source retention |
| Engine memory | Read columns, processing keys | Workload permissions, crash dumps, isolation |
| Temp/spill files | Intermediate data, potentially IDs | Encryption, permissions, cleanup schedule |
| Spark/ETL cache | Wide DataFrame schemas | Cache post-projection, TTL, release |
| Data lake stage | Temporary partitions, Parquet/CSV | Labels, ACLs, lifecycle |
| Job logs/traces | Query text, field names, input values if mislogged | Sanitization, retention, export controls |
| Analytics output | Approved derived columns | Labels and disclosure controls |
| Backup/snapshot | Copies of both sources and artifacts | Restore/reconcile, policy-based deletion |
| Test/dev clones | Potentially production copies | Use synthetic; dedicated scope/expiry if real data required |
| Partner exports | Copies sent to recipients | Contracts, purpose, expiry, post-use handling |

### 20.2. Column Selection Simplifies Deletion

If a pipeline **never** copied `identity_document_ref` into the lake, there is no copy there to hunt down and delete during lifecycle cleanup. However, columns used transiently (like `learner_id`) still need cleanup procedures for temp files, logs, and copies if any exist.

### 20.3. Source and Output Expirations May Differ

Quarterly aggregates may be kept for a different duration than individual scorecards. Do not derive output retention solely from source labels, nor treat low-column outputs as retainable forever. Require clear purpose, end trigger, basis, and review ownership.

### 20.4. On Valid Deletion Requests

1. Identify relevant source subjects, fields, and versions.
2. Use column lineage to locate dependent outputs/artifacts.
3. Assess whether outputs remain individually linkable, hold sensitive data, or are sufficiently distant aggregates handled under separate policy.
4. Inspect caches, temps, indexes, exports, backups, and partners.
5. Handle copies within control boundaries per active obligations/exceptions.
6. Verify results and clearly record remaining retention windows or unverifiable targets.

Never claim "all traces deleted" solely because `DELETE` succeeded on the source table; equally, do not blindly delete audit data under retention obligations without assessment.

## 21. Full Case Study: Course Completion and Average Score Report

### 21.1. Business Requirements

Academic affairs needs an internal dashboard containing:

- `course_id`.
- `period`.
- `completed_learner_count`.
- `average_final_score`.

An external auditor only needs `course_id`, `period`, and `completed_learner_count` within an approved scope. There is no need to receive learner lists, emails, phone numbers, verification records, or support notes.

### 21.2. Source Inventory

| Source | Columns | Classification and need |
| --- | --- | --- |
| `learner_profiles` | `learner_id`, `email`, `phone`, `birth_date`, `identity_document_ref` | PII and protected documents; unneeded for computation |
| `assessment_results` | `tenant_id`, `course_id`, `learner_id`, `term_id`, `score`, `completed`, `finalized`, `attempt_id` | Selected columns needed for filtering/counting/scoring |
| `courses` | `course_id`, `course_title`, `course_category` | Potentially needed if dashboard groups further |
| `support_tickets` | `ticket_id`, `learner_id`, `notes` | Unrelated to this report's purpose |

Reducing the number of **sources touched** can matter more than optimizing the `SELECT` of an unneeded join.

### 21.3. Initial Anti-Pattern

```sql
-- Illustrative query that must NOT be used as the final report.
SELECT *
FROM learner_profiles AS l
JOIN assessment_results AS r
  ON l.learner_id = r.learner_id
JOIN support_tickets AS t
  ON t.learner_id = l.learner_id;
```

This query not only processes unneeded PII and free text, it can also **multiply rows** because one learner has multiple tickets and submissions. Aggregating `COUNT(*)` afterward yields wrong reports.

### 21.4. Column Selection Design and Single-Result Normalization

If `assessment_results` stores multiple attempts, define which attempt counts as the final result. Suppose a grading workflow sets an `is_effective_result` flag guaranteeing one row per course/term/learner. Computation needs only the normalized result source:

```sql
WITH effective_results AS (
    SELECT r.course_id,
           r.learner_id,
           r.score,
           r.completed
    FROM assessment_results AS r
    WHERE r.tenant_id = :verified_tenant_id
      AND r.term_id = :approved_term_id
      AND r.course_id IN (:authorized_course_ids)
      AND r.finalized = TRUE
      AND r.is_effective_result = TRUE
)
SELECT course_id,
       COUNT(DISTINCT CASE
           WHEN completed = TRUE THEN learner_id
       END) AS completed_learner_count,
       AVG(score) AS average_final_score
FROM effective_results
GROUP BY course_id;
```

**Explicitly stated assumptions:** `is_effective_result` is verified to select only effective results; `score` exists only on graded records and averages per approved definition; `AVG(score)` ignores `NULL` in SQL, which may or may not fit business rules. Without such a flag/key, design proper version selection rather than inventing a nonexistent predicate.

### 21.5. Verifying Dependency Fields

| Query component | Columns used | Present in output? |
| --- | --- | --- |
| Tenant/course permissions | `tenant_id`, `course_id` | Course ID only |
| Reporting term | `term_id` | Period can come from approved parameter |
| Effective result selection | `finalized`, `is_effective_result` | No |
| Count completers | `completed`, `learner_id` | Count only |
| Compute average | `score` | Average value only |

Neither `email`, `phone`, `identity_document_ref`, nor `support_notes` appears in this use case's dependencies.

### 21.6. Separating Internal and External Outputs

Internal dashboard can use:

```json
{
  "courseId": "C-07",
  "period": "2026-Q4",
  "completedLearnerCount": 138,
  "averageFinalScore": 87.6
}
```

External auditor needs only:

```json
{
  "courseId": "C-07",
  "period": "2026-Q4",
  "completedLearnerCount": 138
}
```

Values are **synthetic figures**. Never share one "full report" file and tell the external recipient to view only the first three columns. Each output gets its own schema, permissions, recipient, purpose, label, and retention.

### 21.7. Reduced Data Path

```mermaid
flowchart LR
    R[("assessment_results: many columns")]
    S["Approved scope + filter + selected dependencies"]
    A["Aggregate distinct learners / score"]
    C["Validate counts, small groups, labels"]
    I[("Internal summary")]
    E[("External summary: 3 columns only")]
    G["Authorized delivery"]
    R --> S --> A --> C
    C --> I
    C --> E --> G
```

The pipeline never joins `learner_profiles` or `support_tickets`; `learner_id` stays inside the computation zone and never enters exports. If the dashboard adds per-learner drill-down, that is a **new use case requiring its own contract and permissions**.

### 21.8. Required Actions Beyond the Query

1. Approve course and term scope.
2. Review semantics of "completed" and average score.
3. Verify source labels, owners, and dependency columns.
4. Inspect execution plan for column pruning.
5. Inspect temp tables/caches, logs, and actual ETL results.
6. Assess small groups and output inference risk.
7. Apply dashboard and partner export permissions.
8. Attach labels/lineage/retention to both output artifacts.
9. Test schema edits, permissions, and job context changes.

### 21.9. Common Implementation Pitfalls

- Confusing `COUNT(*)` with unique learners despite multiple attempts.
- Selecting `course_id` and `score` while forgetting finalization status.
- Instantiating full user entities in memory just to read `learner_id`.
- Joining the profile table to fetch `email` even when unused.
- Writing learner-ID intermediates out to a broad warehouse after aggregating.
- Failing to filter tenant before running the job.
- Allowing dashboards to export raw rows even when UI shows charts only.
- Downgrading summary labels to PUBLIC when single-learner groups exist.
- Retaining temp files long-term or restoring from backups with stale permissions.

## 22. When a System Cannot Push Down Column Selection

### 22.1. Wide Structured JSON Payloads

An upstream API returns only `full_learner_record` without `fields` or narrow views. Even if the consumer keeps only three fields after parsing, **the full payload crossed the network and consumer memory**.

Mitigation paths:

1. Propose that upstream build a purpose-specific endpoint/DTO.
2. Place an **authorized intermediary service** to reduce data closer to the source; weigh intermediary costs/risks.
3. If upstream cannot change, govern the consumer as a full-source processing zone: permissions, logs, caches, egress, retention, and reviews.
4. Document the limitation in data maps/risks; do not falsely report physical minimization as complete.

### 22.2. Batch Data Requiring Full File Reads

Some file formats require scanning/parsing entire contents to extract one field. Options:

- Migrate to projection-friendly formats where appropriate.
- Split purpose-specific data products at creation time.
- Partition data and protect processing zones/temporary storage.
- Drop unneeded columns immediately after parsing; never emit them to sinks.
- Reduce files/partitions/records accessed and logging verbosity.

**Selecting fewer output columns remains valuable** even when physical reads cannot be fully avoided, provided residual risks are accurately documented.

### 22.3. Minimization Must Still Fail Safely

When schemas change or connectors lack projection support, applications must not silently fall back to `SELECT *`. Fail, require review, or route to a tighter path. Prevent jobs from "self-healing" by reading all fields and filtering later in overly broad zones.

## 23. Testing: Proving Queries and Pipelines Select Only Needed Columns

### 23.1. Column Contract Tests

| Test | Purpose | Expected result |
| --- | --- | --- |
| SQL/DAO returns minimal DTO | Prevent over-fetch | No email, phone, secret, notes |
| Statistics-purpose job | Control dependencies | Only needed group/filter/dedup/score columns |
| Source adds `sensitiveComment` field | Prevent schema drift | New field does not enter job/output |
| Swap course/tenant ID | Row-level authorization | No cross-tenant processing or output |
| User requests `email` via API | Dynamic field allowlist | Rejected/omitted per contract; no raw SQL concatenation |
| CTE/Join includes extra profile table | Detect unneeded sources | Query or plan avoids joining that table |
| Projected Parquet read | Projection pushdown | Scan node requests only relevant columns where supported |
| Wide CSV/JSON input | Identify limits | Flag that parsing touches raw payload; protect read zone |
| Cache DataFrame pre-projection | Control intermediates | No out-of-policy excess materialization |
| Spark spill/checkpoint | Protect scratch | Temp ACLs, encryption/retention, and proper cleanup |
| Small-group aggregate query | Disclosure/inference | Reviewed/suppressed per policy pre-release |
| New nested JSON field | Control serializer | Output remains within allowlist |
| Failed query with raw parameter | Telemetry minimization | Log records only error code/template, not values |
| CSV/XLSX export | Inspect artifacts | Only authorized columns; no hidden sheets/extra metadata |
| Async worker job permissions changed | Revalidation | Job blocked/reviewed as needed |
| Backup restores old artifact | Lifecycle and permissions | Revoked data is not re-published |
| Test data | Avoid unneeded copies | Synthetic fixtures; no full production imports |

### 23.2. Negative Assertions with Canary Data

Create synthetic records containing canary fields:

```json
{
  "learner_id": "L-101",
  "course_id": "C-07",
  "completed": true,
  "email": "canary-do-not-export@example.test",
  "identity_document_ref": "CANARY-ID-DO-NOT-PROPAGATE",
  "support_notes": "CANARY-PRIVATE-NOTE"
}
```

End-to-end tests assert canary strings **never appear** in:

- API/report outputs.
- Job-created temp files if unneeded by purpose.
- New events/queues/DLQs.
- Logs/traces/debug dumps.
- BI exports, previews, search indexes.
- External artifacts and test telemetry backend records.

Not seeing a canary in responses **does not prove** the source engine never read it. Combine query/plan inspection, flow checks, and instrumentation.

### 23.3. Positive Assertions: Preserve Correctness

Avoid breaking functionality through minimization:

- Instructors still see exact scores for assigned courses.
- Reports still count unique learners accurately without double-counting attempts.
- Reporting terms, `finalized` predicates, and tenant scope remain active.
- Analytics tools still compute approved data-quality metrics.
- Security audits still identify actor/action/outcome sufficiently for investigations.
- Small groups follow approved disclosure rules.

**Negative tests + positive tests + plan/runtime inspection** form the required triad: no leaks, intact business logic, and genuine reduction of intermediate data.

### 23.4. CI Guardrails

Feasible controls:

1. Lint or review `SELECT *` in queries touching sensitive data; avoid falsely blocking `COUNT(*)`.
2. Contract tests checking output and dependency column lists against registries.
3. Tests ensuring DTOs never serialize entities or out-of-allowlist nested fields.
4. Query plan/snapshot comparisons for critical jobs, accounting for DB version/distribution changes.
5. Schema evolution tests when adding sensitive fields.
6. SQL parameter logging / HTTP body logging checks in test environments using canaries.
7. Reviews of permission changes and service account rosters.
8. Alerts when output schemas gain new fields or jobs read uninventoried datasets.

Guardrails need an exception-review owner; extra columns in a plan are not always violations if required for filtering/authorization.

## 24. Monitoring Effectiveness and Processing Quality

### 24.1. Suggested Metrics

| Metric | Meaning | Limitation |
| --- | --- | --- |
| Source columns requested by job | Level of column selection | Insufficient to tell if columns are sensitive |
| % of allowed columns actually used | Detects unused columns | Contract needs updating when purpose changes |
| Bytes scanned / bytes transferred | I/O and egress impact | Varies with storage/format/compression |
| Intermediate temp/cache volume | Copy risk and cost | Few bytes do not prove zero secrets |
| Datasets touched by pipeline | Source access surface | A single dataset can still be highly sensitive |
| Sensitive-category columns in intermediates | Minimization quality | Requires observation or real audits |
| Unreviewed schema changes | Drift risk | Must inspect mappings/serializers |
| `SELECT *` queries in sensitive zones | Anti-patterns needing review | Some operational queries have different valid scopes |
| % of jobs with lineage/owner/purpose | Traceability | Metadata existence does not guarantee enforcement |
| Disclosure-reviewed output rows/groups | Inference risk | Reviews must verify quality |
| % of expired artifacts processed | Lifecycle | Must include related backups/exports |

### 24.2. Do Not Optimize the Wrong Target

A target like "cut column count by 50%" may push developers to drop `tenant_id` or `finalized`, breaking authorization or counts. A query reading only `authentication_secret` remains critically sensitive. Measure:

1. **Necessity** of each column.
2. **Sensitivity** and the environment processing it.
3. **Correctness** of the computation.
4. **Efficiency** in I/O/memory and copy reduction.
5. **Enforcement** of policies, retention, and access controls.

### 24.3. Reviews When Sources and Jobs Change

Triggers should include:

- Adding/modifying/deleting columns in tables or event schemas.
- Changing metric definitions, filter predicates, or deduplication keys.
- Changing recipients, purposes, or contract scope.
- Moving from SQL DB to data lakes, new formats, or connectors.
- Adding JOINs/UDFs, debug logging, caches/checkpoints, or exports.
- Upgrading engines/optimizers in ways that alter physical plans.
- Discovering new labels or data categories.
- Receiving deletion requests, retention changes, or data incidents.

## 25. Responding When a Pipeline Already Processed Excess Columns

### 25.1. Scenario: PII Leaked into Temporary Data Lake Storage

An ETL job ran `SELECT *` from `learner_profiles` and `assessment_results`, saving a wide table to the data lake, then used only score columns for statistics. A BI role can read the temp table.

Response workflow:

1. **Contain:** restrict read permissions on the wide table and halt further unneeded writes.
2. **Identify:** pinpoint job/version, source tables, sensitive columns, buckets/partitions, and authorized users/services.
3. **Trace:** inspect lineage, logs, exports, caches, query history, snapshots, backups, and downstream jobs.
4. **Assess:** separate potential access from observed access; evaluate impact and applicable obligations.
5. **Correct:** replace `SELECT *`, drop unneeded JOINs, define source projections, use narrow views/roles.
6. **Remediate copies:** handle identifiable temp tables, files, indexes, and copies per policy.
7. **Verify:** re-run with canaries, query plans, ACLs, output schemas, and access tests.
8. **Prevent:** add contracts/CI guardrails and schema-change reviews.

Never conclude "no incident because the dashboard did not display email"; assess **what data was processed and who could access it**.

### 25.2. Scenario: Two-Column Query Leaks via UDF

A UDF accepts a full personal-data object and returns two computed values. On error, the UDF serializes its input into the exception message. Despite a narrow output schema, logs hold raw objects.

Measures:

- Replace UDF arguments with minimal attributes, not full records.
- Never place source data in error text.
- Inspect UDF input fields/schemas and stdout/stderr destinations.
- Restrict worker temp/cache/permissions.
- Review emitted logs and fix regression tests.

### 25.3. Scenario: Reclassified Upward After Report Release

Some sources are relabeled `RESTRICTED` after discovering sensitive data or new contract terms. Never assume all summaries must be deleted immediately; evaluate **actual output**, lineage, inference risk, recipients, and obligations. You may need to restrict distribution temporarily during reassessment, revoke stale links, and handle copies within controllable scope.

## 26. Applied Exercise

A development team operates a reporting system for a learning platform. Source `assessment_results` has 28 columns: `tenant_id`, `course_id`, `learner_id`, `term_id`, `score`, `completed`, `finalized`, `attempt_id`, `event_time`, `email`, `phone`, `identity_document_ref`, `support_notes`, and others. An auditor needs only completed learner counts per course/term. Currently ETL reads Parquet into Spark, runs `select("*")`, joins learner profiles, caches, computes counts, and exports CSV.

### 26.1. Practical Tasks

1. Write a specific purpose and definition of `completed_learner_count`, including handling multiple attempts per person.
2. Tabulate **output columns**, **dependency columns**, **authorized columns**, and columns excluded from the job.
3. Classify `learner_id`, `email`, `score`, `identity_document_ref`, and `support_notes` using an illustrative taxonomy.
4. Write a SQL projection counting completed learners per course, scoped by authorized tenant/term/course.
5. Explain why the query must read certain columns in `WHERE` even though they do not appear in `SELECT`.
6. Determine whether `learner_profiles` must be joined; if so, state exact columns and rationale.
7. Write a Spark DataFrame flow using scoped `select`, aggregation, and plan inspection.
8. Compare **physical column pruning** impact when the source is Parquet vs. CSV/JSON.
9. Explain why `COUNT(*)` does not share the semantics of `SELECT *`.
10. Design service account permission limits so the job cannot read `authentication_secret`.
11. Describe how to verify intermediate/cached DataFrames and spills retain no out-of-purpose PII.
12. Propose distinct output schemas for internal dashboards vs. external partners.
13. Evaluate re-identification risk for a single-learner group.
14. Design canary tests proving emails and documents do not enter out-of-scope outputs/logs/caches.
15. Build column lineage including columns used in filters, joins, and deduplication.
16. Propose a lifecycle for job artifacts, temp files, retries, logs, and backups.
17. Describe the response workflow upon discovering the job stored full user profiles in a temp data lake over the past month.
18. Define three KPIs reflecting **privacy, correctness, and performance**.
19. Identify two cases where cutting columns could corrupt results or break access controls.
20. Propose a review process when the source table adds `private_assessment_note`.

### 26.2. Reference Guidance

A strong solution will:

- Omit joining the profile table if unnecessary.
- Filter tenant/course/term from trusted permissions.
- Read only columns used in filters, distinct keys, and metrics.
- Restrict `learner_id` to the approved compute zone, excluding it from external reports.
- Inspect Parquet plans without claiming CSV/JSON skips reading excess bytes if parsers must scan lines.
- Evaluate small-group outputs, recipient roles, and retention windows.
- Check copies/caches/logs/backups rather than inspecting only the final CSV.

Two examples of **wrong column cuts**: dropping `tenant_id` from scope controls can allow cross-tenant reads; dropping `learner_id` when unique learners are required can count attempts instead of learners. If tenant isolation is enforced by an equivalent trusted mechanism, the design may differ; preserving control and semantics is what matters.

## 27. Column Selection Implementation Checklist

- [ ] Defined owner, purpose, and scope for each job/query.
- [ ] Inventoried sources, columns, categories/labels, source schema versions, and recipients.
- [ ] Distinguished output columns, dependency columns, authorized columns, and physically read columns.
- [ ] Evaluated `WHERE`, `JOIN`, `GROUP BY`, windows, dedup, UDFs, and row authorization.
- [ ] Eliminated `SELECT *` in sensitive jobs used purely for "development convenience."
- [ ] Avoided joining other datasets unless required by the goal.
- [ ] Used source-side projection or aggregation where appropriate.
- [ ] Inspected query plans / scan columns / bytes read on supporting engines.
- [ ] Avoided assuming all formats/connectors support projection pushdown.
- [ ] Computed row/tenant/course scope from trusted permissions.
- [ ] Applied least-privilege source/column grants to service accounts where supported.
- [ ] Established purpose–column contracts with default deny for new fields/schemas.
- [ ] Validated dynamic column selection via server-side allowlists.
- [ ] Prevented DTOs/serializers/GraphQL/events from propagating excess fields downstream.
- [ ] Avoided masking when **not accessing the column** upfront is possible.
- [ ] Ensured transient columns used for distinct/joins do not outlive their purpose.
- [ ] Checked temp tables, DataFrame caches, spills, checkpoints, and job retries.
- [ ] Prevented UDFs from receiving full records or serializing sensitive data on errors unnecessarily.
- [ ] Kept SQL parameter logging, traces, metrics, and job logs free of excess inputs.
- [ ] Labeled outputs based on content, purpose, recipient, and inference risk.
- [ ] Prevented BI/dashboards/exports from letting aggregate viewers download out-of-scope raw data.
- [ ] Maintained column lineage covering outputs and filter/join dependency columns.
- [ ] Defined retention/deletion across sources, intermediates, artifacts, logs, backups, and tests.
- [ ] Added negative tests against field leaks and positive tests verifying accuracy.
- [ ] Added regression tests for schema, query, engine, connector, or policy changes.
- [ ] Established incident procedures when PII is over-copied into data lakes or logs.

## 28. Key Takeaway

**Column selection is reducing data directly inside processing, not merely deleting columns from the final result.** You must account for dependency columns used for filtering, joining, deduplicating, computing, and authorizing. A query returning two columns may still read many columns; a job selecting few columns may still have an overly privileged service account or temp copies holding PII. Always evaluate **query logic, actual runtime behavior, policies, and data lineage** together.

In `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, the practice workflow is: **define purpose → inventory, label, and verify sources → list output/dependency columns → reduce sources and joins → push projections/filters where possible → protect intermediates → assess output labels and small groups → limit recipients, exports, retention/deletion → test and monitor**.

A good design does not simply minimize column count; it uses **the exact columns needed to fulfill a valid function accurately, without widening permissions or spreading excess values**.

**Directional references:** relational projection concepts, query optimization, predicate/projection pushdown, and query execution plans in database systems; Spring Data JPA/JDBC documentation on DTO projections and repository queries; Apache Spark SQL/DataFrame documentation on column pruning and execution plans; OWASP API Security Top 10 on Broken Object Level Authorization / Broken Object Property Level Authorization; OWASP Authorization and Logging Cheat Sheets; NIST Privacy Framework and NIST SP 800-53 on minimization, access control, and auditing. SQL, Java, PySpark snippets and configs in this lesson are **illustrative learning examples**; real deployments must verify schemas, engine versions, security effectiveness, and applicable policies/obligations.
