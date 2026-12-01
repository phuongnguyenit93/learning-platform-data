# Reviewing SQL, Parameterization, and Untrusted Changelog Sources

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, we learn how to manage schema and data changes using **changelogs, changesets, preconditions, checksums, and deployment history**; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. A changelog is code capable of executing against a database with elevated privileges. An unsafe string-concatenated SQL statement, a tampered SQL file, or an untrusted dependency can turn a schema deployment into an unauthorized command execution vector.

This lesson belongs to the **Security** chapter and focuses on three interconnected practices: reviewing SQL in changesets and application-generated queries; parameterizing input data to prevent SQL injection; and verifying the origin, integrity, and access permissions of changelogs and all resources they reference. The goal is to ensure **only inspected migrations from trusted sources, executed under an appropriately scoped identity**, can affect the database.

## 1. Threat Model When Deploying Liquibase

Liquibase does not inherently make SQL safe. It reads changelogs, determines which changesets must run, and sends statements to the DBMS. If a changelog contains dangerous SQL or was altered by an unauthorized party, Liquibase will still execute those statements using the migration account.

Common risk sources:

| Source | Example | Possible Consequence |
|---|---|---|
| Application-generated SQL | Concatenating input strings into a query | SQL injection, out-of-scope data read/modification |
| SQL in changesets | `sql`, `sqlFile`, formatted SQL with arbitrary statements | Executing unintended DDL/DML |
| Property substitution | Untrusted configuration value interpolated into SQL | Altering statement syntax or predicates |
| Included files | `include`, `includeAll` loading additional changelogs | Loading unreviewed migrations |
| Referenced resources | `sqlFile`, CSVs for `loadData`, config files | Altering executed statements or loaded data |
| Plugins/extensions | External custom changes, preconditions, or `ResourceAccessor` | Code execution inside the Liquibase process |
| Pipeline/build | Tampered artifact, dependency, or runner | Deploying malicious migrations using valid credentials |
| Secrets and logs | Passwords inside URLs, properties, or SQL logs | Exposure of database connection details |

Distinguish **syntactic validity**, **content integrity**, and **origin trust**. `validate` can catch certain changelog/checksum issues; checksums can detect when a changeset's content no longer matches history; neither proves that the artifact's creator was authorized or that the SQL is business-safe.

## 2. SQL Injection and How Input Data Alters Statements

SQL injection occurs when data is interpreted as part of SQL syntax rather than as a value. For example, an application concatenates a user's email directly into a query:

```java
String sql =
    "SELECT id, email FROM customer WHERE email = '" + email + "'";
Statement statement = connection.createStatement();
ResultSet result = statement.executeQuery(sql);
```

If `email` contains quotes and additional SQL clauses, the resulting query can be altered. An application could inadvertently allow reading extra rows, bypassing authentication checks, or executing unintended operations if the driver and database privileges permit.

**Never solve this by manually replacing quotes or stripping a few characters.** Blacklists routinely miss encodings, comments, DBMS-specific syntax, and equivalent representations. Use prepared statements or APIs that support bind parameters.

### 2.1. Parameterizing with JDBC `PreparedStatement`

```java
String sql =
    "SELECT id, email FROM customer WHERE email = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, email);

    try (ResultSet result = statement.executeQuery()) {
        while (result.next()) {
            long id = result.getLong("id");
            String address = result.getString("email");
            // Process results according to business logic.
        }
    }
}
```

The question mark is a parameter placeholder. The driver sends the `email` value as data, separate from the SQL structure. Even a string resembling SQL syntax is compared strictly as a value, never becoming a new operator or statement.

Key rules:

- Use the binding method matching the column type: `setString`, `setLong`, `setBigDecimal`, `setTimestamp`, etc.
- Never concatenate parameter values into the SQL string before calling `prepareStatement`.
- Never fall back to `Statement` just to construct dynamic queries.
- Use try-with-resources to close statements and result sets.
- Enforce database privileges: parameterization prevents syntax alteration, but it does not replace authorization.

### 2.2. Spring `JdbcTemplate` and `NamedParameterJdbcTemplate`

