# Behavior When No Filter Is Passed or Changesets Have No Labels

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, under the **Execution Filters** chapter, a question that easily causes deployment mistakes is: **If no context or label filter is passed when running Liquibase, which changesets will execute?** A related question is: **When a pipeline does pass a filter, are changesets without a context or label skipped?**

The answer has major operational significance: under Liquibase's standard filtering mechanics, **not passing a filter does not mean "run no changesets"**; and **an unlabeled changeset is not excluded merely because the runner passed a label filter**. Filters select changesets that have matching conditions, whereas changesets without the corresponding filter condition are typically treated as universally applicable. Meanwhile, the syntax requiring an explicit context via the **@** prefix creates an exception that must be understood carefully.

This lesson helps identify exact default behaviors, read and design changelogs with contexts/labels, test missing-filter or mismatched-filter scenarios, and run verified migrations across the Liquibase CLI, Spring Boot, and CI/CD. This is part of the broader goal: managing schema and data changes with changelogs, changesets, preconditions, checksums, deployment history, and safe rollbacks across multiple environments.

## 1. What Problem Do Execution Filters Solve?

A single changelog can contain both shared changes and changes appropriate only for a subset of environments or a specific deployment wave. For example:

- Creating the **customer_event** table across all environments.
- Inserting illustrative data for the development environment.
- Creating data intended solely for integration testing.
- Enabling a change belonging to the **release-2026** deployment wave.
- Running an operation only when both an environment condition and a release condition are met.

Liquibase provides two common selection mechanisms:

- **Context**: the **contextFilter** attribute on a changeset expresses a context-based selection condition; the executor passes the corresponding **context filter**. In examples, contexts might be **dev**, **test**, or **prod**.
- **Label**: the **labels** attribute attaches classification labels to a changeset; the executor passes a **label filter** to select the set of labels to apply. In examples, labels might be **release-2026**, **feature-billing**, or **hotfix**.

Context and label are two separate axes. A changeset can carry neither, one, or both. Context/label names are chosen by the team; Liquibase does not inherently know that **dev** means safe or **prod** means real data. Behavior depends on **attributes in the changelog, filters passed at runtime, and the actual Liquibase version**.

Filters also do not decide by themselves whether a changeset runs. Liquibase also checks changeset identity, the **DATABASECHANGELOG** table, deployment status, attributes such as **runAlways/runOnChange**, **dbms**, preconditions, and database execution capability. Therefore, in this lesson, the phrase **"eligible"** means **having passed the context/label selection step alone**; actual execution still depends on the other mechanisms.

## 2. The Most Important Default: What Happens When No Filter Is Passed?

When running a normal update command **without passing a context filter or a label filter**, Liquibase does not automatically exclude changesets merely because they have a context or label attached.

Specifically:

1. **Changeset with no context and no label**: passes the filter check to run.
2. **Changeset with an ordinary context**, such as **dev**: remains eligible when no context filter is passed at all.
3. **Changeset with a label**, such as **release-2026**: remains eligible when no label filter is passed.
4. **Changeset with both an ordinary context and a label**: remains eligible if neither filter is passed.
5. **Changeset requiring an explicit context via the @ prefix**, such as **@dev**: not eligible if no matching context filter is passed.

This is the difference between "attaching an ordinary context" and "requiring the runner to specify a context." If you merely add **contextFilter: dev** to a changeset containing development data and then run **liquibase update** with no context filter, that changeset can still run in production. If data safety depends on running only when the deployer chooses **dev**, you can use the **@dev** syntax where supported by your Liquibase version, combined with pipeline configuration and other controls.

**Passing no filter is not equivalent to an empty filter meaning "block everything."** In operations, verify the actual values passed from the CLI, application config, or environment variables; missing configuration usually leads to a broader scope than intended rather than automatically enforcing a deny policy.

## 3. How Are Unlabeled Changesets Handled?

