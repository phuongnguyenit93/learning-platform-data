# XML, YAML, JSON, and Formatted SQL Syntax Errors

## 1. Identifying the Right Error Type Before Fixing

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase manages schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. Changelogs can be written in XML, YAML, JSON, or formatted SQL. When a migration fails, syntax errors in the changelog file are often mistaken for SQL errors returned by the database. These two categories appear at different stages and require different remedies.

**Syntax or parse errors** occur when Liquibase cannot read the file, interpret its structure, or recognize changeset directives. For example: an XML file missing a closing tag, YAML with incorrect indentation, JSON with a trailing comma, or formatted SQL missing the header directive at the top of the file. In these cases, Liquibase may not even build a changeset model to execute.

**Execution errors** occur after the changelog has been parsed and Liquibase sends statements to the DBMS. For example: insufficient privileges to create a table, a column name already exists, an unsupported data type, a unique constraint violation, or an SQL statement invalid for the target DBMS.

A single run can contain both types of issues. For instance, fixing YAML allows the parser to read it, only for the database to reject the SQL statement afterward. Therefore, classify the error by stage, read the root message, and determine which changesets were actually applied.

This lesson teaches how to author and validate all four changelog formats, read parser errors, distinguish them from DBMS errors, verify includes/resources, and recover safely after a failed migration. The goal is to fix the true root cause while keeping changeset history and data consistent.

## 2. Changelog Parsing Lifecycle and Where Errors Appear

A Liquibase workflow generally follows these high-level steps:

```text
Load root changelog
        |
        v
Resolve include / includeAll / resources
        |
        v
Parse XML / YAML / JSON / formatted SQL
        |
        v
Build changesets and validate structure
        |
        v
Connect to database, read DATABASECHANGELOG
        |
        v
Determine pending changesets
        |
        v
Check preconditions / checksums / filters
        |
        v
Generate and execute SQL or change type
        |
        v
Record execution history
```

The stage where the error occurs narrows down the cause:

| Stage | Common Symptoms | Error Category |
|---|---|---|
| Load root changelog | File not found, wrong classpath | Resource/configuration |
| Resolve includes | Missing child file, wrong relative path | Resource/changelog graph |
| Parse XML/YAML/JSON | Parser reports line/column, invalid token or node | Syntax/format |
| Parse formatted SQL | Missing header, malformed directive | Changelog format |
| Validate changeset | Missing id/author, invalid change structure | Changelog validation |
| Read history | Missing metadata privileges, wrong schema | Database access |
| Check checksum/precondition | Checksum mismatch, HALT | Migration validation |
| Execute SQL | SQLState, syntax error, constraint, permission denied | DBMS execution |

A "syntax error" message is not enough to conclude the fault lies in the changelog. Check whether the error came from the XML/YAML/JSON parser or from the DBMS parser receiving the SQL statement. Logs typically include a stack trace and nested causes; locate the root exception, file, line, changeset, and related statement.

## 3. General Principles for Writing Changelogs

All four formats represent a root changelog and a list of changesets, though their structural syntax differs. A syntactically valid file can still describe an incorrect migration, so check both syntax and semantics.

A changeset should have:

- A stable and unique **id** within the appropriate scope.
- An **author** following team conventions.
- A stable logical changelog file path.
- A clear list of changes or SQL.
- Preconditions when input state must be verified.
- Rollback appropriate for the impact and DBMS capabilities.
- Context, label, dbms, or execution attributes only when genuinely needed.

For example, the same table-creation intent can be expressed in XML, YAML, or JSON. With formatted SQL, changesets are declared via comment directives. Do not mix syntax from one format into another.

**File-reading rule:** inspect the exact root changelog used by the application/pipeline, then trace each include. A child file with perfect syntax that is never included will not run; conversely, a draft file accidentally included can break the migration.

## 4. XML: Namespaces, Tags, and Special Characters

XML has a strict hierarchical structure. Every opening tag must have a matching closing tag, tag names are case-sensitive, and attributes must be quoted. Liquibase XML changelogs usually declare namespaces and schema locations on the root element.