With Spring JDBC, pass values as parameters:

```java
String sql =
    "SELECT id, email FROM customer WHERE tenant_id = ? AND email = ?";

List<CustomerRow> rows = jdbcTemplate.query(
    sql,
    (rs, rowNum) -> new CustomerRow(
        rs.getLong("id"),
        rs.getString("email")
    ),
    tenantId,
    email
);
```

Or use named parameters:

```java
String sql = """
    SELECT id, email
    FROM customer
    WHERE tenant_id = :tenantId
      AND email = :email
    """;

MapSqlParameterSource params = new MapSqlParameterSource()
    .addValue("tenantId", tenantId)
    .addValue("email", email);

List<CustomerRow> rows =
    namedParameterJdbcTemplate.query(sql, params, rowMapper);
```

Named parameters make SQL easier to read, while the principle remains identical: values are bound separately. Never manually replace `:email` with user input via `String.replace`.

### 2.3. MyBatis: Distinguishing Bound Values from Text Substitution

In MyBatis:

- `#{email}` is parameter binding and should be used for values.
- Text substitution syntax using a dollar sign with a braced placeholder injects content directly into SQL before execution; if the source is untrusted, this creates an injection vulnerability.

Safe example for values:

```xml
<select id="findCustomer" resultType="Customer">
    SELECT id, email
    FROM customer
    WHERE email = #{email}
</select>
```

Never use text substitution for data originating from requests, import files, or users. If you need dynamic column names or sort directions, map them through a fixed allowlist in source code—never pass arbitrary strings straight into SQL.

## 3. Values Can Be Bound; Table and Column Names Need Allowlists

SQL parameters normally represent **values**, not identifiers such as table names, column names, schemas, operators, or `ASC`/`DESC` keywords.

The following example does not work as intended:

```java
String sql = "SELECT * FROM customer ORDER BY ?";
```

A bound parameter in that position is treated as a constant value, not a column name. Never fix this by concatenating input directly:

```java
// Unsafe if sortField comes from a request.
String sql = "SELECT * FROM customer ORDER BY " + sortField;
```

Map inputs to a fixed set of identifiers instead:

```java
Map<String, String> allowedSortColumns = Map.of(
    "created", "created_at",
    "email", "email",
    "name", "display_name"
);

String column = allowedSortColumns.get(sortKey);
if (column == null) {
    throw new IllegalArgumentException("Unsupported sort field");
}

String direction = descending ? "DESC" : "ASC";
String sql =
    "SELECT id, email FROM customer ORDER BY " + column + " " + direction;

// Other filter values are still bound using PreparedStatement.
```

Here, only a `column` string looked up from a fixed map and a `direction` chosen from a boolean in source code enter the syntax. Never pass raw request values into table/column names. If the DBMS has identifier quoting rules, apply the appropriate DBMS quoting mechanism while still enforcing the allowlist; quoting an identifier does not make an arbitrary name authorized.

## 4. Reviewing SQL in Liquibase Changesets

SQL in changelogs is typically written by the development team and reviewed alongside source code. Every changeset must be treated as a change executable with the migration account's privileges.

Forms requiring review:

- Standard change types such as `createTable`, `addColumn`, `insert`, `update`, `delete`.
- `sql` containing inline SQL statements.
- `sqlFile` referencing SQL files outside the changelog.
- Formatted SQL changelogs.
- `preConditions`, especially `sqlCheck` and custom preconditions.
- `loadData`/`loadUpdateData` reading data from CSVs.
- Custom changes or extensions running Java code.
- Rollback SQL and recovery scripts.

For each statement, ask:

1. Does it target the exact expected object and schema?
2. Does the `WHERE` clause constrain the data scope?
3. Are there statements granting privileges, creating users, changing owners, or disabling security checks?
4. Is there dynamic SQL, property substitution, or an identifier sourced externally?
5. Could it execute multiple unintended statements?
6. Does it read/write sensitive data or emit data to logs?
7. Is the rollback equally safe, and could it expose or overwrite data?

### 4.1. Prefer Structured Change Types When Appropriate

Example inserting a reference data row:

```yaml
databaseChangeLog:
  - changeSet:
      id: "SEC-3101-seed-customer-status"
      author: "database-platform"
      changes:
        - insert:
            tableName: customer_status
            columns:
              - column:
                  name: code
                  value: "PENDING"
              - column:
                  name: description
                  value: "Pending processing"
```

Structured change types separate table, column, and value definitions, reducing the need to concatenate SQL strings. They do not automatically guarantee correctness: you must still check the target table, uniqueness, existing data, permissions, and rollback.

### 4.2. Custom SQL Must Be Reviewed Like Application Code

Example of a fixed query checking data before adding a constraint:

```yaml
preConditions:
  - onFail: HALT
  - onError: HALT
  - sqlCheck:
      expectedResult: "0"
      sql: |-
        SELECT COUNT(*)
        FROM customer
        WHERE status IS NULL
```

This query uses fixed SQL and accepts no content from user requests or user-supplied files. If you need to check a configurable value, inspect its source and substitution mechanism; never concatenate untrusted input into a `sqlCheck` query.

`preConditions` are not a security boundary. They evaluate conditions to govern changeset behavior; they do not authenticate changelog authors, restrict database privileges, or replace DBMS-enforced constraints.

## 5. Liquibase Property Substitution Is Not SQL Parameter Binding

Liquibase supports properties in changelogs to reuse configuration, such as a schema name or a value passed via deployment config. Property substitution is **text replacement before SQL is sent to the database**; it differs from prepared statement parameter binding.

This matters critically when properties come from:

- Environment variables configured by pipelines.
- Properties files with broad write permissions.
- Command-line arguments.
- Secrets or config stores.
- Artifacts/changelogs supplied by another system.
- Values entered via a UI or by an operator.

If an untrusted property is substituted into SQL, quotes, comments, or operators in the value can alter the final syntax.

### 5.1. Properties for Identifiers Must Also Be Controlled

For instance, a schema name might be configured per environment. A schema is an identifier, not a bound value. You should:

1. Source the value from managed deployment config, never from requests.
2. Validate that the value belongs to an allowlist of permitted schemas.
3. Disallow delimiters, comments, or arbitrary syntax characters.
4. Inspect the preview SQL after substitution.
5. Verify the migration account only has permissions on the target schema.

Never rely on substitution to make a dynamic input into a safe identifier. If multiple valid schemas are needed, use a team-owned configuration allowlist.

### 5.2. Never Inject Arbitrary Input into SQL

Dangerous design pattern:

```text
Value comes from a request or import file
       |
       v
Passed verbatim into a Liquibase property
       |
       v
Property substituted into the middle of SQL
       |
       v
Final SQL structure can be altered
```

A safer pattern is sourcing data from controlled inputs, validating types/domains, and using structured change types or application-level bind parameters. For migrations needing dynamic values, design per DBMS/version and review the rendered SQL; never assume Liquibase properties behave like `PreparedStatement`.

## 6. Controlling `include`, `includeAll`, and Resource Paths

A master changelog can load additional files via `include` or `includeAll`. Consequently, trusting only the master file's origin is insufficient: **every file loaded across the include tree falls inside the trust boundary**.

Risks include:

- A new file added to an `includeAll` directory without review.
- A changelog file replaced between review and deployment.
- Relative paths pointing to the wrong directory after moving files.
- Case-sensitivity differences between Windows machines and Linux runners causing unexpected resource loading.
- External resources or URLs whose contents change over time.
- Accompanying SQL/CSV files missing from the reviewed artifact.

### 6.1. Prefer Explicit `include` Lists for Sensitive Changes

Example:

```yaml
databaseChangeLog:
  - include:
      file: changes/SEC-3101-seed-customer-status.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/SEC-3102-add-customer-status-check.yaml
      relativeToChangelogFile: true
```

An explicit list lets reviewers see the exact files loaded and their execution order. If using `includeAll`, you must:

- Restrict the directory to controlled changelogs only.
- Prevent untrusted build/runtime accounts from writing to the directory.
- Establish deterministic naming and ordering rules.
- Review newly added, deleted, and renamed files.
- Verify the changeset list via `status` and preview SQL of the exact artifact.

