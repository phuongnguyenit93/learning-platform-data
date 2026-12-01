# Checking Syntax Support by Version and Changelog Type

In the **Formats** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, choosing XML, YAML, JSON, or formatted SQL to write a changelog is not merely a formatting preference. Whether a construct is accepted by Liquibase also depends on **the actual running Liquibase version**, **the changelog type**, **the features or extensions in use**, and **the target database management system**. Therefore, before introducing new syntax into a migration, you must know whether it is supported in the exact environment combination being deployed.

Liquibase helps manage schema and data changes through changelogs, changesets, preconditions, checksums, and deployment history, while supporting rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. A changelog with valid structure that uses syntax unsupported by the deployed runtime version can still prevent a pipeline or application from starting. Conversely, a change accepted by the parser is not guaranteed to generate valid SQL for the target DBMS.

The goal of this lesson is to know how to **verify syntax support**, classify root causes when errors occur, and build a repeatable testing workflow so you never have to guess changelog compatibility.

## 1. The Question "Is This Syntax Supported?" Has Four Layers

When encountering a Liquibase example in documentation or a pull request, separate four distinct questions:

1. **Does the Liquibase version understand this feature?** An attribute, change type, or mechanism may be added, changed, or deprecated across versions. Example syntax written for a newer release may not work in an application running an older version.
2. **Does the changelog format have a way to express this feature?** XML, YAML, JSON, and formatted SQL follow different syntax rules. For example, a changeset attribute is written as an XML attribute, a YAML key, or a comment directive in formatted SQL; you cannot copy syntax verbatim from one format to another.
3. **Does it require a specific edition or extension?** Some capabilities depend on a commercial edition, extension, plugin, or additional SQL executor. Simply changing a file extension or adding an attribute will not install missing runtime capabilities.
4. **Can the target DBMS execute that change?** The parser may read the change cleanly while the generated SQL is unsupported by the DBMS, or supported under different conditions and limitations.

This can be summarized in the following table:

| Verification Layer | What to Confirm | Common Error Symptoms |
|---|---|---|
| Engine and version | The Liquibase version reading and executing the changelog | Unrecognized change type or new attribute |
| Format-specific parser | How XML/YAML/JSON/formatted SQL expresses the syntax | Structural, key name, directive, or parse errors |
| Edition/extension | Whether the feature and parser/extension exist in the runtime | Missing implementation or feature unavailable message |
| DBMS, driver, and executor | Whether the generated SQL executes on the target platform | SQL, constraint, transaction, or data type errors |

**Never make a blanket claim like "Liquibase supports syntax X" without checking all four layers.** A change may run on PostgreSQL with a recent CLI yet fail on another DBMS, or pass with the CLI yet fail to be recognized by a Spring Boot app running an older Liquibase dependency.

## 2. Distinguishing the Four Common Changelog Types

Liquibase can manage the same change objective using formats with different representations.

| Format | How Changes Are Described | How Structure Is Checked | Key Notes |
|---|---|---|---|
| **XML** | Elements, attributes, namespaces | Well-formed XML; Liquibase XSD; engine validation | The referenced XSD may restrict which elements/attributes are considered valid |
| **YAML** | Keys, lists, indented structure | YAML parser followed by Liquibase parser/changelog validator | Scalar types and indentation easily cause bugs; no XML XSD equivalent |
| **JSON** | Objects, arrays, corresponding keys | JSON parser followed by Liquibase validator | Commas, braces, data types, and array nesting must be exact |
| **Formatted SQL** | Plain SQL with comment directives | Formatted SQL recognizer and corresponding parser | Does not automatically support every structure, attribute, or precondition of XML/YAML/JSON |

**Formatted SQL** differs from an arbitrary SQL file referenced via **sqlFile**. A file starting with the formatted SQL directive can hold multiple individually identified changesets. By contrast, a plain SQL file invoked from an XML/YAML/JSON changeset via sqlFile is simply the payload wrapped by that changeset; the enclosing changeset carries the ID, author, and execution history.

Therefore, when comparing feature support, first identify whether a file is a **formatted SQL changelog**, a **structured XML/YAML/JSON changelog**, or **embedded/referenced SQL content**.

## 3. One Change, Four Different Syntaxes

The examples below all demonstrate **the exact same goal**: creating a syntax-probe table **lb_syntax_probe** with primary key **id**. They are **four alternative options**, not four migrations to run together. Putting all four into a single changelog will cause subsequent table creations to fail because the table already exists.

### 3.1. YAML Changelog

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "probe-create-table"
      author: "platform"
      changes:
        - createTable:
            tableName: lb_syntax_probe
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
      rollback:
        - dropTable:
            tableName: lb_syntax_probe