Minimal example:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="http://www.liquibase.org/xml/ns/dbchangelog
        http://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-4.30.xsd">

    <changeSet id="001-create-customer" author="platform-team">
        <createTable tableName="customer_account">
            <column name="id" type="BIGINT">
                <constraints primaryKey="true" nullable="false"/>
            </column>
            <column name="email" type="VARCHAR(320)"/>
        </createTable>
    </changeSet>
</databaseChangeLog>
```

The XSD version in the example must match your project's Liquibase version and how schema validation is managed. Do not mechanically change version numbers during upgrades. The namespace must use the exact Liquibase URI; a wrong namespace can prevent the parser from recognizing changelog elements even if the XML looks valid.

### 4.1. Common XML Errors

| Error | Invalid Example | How to Fix |
|---|---|---|
| Missing closing tag | Opening changeSet without closing it | Close tags properly in correct nesting order |
| Mismatched closing tag | Opening createTable, closing createTables | Opening and closing tag names must match |
| Wrong casing | changeset instead of changeSet | Use exact Liquibase element names |
| Missing quotes | id=001 | Write id="001" |
| Wrong namespace | Custom URI or missing namespace | Use the exact Liquibase namespace |
| Attribute at wrong level | Putting tableName on changeSet | Place attributes on the corresponding change element |
| Unescaped special characters | name="A & B" | Use &amp;, or CDATA when appropriate |
| Incorrect tag nesting | Placing column outside createTable | Follow the XSD structure |

In XML, ampersand and less-than characters in content/attributes generally must be escaped as &amp; and &lt;. If SQL statements or expressions contain many special characters, CDATA can be used where XML allows, though CDATA does not replace Liquibase structural validation.

### 4.2. Checking Namespace and Schema Location

The two declarations serve distinct purposes:

- xmlns defines the namespace of the elements.
- xsi:schemaLocation links the namespace to an XSD for structural validation.

An XSD URL with the wrong version can cause IDE errors or unexpected validation behavior. Use the template generated/recommended for your project's Liquibase version and verify with the exact runtime dependency. Do not remove the namespace just to clear red squiggles in the IDE; doing so can prevent Liquibase from recognizing the changelog.

### 4.3. Well-Formed XML Is Not Necessarily a Valid Changelog

An XML parser only confirms the document is syntactically well-formed XML. Liquibase also requires elements and attributes matching the changelog schema. For instance, a custom XML tag may be well-formed yet not a supported Liquibase change type.

When encountering an error, distinguish:

1. Malformed XML: unclosed/mismatched tags, quotes, entities.
2. Invalid XML per XSD: elements/attributes in wrong positions or unsupported.
3. Validly parsed changelog, but the DBMS rejects the SQL during execution.

## 5. YAML: Indentation and Data Types

YAML expresses structure using indentation and hyphens. Just one wrong indentation level can alter the relationship between changeSet, changes, createTable, columns, and column.

Example:

```yaml
databaseChangeLog:
  - changeSet:
      id: "001-create-customer"
      author: "platform-team"
      changes:
        - createTable:
            tableName: customer_account
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(320)
```

Read the structure from outside in:

- databaseChangeLog is the root.
- A hyphen starts an item in the changeset list.
- changeSet holds metadata and the changes list.
- createTable holds tableName and columns.
- columns is a list of column items.
- constraints belong to the corresponding column.

### 5.1. Common YAML Errors

| Error | Symptom | How to Fix |
|---|---|---|
| Using tabs | Parser reports invalid character | Use spaces only |
| Wrong indentation | Node nested incorrectly or becomes a sibling | Realign indentation levels consistently |
| Missing hyphen | List item is not recognized | Add `-` at the right indentation level |
| Misplaced colon | Parser misinterprets key/value | Use `key: value` |
| String with `:` or `#` | Value split or treated as comment unexpectedly | Put the string in quotes |
| Unclosed quote | Parser reports unexpected end | Close the matching quote |
| Unexpected boolean/null | Value parsed as a non-string type | Quote when you want a literal string |
| Wrong SQL block | SQL folded onto one line or loses newlines | Use `|` for line-preserving blocks |
| Duplicate key | Parser/loader rejects or overwrites | Remove duplicate keys, keep one explicit value |

YAML uses spaces, not tabs, for indentation. Standardize on two spaces per level in changelogs. Never align visually with tabs because editors render tab widths differently.

### 5.2. Quoting Strings with Special Meaning