Never treat `relativeToChangelogFile` as a security measure. It resolves how paths are calculated, not file authenticity.

### 6.2. URLs or External Resource Repositories

If a project permits loading changelogs/resources from URLs, repositories, or artifact stores, pin the source and version. Avoid referencing mutable URLs whose content could change after a pull request is approved. Use immutable artifacts, protected commits/tags, or verified digests; enforce TLS and repository read permissions.

Never download and execute changelogs from URLs supplied by end users, webhooks, or arbitrary tickets. If migrations must be imported from another team, bring them through your trusted repository's review and packaging workflow first.

## 7. Protecting `sqlFile`, CSVs, and Referenced Resources

A changeset may reference another file instead of embedding SQL inline:

```yaml
databaseChangeLog:
  - changeSet:
      id: "SEC-3110-update-reference-codes"
      author: "database-platform"
      changes:
        - sqlFile:
            path: sql/SEC-3110-update-reference-codes.sql
            relativeToChangelogFile: true
            splitStatements: true
```

Reviewers must open and inspect `sql/SEC-3110-update-reference-codes.sql`, not only the YAML. Verify that the path resolves to the right file inside the artifact, encoding, delimiter, statement count, read permissions, and the release artifact's checksum.

For `loadData`/CSVs:

- Verify the file came from an approved data source.
- Check headers, column ordering, encoding, delimiters, quotes, and escapes.
- Inspect cell contents for sensitive formulas/strings or out-of-domain values.
- Check row counts, unique keys, nulls, and duplicate records prior to loading.
- Never place personal data or secrets into the repository unless explicitly permitted by policy.
- Restrict write permissions and ensure the file inside the artifact matches the reviewed file.

A CSV file can modify thousands of rows even when the changeset is just a few lines of YAML. Assess data impact and rollback at realistic scale.

## 8. What Do Liquibase Checksums Protect—and What Do They Not Protect?

Liquibase stores a changeset checksum (typically in the `MD5SUM` column) inside `DATABASECHANGELOG`. On subsequent runs, Liquibase compares the current checksum against the stored value to detect certain content modifications after a changeset has already executed.

Checksums are useful for:

- Detecting unintended edits to previously applied changesets.
- Protecting the immutability of migration history.
- Assisting investigations when an artifact differs from what was deployed.
- Identifying certain changes in changeset content per the version's checksum rules.

Checksums are **not digital signatures or author authentication**:

- Anyone with permission to edit changelogs and update metadata can alter both the content and the history.
- A changeset that is malicious from the start will still have a valid checksum.
- Checksums do not prove a pull request was reviewed or that an artifact came from a trusted pipeline.
- Fields Liquibase excludes from checksums or version-specific calculation changes mean checksums do not cover every byte of an artifact.
- Checksums do not replace signature checks, repository access controls, provenance, and build integrity controls.

Never run `clearCheckSums` or add `validCheckSum` simply to silence an unexplained warning. First determine which artifact was deployed, which changeset changed, which environments ran it, and whether tampering occurred. Only resolve checksums through an approved procedure once root cause and impact are understood.

## 9. Verifying Artifact Provenance and Integrity

To trust a changelog, protect the entire chain from source to database:

```text
Changelog + SQL/CSV + extensions
          |
          v
Pull request and authorized review
          |
          v
Build from protected commit
          |
          v
Immutable artifact + digest/provenance
          |
          v
Pipeline verifies artifact and dependencies
          |
          v
Liquibase job with scoped credentials
          |
          v
Database and audit history
```

Controls to implement:

1. Private repository or appropriate access controls; protect release branches and require reviews.
2. `CODEOWNERS` or equivalent for changelogs, SQL, build scripts, and pipelines.
3. CI runs validation and inspects every included/referenced file.
4. Build artifacts from reviewed commits; never modify files after packaging.
5. Attach version/digest and provenance; verify prior to deployment.
6. Pin Liquibase version, JDBC driver, extensions, and dependencies; never pull "latest" arbitrarily at runtime.
7. Record release logs, commits, artifact digests, approvers, and changeset lists.
8. Control write permissions on artifact stores and pipeline secrets.

