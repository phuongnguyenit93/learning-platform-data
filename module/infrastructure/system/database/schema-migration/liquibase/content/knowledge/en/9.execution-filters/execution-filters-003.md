# Labels and Tagging Changes in Liquibase

In a Liquibase project, not every changeset is appropriate to execute in every deployment. A change might belong to a billing feature, a reporting enhancement group, or a data migration step that needs to be enabled deliberately. **Labels** provide metadata to classify changesets and combine with a **label filter** at execution time. As a result, development teams can select the subset of changes appropriate for a deployment goal without duplicating changelogs for each environment.

This lesson belongs to the **Execution Filters** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module covers managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

**Learning objectives:** after this lesson, you will be able to explain what labels are, attach labels to changesets in YAML/XML/JSON/formatted SQL, build label filter expressions, distinguish labels from contexts and database tags, verify which changesets will execute, and design safe deployment workflows across multiple teams or multiple environments.

## 1. What Are Labels and What Problem Do They Solve?

A **label** is a name or classification attribute attached to a changeset. For example:

- **billing**: a change belonging to the billing business domain.
- **customer**: a change belonging to the customer data domain.
- **reporting**: a change serving reporting needs.
- **feature_invoice_v2**: a change belonging to a specific feature group.
- **data_backfill**: a change intended for data transformation.
- **release_2026_11**: a change grouped into a planned release wave.

When running Liquibase, a **label filter** is an expression supplied by the deployer to specify which labeled changesets match the run. In many common Liquibase setups, if no label filter is provided, a changeset with ordinary labels **can still execute**; a label does not by default mean "run only when enabled." This is a particularly important point for sensitive migrations.

Consider the flow:

~~~mermaid
flowchart TD
    A[Changelog containing changesets] --> B[Read ID, author, labels]
    B --> C{Recorded in DATABASECHANGELOG?}
    C -->|Yes| D[Do not re-run by default]
    C -->|No| E{Matches filters and conditions?}
    E -->|No| F[Not applied in this update]
    E -->|Yes| G[Check preconditions]
    G --> H[Execute change when eligible]
    H --> I[Update DATABASECHANGELOG]
~~~

This diagram illustrates the basic idea and does not cover exceptions such as **runAlways**, **runOnChange**, **MARK_RAN**, and lock management. Labels are one of several conditions Liquibase evaluates; they do not replace deployment history or preconditions.

### 1.1. Problems That Should Not Be Solved with Labels

Labels are not:

- A way to choose a JDBC URL, database, schema, or connection account.
- A database access control mechanism.
- A tool replacing backward-compatibility steps between two application versions.
- Proof that a changeset executed successfully.
- A mechanism that automatically rolls back inappropriate changes.
- A way to guarantee a changeset runs strictly once if runAlways/runOnChange configuration allows otherwise.

Labels help with **selection**, while the final outcome still depends on the connection, DATABASECHANGELOG history, other filters, and database state.

## 2. Concepts to Distinguish

| Concept | Where Is It Declared? | Purpose |
|---|---|---|
| **labels** | Changeset metadata, or scopes supported by Liquibase | Describes which groups a changeset belongs to |
| **label filter** | Update command, CLI config, Spring Boot, or pipeline | Selects matching changeset groups for an execution |
| **contexts/contextFilter** | Changeset metadata and runtime parameter | Execution condition by context such as dev, test, seed |
| **dbms** | Changeset metadata | Restricts by database management system |
| **precondition** | In changelog/changeset | Checks actual database conditions before running |
| **tag database** | Deployment history marker | Supports workflows such as rolling back to a milestone |
| **DATABASECHANGELOG** | Internal table in target database | Records processed changesets and history metadata |

**Labels differ from database tags.** Marking a changeset with **labels** does not create a rollback milestone in the database. Conversely, a database tag used for deployment history is not used as a label filter.

**Labels differ from contexts.** Both can filter changesets, but they are used with distinct semantics and evaluation rules. A common organizational practice is to use contexts for deployment contexts and labels for features or change groups; this is a **team convention**, not a mandatory technical constraint.

## 3. Attaching Labels in a YAML Changelog

