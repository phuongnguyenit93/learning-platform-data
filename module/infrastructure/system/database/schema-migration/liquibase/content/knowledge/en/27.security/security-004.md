# Controlling Sensitive Information in Logs and Preview SQL

## 1. Why Do Logs and Preview SQL Need Protection?

Liquibase is commonly executed in CI/CD pipelines, deployment jobs, or during Spring Boot startup. During execution, the tool connects to the database, reads configuration, evaluates changelogs, generates SQL, runs changesets, and records history. Logs and preview SQL help investigate errors, review changes, and trace releases. However, they can also expose sensitive information if recorded or shared without controls.

A log can inadvertently contain JDBC URLs, usernames, internal paths, exception payloads, or parameter values. Preview SQL can contain literals written in changesets, data from `loadData`/`insert`, business logic, customer names, or internal identifiers. A SQL file does not need to contain a connection password to still qualify as sensitive data.

Risks do not stem solely from printing secrets directly. Debug logging can expand what gets recorded; shell history or process lists can expose passwords passed on the command line; CI artifacts might be downloadable by people without deployment privileges; preview SQL files may be retained longer than necessary; and an error message might print an entire SQL statement containing sensitive values.

This lesson belongs to the **Security** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module teaches how to manage schema and data changes using Liquibase with changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. The focus of this lesson is controlling sensitive information in logs and preview/update/rollback SQL outputs so review workflows remain useful without leaking secrets or out-of-scope data.

After completing this lesson, readers will be able to:

1. Identify sensitive information that may appear in logs, changelogs, and preview SQL.
2. Distinguish connection credentials from literals/data used by migrations.
3. Establish policies against placing secrets in changelogs, command lines, logs, or public artifacts.
4. Select appropriate log levels, data masking mechanisms, access permissions, and retention periods.
5. Protect preview SQL files, CI/CD logs, and rollback SQL outputs.
6. Handle secret exposure incidents, assess impact scope, and recover safely.

## 2. Classifying Data That Needs Protection

Not all information appearing in logs has the same sensitivity level. Classify data before deciding whether it can be logged, shared, or stored.

| Category | Examples | Handling |
|---|---|---|
| Authentication secrets | Database passwords, tokens, private keys, certificate private keys | Never write to logs/changelogs/SQL artifacts; inject via secret manager or secure mechanism |
| Connection details | JDBC URL, hostname, port, database name, username | Classify by environment; mask or restrict access when it could aid infrastructure reconnaissance |
| Business data | Email, phone number, customer name, order ID, account number | Never put real data in examples/logs; minimize, mask, or use synthetic data |
| Literal values in SQL | Insert/update values, defaults, mappings, `WHERE` conditions | Review contents; exclude personal data and secrets from changelogs |
| Operational metadata | Schema, table, column, service name, internal paths | Protect per internal classification; avoid publishing artifacts publicly |
| Error details | SQL statement, bind values, stack traces, driver exceptions | Keep details in restricted locations; post generic messages in broader channels |
| Release trail | Commit, changeset id, artifact digest, deployment timestamp | Can be logged for auditing without credentials or sensitive payloads |

### 2.1. Credentials and Data in SQL Are Two Distinct Issues

A datasource password is used to open a connection; it is not part of the DDL statements Liquibase generates. Still, storing passwords in configuration files, passing them on the command line, enabling debug mode, or printing entire configurations can expose them.

Meanwhile, preview SQL can contain literal values if a changeset declares `INSERT`, `UPDATE`, `loadData`, or raw SQL. For example:

~~~sql
INSERT INTO customer_contact (customer_id, email)
VALUES (10021, 'customer@example.invalid');
~~~

Even though this is illustrative data, similar SQL with production data can reveal personally identifiable information. A preview file must therefore be classified based on its actual contents rather than assuming "it's just DDL so it can be public".

### 2.2. Distinguishing Secrets from Non-Secret Configuration