If your organization uses artifact signing or attestations, verify signatures and signer identity against trust policy. A checksum generated by the same untrusted pipeline does not prove independent artifact verification.

## 10. Protecting Dependencies, Plugins, and Custom Extensions

Liquibase can be extended with extensions, custom changes, custom preconditions, listeners, or components loaded onto the classpath. This is executable code running inside a process that may hold database credentials.

Before adding a dependency:

- Identify the exact vendor, repository, and version.
- Inspect release origin, maintenance history, known vulnerabilities, and compatibility.
- Pin versions, control transitive dependencies, and maintain dependency locks/SBOMs where supported.
- Never download JARs from arbitrary links during production deployment.
- Review custom change/precondition code; they can execute Java and perform actions beyond standard SQL.
- Restrict the classpath to only the required extensions.

A custom precondition should not make arbitrary network calls, read unrelated secrets, or execute shell commands. If an extension exhibits out-of-database behavior, include it in the threat model and test it in an isolated environment.

## 11. Managing Secrets, Credentials, and SQL Logs

Liquibase credentials typically hold stronger DDL privileges than runtime accounts. If compromised, an attacker can alter schemas, create users, read data, or disrupt the database.

Principles:

- Retrieve passwords/tokens from a secret manager or runner secret mechanism.
- Never commit passwords to `liquibase.properties`, YAML, XML, shell scripts, or sample files.
- Never pass secrets via command-line arguments if they could appear in process lists, shell history, or logs.
- Never print full JDBC URLs if they contain credentials.
- Use TLS/CA verification according to database connection policy.
- Issue credentials per environment and rotate them when people or runners lose access.
- Keep production credentials separate from dev/test; never share credentials across pipelines.

### 11.1. SQL Logging Can Leak Data

SQL logs help troubleshooting, yet they can contain:

- Emails, phone numbers, identifiers, or business data.
- Bound values or literals inside statements.
- Internal schema/table names and security structures.
- JDBC URLs, usernames, or configuration details.

Choose a log level sufficient for operations, restrict logging of sensitive parameters, secure the log store, and set appropriate retention limits. When debugging, use synthetic/anonymized data and never leave verbose logging enabled in production longer than needed.

## 12. Least Privilege for Migration Accounts

The migration account needs permissions to create/update objects within its scope, yet it should not be a global superuser or DBA by default.

Permission design:

| Account | Required Permissions | Should Not Have by Default |
|---|---|---|
| Runtime application | CRUD on permitted business objects | `CREATE`/`DROP` schema, role administration |
| Liquibase migration | Necessary DDL/DML in managed schema; read/write history and lock tables | Superuser, cluster-wide admin privileges |
| Inspection/read-only | Read metadata and approved data | DDL, DML, ability to alter history |
| DBA/break-glass | Administrative rights under emergency procedures | Credentials used routinely in CI |

Some DBMSs require special privileges to create extensions, schemas, roles, or specific object types. When needed, separate platform provisioning steps from application migrations and have DBAs run them through a controlled process. Never permanently widen privileges just to make one changeset convenient.

### 12.1. Environment and Schema Isolation

- Use separate credentials for dev, test, staging, and production.
- Restrict the default schema and privileges on other schemas.
- Verify the JDBC URL/database/schema before execution.
- Never allow users to choose production URLs or credentials via untrusted parameters.
- Prefer short-lived/ephemeral credentials if supported by the platform.
- Audit which actor/runner used credentials for deployment.

## 13. Hardening Pipelines and Liquibase Execution Points

A secure pipeline never takes an arbitrary changelog from a pull request and runs it with production secrets. Clearly separate:

1. **Pull request checks:** read changelog, validate, verify paths and dependencies, generate preview SQL against a non-sensitive database.
2. **Rehearsal:** use a test database with realistic structure and data and restricted credentials.
3. **Release approval:** artifact built from a reviewed commit, with digest and approver identity.
4. **Production deployment:** protected job retrieves verified artifact and fetches production secrets from a secure store.
5. **Post-deployment verification:** reconcile `DATABASECHANGELOG`, schema, metrics, and logs.