Example schema change for an invoicing feature:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-001"
      author: "billing-team"
      labels: "billing,feature_invoice_v2"
      comment: "Create invoice table for invoice v2"
      changes:
        - createTable:
            tableName: invoice
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: invoice_code
                  type: varchar(80)
                  constraints:
                    nullable: false
      rollback:
        - dropTable:
            tableName: invoice
~~~

Here, the changeset has two labels: **billing** and **feature_invoice_v2**. Labels help the deployment process select groups of changes, but they do not by themselves guarantee the ability to create the table.

Items to check during review:

1. **id** and **author** identify the changeset along with the changelog path.
2. **labels** record the business domain or purpose.
3. **changes** contain the actual change.
4. **rollback** describes how to reverse it if appropriate.
5. The root changelog must include the file or the changeset must be in the active execution flow.
6. The target database must be selected accurately before labels are evaluated.

The label name **feature_invoice_v2** is purely for classification. It does not force Liquibase to verify whether the application supports invoice v2. If you need to verify actual schema state, add an appropriate precondition.

### 3.1. A Single Changeset with Multiple Labels

A change can belong to multiple groups at the same time:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-002"
      author: "billing-team"
      labels: "billing,reporting"
      changes:
        - createIndex:
            tableName: invoice
            indexName: idx_invoice_code
            columns:
              - column:
                  name: invoice_code
      rollback:
        - dropIndex:
            tableName: invoice
            indexName: idx_invoice_code
~~~

Attaching multiple labels to a changeset makes it easy to combine attributes such as business domain and work category. Use a consistent convention for delimiters and expressions, and verify how your current Liquibase version parses label lists.

## 4. Attaching Labels in XML, JSON, and Formatted SQL

Liquibase supports multiple changelog formats. Classification semantics with labels remain similar, even though the syntax differs.

### 4.1. XML

~~~xml
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="http://www.liquibase.org/xml/ns/dbchangelog
    http://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <changeSet id="20261119-003"
               author="customer-team"
               labels="customer,feature_profile">
        <addColumn tableName="customer">
            <column name="profile_note" type="varchar(255)"/>
        </addColumn>
        <rollback>
            <dropColumn tableName="customer" columnName="profile_note"/>
        </rollback>
    </changeSet>
</databaseChangeLog>
~~~

In XML, the **labels** attribute is placed on the **changeSet** element. Use the namespace and XSD matching the deployed Liquibase version.

### 4.2. JSON

~~~json
{
  "databaseChangeLog": [
    {
      "changeSet": {
        "id": "20261119-004",
        "author": "customer-team",
        "labels": "customer,feature_profile",
        "changes": [
          {
            "addColumn": {
              "tableName": "customer",
              "columns": [
                {
                  "column": {
                    "name": "preferred_locale",
                    "type": "varchar(16)"
                  }
                }
              ]
            }
          }
        ]
      }
    }
  ]
}
~~~

The JSON example illustrates label and change-type declarations. In a real project, run **validate** with your actual Liquibase version and configuration schema rather than assuming every structural example is compatible across all versions.

### 4.3. Formatted SQL

In formatted SQL, labels can be declared directly on the changeset marker:

~~~sql
--liquibase formatted sql

--changeset customer-team:20261119-005 labels:customer,feature_profile
ALTER TABLE customer
ADD COLUMN preferred_timezone VARCHAR(64);

--rollback ALTER TABLE customer DROP COLUMN preferred_timezone;
~~~

Notes:

- The first line identifies formatted SQL.
- The **--changeset author:id** marker identifies the changeset.
- The **labels:** attribute records classification metadata.
- **--rollback** specifies the reversing statement; rollback safety still needs evaluation.
- SQL must fit the target DBMS. For data changes and DDL with dialect-specific syntax, you can add the **dbms** attribute.

The snippets in this lesson are standalone illustrative scenarios; do not combine them all into one changelog and execute them sequentially if prerequisite tables or schemas do not yet exist.

## 5. When Is a Label Filter Provided?

There are two separate tasks to coordinate:

**Development time:** authors attach labels to changesets in the changelog.

**Execution time:** deployers configure the **label filter** for the Liquibase command, Spring Boot application, or pipeline.

Suppose a changelog contains:

~~~text
changeset A: labels = billing
changeset B: labels = reporting
changeset C: labels = billing,feature_invoice_v2
changeset D: no labels
~~~