~~~

YAML uses a list under **databaseChangeLog**, where each item contains **changeSet**; **changes** is also a list. Common mistakes are placing **changes** at the wrong indentation level, misspelling key casing, or leaving scalars that the parser coerces into the wrong type. When a string looks like a number, date, or boolean but must remain text, wrap it in quotes.

### 3.2. JSON Changelog

~~~json
{
  "databaseChangeLog": [
    {
      "changeSet": {
        "id": "probe-create-table",
        "author": "platform",
        "changes": [
          {
            "createTable": {
              "tableName": "lb_syntax_probe",
              "columns": [
                {
                  "column": {
                    "name": "id",
                    "type": "BIGINT",
                    "constraints": {
                      "primaryKey": true,
                      "nullable": false
                    }
                  }
                }
              ]
            }
          }
        ],
        "rollback": [
          {
            "dropTable": {
              "tableName": "lb_syntax_probe"
            }
          }
        ]
      }
    }
  ]
}
~~~

JSON requires valid objects and arrays; the last item in an object or array cannot have a trailing comma. In JSON, **true** is a boolean while **"true"** is a string. A file with valid JSON can still violate the changelog structure expected by Liquibase, so validation against the actual runtime is still required.

### 3.3. XML Changelog

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      http://www.liquibase.org/xml/ns/dbchangelog
      http://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-4.24.xsd">

    <changeSet id="probe-create-table" author="platform">
        <createTable tableName="lb_syntax_probe">
            <column name="id" type="BIGINT">
                <constraints primaryKey="true" nullable="false"/>
            </column>
        </createTable>
        <rollback>
            <dropTable tableName="lb_syntax_probe"/>
        </rollback>
    </changeSet>
</databaseChangeLog>
~~~

The path **dbchangelog-4.24.xsd** in this example illustrates referencing **a specific XSD version**. It does not imply every engine uses or supports this exact XSD. A project must pick an XSD matching its Liquibase version and active features, then verify directly in the target environment.

### 3.4. Formatted SQL Changelog

~~~sql
--liquibase formatted sql

--changeset platform:probe-create-table
CREATE TABLE lb_syntax_probe (
    id BIGINT PRIMARY KEY
);

--rollback DROP TABLE lb_syntax_probe;
~~~

The file is identified by the formatted SQL header and **--changeset author:id** directive. The SQL must conform to the DBMS dialect. Rollback in this example is explicitly specified via the formatted SQL directive because Liquibase cannot automatically infer reversals for arbitrary handwritten SQL.

**Significance of the comparison:** One goal, four declarations, and four parsing pipelines. Supporting the **createTable** change type in YAML/XML/JSON in a given release does not guarantee every extra directive in formatted SQL has identical coverage.

## 4. Checking Which Liquibase Version Actually Runs

The first step in any compatibility investigation is verifying the **runtime**, rather than guessing from sample files, documentation pages, or IDE plugins.

With the Liquibase CLI, you can check:

~~~bash
liquibase --version
~~~

When a Spring Boot application runs Liquibase, the version used is typically the version of **the Liquibase dependency on the application classpath**. The CLI installed on a developer's laptop may differ. Therefore, confirm the actual version in all three places:

- The developer workstation or migration authoring environment.
- The CI/CD job performing validation or updates.
- The Spring Boot runtime or migration job deploying to the database.

A reliable process records together the **Liquibase version**, **edition/license**, **loaded extensions**, **DBMS and DBMS version**, **driver**, and **changelog format**. When an error appears in only one environment, these parameters are the first comparison point.

For instance, a change authored using newer YAML syntax might pass a developer's local CLI check yet fail when Spring Boot starts because the app bundles an older Liquibase version. That is a **runtime mismatch**, not necessarily a YAML syntax error.

Never try to "fix" this merely by swapping XSD URLs, guessing attribute names, or skipping validation. Upgrading Liquibase requires verifying existing changelog compatibility, checksums, runtime behavior, and driver/DBMS interactions.

## 5. XML XSDs Do Not Replace Engine Verification

XML introduces an extra layer: **namespaces and XSDs**. An XSD defines which elements, attributes, and nesting positions are considered valid under that schema.

When XML fails, errors fall into these groups:

- Non-well-formed XML: missing closing tags, unescaped characters, unquoted attributes.
- Wrong namespace or **schemaLocation**, or an XSD that cannot be downloaded or resolved.
- Element or attribute missing from the referenced XSD.
- The XSD accepts the structure yet the Liquibase runtime lacks support for that feature—or conversely, the engine supports it while an outdated XSD reference rejects it before execution.