Values like yes, no, on, off, null, or strings containing colons or hash symbols may be interpreted according to YAML rules and parser versions. If a literal string is intended, wrap it in quotes.

Example:

```yaml
databaseChangeLog:
  - changeSet:
      id: "DB-210-add-label"
      author: "platform-team"
      changes:
        - addColumn:
            tableName: customer_account
            columns:
              - column:
                  name: label
                  type: VARCHAR(100)
                  defaultValue: "on: hold"
```

Numeric-looking IDs can be parsed as numbers if unquoted. Putting IDs in quotes preserves the exact string and prevents dropping leading zeros.

### 5.3. Block Scalars for Multi-Line SQL

YAML uses `|` to preserve newlines across multiple lines and `>` to fold lines into spaces. For multi-line SQL, usually use `|` to preserve formatting:

```yaml
databaseChangeLog:
  - changeSet:
      id: "DB-211-backfill-status"
      author: "platform-team"
      changes:
        - sql:
            sql: |
              UPDATE customer_account
              SET status_code = 'ACTIVE'
              WHERE status_code IS NULL;
```

Using `>` or wrong indentation can fold SQL lines unexpectedly. Inspect the actual content passed to the change by the parser and review the SQL preview.

### 5.4. Comments and Document Separators

YAML comments start with `#` when recognized outside strings. If a value contains `#`, quote it. YAML does not use trailing commas in lists like JSON; each list item is denoted by a hyphen.

If a file contains multiple `---` document separators, check the format and parser behavior supported by your Liquibase version. For standard changelogs, keep a single clear root structure to prevent the loader from encountering unintended multiple documents.

## 6. JSON: Double Quotes, Commas, and Data Types

JSON has strict syntax:

- Keys and strings must use double quotes.
- No trailing comma after the last element.
- Comments (`//` or `/* ... */`) are not supported.
- Booleans are unquoted `true`/`false`.
- Null is unquoted `null`.
- Arrays use `[]` and objects use `{}`.

JSON changelog example:

```json
{
  "databaseChangeLog": [
    {
      "changeSet": {
        "id": "001-create-customer",
        "author": "platform-team",
        "changes": [
          {
            "createTable": {
              "tableName": "customer_account",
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
                },
                {
                  "column": {
                    "name": "email",
                    "type": "VARCHAR(320)"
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
```

This is a structural example for a JSON changelog; change type attributes must still follow the Liquibase schema for the version in use.

### 6.1. Common JSON Errors

| Error | Invalid Example | How to Fix |
|---|---|---|
| Single quotes | `'id': '001'` | Use `"id": "001"` |
| Trailing comma | `"author": "team",}` | Remove the trailing comma |
| Comments | `// add customer` | Remove comments or keep notes outside JSON |
| Missing closing bracket | Missing `]` or `}` | Match every bracket pair |
| Wrong type | `"nullable": "false"` | Use boolean `false` if the property expects a boolean |
| Duplicate key | Two `id` properties | Keep a single unique key |
| Improper escaping | String containing unescaped quotes | Use `\"` or valid escaping |
| Wrong root | Missing `databaseChangeLog` | Use the proper root structure |

A JSON parser often reports the position near where it detected an error, not necessarily the exact offending character. When an error is reported at `}`, check commas, quotes, and brackets on the few preceding lines.

### 6.2. Escaping JSON Strings

For example, SQL strings containing double quotes or newlines must be escaped per JSON rules. Do not insert raw newlines inside a JSON string; use `\n` when representing a newline inside a JSON string.

Do not use YAML syntax such as block scalar `|` in JSON. Do not use comments to annotate changesets; if metadata is needed, use changelog attributes supported by Liquibase.

## 7. Formatted SQL: Headers and Directives Are Part of Changelog Syntax

Formatted SQL is an SQL file containing comment directives so Liquibase recognizes changesets. It is not the same as a plain SQL file referenced by the `sqlFile` change type.

A basic formatted SQL file:

```sql
--liquibase formatted sql

--changeset platform-team:001-create-customer
CREATE TABLE customer_account (
    id BIGINT NOT NULL PRIMARY KEY,
    email VARCHAR(320)
);

--rollback DROP TABLE customer_account;
```

Components:

- `--liquibase formatted sql` declares the file format.
- `--changeset author:id` begins a changeset.
- Subsequent SQL statements belong to that changeset until the next changeset directive or end of file.
- `--rollback` provides an explicit rollback statement.

Directives must match the exact comment format recognized by Liquibase. If the header is missing or misspelled, Liquibase may fail to recognize the file as a formatted SQL changelog.

### 7.1. Common Directive Errors

| Error | Possible Consequence | How to Fix |
|---|---|---|
| Missing header | File is not recognized as formatted SQL | Add `--liquibase formatted sql` at the top |
| Typo in header | Liquibase ignores directives | Use the exact directive string |
| Missing `--changeset` | Changesets cannot be identified | Declare author and id |
| Missing colon | Author and ID are not separated | Use `author:id` |
| Directive placed mid-SQL | Directive is not where parser expects | Place directives on their own comment line |
| Misplaced `--rollback` | Rollback attached to wrong scope or ignored | Place within the corresponding changeset scope |
| Changing author/id post-deploy | Identity differs from history | Keep deployed identity; create a new changeset if needed |

A regular SQL comment is not a directive. Do not put a `--changeset` line inside a block comment or inside an SQL string literal and expect Liquibase to recognize it.

### 7.2. Multiple Changesets in One File

A single formatted SQL file can contain multiple changesets:

```sql
--liquibase formatted sql

--changeset platform-team:001-create-customer
CREATE TABLE customer_account (
    id BIGINT NOT NULL PRIMARY KEY
);
--rollback DROP TABLE customer_account;

--changeset platform-team:002-add-customer-email
ALTER TABLE customer_account
    ADD COLUMN email VARCHAR(320);
--rollback ALTER TABLE customer_account DROP COLUMN email;
```

Each `--changeset` directive opens a distinct identity. Keep IDs unique per conventions, keep authors consistent, and do not modify deployed changesets. The logical file path is also part of identity; moving the file can affect history.

### 7.3. splitStatements and endDelimiter

Liquibase can split SQL content into multiple statements. Attributes like splitStatements and endDelimiter are useful when a file contains procedures, functions, or statements with internal semicolons.

Illustrative example of a directive with attributes:

```sql
--liquibase formatted sql
--changeset platform-team:020-create-report-function splitStatements:false
CREATE FUNCTION report_total()
RETURNS INTEGER
LANGUAGE SQL
RETURN 0;
```

SQL function syntax and delimiters depend on the DBMS. The example above only illustrates controlling statement splitting; write the body for the target DBMS and verify the behavior of your Liquibase version. Do not set `splitStatements:false` as a blanket fix for every semicolon issue.

When statements are split incorrectly, the error typically surfaces during DBMS execution rather than in the formatted SQL parser. Check the SQL preview to see which statements Liquibase actually sends.

### 7.4. Comments and Directives

Regular SQL comments may be preserved or stripped depending on how Liquibase processes the SQL. Do not write directives inside comment blocks or rely on comments that get stripped. When using stripComments, splitStatements, or endDelimiter, verify the exact impact on the changeset and target DBMS.

## 8. Distinguishing Formatted SQL from sql and sqlFile

These three approaches serve different purposes:

| Usage | Role |
|---|---|
| Formatted SQL changelog | SQL file that declares changesets directly using Liquibase directives |
| `sql` change type in XML/YAML/JSON | Embeds SQL directly inside a changeset declared in that format |
| `sqlFile` change type | References an external SQL file from a changeset in a changelog |

Example using `sqlFile` in YAML:

```yaml
databaseChangeLog:
  - changeSet:
      id: "030-refresh-customer-view"
      author: "platform-team"
      changes:
        - sqlFile:
            path: sql/refresh_customer_view.sql
            relativeToChangelogFile: true
            splitStatements: false
```

In this case, `refresh_customer_view.sql` is the SQL payload invoked by the changeset. It does not automatically become a formatted SQL changelog just because it has a `.sql` extension. If you want the file to define changesets itself, use proper formatted SQL format and configure the root changelog accordingly.

Confusing these two patterns can cause Liquibase to find no changesets or try to execute directives as SQL. Clarify who owns the identity: the root changelog and `sqlFile` change type, or the formatted SQL file itself.

## 9. Encoding, BOM, Line Endings, and Unicode Characters