Never allow code from untrusted branches to access production secrets via a pull-request pipeline. Be cautious with pipelines running scripts controlled by contributor branches, as build scripts can read environment variables or exfiltrate secrets.

### 13.1. A Controlled Deployment Flow

```mermaid
flowchart TD
    PR[Pull request]
    REVIEW[Review SQL, paths, properties, dependencies]
    CI[Validate and preview SQL]
    BUILD[Build immutable artifact]
    VERIFY[Verify digest/provenance]
    APPROVE[Production approval]
    DEPLOY[Liquibase job with dedicated secret]
    CHECK[Verify history, schema, and metrics]
    PR --> REVIEW --> CI --> BUILD --> VERIFY --> APPROVE --> DEPLOY --> CHECK
```

Each stage needs distinct permissions. Someone who edits changelogs should not automatically have permission to deploy to production; build runners should not automatically read production secrets; runtime applications do not need DDL rights.

## 14. Reviewing Properties, Contexts, Labels, and Preconditions as Configuration Boundaries

These mechanisms control which changesets are selected or which values enter a changelog, but they do not replace authentication/authorization.

- **Context/label:** deployment filters; the mere name `prod` does not prove the actual environment.
- **DBMS filter:** restricts target DBMS; does not verify changelog origin.
- **Precondition:** checks conditions before execution; does not grant privileges and does not prevent SQL injection if its query concatenates input.
- **Property:** configuration text replacement; values must come from trusted sources and be validated.
- **Logical file path/include:** identifies and loads resources; does not authenticate file contents.

During reviews, inspect default values, overrides, property precedence order, and pipeline inputs. Prevent someone who can edit environment variables—but lacks changelog review rights—from altering production SQL uncontrollably.

## 15. Suspicious Signs in Changelogs

The following changes require clear justification and thorough review:

- SQL containing `DROP`, `TRUNCATE`, `DELETE` without `WHERE`, or full-table updates.
- Creating users/roles, granting broad privileges, changing owners, or disabling policies/constraints.
- Calling functions/procedures outside the module's scope.
- Reading files, making network calls, or executing custom Java code without clear justification.
- Properties interpolated directly inside SQL statements or identifier names.
- Including files from broadly writable directories or mutable sources.
- Adding new JARs/extensions without verified origin and pinned versions.
- Disabling checksums/validation or adding `validCheckSum` without explanation.
- Modifying already-deployed changesets or deleting/editing `DATABASECHANGELOG` records.
- SQL logs or comments containing secrets/sensitive data.

A risky change is not automatically malicious; there may be a legitimate business need. However, it requires a proportional owner, rationale, scope, approval, rehearsal, and recovery plan.

## 16. Responding When an Untrusted Changelog or SQL Is Detected

If artifact/changelog tampering or SQL injection is suspected:

1. **Halt the job before execution** if not yet run; preserve the artifact, digest, commit, and logs for investigation.
2. Never hotfix files in place and resume the same pipeline. Verify the source of the change and build a fresh artifact from a trusted commit.
3. If already executed, pinpoint the exact database, changeset, timestamp, account, statements, and affected data scope.
4. Coordinate with DBAs/security to inspect audit logs, sessions, users/roles, new objects, permissions, and anomalous access.
5. Isolate or rotate potentially exposed credentials; never erase log evidence.
6. Reconcile `DATABASECHANGELOG` against the verified artifact; never manually alter checksums or delete history to clean up state.
7. Assess read/modified/deleted data, identify backups/PITR, and determine recovery or forward-fix plans.
8. Redeploy only after root cause, scope, permissions, and artifact integrity are resolved, with appropriate owner approval.

If a change partially executed, do not assume a full rollback occurred. DDL may be non-transactional depending on the DBMS; inspect actual schema and data state before running subsequent commands.

## 17. Example: Reviewing a Changeset Before Merging

Suppose a pull request adds a status column and seeds reference data. Reviewers should check:

```yaml
databaseChangeLog:
  - changeSet:
      id: "SEC-3201-add-customer-review-state"
      author: "customer-platform"
      comment: "Add profile review status"
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: customer
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: review_state
                  type: VARCHAR(20)
                  constraints:
                    nullable: true
      rollback:
        - dropColumn:
            tableName: customer
            columnName: review_state
```

Review points:

- Do the ID/author follow conventions and avoid collisions?
- Does `tableExists` target the right schema, and is the migration account connecting to the right database?
- Is a nullable column compatible with older application instances and existing data?
- Is there any unnecessary custom SQL or property substitution?
- Rolling back by dropping the column can lose newly written data; has that impact been accepted?
- Is the changelog file included from a trusted master changelog?
- Does the built artifact contain the exact file and path?

If the pull request adds a `sqlFile`, review that SQL file and every resource it further references. A clean changeset does not guarantee the entire resource tree is clean.

## 18. Security Checklist Before Running Liquibase in Production

- [ ] Changelogs originate from a reviewed repository/commit and a verified immutable artifact.
- [ ] All `include`, `includeAll`, `sqlFile`, CSVs, and dependencies lie within the trust boundary.
- [ ] No mutable URLs/resources or end-user-controlled download sources exist.
- [ ] SQL is reviewed; application inputs use bind parameters, never string concatenation.
- [ ] Dynamic identifiers are chosen from allowlists; no arbitrary substitution is used.
- [ ] Property substitution receives only configuration from trusted sources, validated and inspected in preview SQL.
- [ ] `preConditions`/`sqlCheck` never concatenate untrusted input into SQL.
- [ ] Changesets have clear DDL/DML scope, `WHERE` clauses, schemas, and rollbacks.
- [ ] Checksums are used to detect history tampering, not mistaken for digital signatures.
- [ ] No unjustified `clearCheckSums`, `validCheckSum`, or manual edits to `DATABASECHANGELOG`.
- [ ] Liquibase version, JDBC driver, extensions, and dependencies are pinned/controlled.
- [ ] Secrets live in a secret manager; logs contain no passwords, tokens, or sensitive data.
- [ ] Migration credentials are environment-specific and follow least privilege.
- [ ] Pipelines never expose production secrets to code from untrusted branches.
- [ ] Approvals, audit logs, backup/restore readiness, and incident response plans are in place.
- [ ] Post-deployment checks reconcile changesets, schema, permissions, and metrics.

## 19. Lab Exercise: Finding Injection Flaws and Untrusted Changelog Sources

Practice against a simulated application and database:

1. Build an API to look up customers by email. Write one vulnerable string-concatenated version and one version using `PreparedStatement`.
2. Send inputs containing quotes, comments, and SQL-like syntax. Observe the concatenated version and confirm the bound version treats input strictly as a value.
3. Add a dynamic sort filter. Try passing a column name outside the allowlist and confirm the request is rejected.
4. Write a changeset using `sqlCheck` with a fixed SQL query; determine what happens if a property originates from an untrusted source.
5. Create a master using explicit `include` and another test using `includeAll`; verify how new files could be loaded and how CI detects unexpected changes.
6. Modify a referenced SQL file in a test run; observe how checksums/history react. Do not edit metadata to suppress the warning.
7. Build an artifact from a reviewed commit, record its digest, and verify the artifact before running it against a test database.
8. Grant the migration account permissions solely on the test schema; confirm the runtime account cannot create tables or grant roles.
9. Inspect logs to confirm no credentials or sensitive values are printed.
10. Write a review report covering changelog origin, SQL, properties, dependencies, permissions, checksums, and verification results.

**Conclusion:** Securing Liquibase requires controls from individual SQL statements all the way to artifacts and execution accounts. Use prepared statements for application input values, allowlists for dynamic identifiers, keep untrusted data out of property substitution, review the entire `include`/`sqlFile`/CSV tree, and verify artifact provenance. Checksums help detect content modifications, while signatures/provenance, repository access controls, dependency pinning, secret management, and least privilege form the real trust chain. Combining these controls with reviews, rehearsals, and auditing enables `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` workflows to mitigate SQL injection, unauthorized migrations, and supply-chain risks in production deployments.