If runtime provides the **billing** filter, changesets with matching labels can be considered for execution. However, do not overlook changeset D: in typical Liquibase behavior, **a changeset without labels is still processed even when a label filter is set**. This is why a label filter cannot simply be treated as a closed allowlist for the entire changelog.

Similarly, if runtime **does not supply a label filter**, Liquibase typically does not automatically skip changesets just because they carry labels. Verify the exact semantics of the version you use and inspect the actual pending set.

### 5.1. Necessary Conditions for a Changeset to Be Applied

A changeset is executed by Liquibase when all relevant conditions align, such as:

- It is included in the loaded changelog flow.
- It has not been marked as already executed, or it falls under a supported re-run rule.
- It matches DBMS, contexts, and label filter.
- Preconditions pass or are handled according to the declared policy.
- The connection reaches the right database and the user has sufficient privileges.
- No syntax errors, locks, or other execution errors block it.

Labels **do not override** these other conditions.

## 6. Logical Expressions in Label Filters

A label filter can use expressions to select groups of changesets by their labels. Common operators and structures include:

| Expression | Purpose |
|---|---|
| **billing** | Selects changesets matching the billing label |
| **billing OR reporting** | Selects billing or reporting |
| **billing AND feature_invoice_v2** | Selects groups carrying both classification conditions |
| **billing AND NOT experimental** | Selects billing while excluding experimental per parser semantics |
| **(billing OR reporting) AND release_2026_11** | Combines business domains with a release wave |

Parentheses clarify intent when an expression contains multiple operators. Some versions/syntaxes allow commas as an OR shorthand; for reviewable documentation, prefer explicit expressions and verify via **status** or **update-sql**.

### 6.1. Classification and Selection Table Example

Suppose:

| Changeset | Labels |
|---|---|
| A | billing,release_2026_11 |
| B | reporting,release_2026_11 |
| C | billing,experimental |
| D | customer,release_2026_10 |

Planned filter:

~~~text
(billing OR reporting) AND release_2026_11
~~~

The expression's intent is to select **A** and **B**, and not select **C** or **D**. However, the final outcome depends on the exact syntax and how the parser in your Liquibase version interprets the changeset labels and filter. Before releasing, confirm with Liquibase's actual output rather than treating an illustrative table as execution proof.

### 6.2. What Are the Risks of Using NOT?

A negated expression such as:

~~~text
NOT experimental
~~~

may be interpreted differently than expected for **unlabeled changesets**, or when a changeset carries multiple labels. Therefore, never use a single negated filter to assert that all remaining changes are safe.

If a migration is highly sensitive, design an **authorized execution set** under a controlled process, inspect all pending changesets, and consider separating pipelines or changelog entry points when stricter control is needed.

### 6.3. Do Not Confuse Changeset Labels with Filters

The following two lines serve different roles:

~~~yaml
labels: "billing,release_2026_11"
~~~

~~~text
--label-filter="billing AND release_2026_11"
~~~

The YAML line is **changeset metadata**. The CLI line is a **selection request at execution time**. Avoid putting complex filter expressions arbitrarily into the labels field unless the team has standardized and verified parser rules, because labels are generally meant for clear classification while selection control belongs to the deployer.

## 7. Critical Rules When Labels or Filters Are Absent

This is the group of mental-model errors most likely to cause incidents.

### Case 1: Changeset Has Labels, No Label Filter Is Passed

Example:

~~~yaml
labels: "experimental"
~~~

Do not assume the changeset will definitely be skipped just because it has the word **experimental**. In common default behavior, a labeled changeset can still run when **no filter is provided**. Therefore:

- Do not rely on labels as an "off by default" lock for dangerous migrations.
- Apply review and approval workflows outside of labels.
- Verify actual behavior with the Liquibase version being deployed.

### Case 2: Changeset Has No Labels, a Filter Is Passed

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "baseline-001"
      author: "db-team"
      changes:
        - createTable:
            tableName: application_version
            columns:
              - column:
                  name: id
                  type: bigint
~~~

Under typical Liquibase semantics, an unlabeled changeset can still execute even when runtime passes a label filter. Thus, the filter **billing** does not mean every non-billing changeset is skipped.

### Case 3: Changeset Already Ran Previously