Three points to remember:

1. **An XSD version is not a Liquibase upgrade command.** Changing an old XSD to a newer XSD does not upgrade the JAR or binary in your environment.
2. **XSD validates XML syntax, not DBMS SQL capabilities.** A schema-valid element may still be unsupported or restricted on the target DBMS.
3. **Latest XSD and version-pinned XSD serve different purposes.** Using latest can be convenient for experimentation, whereas reproducible environments should align the runtime version and schema reference explicitly; pinning a matching XSD aids code review and traceability.

For extensions with custom namespaces, also verify the extension's namespace and XSD, and confirm the extension is actually loaded. XML accepting a namespace does not guarantee the runtime carries the implementation needed to execute it.

## 6. YAML and JSON: Valid Format Can Still Be Invalid Liquibase

YAML or JSON is parsed into data structures before Liquibase interprets them as a changelog. Therefore, distinguish two layers:

**Layer one: data language syntax**

- YAML: indentation, colons, quotes, lists, and scalar types.
- JSON: braces, commas, strings, numbers, booleans, null, and arrays.

**Layer two: changelog model**

- Root must be valid, e.g., **databaseChangeLog**.
- Items must be Liquibase-recognized entries such as **changeSet**, **include**, or other valid changelog elements.
- Change type and attribute names must be supported by the engine.
- Attributes must sit at the right nesting level with the right data types.

Example YAML snippet:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-01"
      author: "platform"
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: preferred_name
                  type: VARCHAR(120)
~~~

If **changes** is accidentally aligned at the same indentation level as **changeSet**, YAML may still parse into a valid data structure, yet Liquibase will not interpret it as the intended changeset. Conversely, wrong data types or attribute names can produce parse/validation messages depending on the version.

In particular, never copy XML attributes into YAML/JSON without checking format-specific mapping. One concept may share a name while differing in nesting or structure. The surest check is creating a minimal changelog in the target format and having **the actual Liquibase runtime** parse, validate, and generate SQL.

## 7. Formatted SQL: Checking Directives by Version

Formatted SQL is attractive when a team wants readable SQL, DBMS-specific syntax, or direct statement review. However, it relies heavily on **comment directives** recognized by the running version's parser.

Core components typically include:

~~~sql
--liquibase formatted sql

--changeset platform:add-customer-code
ALTER TABLE customer ADD COLUMN customer_code VARCHAR(40);

--rollback ALTER TABLE customer DROP COLUMN customer_code;
~~~

When using advanced features such as **preconditions, contexts/labels, include, multi-statement rollbacks, delimiter controls, or runWith**, carefully check your Liquibase version, edition, and exact formatted SQL syntax. Support for certain directives does not necessarily appear at the same time or with the same limits as in XML/YAML/JSON.

For example, **runOnChange** is configured as a changeset attribute in structured formats; in formatted SQL, it is expressed via a comment directive that must obey exact spelling, spacing, colons, and parser rules. Never assume an attribute valid in XML can simply be pasted onto a SQL comment line and work automatically.

Key checks:

- Does the parser genuinely recognize the file as **formatted SQL**?
- Are the header and directives in valid positions?
- Does your version's parser recognize the new attribute/directive?
- Are statements with semicolons, blocks, procedures, or custom delimiters split accurately?
- Are rollbacks specified and tested on the actual DBMS?
- Is a specific extension or dedicated executor required?

A common mistake is running the file directly in a database SQL tool, seeing it succeed, and assuming the Liquibase changelog is also valid. Standard SQL clients ignore or treat comments differently; Liquibase must parse directives and record changeset history, so **the two checks are not equivalent**.

## 8. Features Often Mistaken as "Already Supported Syntax"

### 8.1. Change Types and Attributes

Examples like **addColumn**, **createIndex**, **modifyDataType**, or changeset attributes may appear in Liquibase descriptions. Verify both levels: does the engine recognize the change type/attribute, and is it expressed properly in the chosen changelog format? Seeing an attribute in current documentation does not prove it works in your project's older version.

### 8.2. Preconditions

**preConditions** check conditions before proceeding. However, the ability to declare a specific precondition can depend on format, placement (changelog vs. changeset level), version, and parser limits. An XML **sqlCheck** block cannot be converted into a formatted SQL line by guesswork. Verify syntax for your exact format and version.

Additionally, distinguish **parsing the condition** from **executing the condition and returning the expected result on the DBMS**. A SQL query inside sqlCheck may satisfy Liquibase syntax yet fail on the database.

### 8.3. Rollback

