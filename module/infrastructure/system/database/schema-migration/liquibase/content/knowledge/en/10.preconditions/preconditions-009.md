# Writing Clear Error Messages and Considering Check Cost

Preconditions act as a gate verifying database state before Liquibase applies a changeset or processes a changelog. Yet a gate is only useful when **the message is clear enough for operators to know what went wrong** and **the check cost is reasonable enough not to slow down or overload the deployment process**. A generic message like "precondition failed" does not distinguish a wrong-environment database, a missing table, data violating a constraint, missing metadata read privileges, or an overly expensive check query.

This article belongs to the **Preconditions** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module's goal is to manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This article focuses on designing messages with onFailMessage/onErrorMessage, selecting behaviors on failure, estimating check costs, and turning them into observable pipeline verification steps.

## 1. Two Quality Criteria for a Precondition

A good precondition must satisfy two criteria simultaneously:

**Diagnosable:** When it fails, anyone reading the logs immediately understands which condition failed, which object or scope is involved, what state was expected, and what investigation step to take next. Messages must not confuse non-compliant data with technical query errors.

**Lightweight and stable:** The precondition checks only what is necessary, avoids scanning huge tables unnecessarily, mutates no data, and does not rely on volatile out-of-band state. Costs include SQL queries, metadata reads, schema snapshots, database load, memory, connection hold time, and pipeline impact.

Optimizing one side must not sacrifice the other. For instance, removing all checks to save time can let a migration crash later with a hard-to-recover DDL error. Conversely, letting a sqlCheck scan hundreds of millions of rows before every application startup can hurt availability.

### 1.1. Questions to Answer Before Writing a Check

- Which operation does the condition guard, and at changelog or changeset level?
- Is the check truly needed, or does Liquibase already track that state via changeset history?
- If false, do we want to halt deployment, or is there a valid reason to skip?
- What safe action can an on-call operator take after reading the message?
- Is there an equivalent check that reads less data or metadata?
- How does check cost scale as object counts or row counts grow?
- Does the condition carry the same semantics on both fresh databases and populated databases?

## 2. Distinguishing Condition Failures from Evaluation Errors

Liquibase separates these two situations because appropriate handling and messaging differ.

| Situation | Meaning | Examples | Investigation Direction |
|---|---|---|---|
| Precondition failed | Check ran cleanly, yet result failed requirements | sqlCheck expected 0 but returned 12; required table missing | Verify schema/data state and prerequisite migrations |
| Precondition error | Check could not be evaluated as expected | Invalid SQL syntax; missing metadata permissions; connection error | Check syntax, privileges, JDBC, schema, DBMS, and logs |

Example: before adding NOT NULL to orders.shipping_address, a query counting rows with NULL shipping_address returns 8. That is **failed**: the query worked, yet data is not ready.

If that same query errors because the orders table does not exist yet, that is an **error**: a true/false result could not be computed as expected. Do not turn such an error into a generic warning that lets the migration proceed.

Both branches are configured via **onFail** and **onError**, with corresponding user messages **onFailMessage** and **onErrorMessage**.

## 3. What Do onFailMessage and onErrorMessage Do?

The following attributes are declared on the preConditions block in supported formats such as XML and YAML:

- **onFail:** Behavior when the check condition fails, e.g., HALT or WARN.
- **onError:** Behavior when evaluating the condition throws an error.
- **onFailMessage:** Diagnostic text added when the condition fails.
- **onErrorMessage:** Diagnostic text added when condition evaluation errors.

**Messages do not replace behavior.** Setting a readable onFailMessage does not make a migration safe if onFail is set to WARN and proceeds to execute DDL without prerequisites. Conversely, HALT may stop cleanly, yet if the message is vague, operators still waste time hunting down the cause.

Depending on Liquibase version and invocation method, logs may display your custom message alongside engine diagnostics. Do not rely on parsing a rigid log line format. Verify how messages render in your actual runtime and pipeline.

### 3.1. Changeset-Level XML Example