Values such as default schema, changelog path, contexts, or labels are generally not secrets. They may still reveal internal structure, yet they do not require the exact same handling as passwords. Separating the two prevents over-exposing sensitive details in public places while retaining enough metadata for reviews.

A helpful rule: **changelogs describe database changes; secrets provide authorization to execute those changes**. Never embed secrets in a changelog just to let a migration run.

## 3. Sources That Can Leak Information

Audit the entire flow of information, not just log lines written directly by Liquibase.

| Source | Common Risk |
|---|---|
| Liquibase logger | Debug/trace logs additional SQL, parameters, or error details |
| Spring Boot startup logs | Bean/configuration exceptions, datasource errors, or stack traces |
| CLI arguments | Passwords/URLs/tokens appearing in shell history, process lists, or audits |
| Defaults/properties files | Files containing passwords getting committed, backed up, or over-shared |
| Environment variables | Readable by processes/users with host privileges or exposed in diagnostic dumps |
| Changelogs | Sensitive literals, property substitutions, or SQL containing real data |
| Preview SQL | DDL/DML, insert/update values, object names, and internal logic |
| Rollback SQL | Restored values, delete statements, or prior data contents |
| CI/CD console | Echoed commands, environment dumps, shell tracing, or exceptions |
| Build/deployment artifacts | SQL, logs, properties, reports retained too long or shared too broadly |
| Observability platforms | Logs forwarded to systems with different retention and access permissions |
| Tickets/chat/support bundles | Debug files attached without screening for secrets or data |

### 3.1. Secrets Can Leak Across Multiple Copies

A password that once appeared in a console can persist in:

- Centralized logs and log backups.
- Pipeline artifacts.
- Runner caches or workspaces.
- Shell history, transcripts, and process monitoring.
- Support tickets or screenshots.
- Temporary files generated while producing preview SQL.

Deleting a log line in the UI does not guarantee all copies are gone. Once a secret is exposed, evaluate its storage footprint and rotate the credential rather than merely deleting a file.

## 4. Never Pass Credentials Directly via the Command Line

An error-prone habit is placing username/password directly in commands:

~~~bash
liquibase --url=jdbc:postgresql://db-host:5432/orders \
  --username=orders_admin \
  --password=VerySecretValue \
  update
~~~

The example above illustrates **an insecure pattern**. Values can appear in shell history, process lists, CI command echoes, or runner logs. Never pass real passwords this way.

### 4.1. Use a Secret Manager or Secret Injection

Prefer fetching credentials from the platform's secret manager or an organization-approved secret injection mechanism. The pipeline supplies secrets only to the exact job, exact environment, and exact duration required.

Conceptual flow:

~~~text
Secret manager
      |
      v
CI/CD job authorized for the environment
      |
      v
Credentials injected into the Liquibase process
      |
      v
Liquibase connects to the database
      |
      v
Process exits and access expires
~~~

Do not print secret values to the console to "confirm they were received". Only verify that a variable is configured via a present/absent check or a non-disclosing health check.

### 4.2. Environment Variables Are Not Automatically Foolproof

Environment variables generally reduce the risk of saving passwords in shell history and command lines, yet they can still leak through process diagnostics, crash dumps, debug endpoints, or users with host privileges. Harden runners, restrict access, and avoid printing the full environment.

Exact variable names and how Liquibase reads environment variables depend on the version/configuration. Some modern CLIs support variables following the <code>LIQUIBASE_COMMAND_*</code> convention; check the exact version's documentation rather than assuming all versions behave identically.

### 4.3. Defaults Files and Properties Files

Liquibase can read configuration from defaults/properties files. If a file contains credentials:

- Never commit it to the repository.
- Grant minimal read permissions solely to the user running migrations.
- Place it in a protected directory or temporary job mount.
- Never upload it as an artifact or save it in caches.
- Use secret injection to materialize the file if required, then delete it per runner policy.
- Never print the file's contents while debugging.