Suppose a changeset **does not declare labels**. When the deployer runs with any label filter, that changeset **still passes label filtering**. It is treated as a universally applicable changeset that does not require matching a specific label.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "001-create-customer-event"
      author: "platform"
      changes:
        - createTable:
            tableName: customer_event
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false

  - changeSet:
      id: "002-add-release-column"
      author: "platform"
      labels: "release-2026"
      changes:
        - addColumn:
            tableName: customer_event
            columns:
              - column:
                  name: source
                  type: VARCHAR(40)
~~~

Considering labels alone:

| Command / Filter Mode | Changeset 001, unlabeled | Changeset 002, label release-2026 |
|---|---|---|
| No label filter passed | Eligible | Eligible |
| Label filter is **release-2026** | Eligible | Eligible |
| Label filter is **hotfix** | Eligible | No match |
| Label filter is **!release-2026** | Eligible | No match |

This table addresses **label matching** only, assuming no context, dbms, or precondition blocks execution and the changeset has not yet been recorded. The fact that an unlabeled changeset remains eligible **does not mean the filter is disabled**: the label filter still evaluates labeled changesets, without turning shared changesets into rejected ones.

If the goal is to run **only** a labeled change group and strictly skip unlabeled changesets, **a label filter alone does not meet that requirement**. You must design an appropriate changelog or pipeline scope, or add verifiable selection conditions. Never assume a label filter works like an SQL WHERE clause that returns only rows with a matching label.

## 4. Ordinary Contexts vs. Contexts Requiring Explicit @ Selection

For contexts, there is a special exception: the **@** prefix requires a matching context to be specified at execution time.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "010-dev-seed-normal"
      author: "platform"
      contextFilter: "dev"
      changes:
        - sql:
            sql: "INSERT INTO customer_event (id) VALUES (10)"

  - changeSet:
      id: "011-dev-seed-explicit"
      author: "platform"
      contextFilter: "@dev"
      changes:
        - sql:
            sql: "INSERT INTO customer_event (id) VALUES (11)"
~~~

In this example, both changesets are intended to relate to **dev**. However:

| Runtime Context Filter | 010: contextFilter=dev | 011: contextFilter=@dev |
|---|---|---|
| Not passed | Eligible | Not eligible |
| **dev** | Eligible | Eligible |
| **prod** | No match | No match |

This difference is critical if the same changelog is deployed by a CLI tool, a Spring Boot app, and a pipeline whose configurations are not completely identical. **@** is strictly a context expression mechanism in Liquibase-supported syntax; never assume that prepending **@** to a label produces identical behavior.

To avoid relying on syntax tricks unsupported by your project version, verify **contextFilter**, the **@** prefix, and attribute syntax for your exact changelog type and Liquibase version. When working with legacy versions, attribute names and CLI options may differ. Operational conclusions must be verified against the real runtime.

## 5. When Only One of the Two Filters Is Passed

A common design mistake is assuming that passing any single filter puts all changesets under a unified protective barrier. In reality, context and label are evaluated separately.

### 5.1. Context Filter Present, No Label Filter

Suppose an update command passes **context-filter=prod**, while the label filter is left blank:

- Changesets **without a context** remain eligible at the context layer.
- Changesets with context **prod** are eligible.
- Changesets with only context **dev** do not match.
- Changesets with label **release-2026** and **no context** remain eligible: the label does not block them because no label filter was passed.
- Changesets with **@dev** do not match prod.

Thus, **context-filter=prod does not mean running only changesets that have both context prod and a production release label**.

### 5.2. Label Filter Present, No Context Filter

If a pipeline passes **label-filter=release-2026** without passing a context filter:

- Unlabeled changesets remain eligible at the label layer.
- Changesets with label **release-2026** are eligible.
- Changesets with only label **hotfix** do not match.
- Changesets with ordinary context **dev** and label **release-2026** can be eligible because no context filter blocks them.
- Changesets with context **@dev** still require explicit context selection and are therefore not eligible.

Consequently, a label filter is not a substitute for a context filter when a team is separating environments.

### 5.3. Both Context and Label Filters Present

A changeset with both contextFilter and labels generally must satisfy **conditions on both axes** when both filters are supplied. A changeset lacking one axis is not blocked by that empty axis.