~~~xml
<changeSet id="2026-001-require-shipping-address" author="database-team">
    <preConditions
        onFail="HALT"
        onError="HALT"
        onFailMessage="MIG-ADDR-001: Orders still missing shipping_address; complete backfill before adding NOT NULL."
        onErrorMessage="MIG-ADDR-002: Cannot inspect orders data; verify table, schema, and SELECT privileges.">

        <tableExists tableName="orders"/>
        <columnExists tableName="orders" columnName="shipping_address"/>
        <sqlCheck expectedResult="0">
            SELECT COUNT(*) FROM orders WHERE shipping_address IS NULL
        </sqlCheck>
    </preConditions>

    <addNotNullConstraint
        tableName="orders"
        columnName="shipping_address"
        columnDataType="VARCHAR(255)"/>
</changeSet>
~~~

The messages include an error code, affected object, expected state, and next action. In older logging pipelines, ASCII text avoids encoding issues; projects with end-to-end UTF-8 support can use full character sets cleanly.

One limitation remains: if tableExists fails, the onFail message above still talks only about NULL shipping_address data. For more accurate messages, separate distinct assumptions into distinct check steps or craft a message broad enough to remain truthful. onFailMessage/onErrorMessage attach to the preConditions block, not automatically to individual child conditions.

### 3.2. YAML Example

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-002-add-customer-email-index
      author: database-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - onFailMessage: "MIG-IDX-001: Cannot create index; requires customer table and absence of idx_customer_email."
        - onErrorMessage: "MIG-IDX-002: Index metadata check failed; verify schema, permissions, and DB connection."
        - tableExists:
            tableName: customer
        - not:
            - indexExists:
                tableName: customer
                indexName: idx_customer_email
      changes:
        - createIndex:
            tableName: customer
            indexName: idx_customer_email
            columns:
              - column:
                  name: email
~~~

When a YAML message value contains a colon, wrap the string in quotes so the parser does not misinterpret it. For longer messages, you can use a YAML block scalar and verify how logs format it in your runtime.

### 3.3. Changelog-Level Precondition

If an entire changelog is built solely for PostgreSQL, place messages at the changelog level:

~~~xml
<preConditions
    onFail="HALT"
    onError="HALT"
    onFailMessage="MIG-ENV-001: This changelog supports PostgreSQL only; verify JDBC URL and DBMS before deploying."
    onErrorMessage="MIG-ENV-002: Unable to determine DBMS; verify connection and access privileges.">
    <dbms type="postgresql"/>
</preConditions>
~~~

Messaging here is appropriate because the condition guards **the entire changelog scope**. Never use a changelog-level precondition to check "orders table does not exist yet" in a changelog used for future upgrades. Once a migration has created orders, that condition becomes false and will block newer changesets.

## 4. A Formula for Actionable Messages

A good message can follow this structure:

~~~text
[Check Code] Cannot <operation or goal>.
Required condition: <expected state>.
Object/scope: <schema, table, column, or migration name>.
Action: <safe verification or remediation step>.
~~~

You do not need to force every message into four long sentences. One or two sentences work well if complete. For changelog-level checks, mention the DBMS or global scope; for changesets, mention the guarded object and operation.

| Weak Message | Problem | Better Message |
|---|---|---|
| Precondition failed | Unknown which condition failed | MIG-ORD-001: Cannot add NOT NULL to orders.shipping_address; NULL rows remain. Finish backfill, re-check, then deploy |
| Invalid database | Too vague; sounds like broken connectivity | MIG-ENV-001: Changelog requires PostgreSQL; check JDBC URL and deployment profile |
| Cannot create index | Unclear which object or what is missing | MIG-IDX-001: Cannot create idx_customer_email; confirm customer exists and no index with that name exists yet |
| Unknown SQL error | Gives no direction for investigation | MIG-CHECK-002: Cannot run orders check query; verify schema, SELECT permissions, and PostgreSQL-compatible SQL |

### 4.1. What Should Be in a Message?

- **Stable diagnostic code:** e.g., MIG-ORD-001 to search across logs, runbooks, and PRs.
- **Blocked goal:** e.g., adding constraint, creating index, backfilling, or creating table.
- **Expected condition:** zero NULLs, table exists, DBMS is PostgreSQL.
- **Safe scope:** table/column/schema names, and changeset ID if helpful.
- **Remediation direction:** inspect state first, then fix data or migration and re-run controllably.

### 4.2. What Should Never Be in a Message?