Example command referencing only a config file:

~~~bash
liquibase --defaults-file=./secure/orders-production.properties validate
liquibase --defaults-file=./secure/orders-production.properties update
~~~

This example assumes the file has appropriate permissions and resides outside source control. The file path alone does not make it secure; filesystem permissions, backups, retention, and logs still require management.

## 5. Never Put Secrets in Changelog Parameters

Liquibase supports property substitution for changelog reuse. For example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-tenant-table
      author: platform
      changes:
        - createTable:
            schemaName: ${app.schema}
            tableName: tenant_config
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

The property <code>app.schema</code> here is a schema name, not a secret. Values can be passed per environment if controlled and validated.

Never use property substitution to inject passwords, API tokens, private keys, or personal data into SQL statements. Once Liquibase substitutes a property into SQL, the resolved value can appear in preview SQL, logs, exceptions, or audit histories.

### 5.1. Choosing Appropriate Properties

| Acceptable Properties in Changelogs | Values That Do Not Belong in Changelogs |
|---|---|
| Allowlisted schema/namespace | Database passwords |
| Table name or standard prefix | Access tokens/API keys |
| Context/label or release marker | Private keys/certificate secrets |
| Non-sensitive configuration values | Real customer emails/phone numbers |
| Non-secret environment identifiers | Personal data or credentials embedded in SQL |

A generic property name like <code>app.schema</code> does not indicate whether it is safe. Review the input source and where the value is consumed.

### 5.2. Changelogs Are Not Secret Stores

Never store secrets as:

- Literals in YAML/XML/JSON/SQL.
- Comments in changelogs.
- CSV files loaded via `loadData`.
- Stored procedure bodies or SQL functions.
- Rollback blocks.
- Default property values in committed config files.

If a migration must create a new account or credential, design provisioning using an appropriate secret manager/DBA workflow. Changelogs can create permission structures or roles per policy, but real passwords should never be embedded in version-controlled content.

## 6. Controlling Log Levels

The log level determines how much information is emitted. Logger names and configuration syntax may vary by Liquibase version, Spring Boot version, and logging backend.

| Log Level | Purpose | Recommendation |
|---|---|---|
| SEVERE/ERROR | Errors requiring attention | Retain enough detail to investigate while screening sensitive exceptions/SQL |
| WARNING | Abnormal conditions | Avoid putting payloads or credentials in messages |
| INFO | Progress, changesets, and overall results | Typically appropriate for routine operations |
| FINE/DEBUG | Detailed diagnostics | Enable only temporarily and in access-restricted environments |
| TRACE | Highly granular traces | Avoid long-term use in production without evaluating emitted data |

Do not assume DEBUG always prints passwords; equally, do not assume INFO logs can never contain sensitive details. Exposure depends on the logger, exceptions, custom code, drivers, and configuration.

### 6.1. Spring Boot Logging

General log level configuration example:

~~~yaml
logging:
  level:
    liquibase: INFO
    org.springframework.boot.autoconfigure.liquibase: INFO
~~~

Exact package/logger names depend on dependencies and versions. Verify the actual loggers in your application. Do not raise the entire root logger to DEBUG just to investigate a single migration error.

### 6.2. CLI Logging

The CLI provides log level and output format options depending on version. Before enabling verbose levels, determine:

- Where will logs go: console, file, CI logs, or a log aggregator?
- Who can read them?
- Will they print SQL, parameters, JDBC URLs, or exception details?
- Will logs be uploaded as artifacts?
- Are the start and stop times for debug logging recorded?

If production debugging is necessary, scope it to a single run/job, collect logs in an appropriately restricted location, and turn it off immediately once sufficient data is gathered.

## 7. Redacting Data in Logs: Design at the Source First

Redaction is an added safeguard, not an excuse to write secrets into logs. The safest approach is avoiding putting secrets/sensitive payloads into messages in the first place.

