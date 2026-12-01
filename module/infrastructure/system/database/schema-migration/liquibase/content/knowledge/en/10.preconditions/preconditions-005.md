# Combining Conditions with AND, OR, and NOT in Liquibase

## 1. Why Combine Multiple Preconditions?

In Liquibase, a **precondition** is a check evaluated before executing the change described in a changelog or changeset. A migration may require multiple assumptions to hold simultaneously: the table already exists, the column does not yet exist, the connected DBMS is supported, and legacy data has been prepared. Checking only a single factor can still allow a changeset to fail or leave an unexpected state.

For example, suppose we need to add the column <code>customer.phone_number</code>. Minimal safety conditions might be:

- The <code>customer</code> table already exists.
- The <code>phone_number</code> column does **not** yet exist.
- The connected DBMS and schema match the design.

The logic the author wants to express is: **table exists AND NOT(column exists)**. If execution is permitted on two DBMSs, you can add **(DBMS = PostgreSQL OR DBMS = MySQL)**. Liquibase supports the three logical operators <code>and</code>, <code>or</code>, and <code>not</code> to express such relationships directly inside preconditions.

This lesson belongs to the **Preconditions** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module scope covers managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and integrating Spring Boot or CI/CD. Understanding logical conditions helps changelogs state assumptions clearly, block changes when the schema is in the wrong state, and produce verifiable deployment results.

After this lesson, learners will be able to:

1. Write nested logical expressions from basic preconditions.
2. Distinguish a **false** condition outcome from an **evaluation error**.
3. Choose <code>onFail</code> and <code>onError</code> appropriate to the risk profile.
4. Predict when a changeset will run, be blocked, be skipped, or be marked as processed.
5. Test logical expressions across environments prior to production deployment.

## 2. Where Are Preconditions Evaluated?

In a changelog, preconditions can be declared at the **changelog level** or **changeset level**.

| Scope | Meaning | When to Use |
|---|---|---|
| Changelog | Confirms general conditions for processing the entire changelog | Checking DBMS, baseline state, or a mandatory requirement before applying changes |
| Changeset | Confirms assumptions right before a specific changeset is evaluated for execution | Checking tables/columns/indexes and data that a single change depends on |

A changeset-level precondition does not apply to remaining changesets. Conversely, a changelog-level condition does not replace individual checks for specific changes. It is best to place conditions at the narrowest scope that accurately expresses the constraint.

Common precondition types:

| Precondition | Question It Answers |
|---|---|
| <code>dbms</code> | Is the connection using an allowed DBMS type? |
| <code>tableExists</code> | Does the target table exist? |
| <code>columnExists</code> | Does the column already exist in the target table? |
| <code>indexExists</code> | Does the checked index name/structure exist? |
| <code>foreignKeyConstraintExists</code> | Does the foreign key exist according to DBMS metadata? |
| <code>primaryKeyExists</code> | Does a primary key already exist? |
| <code>sqlCheck</code> | Does the SQL query result equal the expected value? |
| <code>runningAs</code> | Does the connection role or account match the expected executor? |
| <code>changeSetExecuted</code> | Has the dependent changeset already been recorded in history? |

Preconditions may differ in supported attributes or how metadata is queried across DBMSs and Liquibase versions. Never assume every check is cheap, permission-free, or behaves identically across all databases.

## 3. AND, OR, NOT Logic: Core Principles

Suppose <code>A</code> and <code>B</code> are two conditions returning true (<code>true</code>) or false (<code>false</code>).

| A | B | A AND B | A OR B |
|---|---|---|---|
| True | True | True | True |
| True | False | False | True |
| False | True | False | True |
| False | False | False | False |

<code>NOT A</code> inverts the result of <code>A</code>: if A is true then NOT A is false; if A is false then NOT A is true.

Meaning of the three operators:

- **AND:** all child conditions must be true. Use when a migration has multiple simultaneous mandatory conditions.
- **OR:** at least one child condition must be true. Use when multiple alternative states are equally acceptable.
- **NOT:** the child condition must be false. Use to express "does not exist yet", "not in group", or to negate a compound expression.

Examples:

| Expression | Verbal Reading |
|---|---|
| <code>tableExists(customer) AND NOT columnExists(customer.email)</code> | Add column only when table exists and column does not |
| <code>dbms(postgresql) OR dbms(mysql)</code> | Accept only one of the two DBMS types |
| <code>NOT indexExists(idx_customer_email)</code> | Proceed only if no index with that name exists yet |
| <code>A AND (B OR C)</code> | A is required; simultaneously either B or C must hold |
| <code>NOT (A OR B)</code> | Neither A nor B may be true |

In Liquibase, sibling conditions at the same level normally combine implicitly with AND logic. However, **when you need to express intent clearly or nest OR/NOT, write explicit logical groups**.

### 3.1. Use Parentheses in Reasoning, Nesting in Changelogs

Mathematical expression:

~~~text
DBMS_OK AND TABLE_EXISTS AND NOT COLUMN_EXISTS
~~~

Tree reading:

~~~text
AND
├── OR
│   ├── DBMS = PostgreSQL
│   └── DBMS = MySQL
├── tableExists(customer)
└── NOT
    └── columnExists(customer.phone_number)
~~~

In YAML, XML, or JSON, indentation levels and nested blocks replace mathematical parentheses. **Wrong indentation can change the meaning of the entire expression**, even when every individual condition looks reasonable.

### 3.2. Logical Transformation Rules

A few useful identities during review:

- <code>NOT (A AND B)</code> is equivalent to <code>(NOT A) OR (NOT B)</code>.
- <code>NOT (A OR B)</code> is equivalent to <code>(NOT A) AND (NOT B)</code>.
- <code>NOT (NOT A)</code> is equivalent to <code>A</code>.

These are Boolean logic rules. In real execution, a precondition can also **error during evaluation**. Those identities describe true/false equivalence only when every condition evaluates normally; they do not guarantee both structures have the same cost, number of metadata lookups, or error-triggering order.

## 4. Basic YAML Pattern for Logical Groups

A changeset that adds a column only when the table exists and the column does not yet exist:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-add-customer-phone
      author: db-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - and:
            - tableExists:
                tableName: customer
            - not:
                - columnExists:
                    tableName: customer
                    columnName: phone_number
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: phone_number
                  type: varchar(30)
~~~

This is a common pattern in YAML changelogs: <code>preConditions</code> is a list, while <code>and</code> and <code>not</code> also contain child conditions. Preserve exact list structure and indentation levels when converting from XML to YAML.

Suppose:

- <code>customer</code> already exists;
- <code>phone_number</code> does not exist yet;
- Liquibase is connected to the right database/schema.

Then <code>tableExists</code> is true, <code>columnExists</code> is false, <code>not</code> inverts it to true, and the entire <code>and</code> evaluates to true. Liquibase can proceed to execute the changeset.

If the table does not exist, the AND group is false; <code>onFail: HALT</code> stops processing. If metadata cannot be read due to permissions or connectivity, that can be an **error** rather than just a failed check; <code>onError: HALT</code> also stops execution.

**Note:** example code illustrates logic and changelog syntax. Validate with your actual Liquibase version, verify the target schema, and evaluate application compatibility before deploying.

## 5. AND: All Assumptions Must Be Satisfied

AND fits migrations requiring **multiple mandatory conditions** to hold simultaneously. For example, creating an index on <code>order_number</code> is only safe when the table and column exist, while the index does not yet exist.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 002-index-orders-order-number
      author: db-team
      preConditions:
        - onFail: HALT
        - and:
            - tableExists:
                tableName: orders
            - columnExists:
                tableName: orders
                columnName: order_number
            - not:
                - indexExists:
                    tableName: orders
                    indexName: idx_orders_order_number
      changes:
        - createIndex:
            tableName: orders
            indexName: idx_orders_order_number
            columns:
              - column:
                  name: order_number
~~~

Evaluation order:

1. Table <code>orders</code> must exist.
2. Column <code>orders.order_number</code> must exist.
3. Index <code>idx_orders_order_number</code> must **not** yet exist.
4. Only if all hold is the changeset allowed to create the index.

AND guards against "creating an index on a missing column" and "duplicate index name" errors. However, it **does not prove** the column has the right data type, that index creation will not lock the table for too long, or that the database has enough resources. Such factors must be verified with other tools or tested on the target DBMS.