You can visualize this as:

~~~text
                    Unexecuted changeset
                             |
                             v
                 Check context eligibility
                     |               |
                   Pass            Fail
                     |               |
                     v               v
                 Check label       Skip
                     |
                +----+----+
                |         |
              Pass      Fail
                |         |
                v         v
         Continue checking   Skip
         history, dbms,
         preconditions...
~~~

The model above explains **filter-based selection**, not the full internal order Liquibase follows at runtime. The DATABASECHANGELOG table and execution rules still govern actual deployment.

## 6. Combined Truth Table for an Illustrative Changelog

Consider the six changesets below, assuming none have been deployed yet, all are valid on the target DBMS, none have blocking preconditions, and none use special re-run rules:

| ID | Context in Changeset | Labels | Meaning |
|---|---|---|---|
| **A** | Not declared | Not declared | Shared schema |
| **B** | **dev** | Not declared | Dev data using ordinary context |
| **C** | **@dev** | Not declared | Data requiring explicit dev selection |
| **D** | Not declared | **release-2026** | Change tagged for release wave |
| **E** | **@dev** | **release-2026** | Needs explicit dev and matching release label |
| **F** | Not declared | Not declared | Additional shared change |

Results evaluating context/label alone:

| Filters Passed at Update | A | B | C | D | E | F |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| No context, no label filter | ✓ | ✓ | – | ✓ | – | ✓ |
| Context **prod**, no label filter | ✓ | – | – | ✓ | – | ✓ |
| Context **dev**, no label filter | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| No context, label **release-2026** | ✓ | ✓ | – | ✓ | – | ✓ |
| Context **dev**, label **release-2026** | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Context **dev**, label **hotfix** | ✓ | ✓ | ✓ | – | – | ✓ |
| Context **prod**, label **release-2026** | ✓ | – | – | ✓ | – | ✓ |

**✓** means eligible through both filters; **–** means excluded at the filter layer. Notably:

- A and F **have no labels or contexts** yet remain eligible in every row.
- B has context **dev** yet remains eligible when no context filter is passed.
- D has label **release-2026** yet remains eligible when no label filter is passed.
- C and E **do not run without a matching context filter**, because they use **@dev**.
- Passing both dev and release-2026 **does not exclude B, C, A, or F simply because they have no labels**.

This table should be used as a foundational test case for reviewing filter logic. If stricter behavior is required, redesign condition tagging, changelog organization, or deployment configuration.

## 7. Self-Contained YAML Example to Observe Behavior

Below is an illustrative changelog containing shared changesets, an ordinary context, an explicit-required context, and labels. Run it **on an isolated test database**; each time you want to compare two scenarios, start from an identical state or reset the environment, because executed changesets are recorded in DATABASECHANGELOG and will not automatically re-run.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "filter-demo-001-create-table"
      author: "platform"
      changes:
        - createTable:
            tableName: filter_demo
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: note
                  type: VARCHAR(80)
                  constraints:
                    nullable: false

  - changeSet:
      id: "filter-demo-002-normal-dev"
      author: "platform"
      contextFilter: "dev"
      changes:
        - insert:
            tableName: filter_demo
            columns:
              - column:
                  name: id
                  valueNumeric: 2
              - column:
                  name: note
                  value: "normal-dev"

  - changeSet:
      id: "filter-demo-003-explicit-dev"
      author: "platform"
      contextFilter: "@dev"
      changes:
        - insert:
            tableName: filter_demo
            columns:
              - column:
                  name: id
                  valueNumeric: 3
              - column:
                  name: note
                  value: "explicit-dev"

  - changeSet:
      id: "filter-demo-004-release"
      author: "platform"
      labels: "release-2026"
      changes:
        - insert:
            tableName: filter_demo
            columns:
              - column:
                  name: id
                  valueNumeric: 4
              - column:
                  name: note
                  value: "release-2026"

  - changeSet:
      id: "filter-demo-005-explicit-dev-release"
      author: "platform"
      contextFilter: "@dev"
      labels: "release-2026"
      changes:
        - insert:
            tableName: filter_demo
            columns:
              - column:
                  name: id
                  valueNumeric: 5
              - column:
                  name: note
                  value: "dev-and-release"

  - changeSet:
      id: "filter-demo-006-common"
      author: "platform"
      changes:
        - insert:
            tableName: filter_demo
            columns:
              - column:
                  name: id
                  valueNumeric: 6
              - column:
                  name: note
                  value: "common"