### 7.1. Never Log Whole Configuration Objects

Avoid:

~~~java
log.debug("Liquibase configuration: {}", liquibaseProperties);
log.info("Datasource: {}", dataSourceProperties);
~~~

Configuration objects may contain URLs, usernames, passwords, or other parameters depending on implementation. Instead, log selected non-sensitive fields:

~~~java
log.info(
    "Starting schema migration: service={}, changelog={}, environment={}",
    serviceName,
    changeLogPath,
    environmentName
);
~~~

Never log passwords, tokens, or entire datasource objects. If you need to identify the target, use an approved connection alias or classified database identifier.

### 7.2. Never Log SQL Parameter Values by Default

A query may look structurally harmless while its bind parameters contain emails, account numbers, or personal details. When query tracking is needed, prefer logging:

- Changeset name or operation.
- Operation type (DDL/DML).
- Execution duration.
- Affected row count if non-sensitive.
- Standardized error code.

Never write full bind values or row contents to operational logs. If an investigation requires a specific value, use an audited data-access process.

### 7.3. Data-Schema-Driven Redaction

If your logging framework supports filters/masking, define sensitive fields by name and context, such as password, token, authorization, email, or account number. However:

- Regex-based redaction can miss different encodings or formats.
- A secret can appear in an exception message without a known key name.
- SQL statements can contain literals without field names.
- Stack traces or nested causes can repeat sensitive contents.

Therefore, inspect actual outputs after masking and maintain the principle of never logging sensitive payloads at the source.

## 8. Preview SQL: Useful, Yet Not a Public Artifact

SQL preview commands let you review the DDL/DML Liquibase plans to execute. Depending on the version, you can use <code>update-sql</code> or equivalents such as <code>updateSQL</code>. For example:

~~~bash
liquibase --defaults-file=./secure/orders.properties update-sql
~~~

Preview SQL helps:

- Inspect target objects/schemas.
- Catch unexpected `DROP`/`ALTER`/`UPDATE` statements.
- Review changeset ordering and dependencies.
- Check DBMS-specific SQL.
- Evaluate lock potential, runtime, and data impact.

Yet a preview file can also reveal:

- Literals declared in changesets.
- Mapping values or imported data.
- Internal schema/table/column names.
- Business logic or query predicates.
- Rollback/restore statements and system structure.

**Never upload preview SQL to public artifacts or broadly accessible logs by default.** Classify it by content and share it only with reviewers who need it.

### 8.1. Preview SQL Can Contain Real Data

Example changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 010-add-reference-value
      author: platform
      changes:
        - insert:
            tableName: system_setting
            columns:
              - column:
                  name: setting_key
                  value: support_contact
              - column:
                  name: setting_value
                  value: support@example.invalid
~~~

If real data is placed into similar changes, preview SQL will expose those literals. Never place real personal production data in changelogs merely for convenience during seeding or migration. If sensitive data must be moved, use a dedicated data pipeline with proper permissions, logging, and auditing.

### 8.2. Preview Does Not Confirm a Migration Has Run

Preview SQL describes the planned SQL based on the changelog, configuration, and state Liquibase observed when generating output. It does not prove:

- That the SQL executed successfully.
- That the production database matches that exact state at execution time.
- That locks and transactions will behave as expected.
- That post-migration data satisfies business rules.
- That no other writer modified data after the preview.

Use preview for review, then run `update` with the same artifact/parameters and verify the result.

## 9. Protecting Preview SQL and Rollback SQL Files

When preview SQL must be saved to a file, treat that file as a controlled deployment artifact:

- Write to a temporary workspace with restricted read permissions.
- Never place it in public directories, web roots, or source repositories.
- Never upload it by default into artifacts shared across all projects.
- When review is needed, grant time-bound access to the appropriate reviewer group.
- Set short retention per policy; delete temporary copies once no longer needed.
- Never send files over unapproved chat/email channels.
- Protect backups and logs if the pipeline creates them automatically.