### 5.1. Implicit AND vs. Explicit AND

In many changelogs, sibling conditions at the same level imply AND combination, for example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 003-example-implicit-and
      author: db-team
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer
        - columnExists:
            tableName: customer
            columnName: id
      changes:
        - tagDatabase:
            tag: customer-schema-checked
~~~

Rely on shorthand only when the entire group simply means **all must be true**. If requirements later become "A and (B or C)", add explicit <code>and</code>/<code>or</code> blocks to avoid misinterpretation.

## 6. OR: Accepting One of Multiple Possibilities

OR is true if **at least one** child condition is true. A valid example is allowing a changeset to run when the DBMS is either PostgreSQL or MySQL.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 004-create-import-batch
      author: db-team
      preConditions:
        - onFail: HALT
        - or:
            - dbms:
                type: postgresql
            - dbms:
                type: mysql
      changes:
        - createTable:
            tableName: import_batch
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

When running on PostgreSQL, the first condition is true; on MySQL, the second condition is true. On SQL Server, both are false, so the OR group fails and the changeset halts per <code>onFail: HALT</code>.

**Design note:** if a changeset suits only one DBMS, the changeset-level <code>dbms</code> attribute can express intent more concisely. OR groups are useful when expressing a compound condition with multiple valid possibilities, especially alongside schema or data checks.

### 6.1. OR Is a Choice, Not "Try First Condition and Ignore Errors"

Suppose a system is migrating off a legacy structure that may store status in <code>customer.legacy_state</code> **or** <code>customer.state_code</code>. An OR precondition could check:

~~~yaml
preConditions:
  - onFail: HALT
  - or:
      - columnExists:
          tableName: customer
          columnName: legacy_state
      - columnExists:
          tableName: customer
          columnName: state_code
~~~

The snippet above only means **at least one column exists**. It does not guarantee the subsequent SQL changeset automatically knows which column to pick. If the change statement always references <code>state_code</code>, OR lets a database with only <code>legacy_state</code> pass the check yet still fail on SQL.

Therefore, an OR expression is only accurate when **every accepted state qualifies for the exact same subsequent action**, or when the changeset logic handles each branch appropriately. Do not use OR to paper over divergent schemas across environments without a convergence plan.

### 6.2. A Common Mistake When Placing OR at the Wrong Level

Requirement: "Run only if A is true and at least one of B, C is true."

Correct: <code>A AND (B OR C)</code>.

Wrong intent: <code>(A AND B) OR C</code>, because when C is true it passes even if A is false.

For critical changesets, write the expression in plain language and build a truth table before translating into YAML. This is especially helpful when an OR group includes multiple metadata queries or data conditions.

## 7. NOT: Requiring a Condition to Be False

NOT takes a child expression and negates its true/false result. In migrations, NOT is commonly paired with existence checks:

~~~yaml
preConditions:
  - onFail: HALT
  - not:
      - columnExists:
          tableName: customer
          columnName: phone_number
~~~

Meaning: proceed if the <code>phone_number</code> column does **not** yet exist.

Crucially, **NOT does not automatically convert an error into a false result**. If <code>columnExists</code> cannot read metadata because the connection dropped or permissions are missing, that can be an evaluation error. <code>onError</code> handles that case; never interpret it as "unable to read metadata so the column definitely does not exist."

### 7.1. Negating a Group

Example: require that both temporary tables <code>temp_orders</code> and <code>temp_customers</code> **do not exist** before starting an initialization workflow:

~~~yaml
preConditions:
  - onFail: HALT
  - not:
      - or:
          - tableExists:
              tableName: temp_orders
          - tableExists:
              tableName: temp_customers
~~~

The corresponding expression is <code>NOT (A OR B)</code>, i.e. <code>NOT A AND NOT B</code>. If **either** table exists, the condition fails.

Do not confuse this with:

~~~text
NOT (A AND B)
~~~

The second expression only requires **not both existing at once**: it still allows one table to exist. A small difference in logic-tree structure can cause a huge difference in migration behavior.

### 7.2. NOT and Re-Executability

A <code>NOT tableExists</code> condition can prevent running a table-creation change when the table already exists, yet it does not automatically make the entire system "idempotent." Liquibase primarily uses the history table to decide whether a changeset has run. If the table already exists due to out-of-band work, the condition fails and the system must resolve the drift intentionally.