If a changeset is already recorded in DATABASECHANGELOG, changing the filter on the next run **does not automatically roll back** that changeset. Labels control which changes are considered at runtime; they do not reverse applied state.

### Case 4: A Changeset Is Excluded on This Run

A changeset excluded by a filter is normally not recorded as EXECUTED merely because it was filtered out. It can be reconsidered in future runs if filters and other conditions change.

These principles explain why labels provide flexibility but do not replace deployment controls.

## 8. Designing a Label Naming Convention

Labels should be:

1. **Short and meaningful:** billing, reporting, customer.
2. **Stable:** do not rename labels merely because a team rebrands without a business reason.
3. **Unambiguous:** avoid vague labels like new, fix, test2.
4. **CLI-friendly:** prefer lowercase letters, numbers, underscores, or a tested convention.
5. **Clear in classification dimension:** business domain, feature group, release wave, or change nature.
6. **Free of sensitive data:** labels must never store passwords, tokens, or user information.

You can adopt a convention table:

| Group | Example | Meaning |
|---|---|---|
| Business domain | billing, identity, catalog | Owner or impacted area |
| Feature group | feature_invoice_v2 | Change serving a specific feature |
| Technical purpose | reporting, performance | Performance or reporting change |
| Data | reference_data, backfill | Reference data initialization or transformation |
| Release wave | release_2026_11 | Change group targeted for a release |

Avoid packing multiple semantic dimensions into a single ambiguous name like **prod_billing_final**. Execution environments should be determined by connection configuration and release policy; labels are just one metadata dimension if the organization truly needs it.

### 8.1. Conventions Should Have Operational Documentation

A useful label policy should answer:

- Who is allowed to create new labels?
- When should a new label be created instead of reusing an existing one?
- Are labels mandatory on every changeset?
- How are unlabeled changes handled?
- Which labels are used in development, staging, and production?
- Who approves filters in CI/CD?
- How is the actual list of selected changesets verified?

Without answers to these questions, labels easily degrade into decorative metadata.

## 9. How Do Labels, Contexts, and DBMS Work Together?

A changeset can declare all three simultaneously:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "seed-customer-001"
      author: "seed-team"
      labels: "customer,reference_data"
      contextFilter: "dev"
      dbms: "postgresql"
      changes:
        - insert:
            tableName: customer_category
            columns:
              - column:
                  name: code
                  value: DEMO
              - column:
                  name: display_name
                  value: Demo customer
~~~

Understand the three distinct dimensions:

- **dbms: postgresql** only allows this change to be considered when the connection uses PostgreSQL.
- **contextFilter: dev** scopes the context using Liquibase's context mechanism.
- **labels: customer,reference_data** classifies the change for label filtering when runtime supplies a label filter.

These three conditions do not imply one another. If someone mistakenly connects to a production PostgreSQL database while passing matching contexts and labels, the filter conditions can still be satisfied. Therefore, the most important safeguards remain **endpoints, account privileges, approval workflows, and target database verification**.

Across different Liquibase versions, **context** and **contextFilter** syntax may exist as older/newer attribute names. Always verify against your project's documentation and tools.

### 9.1. What Should Labels Be Used For?

An operationally clear convention:

- Use **contexts** for execution modes such as dev, test, seed, or operational contexts defined by the team.
- Use **labels** for business domains, features, or migration groups.
- Use **dbms** for DBMS-specific SQL.
- Use **preconditions** when actual structure or data checks are needed before applying.

These are organizational guidelines, not a hard requirement from Liquibase that contexts be used only for environments or labels only for features.

## 10. Labeling Data-Modification Changesets

Data migrations are often riskier than simple DDL because they can alter millions of rows or lose original data. Labels help reviewers distinguish a **backfill** or **reference_data** group, but they do not make SQL automatically safe.

Formatted SQL example:

~~~sql
--liquibase formatted sql

--changeset billing-team:20261119-010 labels:billing,backfill dbms:postgresql
--comment: Populate payment status for rows created before status migration
UPDATE payment
SET status = 'PENDING'
WHERE status IS NULL;
~~~

Before running, answer:

- Do the payment table and status column already exist?
- Does the UPDATE target the exact intended row set?
- Could the SQL lock the table or overload the database?
- Do many rows already have other statuses?
- Should it be batched or run off-peak?
- On rollback, is there a way to distinguish newly backfilled data from preexisting data?