Rollback SQL can contain re-inserted old data, recovery statements, or delete operations. Accordingly, it can be as sensitive as—or more sensitive than—update SQL.

### 9.1. Example Safe Preview Storage Workflow

~~~text
Liquibase update-sql
        |
        v
Output to a protected temporary file
        |
        v
Scan for secrets / review contents
        |
        v
Grant per-release reviewer permissions
        |
        v
Review and approve
        |
        v
Record approval outcome; do not keep file longer than needed
~~~

If the system must retain preview SQL for auditability, store it in an artifact repository with access controls, encryption, audit logs, and a retention policy. Never embed full SQL contents in broad release notifications; link instead to an access-controlled artifact.

### 9.2. Artifact Hashing and Integrity

You can store a hash of the preview file alongside the release manifest to detect modifications after review. A hash proves integrity against the hashed file, not that the content is free of secrets or that the SQL is safe. Both content review and access control are needed.

## 10. CI/CD: Masking Secrets and Restricting Output

Pipelines commonly include `validate`, `status`, `update-sql`, `approval`, and `update` stages. Each stage needs output rules:

| Stage | Information to Keep | Information to Avoid |
|---|---|---|
| Resolve secrets | Secret reference/version and issuance success status | Secret values or environment dumps |
| Validate | Outcome, changelog path, tool version | Full config containing credentials |
| Status | Pending changesets and classified target | Raw URL/password/token |
| SQL preview | Separate access-restricted artifact file | Printing full SQL to public console |
| Approval | Reviewer, timestamp, artifact digest | Attaching unnecessary sensitive data payloads |
| Update | Changeset id, status, duration, normalized error | Bind values, secrets, or full environment |
| Verify | Schema/data check results and release id | Full personal records or customer data |

### 10.1. Disable Shell Tracing and Command Echo When Handling Secrets

Some shells/CI runners have a mode that prints every command before running it (such as shell tracing). If a command contains a secret, its value may be printed even if the system performs partial masking. Never enable tracing around steps that fetch or pass secrets to processes. Never assume CI masking is infallible; secrets can be encoded, split, or echoed in exceptions.

### 10.2. Never Print the Full Environment

Avoid diagnostic commands like <code>env</code>, <code>printenv</code>, or dumping full process configuration in production jobs. If debugging is needed, print only non-sensitive variable names or filtered status flags. The same principle applies to Spring Boot actuator/configuration reports: restrict endpoints and apply masking per security configuration.

### 10.3. Keep Preview and Update on the Same Artifact

Preview SQL is only valid for review if generated from the exact same changelog, parameters, DBMS, and artifact that will execute. The pipeline should record:

- Commit/release identifier.
- Digest of the image or package containing the changelog.
- Liquibase version and JDBC driver.
- Database target alias, schema scope, and DBMS/version.
- Non-secret contexts/labels and parameters.
- Hash of the preview SQL.
- Approver and timestamp.

Credentials must not be recorded in the manifest. If an artifact contains SQL with sensitive data, the manifest should only reference the protected artifact.

## 11. Spring Boot: Protecting Startup and Datasource Logs

When Liquibase runs during Spring Boot startup, information can flow through Liquibase loggers, Spring Framework, JDBC drivers, and the connection pool. A connection error may include URLs, hostnames, database names, or stack traces.

Key practices:

- Never log the entire <code>Environment</code>, datasource properties, or `LiquibaseProperties`.
- Use secret references/secret injection instead of writing passwords in `application.yaml`.
- Keep Liquibase logging at `INFO` or an appropriate production level; enable `DEBUG` only temporarily.
- Restrict read permissions on startup logs and log aggregators.
- Inspect driver exceptions before forwarding them to broad logging systems.
- Never expose public actuator/configuration endpoints if they can leak properties.
- Separate runtime users and migration users if the architecture permits.