Changelogs should be saved with a consistent encoding, usually UTF-8. Potential issues include:

- File saved in a different encoding while the runtime reads it as UTF-8.
- Vietnamese or special characters turning into question marks or garbled text.
- A Byte Order Mark (BOM) appearing where the parser does not expect it.
- Copy/pasting curly quotes instead of ASCII quotes in syntax.
- File truncated by merge conflict markers or merge operations.
- Inconsistent line endings making reviews difficult or affecting external scripts.

For XML, the encoding declared in the XML declaration must match the actual file encoding. YAML/JSON must also be saved as valid UTF-8 supported by the parser. For formatted SQL, ensure no stray characters precede the directive header, which would prevent Liquibase from recognizing it.

An easily overlooked error example:

```text
“--changeset platform-team:001”
^ curly quotes from copied text

--liquibase formatted sql
^ header line must start directly with the directive
```

Curly quotes inside comments may be harmless, but curly quotes replacing ASCII quotes in JSON/XML/YAML or SQL strings will cause parser/DBMS failures. Use an editor that displays encoding and inspect leading bytes when a header goes unrecognized.

## 10. Include and Path Errors Often Mistaken for Syntax Errors

A root changelog can parse cleanly while Liquibase still fails to find an included file. For example:

```yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-add-email.yaml
      relativeToChangelogFile: true
```

If the file actually resides in another directory or was not packaged into the artifact, Liquibase reports a resource error. This is not an indentation or SQL error.

Check:

1. Root changelog path in application/CLI configuration.
2. Include paths relative to the root or classpath per configuration.
3. Letter casing in filenames when running on a case-sensitive filesystem.
4. Whether files are packaged into the JAR/WAR or migration artifact.
5. Whether a file was renamed during a merge without updating the include.
6. Whether `includeAll` accidentally loads draft, backup, or non-changelog files.

With `includeAll`, sorting rules and directory scope must be controlled. Do not place plain SQL files, backup files, or documentation alongside changelogs inside an `includeAll` directory if the loader might treat them as resources to load.

## 11. How Parse, Validation, and DBMS Execution Errors Differ

| Category | Example Message/Symptom | How to Verify |
|---|---|---|
| XML parser | Mismatched tag, entity reference, SAX parse error | Inspect XML file and line/column |
| YAML parser | Mapping values are not allowed, tab character, unexpected token | Check indentation, quotes, and lists |
| JSON parser | Unexpected character, expected comma/end object | Check quotes, commas, and brackets |
| Formatted SQL parser | Changeset/header or directive not found | Check header line and `--changeset` |
| Liquibase validation | Missing ID/author, invalid change structure | Check changelog schema and version |
| Resource loader | File not found, cannot open changelog | Check classpath/include/encoding |
| DBMS parser | SQL syntax error, SQLState | Inspect generated SQL and DBMS dialect |
| DBMS constraint | Duplicate key, FK violation, NOT NULL | Check data and constraints |
| Permission | Permission denied, insufficient privileges | Check migration account privileges |

A parser message with a line/column usually indicates where the parser could no longer continue. That position may lie after the actual offending character, such as a trailing comma on the previous line. Inspect the surrounding lines, not solely the exact character cited in the message.

## 12. Step-by-Step Diagnostic Workflow

When Liquibase reports a changelog error, follow this sequence:

1. **Record the exact inputs.** Capture root changelog name, included files, Liquibase version, DBMS, profiles/contexts/labels, and the running artifact.
2. **Read the root exception.** Locate the parser, resource loader, or JDBC/DBMS exception; note the file, line/column, and changeset if identified.
3. **Classify the stage.** Determine whether the failure occurred during file loading, parsing, validation, history check, or SQL execution.
4. **Inspect the cited file.** Open the exact file and relevant lines; check a few lines before and after.
5. **Check format structure.** XML tags/namespace, YAML indentation/types, JSON quotes/commas/brackets, or formatted SQL directives.
6. **Check includes.** Verify resource paths and load order.
7. **Check version compatibility.** Cross-check change types, attributes, and syntax against the artifact's Liquibase version.
8. **Generate SQL preview once the changelog parses.** Use the right URL, root changelog, and filters.
9. **Test on a representative DBMS.** Especially for engine-specific SQL or DDL differences.
10. **Reconcile history and schema after failure.** Determine whether preceding changesets committed and whether partial effects exist.
11. **Apply minimal fixes and re-run in a test environment.** Only release after verifying the actual artifact.