Never assume "the table already exists" means the table's contents match the desired schema. The table could be missing constraints, have wrong column types, or reflect an older version. Marking a changeset as ran without verifying equivalent state undermines history reliability.

## 8. Nesting AND, OR, and NOT in the Same Condition Tree

Example: a migration permitting **PostgreSQL or MySQL**, executing only when table <code>customer</code> exists while column <code>external_ref</code> does not yet exist.

Written mathematically:

~~~text
(DBMS = PostgreSQL OR DBMS = MySQL)
AND tableExists(customer)
AND NOT columnExists(customer.external_ref)
~~~

YAML changelog:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 005-add-external-ref
      author: db-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - and:
            - or:
                - dbms:
                    type: postgresql
                - dbms:
                    type: mysql
            - tableExists:
                tableName: customer
            - not:
                - columnExists:
                    tableName: customer
                    columnName: external_ref
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: external_ref
                  type: varchar(64)
~~~

Here, AND wraps the entire block. OR constrains the supported DBMSs, and NOT verifies the column is absent. If the real system uses dedicated schemas, specify <code>schemaName</code> consistently on both preconditions and changes, or configure an explicit default schema; otherwise the check may inspect a different object from the one modified by SQL.

### 8.1. Testing the Expression with a Truth-Case Table

| DBMS | Table customer | Column external_ref | Precondition Result |
|---|---|---|---|
| PostgreSQL | Exists | Absent | True: changeset can run |
| MySQL | Exists | Absent | True: changeset can run |
| PostgreSQL | Exists | Exists | False: HALT |
| PostgreSQL | Missing | Absent | False: HALT |
| SQL Server | Exists | Absent | False: HALT |
| MySQL | Cannot read metadata | Unknown | May be ERROR: handled via onError |

This table is a vital review tool. It checks whether the written condition accepts **only the states the change can genuinely handle**.

## 9. Writing the Same Expression in XML

Liquibase supports multiple changelog formats. In XML, logical groups are represented by nested elements, while <code>onFail</code> and <code>onError</code> are typically attributes on <code>preConditions</code>.

Equivalent example to the logic above:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="http://www.liquibase.org/xml/ns/dbchangelog
                        https://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <changeSet id="005-add-external-ref" author="db-team">
        <preConditions onFail="HALT" onError="HALT">
            <and>
                <or>
                    <dbms type="postgresql"/>
                    <dbms type="mysql"/>
                </or>
                <tableExists tableName="customer"/>
                <not>
                    <columnExists
                        tableName="customer"
                        columnName="external_ref"/>
                </not>
            </and>
        </preConditions>

        <addColumn tableName="customer">
            <column name="external_ref" type="varchar(64)"/>
        </addColumn>
    </changeSet>
</databaseChangeLog>
~~~

Mapping:

| YAML | XML |
|---|---|
| <code>and:</code> with a list of child conditions | <code>&lt;and&gt;...&lt;/and&gt;</code> |
| <code>or:</code> with a list of child conditions | <code>&lt;or&gt;...&lt;/or&gt;</code> |
| <code>not:</code> containing a child condition | <code>&lt;not&gt;...&lt;/not&gt;</code> |
| <code>- onFail: HALT</code> | <code>onFail="HALT"</code> on <code>&lt;preConditions&gt;</code> |

In both formats, **tree structure** determines meaning; filenames or visual ordering cannot substitute for logical grouping. Real XML must conform to the XSD schema matching your Liquibase version; YAML must be accepted by that same version's parser.

## 10. Failure vs. Error: onFail and onError

A precondition has at least three distinct operational outcomes:

1. **Pass:** the condition group is satisfied and Liquibase can proceed.
2. **Fail:** the check evaluated normally, yet did not pass. For example, <code>tableExists</code> reports the table is missing.
3. **Error:** evaluation could not complete. For example, connection dropped, metadata permissions are missing, or a query in <code>sqlCheck</code> has a syntax error.

Two attributes:

- <code>onFail</code> handles **fail**.
- <code>onError</code> handles **error**.

Never use <code>NOT</code> as a substitute for <code>onError</code>. A metadata access error does not prove an object does not exist.