XML/YAML/JSON can declare structured rollbacks using change types. Formatted SQL uses its own comment-based rollback syntax. Not every change has a safe automatic rollback, especially custom SQL or mutated data. Parser acceptance of a rollback block only proves valid syntax; rollbacks must still be tested on a test database.

### 8.4. Contexts, Labels, and Environment Conditions

Contexts/labels select changesets by environment or release target. Attribute names, expressions, and formatted SQL notation must be confirmed per version. When a change uses **dbms**, verify that the DBMS value is recognized and targets the intended platform. Do not confuse "parser accepts the attribute" with "pipeline configured the right context/label filters."

### 8.5. Include and File Paths

**include** and **includeAll** split changelogs into multiple files, but availability and syntax depend on both format and version. You must also consider **relativeToChangelogFile**, resource/classpath paths, and **logicalFilePath**. Changing paths or how files are resolved can alter changeset identity, risking Liquibase treating an old changeset as new. That is a deployment-history issue, not merely a parser bug.

### 8.6. Executors, Delimiters, and DBMS-Specific SQL

SQL containing procedures, triggers, multi-statement blocks, or engine-specific syntax may require custom delimiter or executor settings. Properties like **endDelimiter**, **splitStatements**, **stripComments**, or **runWith** must be evaluated against the change type, edition/extension, format, and version. If the parser accepts the syntax yet splits statements improperly, errors may only appear during live update execution.

## 9. Workflow for Verifying New Syntax Before Merging

You can follow a concise yet evidence-backed workflow:

### Step 1 — Record the Environment Combination

Include a record in the pull request or deployment notes:

~~~text
Liquibase CLI/runtime: <version confirmed from the system>
Spring Boot dependency: <Liquibase version in the application, if any>
Edition/extension: <relevant name and version>
Changelog type: XML | YAML | JSON | formatted SQL
Target DBMS: <name and version>
Driver/executor: <version or configuration>
Feature being tested: <change type / attribute / directive>
~~~

The bracketed values are placeholders for real environment details, not CLI syntax. The goal is avoiding vague conclusions like "it works on my machine."

### Step 2 — Verify Version-Matched Reference Documentation

Consult syntax docs, changelog format docs, release notes, or extension docs matching **the actual running version**. When documentation notes a feature was introduced in a specific release, treat that as a version requirement; never assume an example on current docs pages works on older releases.

For XML, also check the referenced XSD. For formatted SQL, confirm the directive is truly supported, including preconditions or includes if needed. If version docs cannot confirm it, run a minimal test and record the conclusion as **verified on this specific runtime**, rather than generalizing to all versions.

### Step 3 — Create a Minimal Changelog for the Specific Feature

Remove unrelated changes. If your goal is verifying **runOnChange** in formatted SQL, use a small test changeset that can safely re-run and observe re-execution. If your goal is verifying a precondition, set up an expected condition and observe both passing and failing cases.

A minimal changelog isolates "syntax not supported" from errors caused by dependencies, migration ordering, paths, or data.

### Step 4 — Parse and Validate Using the Exact Binary/JAR

Illustrative check commands:

~~~bash
liquibase --version
liquibase --changelog-file=changelog/probe.yaml validate
liquibase --changelog-file=changelog/probe.yaml update-sql
~~~

The path **changelog/probe.yaml** is just an example; substitute your actual file. Connection and authentication settings should come from your test Liquibase environment config—never hardcode passwords into docs or commits. Some commands require a database connection to inspect history and execution conditions.

- **validate** verifies changelog readability and validation rules supported by that Liquibase version.
- **update-sql** displays the SQL planned for an update, exposing differences in SQL generation and changeset selection.
- Passing these two steps **does not prove the migration executes cleanly or rolls back safely** on a real DBMS.

When testing XML, use the exact XSD selected in the file. When testing formatted SQL, ensure the command points to the actual formatted SQL file.

### Step 5 — Execute on a Test Database and Verify Rollback

On a disposable database or authorized test copy:

1. Establish an initial state matching the target deployment environment.
2. Run Liquibase update using the exact environment configuration.
3. Inspect post-update schema/data and the matching row in **DATABASECHANGELOG**.
4. If the migration has a rollback, test the rollback under an allowed scenario and inspect the result.
5. Re-run update when appropriate to verify repeatability and how Liquibase handles history.

Never run destructive probes or **rollbacks** against production merely to test syntax.

### Step 6 — Repeat on the Release Runtime

If CI/CD or Spring Boot uses a different binary/JAR than your workstation, repeat the verification using **the actual deployment artifact**. Test both a fresh install and an upgrade from a database with existing DATABASECHANGELOG history; testing only on an empty database can miss checksum, ordering, or changeset identity issues.