Do not change multiple error categories at once. Changing format, include paths, identity, and SQL simultaneously makes it hard to tell which change fixed the cause and can introduce new errors.

## 13. Using validate, status, and update-sql Appropriately

The following commands are typically useful:

```bash
liquibase validate
liquibase status --verbose
liquibase update-sql
```

- **validate** checks changelog validity according to Liquibase's supported checks, such as structure and resource references.
- **status --verbose** reports pending changesets against the current database and configuration.
- **update-sql** generates the expected SQL for pending changesets without applying updates.

Commands must use the right root changelog, URL, credentials, schema, context, label, parameters, driver, and Liquibase version. A passing `validate` does not prove the DBMS will execute the SQL successfully. Generating SQL via `update-sql` also does not prove current data satisfies preconditions or constraints.

If `validate` fails, fix parser/changelog/resource issues first. If `validate` passes but `update-sql` or `update` fails, read the SQL and DBMS errors to investigate further.

### 13.1. Reading the SQL Preview

SQL preview helps verify:

- Which SQL statements each change type generated.
- Whether the SQL targets the intended schema/catalog.
- Whether statements were split incorrectly.
- Whether the creation order of tables, columns, indexes, and constraints makes sense.
- Whether context/label/dbms filters selected the expected changesets.

For formatted SQL, the preview also confirms Liquibase interpreted directives and changeset boundaries as intended.

## 14. Independent Syntax Checking Before Running Migrations

Suitable editors and parsers/linters can catch format errors early. Checks should fit each file type:

| Format | Quick Check | Liquibase Check |
|---|---|---|
| XML | XML parser, IDE inspection, XSD-aware editor | `validate` with the exact runtime |
| YAML | YAML parser/linter, indentation check | `validate` with the exact changelog |
| JSON | JSON parser/linter | `validate` with the exact changelog |
| Formatted SQL | Header/directive check, SQL editor | `validate`, `update-sql`, test on target DBMS |

An independent parser can confirm format syntax, yet does not know all Liquibase rules. For example, a YAML parser may accept a file that Liquibase rejects due to an invalid change type or attribute.

Conversely, Liquibase successfully parsing formatted SQL does not mean the SQL is valid for the target DBMS. Both layers of verification are necessary.

### 14.1. Narrowing Scope to Isolate Errors

If the root changelog is large, identify newly added or recently modified files from recent commits. Spin up a separate test database and run against the exact artifact. You can test a child file individually via a lab root changelog if team workflow allows, without modifying the production root just to debug.

Do not delete old includes or bulk-comment out changesets on a production branch to hunt down an error; that alters the selected migration set.

## 15. Fixing Syntax Without Breaking Changeset History

If the error is in a changeset never deployed to any shared environment, fixing the syntax and re-testing is usually the right step.

If the changeset has already been deployed, distinguish:

- **Format fix without changing logical content:** can still alter checksums or parser interpretation depending on content and format; verify against history.
- **SQL/change logic fix:** do not edit an already-run changeset to change its intended outcome; create a new changeset.
- **Moving files:** the logical file path can be part of identity; preserve the old logical path if needed and supported.
- **Changing id/author:** alters identity; never do this casually after deployment.

When changing only whitespace or formatting, do not assume the checksum remains unchanged. Compare actual checksums per Liquibase version and history. Never edit `MD5SUM` directly, delete `DATABASECHANGELOG` rows, or run `clear-checksums` as a workaround for syntax fixes.

### 15.1. A Failed Update May Have Committed Earlier Changesets

If a changelog contains 001, 002, and 003, where 001/002 succeed and 003 fails, history may already record 001/002. Liquibase does not roll back the entire root changelog to its initial state by default.

After an error, inspect which changesets are in `DATABASECHANGELOG`, which objects exist in the actual schema, whether the failing changeset ran inside a transaction, whether the DBMS performs implicit commits for that DDL, and whether any SQL statements executed partially.

Do not delete history to force a clean re-run from the beginning. If partial effects exist, design compensating migrations or restore based on actual state.