~~~

On an initial database without the **filter_demo** table, running update **without configuring either filter** is expected to result in rows with IDs **2, 4, 6**; rows **3, 5** are excluded due to **@dev**. The table is created by the first changeset, though table creation itself inserts no data rows.

If run from a fresh test database with context **prod**, rows **4, 6** are expected. If run with context **dev** and label **hotfix**, rows **2, 3, 6** are expected. These outcomes illustrate filtering rules rather than results executed in a live environment.

This example demonstrates that **attaching labels does not protect a change from an update with no label filter**, and **attaching an ordinary context does not protect a change from an update with no context filter**.

## 8. Verifying with the Liquibase CLI

When using the Liquibase CLI, you can preview selection results using commands appropriate for your running version. The syntax below illustrates passing filters in Liquibase versions supporting the **--context-filter** and **--label-filter** option names:

~~~bash
liquibase --version

liquibase --changelog-file=filter-demo.yaml update-sql

liquibase --changelog-file=filter-demo.yaml \
  --context-filter=dev update-sql

liquibase --changelog-file=filter-demo.yaml \
  --label-filter=release-2026 update-sql

liquibase --changelog-file=filter-demo.yaml \
  --context-filter=dev \
  --label-filter=release-2026 update-sql
~~~

The **\\** character in the snippet is POSIX shell line continuation; if running in PowerShell or CMD, place the entire command on a single line or use the line continuation syntax appropriate for your shell. Context option names also vary across some CLI versions, so confirm via **liquibase --help** or documentation for your exact project version.

**update-sql** lets you inspect the SQL Liquibase plans to execute. For an accurate comparison, each case must connect to a test database with the exact same initial history. If you run multiple commands sequentially after one successful update, changesets already in DATABASECHANGELOG will not appear as new changes; that is history control behavior, not proof that the filter excluded them.

You can also run:

~~~bash
liquibase --changelog-file=filter-demo.yaml validate
liquibase --changelog-file=filter-demo.yaml status --verbose
~~~

When evaluating output, compare **changeset IDs**, contexts, labels, generated SQL, and recorded history. Do not just count SQL statements: one changeset can generate multiple SQL statements, and preconditions or other attributes can affect the planned output.

## 9. When Partially Executed and Filters Change Later

Suppose the first pipeline run passes no filter. Several changesets are recorded in **DATABASECHANGELOG**, while changesets carrying **@dev** are skipped. On the next run, the pipeline runs with context **dev**:

1. Liquibase evaluates the list of changesets in the changelog again.
2. Ordinary already-deployed changesets are recognized by their history identifiers and do not re-run unless re-execution attributes such as **runAlways** or **runOnChange** are set.
3. Changesets previously skipped due to context can now become eligible and execute for the first time.
4. Successfully executed changesets are recorded in DATABASECHANGELOG.

**Skipped by a filter differs from "already executed."** An unselected changeset normally does not become a deployed record simply because it exists in the file. This explains why an "old" change can unexpectedly show up in a new update wave after someone modifies the pipeline's filters.

The history table also stores checksums to verify definitions of previously run changesets. When adding filters or restructuring changelogs, be careful not to arbitrarily modify already-released content. **Changing runtime filters** differs from **changing changeset definitions**; modifying metadata or content can affect checksums depending on the change type and Liquibase version. Never use **clear-checksums** to mask uninvestigated mismatches.

A helpful check is inspecting:

~~~sql
SELECT ID, AUTHOR, FILENAME, EXECTYPE, DATEEXECUTED, MD5SUM
FROM DATABASECHANGELOG
ORDER BY ORDEREXECUTED;
~~~