## 10. Stage-by-Stage Troubleshooting Instead of Guesswork

| When the Error Occurs | What to Check First | How to Verify |
|---|---|---|
| Before entering Liquibase | YAML/JSON/XML file fails to parse | Check language syntax, encoding, braces/indentation/namespaces |
| When Liquibase reads the changelog | Element, change type, attribute, or directive unsupported by parser | Check format, engine version, extensions, and minimal changelog |
| During XML schema validation | Wrong XSD version or element/attribute outside XSD | Check namespace, schemaLocation, XSD, and matching runtime |
| During SQL generation | Change type cannot generate SQL for target DBMS or missing executor | Run update-sql on target DBMS; check extensions and drivers |
| During update execution | SQL, locks, transactions, privileges, or data violate constraints | Run on test DB; inspect SQL and database state |
| Fails in Spring Boot yet CLI succeeds | Runtime or configuration differs between environments | Compare JARs, extensions, changelog paths, properties, contexts, drivers |
| Only one environment reports checksum error | Changeset definition or historical identity changed | Compare artifacts, paths, ID/AUTHOR/FILENAME, and DATABASECHANGELOG |

A message like **unknown attribute** usually points to a schema/parser/version mismatch or a misspelled attribute name; a runtime SQL error does not necessarily relate to parser support. Preserve the full error message and stack trace when investigating rather than reading only the final line.

### How to Avoid Three Common Wrong Conclusions

**Mistake 1: "The XML XSD is newer, so Liquibase definitely supports it."** An XSD does not update the engine, and the engine still needs the corresponding change implementation.

**Mistake 2: "validate succeeded, so the SQL will run on any database."** Validate checks structure and conditions the engine can evaluate at that stage; the actual DBMS and live data enforce their own constraints.

**Mistake 3: "The XML example works, so copying it into formatted SQL will work too."** Each format has its own parser and declaration syntax; advanced capabilities vary across formats and versions.

## 11. When Upgrading Liquibase or Converting Formats

Switching from XML to YAML/JSON or formatted SQL, as well as upgrading Liquibase, can affect far more than presentation. Key considerations:

- **Semantic equivalence**: change ordering, preconditions, contexts/labels, rollbacks, and comment/SQL handling must preserve exact intent.
- **Changeset identity**: changing a changelog path without managing logicalFilePath can make Liquibase treat already-deployed changesets as new.
- **Checksums**: format conversions or parser normalization changes can affect checksum comparisons on executed changesets. Never assume format conversion is safe solely because the resulting SQL looks identical.
- **Backward compatibility**: identify the lowest Liquibase version that must remain supported to avoid introducing newer attributes while older pipelines still run.
- **Extensions and editions**: upgrade in lockstep if new syntax requires dedicated parsers, changes, or executors.
- **DBMS**: verify generated SQL and rollbacks across every DBMS within the project's support matrix.

A safe strategy is keeping released migration history immutable and adopting new formats or syntax starting with new changesets. If converting an entire legacy changelog is unavoidable, follow a dedicated migration procedure, verify on a database copy with realistic history, and explicitly document how identity, checksums, and deployment order are preserved. Never use **clear-checksums** to hide unanalyzed conversion errors.

## 12. Syntax Support Review Checklist

Before merging a migration that uses syntax or features new to the project, answer:

- Have we confirmed the exact changelog type: XML, YAML, JSON, formatted SQL, or plain SQL referenced via sqlFile?
- Have we confirmed the actual Liquibase versions running locally, in CI/CD, and in Spring Boot?
- Are there any edition, extension, driver, or executor mismatches across environments?
- Have we consulted version-matched documentation for the change type, attribute, precondition, or directive in use?
- For XML, do the XSD and namespace match and resolve cleanly in the runtime?
- For YAML/JSON, do list structures, data types, and key names match the Liquibase parser?
- For formatted SQL, are the header, directives, delimiters, and rollbacks recognized by that version?
- Have validate and update-sql been run with the exact binary/JAR to be deployed?
- Has it been executed on a test DBMS, with DATABASECHANGELOG verified and rollback tested if applicable?
- Has it been tested on a database with existing history to catch identity and checksum differences?

**Conclusion:** Checking syntax support means verifying the entire path from **file format → Liquibase parser → version/edition/extension → SQL executed on the DBMS → deployment history**. The reliable approach is documenting the environment, testing the feature in a minimal changelog, running validation and SQL generation with the exact runtime, and verifying update/rollback on a test database. That prevents a syntax choice from turning into an incident as migrations flow through your environments and pipelines.