- Passwords, tokens, JDBC strings containing credentials, or sensitive live values.
- Full customer records or real emails/addresses.
- Claims that data was auto-fixed when preconditions are read-only.
- Dangerous advice such as deleting DATABASECHANGELOG, altering checksums, or switching to MARK_RAN to bypass failures.
- Pre-guessed numeric counts that runtime does not inject automatically.

**Custom messages are typically static text.** Never assume onFailMessage interpolates live sqlCheck results, query durations, or database values. If you want to log violating row counts, use a separate authorized check/observability step without copying sensitive data into messages.

## 5. Pairing with the Right Action: HALT, WARN, CONTINUE, MARK_RAN

Clear messages must accompany the right behavior when conditions fail.

| Behavior | Outcome | Appropriate When | Risk If Misused |
|---|---|---|---|
| HALT | Stops deployment | Mandatory preconditions before DDL/DML, sensitive data, schema constraints | Slows release yet prevents corrupt changes |
| WARN | Warns and continues | Check is purely informational; continuing is approved by design | DDL/DML may execute in an unsuitable state |
| CONTINUE | Skips changeset in current run | Optional, independent changeset eligible for retry | Later steps may run while dependencies remain uncreated |
| MARK_RAN | Skips change yet records history as processed | Thoroughly verified baseline | Marks history "done" while actual schema is missing |

At the changelog level, commonly supported choices are HALT and WARN; CONTINUE and MARK_RAN belong to the changeset level. Likewise, distinguish onFail and onError rather than defaulting everything to WARN.

If a check exists to prevent a data-corrupting migration, **HALT should be the primary choice**. WARN fits only when both a false condition and continuing execution are explicitly designed for.

### Dangerous Example

Suppose a changeSet needs the customer table, yet tableExists fails while onFail=WARN. The table does not exist, yet addColumn still runs; the DDL fails later with far less context.

Conversely, onFail=MARK_RAN would record the changeset in history without adding the column. Downstream changesets depending on that column then risk failing or writing wrong data.

## 6. Where Does Check Cost Come From?

Preconditions are not free. Total cost can be broken down into layers:

~~~text
Total check cost
  = cost to determine which changesets need evaluation
  + cost to fetch metadata / database snapshot
  + cost of SQL query or data scan
  + cost of JDBC data transfer
  + cost of permissions, transaction, and DB state coordination
  + cost of logging / error diagnostics
~~~

This is an analytical model, not an exact measurement formula. Actual impact depends on DBMS, Liquibase version, driver, catalog size, number of tables/columns/indexes, network latency, and database load.

Notably, many metadata-based preconditions may require Liquibase to build or access a **database snapshot** to verify objects. Snapshotting a large catalog can take substantial time even when the check expression looks tiny.

### 6.1. Qualitative Comparison

| Check Type | Potential Cost | Factors to Evaluate |
|---|---|---|
| dbms | Typically low | Reads DBMS info from connection |
| runningAs | Typically low | Reads connection account info |
| changeSetExecuted | Typically centered on Liquibase history | Row count in DATABASECHANGELOG, frequency |
| tableExists / columnExists | May require metadata/snapshot reads | Number of objects in schema, metadata permissions |
| indexExists / foreignKeyConstraintExists | May require deeper snapshots | Number of indexes/FKs, schema structure |
| sqlCheck on an indexed key | Can be low with a good query plan | Indexes, selectivity, locking, network |
| sqlCheck using COUNT on a huge table | Can be high | Scan range, filter selectivity, statistics, data volume |
| customPrecondition | Depends entirely on implementation | I/O, queries, timeouts, side effects |

This table is not a rigid ranking across every database. An indexed sqlCheck can sometimes be cheaper than a metadata snapshot; a poorly written sqlCheck can be far costlier. Always measure on a representative system.

### 6.2. Do Not Multiply Costs Incorrectly

Having 500 changesets in a changelog does not mean 500 changeset-level preconditions run on every deploy. In normal update mode, changesets already recorded as completed are skipped by Liquibase; local preconditions mainly run for changesets being evaluated for execution. runAlways, runOnChange, and other execution flags have their own semantics.

Meanwhile, changelog-level preconditions have global scope, so do not assume they run only once across an application's lifetime. When a changelog runs frequently across multiple pipelines, the cost of global checks still deserves attention.