## 16. Diagnostic Examples for Four Common Scenarios

### 16.1. XML Reports Mismatched Tag

**Symptom:** Liquibase reports a parse error at the closing `createTable` tag.

**Cause:** A `column` or `constraints` tag was not closed properly, or a closing tag was placed at the wrong nesting level.

**How to handle:**

1. Open the XML file and inspect the region before the error line.
2. Pair every opening and closing tag.
3. Check the namespace and XSD.
4. Run `validate`.
5. Once parsing succeeds, run `update-sql` and test on a lab DBMS.

### 16.2. YAML Reports mapping values are not allowed

**Symptom:** Parser reports an error near a line containing `tableName` or `sql`.

**Possible causes:** Wrong indentation, tabs, missing quotes, or an unquoted string containing a colon.

**How to handle:**

1. Convert tabs to spaces.
2. Inspect list and mapping structures.
3. Quote values containing special characters.
4. Use block scalar `|` for multi-line SQL.
5. Run a parser/linter and Liquibase `validate`.

### 16.3. JSON Reports unexpected character

**Symptom:** Parser stops at `}` or `]`.

**Possible causes:** Trailing comma, single quotes, comments, unclosed quote, or missing preceding bracket.

**How to handle:** inspect the few lines preceding the reported position, match `{}` and `[]` pairs, ensure all strings/keys use double quotes, and remove comments/trailing commas.

### 16.4. Formatted SQL Does Not Recognize Changesets

**Symptom:** Liquibase finds no changesets or processes the file as invalidly formatted SQL.

**Possible causes:** Missing `--liquibase formatted sql`, misspelled directive, header not at the top of the file, or malformed `--changeset` line.

**How to handle:** place the proper header at the top of the file, declare `--changeset author:id` on its own line, check encoding/leading characters, and run `validate`. Then inspect `update-sql` to confirm Liquibase recognizes the changesets properly.

## 17. Rules for Multi-Statement SQL, Procedures, and Triggers

Simple SQL statements typically end with a semicolon. However, procedures, functions, and triggers can contain multiple semicolons inside their bodies. If Liquibase splits statements at every `;`, the DBMS receives incomplete SQL fragments.

When seeing errors like `unexpected end`, `missing expression`, or the DBMS parser stopping mid-body, check statement boundaries before editing the function body.

Relevant attributes may include:

- **splitStatements:** whether to split SQL into multiple statements.
- **endDelimiter:** delimiter used to mark statement boundaries.
- **stripComments:** whether to strip comments from SQL before sending.

These can appear in formatted SQL directives or `sql`/`sqlFile` change types depending on supported syntax and version. Choose values based on the DBMS and statement structure. Do not apply a special delimiter out of habit from one DBMS to another engine.

### 17.1. Plain SQL Files vs. Formatted SQL

If a YAML changeset uses `sqlFile`, the referenced SQL file is the payload of the change. If that file contains a formatted SQL header and changeset directives, the team may be mixing two models.

Choose one clear ownership model:

- YAML/XML/JSON root changelog defines the changeset, then invokes `sqlFile` to run SQL.
- Or a formatted SQL file defines its own changesets and is loaded directly as a changelog.

Never let the same change be both included and referenced by both mechanisms, causing it to execute twice.

## 18. Integrating Spring Boot and CI/CD to Catch Errors Early