Reconcile against the changelog and deployment logs. Never treat the absence of an ID from DATABASECHANGELOG as sole proof that a filter blocked it: it could also be due to preconditions, dbms configuration, execution order, or an earlier failed update.

## 10. Filters Are Neither a Security Mechanism Nor a Replacement for Preconditions

Contexts and labels **select** which changesets should be considered in a given execution. They do not verify deployer permissions, confirm whether a database is dev or prod, or prevent someone with production connection rights from running a command without filters.

Scenarios that need explicit handling:

- **Test/dev data**: organize into changelogs or change groups protected by deployment workflows, combined with explicit context conditions where appropriate. Never rely solely on a **dev** tag.
- **Environment-sensitive changes**: govern environment configurations and database privileges, adding appropriate pipeline checks.
- **Preconditions**: inspect actual database state before executing a change, such as checking whether a table exists or data satisfies constraints. Preconditions do not automatically replace environment selection logic.
- **dbms**: restrict by database management system; an untagged changeset may be eligible across multiple DBMSs, yet its SQL still must be compatible.
- **Rollback**: plan rollbacks separately for filter-selected changes; never assume an update filter automatically ensures rollback touches only the corresponding changes.

For example, a changeset with **labels: dev-fixture** can still run if the deployer omits the label filter. If that data must never appear in production, design appropriate guardrails: separate test migrations, use explicit-required contexts where supported by your version, enforce artifact and configuration controls, and restrict execution permissions on real environments.

## 11. Spring Boot: Missing Filter Configuration Easily Causes Confusion

When integrating Liquibase with Spring Boot, the application can run migrations automatically at startup if Liquibase is enabled and configured accordingly. Filters must be configured explicitly for environments requiring selective execution.

Illustrative example for an environment with context **prod** and release wave **release-2026**:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
    contexts: prod
    label-filter: release-2026
~~~

Property names can vary across Spring Boot/Liquibase generations; verify against your exact deployed version. Environment values should come from controlled release configuration rather than copying dev defaults to production.

If **contexts** and **label-filter** are omitted, the application typically invokes Liquibase without applying those filter conditions. In that case, changesets with ordinary contexts or labels remain eligible, following the default rules analyzed earlier. Notably, **omitting a property does not automatically infer a context from the Spring profile**. If an organization wants **spring.profiles.active** to drive Liquibase contexts, configure the mapping deliberately and verify on the real artifact.

When multiple Spring Boot instances start together, Liquibase provides migration locking, yet locking is no substitute for selecting the right context/label policy. An instance starting without filters can still pick unexpected changesets. For large systems, running migrations via a dedicated deployment job with explicit configuration is often easier to control and audit.

## 12. CI/CD: Turning Filters into Verified Inputs

In CI/CD, a common bug is a script reading an empty environment variable and dropping the filter flag:

~~~text
DEPLOY_CONTEXT = prod
RELEASE_LABEL   = release-2026
~~~

If a variable is missing due to a configuration mistake, the final command can degrade into **liquibase update** with no filters. With a changelog containing ordinary-context or labeled changesets, the eligible result can be **broader** than expected.

The deployment workflow should:

1. **Require mandatory filters** per environment when demanded by system policy.
2. **Validate non-empty variables** against an allowed value set before constructing the update command.
3. **Log non-sensitive configuration** into the release log: environment, context filter, label filter, Liquibase version, changelog path, and commit/artifact.
4. **Run validate, status, and update-sql** with the exact parameters that will be used for deployment.
5. **Review the planned changeset list**; verify no test/dev changes or out-of-release changes appear.
6. **Run update once under control** and preserve deployment history evidence.
7. **Verify DATABASECHANGELOG and schema/data state** to confirm applied changes.

If system design requires filters to be non-missing, configure the pipeline to **fail closed**: if a required context or label is missing, stop before invoking Liquibase. Never hope that Liquibase treats a missing filter as "block everything."

When using multiple filter axes, clearly document what each axis represents. For instance, **context=prod** represents the environment, while **label=release-2026** represents release scope. Never cram both into a single hard-to-verify "environment" variable.