## 7. COUNT(*) vs. EXISTS: Same Goal, Different Cost

Suppose we must ensure zero orders have NULL shipping_address before adding NOT NULL. The direct way:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE shipping_address IS NULL;
~~~

Pros: returns the exact count of violating rows, useful for reporting or planning backfills. Cons: to compute the exact total, the DBMS may have to read every matching row even though we only need to know whether at least one violating row exists.

If you only need a **yes/no answer on whether violations exist**, use EXISTS. On PostgreSQL, convert the boolean to 0/1 for sqlCheck convenience:

~~~sql
SELECT CASE
         WHEN EXISTS (
           SELECT 1
           FROM orders
           WHERE shipping_address IS NULL
         )
         THEN 1
         ELSE 0
       END;
~~~

With zero violating rows, the result is 0. With at least one violating row, the result is 1. That suffices to block addNotNullConstraint without needing the exact violating row count.

EXISTS often lets the engine stop scanning as soon as it finds one matching row. However, **there is no guarantee the query will be cheap**: without an index, if matching rows sit near the end of the table, the engine may still scan many pages. The optimizer, statistics, and data distribution determine the actual plan.

### 7.1. Example Lighter Precondition with sqlCheck

~~~xml
<changeSet id="2026-003-orders-address-required" author="database-team">
    <preConditions
        onFail="HALT"
        onError="HALT"
        onFailMessage="MIG-ORD-003: orders.shipping_address contains NULL values; backfill before adding NOT NULL."
        onErrorMessage="MIG-ORD-004: Cannot evaluate orders.shipping_address check; verify privileges, schema, and SQL.">

        <sqlCheck expectedResult="0"><![CDATA[
            SELECT CASE
                     WHEN EXISTS (
                       SELECT 1
                       FROM orders
                       WHERE shipping_address IS NULL
                     )
                     THEN 1
                     ELSE 0
                   END
        ]]></sqlCheck>
    </preConditions>

    <addNotNullConstraint
        tableName="orders"
        columnName="shipping_address"
        columnDataType="VARCHAR(255)"/>
</changeSet>
~~~

This example assumes the orders table and shipping_address column already exist from prerequisite changesets. If you need distinct messages for "missing column" vs. "NULL data remains," split the checks or use a dedicated preflight step instead of bundling everything into one imprecise message.

### 7.2. When Is COUNT(*) Still Appropriate?

- Exact counts are needed to size batch backfills or display diagnostic dashboards.
- The table is small, the query was measured, and runtime is acceptable.
- Inspecting data distribution is an intentional requirement.
- The query uses an index/optimal plan and fits within environment time budgets.

Never optimize mechanically based on operator names alone. Measuring query plans and resource usage is the right basis for decisions.

## 8. Use EXPLAIN and Measurements Instead of Guessing

On PostgreSQL, inspect the query plan using EXPLAIN before putting a sqlCheck into a pipeline:

~~~sql
EXPLAIN
SELECT CASE
         WHEN EXISTS (
           SELECT 1
           FROM orders
           WHERE shipping_address IS NULL
         )
         THEN 1 ELSE 0
       END;
~~~

Signals to watch:

- Seq Scan, Index Scan, or Index Only Scan?
- Do estimated row counts and filter selectivity look reasonable?
- How many tables, joins, or subqueries does the query touch?
- Does the plan change dramatically between a fresh database and production-like data?
- When executed in a test environment, do duration, CPU, I/O, and locks fit the deployment budget?

EXPLAIN does not execute the query the way EXPLAIN ANALYZE does on PostgreSQL. EXPLAIN ANALYZE actually executes the query and incurs real runtime cost, so run it only in authorized environments with read-only statements and full awareness of impact. Never run a heavy test query against production just to see why a precondition is slow.

**Time budget:** Teams should define acceptable check durations based on real scale and deployment windows. No single threshold fits every table and system. A 2-second check might be fine once per deploy, yet unacceptable if repeated across every replica startup path.

## 9. Reducing Metadata Snapshot Costs

Preconditions such as tableExists, columnExists, indexExists, and foreignKeyConstraintExists are very readable, yet on some DBMSs they can trigger metadata lookups or snapshots. A snapshot may enumerate far more objects than the single condition cares about.