Example configuration without secrets:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal:5432/orders
    username: orders_runtime
    password: ${ORDERS_DB_PASSWORD}
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml

logging:
  level:
    liquibase: INFO
~~~

The placeholder illustrates Spring's configuration mechanism; actual secret resolution must be configured by the deployment environment. Never commit files containing real password values. Environment variables must also be protected via host/runner permissions.

### 11.1. A Startup Failure Is No Reason to Leave Debug On Indefinitely

When Liquibase fails:

1. Record the changeset id, release id, DBMS/version, and error category.
2. Inspect details in logs with appropriate access permissions.
3. If raising the log level is necessary, scope it to a single run and a bounded time window.
4. Redact sensitive information before attaching to tickets/support requests.
5. Restore production log levels after the investigation.

Never post full startup logs to public channels without reviewing their contents first.

## 12. Changelogs and Raw SQL: Avoiding Sensitive Literals

### 12.1. DML in Changesets

Change types such as `insert`, `update`, `loadData`, `loadUpdateData`, or raw SQL can cause literals to appear in preview SQL. Before committing:

- Inspect accompanying CSV/JSON/SQL files.
- Use synthetic data for tests.
- Never seed real passwords/tokens.
- If production data movement is required, use a separate ETL pipeline with proper permissions and auditing.
- Never place personal records inside rollback blocks.

### 12.2. Stored Procedures and Functions

SQL creating functions/procedures may contain literals, internal URLs, sensitive logic, or hardcoded credentials. Review bodies, comments, and dynamic SQL strings alike. Never treat content inside database code as safer than placing it inside application code.

### 12.3. SQL Comments and Error Messages

Comments in preview SQL may be preserved in artifacts. Avoid placing tokens, customer details, or unnecessary infrastructure specifics in comments. Exceptions returned by the DBMS can also include portions of SQL; route and store those logs appropriately.

## 13. Access Controls and Retention for Logs/Artifacts

A preview SQL file should have a clear owner, purpose, access scope, and retention period.

| Control | How to Apply |
|---|---|
| Least privilege | Only the migration owner and designated reviewers can read the artifact |
| Encryption at rest | Use an artifact store supporting encryption per policy |
| Encryption in transit | Transfer over protected channels |
| Access audit | Log who viewed/downloaded the file and when |
| Retention | Keep for required audit duration; delete temporary copies early |
| Immutable approval record | Store artifact digest and approval to prove reviewed content |
| Segregation | Do not share application log read permissions with sensitive migration data read permissions |

Do not retain logs indefinitely "just in case". Excessive retention increases the volume of data exposed in a breach. Conversely, deleting too early can destroy investigation evidence. Security/operations owners should approve a clear retention policy.

### 13.1. Sharing with Support or Reviewers

Before attaching logs/SQL to a ticket:

1. Verify whether recipients have clearance for that environment.
2. Search for passwords, tokens, PII, literals, and internal hostnames.
3. Redact unnecessary contents.
4. If the original file is needed, deliver it through an access-controlled artifact store.
5. Record the reference and access expiration without making out-of-policy copies.

Even a console screenshot can expose command lines, usernames, URLs, or data. Review before sharing.

## 14. Responding When a Secret Exposure Is Discovered

If a password/token appears in logs, command lines, preview SQL, or artifacts:

1. **Contain the leak source:** restrict access to the artifact/log, stop link sharing, and disable public access.
2. **Identify the secret type:** database password, token, key, or personal data; identify affected systems and principals.
3. **Assess scope:** storage locations, duration exposed, who could access it, copies, and backups.
4. **Rotate or revoke the secret:** follow the owning system's credential procedures; update the secret store and dependent jobs.
5. **Audit access:** inspect database/CI/CD audit logs for anomalous usage.
6. **Purge copies per policy:** clean up artifacts, workspaces, tickets, and log aggregators; preserve required forensic evidence per regulations.
7. **Fix the root cause:** remove secrets from changelogs/commands/logging code and add checks to prevent recurrence.
8. **Verify:** run a test migration with the new credential and verify outputs are clean of secrets.