The filter **billing AND backfill** can select this group, but it does not automatically provide rollback capability. If the data modification cannot be safely reversed, a recovery or forward-fix plan must be defined in advance.

## 11. Labels in a Safe Schema Evolution Sequence

Consider a feature adding an invoice status following the **expand–migrate–contract** pattern:

1. **Expand:** add a backward-compatible new column.
2. **Migrate:** backfill historical data.
3. **Switch:** the application begins using the new column, following an appropriate release process.
4. **Contract:** drop the old structure after confirming no dependencies remain.

Labels can be attached as:

| Changeset | Labels | Purpose |
|---|---|---|
| add-invoice-status | billing,invoice_v2,expand | Add new column |
| backfill-invoice-status | billing,invoice_v2,backfill | Migrate data |
| add-invoice-status-constraint | billing,invoice_v2,validate | Add constraint once data is ready |
| drop-legacy-invoice-state | billing,invoice_v2,contract | Remove old structure |

The goal is to make change types clearly visible in code reviews and release reports. However, **labels do not automatically create a safe rollout order**:

- If a change depends on a prior step, deployers must guarantee changeset order and schema state.
- If a filter selects **backfill** while omitting **expand**, the migration may fail.
- If a filter selects **contract** too early, older application versions may break.
- If changesets have no filter and ordinary labels still execute, a sensitive contract step could be picked up unintentionally.

For high-risk steps, establish **explicit release checkpoints**, preconditions, and/or separate changelogs/pipelines to enforce dedicated review. Never use a label as the sole "lock button."

## 12. Running Label Filters from the Liquibase CLI

Example using a changelog with a configured PostgreSQL connection:

~~~bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  --label-filter="billing" \
  status --verbose
~~~

Before executing, generate the planned SQL:

~~~bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  --label-filter="billing AND release_2026_11" \
  update-sql
~~~

After verifying the output:

~~~bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  --label-filter="billing AND release_2026_11" \
  update
~~~

In these examples, the JDBC URL, username, password, and driver are assumed to come from secure environment configuration. Avoid putting secrets directly on the command line where they risk being recorded in shell history, process lists, or CI logs.

**Version note:** The command-line flag commonly used in modern Liquibase is **--label-filter**; older systems may use different option names or placement. Flag syntax and argument ordering should be verified with **liquibase --help** for your running version.

### 12.1. When a Filter Contains Logical Operators

Enclose the entire expression in quotes appropriate for your shell:

~~~bash
--label-filter="(billing OR reporting) AND release_2026_11"
~~~

Across bash, PowerShell, or Windows CMD, quoting rules can differ. Avoid letting the shell split the expression into multiple arguments. If your pipeline supports passing filters via safe configuration variables, escaping bugs can be reduced, though you must still verify the final value Liquibase receives.

### 12.2. Required Checks Before Every Update

A recommended operational sequence:

1. Confirm target URL, database, schema, and connection user.
2. Confirm the exact changelog artifact and Liquibase version.
3. Run **validate**.
4. Run **status --verbose** with the exact label filter you plan to use.
5. Run **update-sql** with the same filter to review the SQL.
6. Reconcile the selected changeset list against the approved change list.
7. Only then run **update**.
8. Verify DATABASECHANGELOG and schema/data after completion.

A successful status command does not prove a migration is safe with respect to performance, table locks, or data. Execution SQL must be evaluated independently.

## 13. Configuring Labels When Using Spring Boot

Spring Boot provides its own Liquibase configuration; typically you can set **spring.liquibase.label-filter** to pass a filter into Liquibase at startup.

Example:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db-staging.internal:5432/orders
    username: orders_migrator
    password: "<inject-from-secret-manager>"
    driver-class-name: org.postgresql.Driver

  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    label-filter: "billing AND release_2026_11"
~~~

This example illustrates configuration structure and contains no real password. Verify that your project's Spring Boot and Liquibase versions support this property with the expected semantics.

If the application uses **Spring profiles**, filters can vary by environment:

~~~yaml
# application-staging.yml
spring:
  liquibase:
    label-filter: "billing AND release_2026_11"
~~~

However, exercise caution:

- Filters do not change the target datasource or endpoint.
- The wrong profile can trigger unexpected migrations.
- Do not turn every application startup into an opportunity to run a sensitive, unapproved migration set.
- If DDL privileges are required, consider a dedicated DataSource for Liquibase or an independent migration step in the pipeline.
- If label-filter is omitted in one environment, the selected changeset set may be broader than expected.

When multiple application instances start in parallel, Liquibase provides metadata locking, yet deployment architecture must still be analyzed to prevent unexpected operational impacts and dependencies.

## 14. Labels in CI/CD and Release Governance

A deployment pipeline may receive configuration such as:

~~~text
TARGET_ENV=staging
DATABASE_ENDPOINT=db-staging.internal
LIQUIBASE_LABEL_FILTER=(billing OR reporting) AND release_2026_11
CHANGELOG_ARTIFACT=orders-service-2026.11
~~~

This is an example of pipeline metadata, not secrets or a mandatory Liquibase configuration format. The pipeline should perform these steps:

1. Identify the reviewed and immutable changelog artifact.
2. Retrieve endpoints and credentials from environment configuration/secret store.
3. Display the target environment and planned label filter in the deployment report.
4. Run status checks, validation, and generate planned SQL.
5. Inspect the list of selected changesets, including **unlabeled changesets**.
6. Require approval commensurate with risk level.
7. Run update with the exact verified artifact and filter.
8. Record deployment ID, outcomes, and audit trail details for investigation.

### 14.1. Do Not Use Labels as a Security Boundary

Suppose a team merely tags production changesets with the **production** label and relies on filters to stop development from running them. This approach is brittle if a pipeline omits the filter, changes filter behavior, or contains unlabeled changesets.

A safer design combines:

- Connection accounts scoped to environment-appropriate privileges.
- Explicit production deployment approval controls.
- Reviewed changelog paths and artifacts.
- Pre-update checks against target database state.
- Independent safeguards for dangerous operations.
- Rollback or forward-fix playbooks and data recovery capability.

Labels are useful for **routing sets of changes**, not for replacing those control layers.

### 14.2. Keeping the Same Changelog Across Multiple Environments

When releasing along development → test → staging → production, ideally use the exact same verified changelog artifact. Each environment has its own connection, its own DATABASECHANGELOG history, and its own approved filters as needed.

Never edit old changesets per environment just to tweak labels. Modifying SQL after a changeset has run can cause checksum mismatches and history divergence. For new changes, add new changesets, or use a clearly supported and verified mechanism.

## 15. How Do Labels Affect DATABASECHANGELOG?

Liquibase records processed changesets in **DATABASECHANGELOG**. Depending on the DBMS, metadata schema name, and Liquibase version, the table may include columns such as:

- **ID**, **AUTHOR**, **FILENAME**: changeset identifiers.
- **DATEEXECUTED**, **ORDEREXECUTED**: timestamp and execution order recorded.
- **EXECTYPE**: execution type, such as EXECUTED, RERAN, or MARK_RAN.
- **MD5SUM**: stored checksum.
- **LABELS**, **CONTEXTS**: metadata recorded in history.
- **DEPLOYMENT_ID**: identifier grouping deployment operations as managed by Liquibase.

Example query for PostgreSQL or a DBMS supporting equivalent syntax:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    LABELS,
    CONTEXTS,
    EXECTYPE,
    DATEEXECUTED,
    ORDEREXECUTED
FROM DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
~~~

If the table resides in a dedicated schema, add the appropriate schema qualifier, such as **liquibase_meta.DATABASECHANGELOG**.

Key points to remember:

- A changeset excluded by a filter does not become EXECUTED simply because that update ran.
- When filters change, Liquibase can re-evaluate pending changesets.
- An already-executed changeset does not automatically roll back when a filter no longer matches.
- LABELS metadata in history aids investigation, yet it still needs reconciliation with the changelog artifact and per-run configuration.

**Never manually edit DATABASECHANGELOG** just to make history "match" desired labels. This is Liquibase's state management table, not a filter configuration file.

## 16. Labels and Checksums: Common Misconceptions

Labels are metadata, yet changing metadata or changeset content after deployment must be evaluated carefully. Checksum mechanisms follow specific rules depending on changelog format and Liquibase version.

Do not assume:

- "Changing a label definitely has zero effect on history."
- "Changing a label means the old changeset must re-run."
- "Changing a filter is enough to fix schema state."
- "Renaming a file while keeping the SQL means Liquibase will always recognize the old changeset."

Operationally, follow these steps:

1. Identify which databases have already run the changeset.
2. Compare the deployed artifact against the current changelog.
3. Check ID, AUTHOR, FILENAME/logicalFilePath, and checksum.
4. Assess the impact of the new filter on pending changesets.
5. If schema/data adjustments are needed, prefer adding a new changeset.
6. Verify on a representative database copy before production.

**runOnChange** and **runAlways** are specialized re-execution mechanisms in Liquibase, not label features. Do not enable either attribute merely to "solve" a filter selecting the wrong set of changes.

## 17. Common Mistakes When Tagging and Filtering Labels

| Symptom | Common Cause | How to Check |
|---|---|---|
| Labeled changeset runs even without passing a filter | Labels do not necessarily require a filter to be enabled to run | Confirm runtime semantics and use appropriate rollout controls |
| Filtering for billing yet another changeset still runs | That changeset has no labels or matches another parser condition | Inspect metadata of all pending changesets |
| Filter fails to select expected changesets | Typo in label, expression, or CLI shell escaping | Check actual labels and the filter received by Liquibase |
| Label filter is too broad | Used OR instead of AND or missed parentheses | Rewrite expression and review status/update-sql output |
| Executed on the wrong database | Misconfigured JDBC or DataSource settings | Verify endpoint, database, schema, and user |
| Executed changeset does not change when filter changes | DATABASECHANGELOG already recorded the changeset | Do not expect filters to trigger rollbacks or reruns |
| Pending changeset missing from changelog | File not included or missed by includeAll | Check root changelog, paths, and file types |
| Changeset re-runs unexpectedly | runAlways/runOnChange or changed path/identifier | Inspect metadata and historical FILENAME |
| Validate reports checksum mismatch | Content of an executed changeset was edited | Compare old artifact; prefer creating a new changeset |
| SQL has matching labels yet still fails | Precondition, permissions, schema, or invalid SQL | Analyze database error and planned SQL |
| Staging and production select different sets | Filter, artifact, or history differences | Record artifact/filter and compare pending sets across environments |
| LABELS appears in DATABASECHANGELOG but nobody remembers which filter ran | Deployment reports were not retained | Retain CI/CD logs and controlled deployment metadata |

When investigating, check in order: **target database → changelog version → actual loaded changeset list → label/context filters → history state → SQL/preconditions**. This avoids mistaking connection configuration errors for label filtering bugs.

## 18. Hands-On Exercise: Labeling and Verifying Three Change Groups

**Scenario:** An order service uses PostgreSQL and Liquibase and is preparing three changes:

- Creating a table for a new invoicing feature.
- Creating a reporting view.
- Adding an index to support customer lookup.

The goal is to attach consistent labels and test filters before running.

### Step 1: Create an Illustrative Changelog

Example YAML changelog with three changesets; assume the corresponding source tables already exist:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "practice-001"
      author: "training-team"
      labels: "billing,release_2026_11"
      changes:
        - createTable:
            tableName: training_invoice
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
      rollback:
        - dropTable:
            tableName: training_invoice

  - changeSet:
      id: "practice-002"
      author: "training-team"
      labels: "reporting,release_2026_11"
      changes:
        - createView:
            viewName: training_customer_count
            selectQuery: "SELECT COUNT(*) AS total FROM customer"
      rollback:
        - dropView:
            viewName: training_customer_count

  - changeSet:
      id: "practice-003"
      author: "training-team"
      labels: "customer,performance"
      changes:
        - createIndex:
            tableName: customer
            indexName: idx_customer_email_training
            columns:
              - column:
                  name: email
      rollback:
        - dropIndex:
            tableName: customer
            indexName: idx_customer_email_training
~~~

This is a learning exercise. Verify that the **customer** table and **email** column exist, the **training_invoice** table does not yet exist, and the index name does not collide. Before running on a real database, use an isolated test database and validate with the appropriate Liquibase version.

### Step 2: Set Up Test Filters

Test at least three filters:

~~~text
billing
~~~

~~~text
reporting OR customer
~~~