## 13. Common Mental-Model Pitfalls

| Misconception | Reality to Remember | How to Fix |
|---|---|---|
| "If no filter is passed, Liquibase won't run changesets with contexts/labels" | Ordinary contexts and labels do not self-block when filters are missing | Test update-sql with blank config and inspect the output |
| "A label filter selects only changesets with a matching label" | **Unlabeled** changesets still pass label filtering | Separate changelog scopes or add selection strategies |
| "It has label dev so production cannot run it" | Without a label filter, labels may not restrict changesets | Govern pipeline configs and environment conditions |
| "Setting contextFilter=dev alone is safe enough" | Without a context filter, ordinary contexts can still run | Use explicit **@** contexts where appropriate; verify runtime behavior |
| "Passing context prod also automatically checks release labels" | Context and label are evaluated separately | Pass all required filters explicitly |
| "A changeset skipped by a filter is marked as executed" | Skipped changesets are usually not recorded as executed in history | Compare DATABASECHANGELOG before and after updates |
| "update-sql succeeded so the data is safe" | Generated SQL is only the plan; preconditions, transactions, and real DBMS behavior still apply | Test update on a representative database and inspect results |
| "The Spring profile automatically acts as the Liquibase context" | No universal default mapping exists to rely on across all projects | Configure Spring Liquibase explicitly and verify the artifact |

## 14. Verified Hands-On Exercise

Practice on a temporary database or test schema using the sample changelog from section 7. Keep a clean baseline snapshot so each scenario runs fairly.

**Scenario A — No filter passed**

- Predicted selected changesets: **001, 002, 004, 006**.
- Predicted excluded changesets: **003, 005** due to **@dev**.
- Run **update-sql**, inspect the changeset/SQL list.
- Execute on a fresh test database; confirm the **filter_demo** table contains rows with IDs **2, 4, 6**.

**Scenario B — Context prod, no label filter**

- Predicted selected changesets: **001, 004, 006**.
- Predicted data: IDs **4, 6**.
- Explain why the **release-2026** label on changeset 004 did not block it.

**Scenario C — Context dev, label hotfix**

- Predicted selected changesets: **001, 002, 003, 006**.
- Predicted data: IDs **2, 3, 6**.
- Explain why changeset 003 was selected despite having no labels.

**Scenario D — Re-updating the same database**

- On the database that completed Scenario A, re-run with context **dev**.
- Only unrecorded changesets are considered; in this example, changesets **003** and **005** can now become eligible.
- Reconcile results against DATABASECHANGELOG and actual data.
- Explain why the second run did not replay all the SQL already executed in Scenario A.

When running exercises, always mind your Liquibase version and changelog format; if your project's CLI uses different option names, substitute per version docs. Never use production data for exercises.

## 15. Pre-Deployment Checklist

Before running a migration involving contexts or labels, verify:

- Know the **contextFilter** and **labels** on every changeset scheduled for deployment.
- Confirm the **context filter** and **label filter** actually passed at runtime, rather than assuming from pipeline documentation.
- Evaluated the impact of **passing no filter** on changesets with ordinary contexts and labels.
- Identified **unlabeled/context-less** changesets: they usually remain eligible even when filters are passed.
- Confirmed that your Liquibase version supports **@context** syntax if relying on it for explicit selection.
- Distinguished changes skipped by a filter from changes recorded in **DATABASECHANGELOG**.
- Ran **update-sql** against a database with matching history, inspected planned changesets, and test-executed in a representative environment.
- Verified that Spring Boot and CI/CD do not silently drop options when config values are empty.
- Confirmed preconditions, dbms, rollbacks, and deployment privileges for high-risk changes.

**Conclusion:** In Liquibase, **omitting context/label filters typically broadens selection scope**, while **unlabeled changesets are still treated as universally applicable changes** and are not blocked merely because the runner passed a label filter. Contexts prefixed with **@** are the exception requiring a matching context at execution time. Understanding these defaults, verifying against actual runtime behavior, and requiring pipelines to declare necessary filters will reduce the risk of deploying unintended data or schema across multiple environments.