Never merely delete a file without rotating credentials if someone else could have read the secret. If personal data was exposed, trigger the organization's incident/privacy workflow accordingly.

### 14.1. Post-Exposure Impact Assessment

| Question | Evidence to Gather |
|---|---|
| Where did the secret appear? | CI console, files, shell history, artifacts, log aggregators |
| Who could read it? | Access policies, download/view audits, workspace permissions |
| Is it still valid? | Secret rotation/revocation status |
| Was there anomalous usage? | Database audits, login history, network logs |
| Are there other copies? | Caches, backups, tickets, support bundles |
| Is the leak source fixed? | Pipeline config, changelogs, logger tests, and reviews |

## 15. Conceptual Secure Pipeline Example

~~~text
1. Resolve secret based on job identity
                 |
                 v
2. Verify changelog and parameters contain no secrets
                 |
                 v
3. Validate + status
                 |
                 v
4. Generate SQL preview into protected temporary storage
                 |
                 v
5. Scan / review contents + approval
                 |
                 v
6. Execute update with the exact same artifact/parameters
                 |
                 v
7. Verify schema and DATABASECHANGELOG
                 |
                 v
8. Store audit metadata + digest; apply preview retention
                 |
                 v
9. Revoke job secret access and clean temporary workspace
~~~

### 15.1. What Should Be Printed to Console

Minimalist output example:

~~~text
Migration release: orders-2026.11
Target alias: orders-production
Changelog: db/changelog/db.changelog-master.yaml
Liquibase version: <verified-version>
Validation: PASSED
Pending changesets: 2
SQL preview: stored in restricted artifact
Approval: PASSED
Update: COMPLETED
Verification: PASSED
~~~

This is a conceptual log template. Do not print full URLs, passwords, tokens, bind values, or entire SQL blocks to the console. When access to preview SQL is needed, use an access-controlled artifact reference.

### 15.2. Scanning for Secrets Before Publishing Artifacts

Secret scanning can be added for:

- YAML/XML/JSON/SQL changelogs.
- `loadData` data files.
- Preview SQL and rollback SQL.
- CI logs and artifact manifests.
- Configuration files generated inside workspaces.

Secret scanning catches common token/password patterns, yet has both false negatives and false positives. Never treat a passing scan as absolute proof; input review and policy enforcement remain essential.

## 16. Changelog and Preview SQL Review Checklist

Before approving:

- [ ] No passwords, tokens, private keys, or credential literals in changelogs.
- [ ] No unnecessary personal/production data in `INSERT`, `UPDATE`, `loadData`, or raw SQL.
- [ ] Property substitution uses only classified and controlled values.
- [ ] Preview SQL is generated from the exact artifact, DBMS, schema, contexts/labels, and parameters.
- [ ] Destructive DDL/DML statements and generated literals have been reviewed.
- [ ] Rollback SQL is checked to the same security standard.
- [ ] Preview files are stored in access-restricted storage, never public.
- [ ] Artifacts have retention policies and access auditing.
- [ ] Log levels suit production; debug/trace are not left enabled indefinitely.
- [ ] Loggers never print whole datasource/configuration/environment objects.
- [ ] Command lines and shell traces do not expose secrets.
- [ ] CI/CD masking is tested; never rely on masking as the sole defense.
- [ ] Runtime/migration credentials are separated or appropriately scoped.
- [ ] Secret rotation and incident response procedures exist.
- [ ] Post-deployment outputs are verified and temporary files are cleaned up per policy.

## 17. Common Mistakes