### 10.1. Common Behaviors

| Behavior | Purpose | Notes |
|---|---|---|
| <code>HALT</code> | Stops the migration when condition fails | Usually appropriate for changes carrying schema or data risk |
| <code>WARN</code> | Emits a warning and continues per tool rules | Unsafe if the condition is mandatory for the change to run properly |
| <code>CONTINUE</code> | Skips the changeset during the current run | Applies only in supported scopes, typically changeset-level |
| <code>MARK_RAN</code> | Records the changeset as processed without running its changes | Must verify actual schema already matches the desired outcome |

**Never use MARK_RAN to hide errors or bypass an important condition.** If a table has the right name but wrong structure, marking the changeset ran can cause subsequent migrations to rely on a non-existent state.

At the changelog level, available policies do not necessarily match every option available at the changeset level. Use <code>CONTINUE</code> and <code>MARK_RAN</code> only where version documentation confirms they are valid for that scope.

### 10.2. Choosing onFail as a Business Decision

Suppose a changeset must add a <code>NOT NULL</code> constraint only when every row has a value. If the precondition detects remaining NULL rows, the data state is not yet compliant. In this situation:

- <code>HALT</code> blocks deployment until backfill completes.
- <code>WARN</code> can let the DDL proceed and fail, or impact data unexpectedly.
- <code>MARK_RAN</code> can create a "deployed" record even though the constraint was never applied.

The right strategy is usually HALT, remediating the data through a controlled process, and then re-running with clean history. Write preconditions so they verify **the exact state required by the SQL that follows**.

## 11. Combining with sqlCheck to Verify Data

Not every condition has a dedicated built-in precondition. <code>sqlCheck</code> lets you compare the scalar result of a SQL query against an expected value.

Example: ensure **no customers with NULL email remain** before adding a constraint:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 006-customer-email-not-null
      author: db-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - and:
            - tableExists:
                tableName: customer
            - columnExists:
                tableName: customer
                columnName: email
            - sqlCheck:
                expectedResult: "0"
                sql: SELECT COUNT(*) FROM customer WHERE email IS NULL
      changes:
        - addNotNullConstraint:
            tableName: customer
            columnName: email
            columnDataType: varchar(320)
~~~

The condition above reads as:

~~~text
tableExists(customer)
AND columnExists(customer.email)
AND (COUNT(customer.email IS NULL) = 0)
~~~

If COUNT equals 0, data satisfies the assumption before adding <code>NOT NULL</code>. If COUNT is greater than 0, <code>sqlCheck</code> fails and <code>HALT</code> prevents the change from executing. If the SQL cannot run, <code>onError: HALT</code> blocks proceeding.

**Known limitations:**

- <code>sqlCheck</code> typically requires a single scalar result for comparison. A query returning multiple columns or rows can fail evaluation.
- <code>expectedResult</code> must match the string representation returned by the driver and Liquibase; for COUNT, comparing against <code>"0"</code> is standard.
- SQL may depend on DBMS, default schema, and connection user permissions.
- COUNT on large tables can consume significant time/resources; evaluate cost.
- Between check time and DDL execution, another process may modify data. Preconditions are not business locks and do not guarantee atomicity across the entire check-then-change sequence.

If the application continues writing NULLs while migrations run, coordinate application releases, write rules, backfills, and appropriate transactions; merely adding a sqlCheck is not enough.

### 11.1. Avoiding Two Mistakes with OR and sqlCheck

The expression:

~~~text
tableExists(customer) OR (COUNT(email IS NULL) = 0)
~~~

does not protect <code>addNotNullConstraint</code>: as long as the table exists, OR evaluates to true regardless of how many NULL rows remain. It must be <code>tableExists(customer) AND columnExists(email) AND (COUNT(...) = 0)</code>.

Similarly, <code>NOT sqlCheck(expectedResult=0, ...)</code> flips the meaning: it accepts cases where NULL rows still exist. Always state the target condition clearly in words before negating a sqlCheck.

## 12. Evaluation Order, Short-Circuiting, and Check Cost

Liquibase's <code>AND</code> and <code>OR</code> logical groups evaluate child conditions consistently with Boolean logic; in standard implementations, AND can stop upon hitting false and OR can stop upon hitting true (short-circuiting).