Measures to consider:

1. **Check only what is truly necessary:** Do not re-check the same table ten times when changeset history already guarantees it was created.
2. **Scope schemas explicitly:** When preconditions support schemaName, pass the exact schema; avoid defaults that accidentally scan or match another schema.
3. **Separate prerequisite checks from drift audits:** Preconditions are not full-schema monitors after every deploy.
4. **Benchmark on databases with large catalogs:** A fast check in a two-table lab does not represent production with thousands of objects.
5. **Consider verified catalog-specific queries:** When a metadata check is costly and the project targets one DBMS, an optimized sqlCheck against system catalogs can help, trading off portability and privilege controls.

Do not mass-replace built-in preconditions with ad-hoc SQL queries merely on rumors that snapshots are slow. Built-ins communicate intent clearly and support multiple DBMSs. Optimize only after measuring real cost.

### PostgreSQL Catalog Query Example

When justified by measured technical reasons, PostgreSQL offers to_regclass to check whether a relation exists by name:

~~~sql
SELECT CASE
         WHEN to_regclass('app.customer') IS NULL
         THEN 0 ELSE 1
       END;
~~~

This is a **PostgreSQL-specific** example, not a universal substitute for tableExists: recognized object types, schemas, and privileges must still match requirements. Use it only after measuring cost/accuracy and testing across target environments.

## 10. Condition Ordering and Short-Circuiting

Liquibase lets you combine conditions with AND, OR, and NOT. Logical groups can stop evaluating once the result is determined.

- In AND, if one condition fails, remaining conditions may not need evaluation.
- In OR, if one condition passes, remaining conditions may not need evaluation.
- NOT inverts the inner condition's result.

Example: verify DBMS and table existence before counting rows:

~~~xml
<preConditions onFail="HALT" onError="HALT">
    <and>
        <dbms type="postgresql"/>
        <tableExists tableName="orders"/>
        <sqlCheck expectedResult="0">
            SELECT COUNT(*) FROM orders WHERE shipping_address IS NULL
        </sqlCheck>
    </and>
</preConditions>
~~~

Putting simpler checks before heavier ones is good practice in many cases. Yet do not treat it as an absolute cost guarantee: how the engine evaluates conditions, queries metadata, and handles errors depends on version and runtime. Notably, tableExists itself may incur snapshot cost.

An essential constraint: **check ordering must serve correctness first, optimization second**. If a missing table requires a distinct message, lumping it under a shared onFailMessage can lose diagnostic clarity. If ordering masks a failure reviewers want to catch, redesign it.

### 10.1. Never Rely on Precondition Side Effects

Preconditions must be checks only. Never use SQL inside sqlCheck to INSERT, UPDATE, DELETE, or create objects hoping it will "prepare data." State-changing operations belong in version-controlled changesets with history and proper rollback/forward-fix.

## 11. When to Split Conditions Across Multiple Changesets?

A single preConditions block holds only one onFailMessage and one onErrorMessage for all conditions inside it. If that block checks "table exists," "column exists," "clean data," and "index absent," one shared message can hardly be precise.

Solutions include:

- Splitting changes with distinct responsibilities into smaller changesets.
- Placing each precondition right next to the operation it protects.
- Moving complex data validation into a CI preflight step before update, with richer diagnostics, while keeping a concise precondition to block unsafe states.
- Tagging changesets with static check codes linked to runbooks.

Example email migration workflow:

~~~text
Step 1: add new email column (if absent)
Step 2: backfill legacy data in batches
Step 3: verify zero NULLs remain
Step 4: enforce NOT NULL
Step 5: switch application to new schema
~~~

A multi-stage workflow like this should never be crammed into one precondition and one message. Separating stages also controls compatibility between old and new application versions under an expand–migrate–contract strategy.

## 12. Cost and Accuracy Across Environments

A precondition may run fast locally yet behave differently in staging or production:

| Environment Difference | Risk | How to Verify |
|---|---|---|
| Small data locally, huge in production | COUNT or table scan becomes too slow | Test on representative volume; inspect EXPLAIN and timings |
| public schema locally, app schema in production | Inspects wrong object or misses table | Declare explicit schema; verify search_path |
| Different DDL accounts | onError due to missing metadata or SELECT rights | Test with actual pipeline credentials |
| Different DBMS or version | Engine-specific SQL fails or behaves differently | Verify across all supported DBMSs |
| Multiple replicas starting up | Checks run in multiple processes if migration ownership is unclear | Designate migration runner; inspect logs |
| Data changes during deploy | Condition holds at check time yet breaks before DDL | Coordinate app rollout, transactions, locks, and data migration |

Preconditions check state at evaluation time. A **race condition** can occur between the check and the subsequent operation. For example, zero NULL emails exist when sqlCheck runs, yet the application inserts a NULL row right before addNotNullConstraint executes. DATABASECHANGELOGLOCK coordinates concurrent Liquibase processes; it does not replace application write controls.

Thus, cheap checks and accurate results still require backward-compatibility plans, write controls, or clear transition phases.

## 13. Impact on Changeset History and Checksums

Liquibase identifies changesets primarily by ID, author, and changelog path (or logicalFilePath if configured). DATABASECHANGELOG stores execution history and checksums.

In normal update mode, changesets recorded as complete are not re-executed, and their local preconditions are not continuous drift checks. Mechanisms like runAlways or runOnChange carry specific semantics that must be understood before use.

Points to remember:

- A failed precondition is not a checksum mismatch.
- A passing sqlCheck does not prove prior changeset contents were untouched.
- MARK_RAN can leave history differing from actually executed changes.
- CONTINUE can leave changes unapplied and reconsidered on a future run.
- Never manually edit DATABASECHANGELOG to bypass errors, arbitrarily clear checksums, or alter file identifiers to force re-runs.

On PostgreSQL you can view history:

~~~sql
SELECT id, author, filename, exectype, dateexecuted, orderexecuted
FROM databasechangelog
ORDER BY orderexecuted;
~~~

If a message reports an object exists while the changeset has no history, investigate manual creation, baselining, overlapping migrations, or renamed file paths. Never flip onFail to MARK_RAN without confirming the entire object and its constraints match.

## 14. Error Messages in Spring Boot and CI/CD Pipelines

When Spring Boot is configured to run Liquibase at startup, a HALT precondition can stop the application from starting. That is usually desirable when schema is unsafe. Still, logs must clearly tell operators the issue stems from database/migration rather than HTTP or business logic errors.

A pipeline should log:

- Environment name and approved job/deployment ID.
- Related changelog and changeset identifiers.
- Team-standardized diagnostic code.
- Whether onFail or onError triggered.
- Deployment outcome and DATABASECHANGELOG verification step.
- Link to the corresponding runbook or investigation guide.

Never put passwords, tokens, or full JDBC URLs with credentials into logs. If logging check queries, ensure queries contain no sensitive literals.

### Recommended Verification Sequence

1. Review messages: will an on-call engineer understand what happened and what to do next?
2. Run Liquibase validate with real runtime/configuration.
3. Review status --verbose and update-sql before executing, without assuming preview measures full precondition cost.
4. Test on both an empty database and one with a prior version applied.
5. Deliberately trigger both **fail** and **error** cases to confirm distinct messages appear.
6. Benchmark sqlCheck/metadata checks against representative data.
7. Run update in the lab and compare schema, data, and DATABASECHANGELOG.
8. Inspect CI/CD logs and confirm error codes and remediation guidance render cleanly.

Common CLI commands once connectivity is configured:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
~~~

Verify exact command/option names against your Liquibase version. update applies real changes, so run it only against verified target databases. How deeply preconditions evaluate during validate, status, and preview can vary; do not treat those modes as perfect replicas of update.

## 15. Troubleshooting: Slow Checks, Wrong Messages, or Permission Errors?