| Mistake | Risk | Remediation |
|---|---|---|
| Passing passwords with `--password` | Exposed in history/processes/logs | Use secret injection or protected config files |
| Committing defaults files with credentials | Secrets persist in Git history and clones | Move secrets to secret manager; revoke exposed credentials |
| Printing entire environment while debugging | Exposes multiple secret variables at once | Log only allowlisted fields |
| Leaving DEBUG/TRACE enabled long-term | Excess data logged and higher cost | Scope duration/scope and inspect output |
| Assuming preview SQL is non-sensitive | Leaks literals or migration data | Review and classify preview files |
| Uploading previews to public artifacts | Out-of-scope users can read SQL | Private store, restricted permissions, retention |
| Putting tokens in changelog parameters | Values can appear in SQL/logs | Never use changelogs as secret stores |
| Relying solely on CI masking | Encoding/exceptions can bypass masks | Prevent secrets from entering output at the source |
| Logging raw exceptions to broad channels | May contain SQL, URLs, or bind values | Normalize messages; keep details in restricted locations |
| Using production data in `loadData` | Leaks PII into repositories and previews | Use synthetic data or dedicated data pipelines |
| Retaining preview/rollback SQL indefinitely | Increases exposure window and footprint | Policy-based retention and temporary cleanup |
| Only deleting artifacts after an incident | Credentials may already have been read | Rotate/revoke secrets and trace copies |
| Skipping scans on companion CSV/SQL files | Secrets sit outside the main YAML | Scan all inputs and related artifacts |
| Sharing one superuser account for runtime and migration | Amplifies impact when credentials leak | Separate identities and apply least privilege |

## 18. Lab Exercises

### Exercise A — Inspecting Command Line and Secret Handling

In an isolated local environment:

1. Configure Liquibase using a test credential.
2. Observe command-line passing and identify where arguments may be recorded.
3. Switch to secret injection or a permissions-restricted defaults file.
4. Check console output, process diagnostics, and shell history per environment policy.
5. Confirm no secret values appear in saved outputs.

Never use production passwords for exercises and never print real values to logs for verification.

### Exercise B — Preview SQL with Literals

1. Create a changeset that `INSERT`s a dummy value.
2. Generate the update preview SQL.
3. Identify which literals appear in the file.
4. Replace with synthetic data and re-verify.
5. Store the preview in a permissions-restricted directory/store.
6. Verify the artifact is not public and has appropriate retention.

Goal: understand that preview SQL can expose contents and data from changesets.

### Exercise C — Log Levels and Redaction

1. Run Liquibase at `INFO`.
2. Enable `DEBUG` in a test environment with synthetic data.
3. Compare the volume of information emitted at both levels.
4. Inspect Spring Boot, Liquibase, and JDBC driver loggers.
5. Test filters/redaction and confirm nested exceptions do not leak values.
6. Restore log levels to production configuration.

### Exercise D — Incident Response

Simulate a test artifact containing a dummy token:

1. Restrict access to the artifact.
2. Revoke the test token.
3. Locate copies in simulated workspaces/logs/tickets.
4. Fix the pipeline so it stops printing tokens.
5. Re-run scanning and verify outputs are clean.

Goal: practice leak containment, secret rotation, and recurrence prevention.

## 19. Takeaways

Logs and preview SQL are vital evidence for reviewing and operating Liquibase, yet they can contain credentials, literals, business data, and internal metadata. **Never put secrets in changelogs, command lines, or logs; never assume preview SQL is a public artifact.** Use secret managers/injection, least privilege, appropriate log levels, output allowlists, artifact access controls, and intentional retention.

When troubleshooting is required, raise log levels temporarily and collect details in appropriately restricted storage. When generating update/rollback SQL, review contents and protect files as deployment artifacts. If a secret leaks, restrict access, rotate/revoke credentials, track down copies, and fix the root cause. Combining stable changelogs, preconditions, checksums, `DATABASECHANGELOG` history, and output controls in Spring Boot/CI/CD ensures migrations remain traceable without exposing information beyond what is needed.