In Spring Boot, the root changelog is typically configured as:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
```

The root file and all included files must be packaged in the artifact. A path that works on a developer's machine can fail when running from a JAR if files are outside the classpath or differ in casing.

A pipeline should include steps to:

1. Parse/lint XML, YAML, JSON, and verify formatted SQL directives.
2. Verify included files and resources inside the artifact.
3. Run Liquibase `validate` with the exact dependency version.
4. Generate `update-sql` to review SQL and statement boundaries.
5. Run migrations against a database matching the production engine.
6. Verify preconditions, data, constraints, and rollbacks.
7. Store the changelog artifact alongside the commit/image digest.
8. Deploy only after all validation gates pass.

### 18.1. Prevent Parse Errors from Letting the App Start on an Old Schema

If Spring Boot runs Liquibase during context initialization and changelog parsing fails, the integration bean typically fails to initialize, preventing the application context from starting. This fail-fast behavior is appropriate when the new schema is mandatory.

If migrations run in a separate job, the pipeline must halt the rollout when that job fails. Do not disable Liquibase in the application runtime and then forget to run the migration job before deploying.

### 18.2. Verify the Exact Artifact Being Released

A common mistake is running `validate` against the working tree while the packaged artifact is missing files or contains a different changelog version. Run validation on the built artifact itself or equivalent packaged resource contents.

Record the Liquibase version, root changelog, DBMS, and driver. Supported attributes can vary across versions; a changelog that parses on a developer machine does not guarantee the production runtime uses the same parser.

## 19. Changelog Syntax Troubleshooting Checklist

- [ ] Identified whether the error occurred during resource loading, parsing, Liquibase validation, or DBMS execution.
- [ ] Read the root exception and noted the file, line/column, and changeset.
- [ ] Checked the exact root changelog and all includes.
- [ ] XML has valid namespaces, schema locations, opening/closing tags, and entities.
- [ ] YAML uses spaces, valid indentation/lists/mappings, and quoted special strings.
- [ ] JSON uses double quotes, no comments/trailing commas, and matched brackets.
- [ ] Formatted SQL has header and changeset directives in the right position/syntax.
- [ ] Multi-statement SQL has appropriate `splitStatements`/`endDelimiter` settings.
- [ ] Files use consistent encoding with no stray bytes before the header.
- [ ] Change types and attributes are compatible with the running Liquibase version.
- [ ] Ran `validate` and inspected `update-sql` with the right configuration.
- [ ] Tested SQL on the target DBMS if using engine-specific syntax or DDL.
- [ ] Inspected `DATABASECHANGELOG` and actual schema after a failed run.
- [ ] Did not delete history, edit checksums, or mark changesets as run just to bypass errors.
- [ ] Preserved identity and intent of deployed changesets; added new logic changes via new changesets.
- [ ] Release artifact contains the exact root changelog and included resources.

## 20. Hands-On Lab: Fixing Four Syntax Errors in a Lab Environment

**Goal:** classify and fix XML, YAML, JSON, and formatted SQL errors without impacting shared databases.

### Step 1. Create an Intentionally Broken XML Changelog

Remove a closing tag in a table-creation example. Run `validate`, noting the file and location reported by the parser. Fix the tag, re-run, and confirm the parse error disappears.

### Step 2. Create a YAML Changelog with Bad Indentation

Shift `columns` out of alignment with `createTable` or insert tabs. Run parser/validate, fix indentation with spaces, and confirm the changeset structure is valid.

### Step 3. Create JSON with a Trailing Comma

Add a comma after the last property or last array element. Confirm the JSON parser reports an error, remove the comma, and re-check.

### Step 4. Create Formatted SQL Missing the Header

Create a file with only `--changeset team:001` and SQL, omitting `--liquibase formatted sql`. Observe how Liquibase handles it, add the proper header, and confirm the changeset is recognized. Never run broken files against a shared database.

### Step 5. Distinguish Parser Errors from DBMS Errors

Use a formatted SQL file with a valid header, but intentionally write an invalid table name or SQL invalid for the lab DBMS. Observe that the error occurs during SQL execution rather than file parsing. Record the SQLState and failing changeset.

### Step 6. Inspect History After Failure

Run a sequence with a valid changeset before a failing changeset. Inspect `DATABASECHANGELOG`, schema, and data to determine which changes committed. Do not delete records to re-run from scratch.

### Step 7. Add Checks to the Pipeline

Set up lint/parse, Liquibase `validate`, `update-sql`, and migration tests on the matching DBMS. Ensure the pipeline fails if either parser checks or migration tests fail.

**Completion criteria:** able to identify all four format errors, distinguish parser errors from DBMS SQL errors, fix the right file, and prove the history/schema state after a failed run.

**Conclusion:** XML, YAML, JSON, and formatted SQL have different syntax rules, yet all must produce changelogs Liquibase interprets accurately. Determine whether an error occurs during parsing, validation, resource loading, or DBMS execution; verify namespaces/indentation/quotes/directives/encoding and includes according to format. After fixing, run `validate`, inspect SQL preview, and test on the target DBMS. If a prior run partially applied changesets, reconcile actual history and schema before retrying to preserve data and deployment history.