| Symptom | Likely Cause | Remediation |
|---|---|---|
| Logs only say precondition failed | Missing onFailMessage or overly generic text | Add check code, expected state, and remediation action |
| Reports NULL data when table does not even exist | Multiple checks grouped under one onFailMessage | Split steps or write an accurately scoped message |
| Slow only in production | Large data/catalog, network latency, locks | Measure query plan and snapshot/metadata on representative environment |
| sqlCheck counting rows takes too long | COUNT(*) scans too many rows | Consider EXISTS/CASE and indexes when only existence of violations matters |
| onError fires instead of onFail | Broken SQL/metadata check, missing rights, wrong schema | Inspect exception, query, and connection user |
| tableExists fast in lab, slow in large systems | Metadata snapshot/catalog scale differences | Scope schema explicitly, avoid repetition, optimize based on measurements |
| WARN logged yet migration still fails | Mandatory condition downgraded to warning | Use HALT and fix prerequisite state |
| MARK_RAN breaks later migrations | Changeset recorded in history while object was never created | Inspect actual database state and fix via corrective migration |
| CI passes, Spring Boot startup fails | Different JDBC profile, permissions, or context/label | Use identical verification config and artifact |
| Precondition passes yet DDL fails | Race condition, data changed, permissions/transaction | Check rollout timing, locks, and application compatibility |

If the issue stems from bad database data, never simply tweak onFailMessage to silence the alert. Fix the data or migration and re-test. When check cost is the bottleneck, any optimization must preserve exact check semantics; a fast check that misses violating data is no longer a useful precondition.

## 16. Hands-On Lab: Writing Messages and Measuring Cost

Use a PostgreSQL lab isolated from production.

**Lab A — Testing fail and error messages.** Create an orders table with a shipping_address column. Write an addNotNullConstraint changeset with sqlCheck expectedResult=0 and distinct onFailMessage/onErrorMessage values. Insert a NULL row to trigger fail; then on another lab database, intentionally misspell a column name in sqlCheck to observe error. Capture log output and explain why the two causes differ.

**Lab B — Comparing COUNT and EXISTS.** Populate test data with representative row counts, run EXPLAIN on COUNT(*) and CASE WHEN EXISTS, and compare plans. Measure timings in the lab both with zero violating rows and with one violating row. Do not assume EXISTS is always faster; analyze what actual conditions make one query cheaper.

**Lab C — Measuring metadata checks.** On a lab schema with many tables and indexes, use tableExists or indexExists preconditions and compare overall verification duration. Observe logs/timings on the same Liquibase version. Try specifying schemaName explicitly and confirm it still evaluates the intended object.

**Lab D — Testing WARN and MARK_RAN risks.** On a completely optional, independent changeset, test WARN, CONTINUE, and MARK_RAN at valid scopes. Compare actual executed SQL, DATABASECHANGELOG history, and subsequent update runs. Never use this experiment to bypass core constraints.

**Lab E — Review like an on-call engineer.** Share the failure log (scrubbed of sensitive data) with someone who did not write the migration. They should identify the exact object, expected condition, and first investigation step without opening the full source code. If they cannot, rewrite the message.

## 17. Pre-Merge Checklist for Changesets with Preconditions

| Question | Passing Criterion |
|---|---|
| Are fail and error clearly separated? | onFailMessage/onErrorMessage reflect exact semantics |
| Is the message diagnosable? | Includes object, expectation, action, and check code |
| Any risk of leaking secrets or customer data? | No credentials, PII, or tokens in messages/logs |
| Are onFail/onError appropriate? | Mandatory checks use HALT or approved policy |
| Are compound group messages accurate for every fail branch? | Does not blame the wrong cause for another condition |
| Has metadata cost been considered? | Avoids unnecessary snapshots/repetition; benchmarked on representative catalog |
| Is the sqlCheck query lightweight enough? | Query plan and timings fit the deployment window |
| Are target schema and privileges verified? | JDBC URL, schemaName, and user confirmed |
| Tested fail, error, and success paths? | Evidence for each scenario with clear logs |
| Tested fresh install and upgrade? | No unexpected differences between fresh and existing environments |
| Race conditions/transactions/rollbacks considered? | Operational and recovery plans ready if needed |
| Is Liquibase history kept intact? | Never edit checksums/IDs/paths recklessly to bypass failures |

**Conclusion:** A quality precondition does more than return true/false; it provides a **reliable explanation** when deployment cannot proceed and performs its check at a **reasonable cost**. Use onFailMessage/onErrorMessage to turn failures into concrete actions, prefer HALT for mandatory checks, measure cost rather than guessing, and keep checks focused and read-only. Combined with changeset history, testing on representative data, rollbacks, and orchestrated CI/CD workflows, clear messages and efficient checks substantially reduce Liquibase operational risk.