~~~text
(billing OR reporting) AND release_2026_11
~~~

Predict which change groups will be selected according to each expression's intent, then compare against **status --verbose** and **update-sql** output. Do not execute update until the output matches the design.

### Step 3: Add an Unlabeled Changeset

Add a small test changeset without declaring labels. Re-run status or update-sql with the **billing** filter. Observe whether it is selected. The goal is to directly observe Liquibase's behavior on unlabeled changesets rather than merely memorizing a rule without testing it.

### Step 4: Execute on a Development Database

After reviewing:

1. Select a confirmed filter.
2. Run update on the test database.
3. Check which tables/views/indexes were created.
4. Query DATABASECHANGELOG to inspect ID, LABELS, and EXECTYPE.
5. Run the exact same command a second time; observe that already-executed changesets do not automatically re-run by default.
6. Change the filter to select the unexecuted group; recheck status before running update.
7. When testing rollback, only do so on a test database and check dependent objects.

The expected outcome is understanding that labels affect **which new changesets are selected**, without altering the history of already-executed changesets.

## 19. Self-Check Questions

**Question 1. Are labels declared in the changelog or on the CLI?**

Labels are attached to changesets in the changelog. A **label filter** is usually passed at runtime through the CLI, Spring Boot, or a pipeline.

**Question 2. Is a changeset labeled experimental guaranteed to be skipped when running update without a label filter?**

No. Under common default behavior, ordinary labels do not automatically block a changeset when no filter is supplied. Always verify your version's behavior and apply proper release controls.

**Question 3. Does running with the billing filter guarantee that unlabeled changesets will not run?**

No. Unlabeled changesets can generally still run. You must always inspect the actual list of pending changesets.

**Question 4. Can a label select the production database instead of a JDBC URL?**

No. The target database is determined by the connection. Labels only influence changeset selection over that connection.

**Question 5. Are labels and database tags the same thing?**

No. Labels are metadata for classifying and filtering changesets; a database tag is a history milestone used in workflows such as tag-based rollback.

**Question 6. After a changeset has run, does removing its label from the filter automatically roll it back?**

No. Applied changes remain in place unless a separate appropriate migration or rollback operation is executed.

**Question 7. Can labels guarantee that an expand–migrate–contract workflow is always safe?**

No. Labels do not replace dependency ordering, application-schema compatibility, preconditions, data checks, or release approvals.

**Question 8. Why must update-sql be run with the exact filter before update?**

Because the same changelog can select different sets of changesets depending on filters and each database's history. Reviewing planned SQL catches unexpected changes before touching the database.

## 20. Checklist for Applying Labels in Real Projects

- [ ] Every label has a meaning and scope agreed upon by the development team.
- [ ] Changelogs use label syntax appropriate for the format and Liquibase version.
- [ ] Unlabeled changesets are reviewed and not assumed to be excluded.
- [ ] Behavior when no label filter is provided has been verified.
- [ ] Filter expressions use AND/OR/NOT and parentheses deliberately.
- [ ] Filters are recorded alongside deployment artifacts and environments.
- [ ] Labels are distinguished from contexts, dbms, and database tags.
- [ ] Labels are not used in place of JDBC configuration or access-control mechanisms.
- [ ] Sensitive changes have appropriate preconditions and independent control layers.
- [ ] Ran validate, status --verbose, and update-sql with the actual filter.
- [ ] Reconciled all pending changesets, including unlabeled ones.
- [ ] Verified SQL, data impact, rollback, and dependency relationships.
- [ ] Avoided arbitrarily editing deployed changesets to alter labels or bypass checksums.
- [ ] In multi-environment deployments, endpoints, privileges, filters, and artifacts are all confirmed.
- [ ] Results are traceable in DATABASECHANGELOG and CI/CD logs.

**Conclusion:** Labels help describe and flexibly select groups of changesets, especially when one changelog serves multiple features or release waves. To use them safely, understand the difference between **labels** metadata and the runtime **label filter** parameter, recognize that unlabeled changesets or omitted filters can produce surprising behavior, and always verify the exact SQL set to be applied to the right database. Combining labels with DATABASECHANGELOG history, preconditions, release governance, and migration testing yields a schema and data change workflow that is explainable, verifiable, and maintainable.