However, **do not design migrations assuming every precondition must execute**, nor rely on evaluation order to trigger side effects. Preconditions should be read-only checks. Never write data-modifying SQL inside <code>sqlCheck</code>.

A useful ordering guideline:

1. Run lightweight, broad checks first, such as <code>dbms</code>.
2. Check table/column existence before running sqlCheck queries that depend on those objects.
3. Place expensive metadata lookups or COUNT queries after conditions that can exclude early.
4. Use <code>AND</code>/<code>OR</code> to express **true business logic**; never alter logical semantics just for performance tuning.

For example, if <code>sqlCheck</code> queries a table that does not exist yet, it may error instead of returning false. Placing <code>tableExists</code> earlier in the same AND group makes intent clear and can avoid an unnecessary query. Even so, if a missing table must halt the migration, keep appropriate <code>onFail/onError</code> settings rather than relying solely on short-circuiting.

## 13. Preconditions Do Not Replace Cross-Environment Consistency

Suppose staging has an <code>orders</code> table with column <code>legacy_status</code>, while production has <code>status_code</code>. An OR expression might accept both, yet if the very next changeset updates only <code>status_code</code>, staging will still fail.

To use Liquibase safely across environments:

- Specify target schemas and object names via real configuration; prevent preconditions from inspecting the wrong schema.
- Use changesets with DBMS/context/label filters when logic must diverge explicitly, and verify active filters.
- Never turn OR into a way to validate multiple incompatible schema states.
- On databases with real data, inspect state both before and after migration, not merely whether the command exited cleanly.
- Run the exact same reviewed changelog in Spring Boot or CI/CD jobs rather than maintaining two divergent versions.

During rolling application deployments, a passing precondition does not prove old application instances are compatible with the new schema. Design expand, data-migration, and contract phases independently of migration run guards.

### 13.1. Limits of Relying Only on update-sql

Commands like <code>validate</code>, <code>status</code>, and SQL preview via <code>update-sql</code> help review changelogs, pending changesets, and planned SQL. However:

- <code>validate</code> does not prove all SQL/data preconditions will pass in production.
- <code>status</code> relies on deployment history and the changeset list, not a full migration dry run.
- When generating SQL offline or via <code>update-sql</code>, precondition evaluation behavior may depend on configuration such as <code>onSqlOutput</code>, connection state, and Liquibase version.

Therefore, a SQL preview alone cannot verify every precondition against the target database. To be certain, test with real configuration and DBMS in a safe environment and compare results prior to rollout.

## 14. Common Mistakes Combining AND, OR, and NOT

| Mistake | Consequence | Fix |
|---|---|---|
| Using OR when all conditions are mandatory | An incomplete state still passes | State the expression verbally, pick AND, and build a truth table |
| Writing <code>NOT (A AND B)</code> instead of <code>NOT (A OR B)</code> | May allow an unwanted object to exist | Apply De Morgan's laws and test all four A/B cases |
| Placing <code>not</code> at the wrong YAML nesting level | Negates an entire group instead of one child condition | Review tree structure and indentation; use XML when clarity is needed |
| Confusing fail and error | Missing metadata permissions misinterpreted as object absence | Handle <code>onFail</code> and <code>onError</code> separately |
| Using <code>MARK_RAN</code> when part of the schema exists | History records the changeset even though intended state is incomplete | HALT, inspect actual schema, and choose a verified fix path |
| Precondition checks table in schema A, change alters schema B | Migration targets the wrong destination | Use consistent schemaName; verify default schema and SQL preview |
| sqlCheck returns multiple rows/columns | Evaluation error or unexpected comparison | Write a single-value query and test on target DBMS |
| OR accepts DBMS A/B while SQL only works on A | Syntax or behavior failure on DBMS B | Test on both DBMSs; split changesets if needed |
| Checking only "column exists" to justify MARK_RAN | Column may have wrong type or missing constraints | Verify equivalent schema state; do not skip needed changes |
| Treating preconditions as race-condition protection | Data can change after the check executes | Design transactions, locks, rollout steps, and app behavior properly |
| Testing only the happy path | Misses NOT/OR bugs when tables/columns are missing | Test pass, fail, and error scenarios |

## 15. Design and Verification Exercises

### Exercise A: Add Column When Conditions Are Met

Requirement: add <code>customer.loyalty_tier</code> only if the table exists and the column does not yet exist.

Expression:

~~~text
tableExists(customer) AND NOT columnExists(customer.loyalty_tier)
~~~

Minimal test cases:

| Table customer | Column loyalty_tier | Expectation |
|---|---|---|
| Exists | Absent | PASS |
| Exists | Exists | FAIL |
| Missing | Absent | FAIL |
| Cannot read metadata | Unknown | ERROR |

### Exercise B: Restrict Supported DBMSs

Requirement: change runs on PostgreSQL or MySQL, and table <code>payment</code> must exist.

Expression:

~~~text
(dbms(postgresql) OR dbms(mysql)) AND tableExists(payment)
~~~

If written as <code>dbms(postgresql) OR (dbms(mysql) AND tableExists(payment))</code>, PostgreSQL would be allowed through even when table <code>payment</code> is missing. This is a classic example of **OR at the wrong level**.

### Exercise C: Disallow Any Temporary Table Existing

Requirement: neither <code>tmp_invoice</code> nor <code>tmp_payment</code> may exist.

Two equivalent expressions:

~~~text
NOT (tableExists(tmp_invoice) OR tableExists(tmp_payment))

NOT tableExists(tmp_invoice) AND NOT tableExists(tmp_payment)
~~~

If either table exists, it must FAIL. Test all four existence combinations of the two tables.

### Exercise D: Verify Data Before NOT NULL

Requirement: add NOT NULL to <code>account.email</code> only when the table/column exist and the count of NULL email rows is 0.

Expression:

~~~text
tableExists(account)
AND columnExists(account.email)
AND (SELECT COUNT(*) FROM account WHERE email IS NULL) = 0
~~~

Beyond testing logic, determine whether data can change during deployment and verify that the SQL suits the target DBMS.

### 15.1. How to Self-Verify the Exercises

In a learning database isolated from real systems:

1. Create a schema state where the expression is expected to PASS; run Liquibase and inspect history.
2. Prepare a FAIL state (e.g., pre-create a column or omit a table); verify <code>onFail</code> behavior.
3. Test a safe ERROR scenario (e.g., restricted metadata permissions or invalid SQL in a lab environment); verify <code>onError</code>.
4. Compare actual schema against expected changes after each run.
5. Never manually edit <code>DATABASECHANGELOG</code> to repeat tests; use a fresh test database or a controlled reset/rollback process.

## 16. Pre-Release Checklist for Changesets with Logical Groups

- [ ] Expressed the condition as a clear, concise sentence and Boolean expression.
- [ ] Used AND for all mandatory conditions; OR only for genuinely equivalent states; NOT negates the right target.
- [ ] YAML nesting/indentation or XML tags accurately represent the intended grouping.
- [ ] Preconditions check the exact schema/catalog, tableName, and columnName used by the change below.
- [ ] Defined clear strategies for FAIL and ERROR, especially for permission or connectivity issues.
- [ ] Avoided using MARK_RAN/CONTINUE to hide unexplained schema divergence.
- [ ] sqlCheck queries do not mutate data, return a predictable single result, and have acceptable cost.
- [ ] Tested key PASS, FAIL, and ERROR states against the exact target DBMS/version.
- [ ] Kept changelog, contexts/labels, Liquibase version, and connection settings consistent from test to deploy.
- [ ] Planned rollback/forward-fix, application compatibility, and post-deployment verification.

## 17. Key Takeaways

In Liquibase, **AND** requires all assumptions to hold, **OR** allows one of several valid states, and **NOT** requires a condition to be false. Operators can be nested to express compound conditions such as <code>(PostgreSQL OR MySQL) AND tableExists(customer) AND NOT columnExists(customer.external_ref)</code>. What determines correctness is **the logic-tree structure**, not the sheer number of preconditions added.

Preconditions detect environments that violate assumptions and block unsuitable migrations, yet they do not replace data testing, privilege management, transaction strategies, application compatibility, or rollbacks. Pair accurate expressions with clear <code>onFail/onError</code> policies, SQL previews, case-by-case testing, and deployment history checks so schema changes remain predictable, repeatable, and traceable.
