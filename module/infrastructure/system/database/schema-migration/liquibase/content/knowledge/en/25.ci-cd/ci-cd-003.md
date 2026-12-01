# Passing Environment Configuration and Secrets in a Pipeline

## 1. Purpose and Context

A CI/CD pipeline needs to know which database to connect to, which changelog to run, which schema to target, which contexts/labels to select, and which identity to authenticate with. These values vary by environment. A local database URL differs from staging and production; schemas may differ; and the production migration account often holds distinct DDL privileges. Putting all of these into source code or passing them ad hoc on the command line risks running against the wrong database or leaking credentials.

In a Liquibase workflow, distinguish two groups of inputs:

- **Environment configuration:** values describing the target and execution settings, such as JDBC URL or target alias, schema, changelog path, contexts, labels, timeouts, and DBMS options.
- **Secrets:** database passwords, access tokens, private keys, certificate private keys, or credentials used to retrieve secrets from another system.

Configuration can reside in version-controlled files if it is non-sensitive and contains no secrets. Secrets must be supplied at runtime from a secret store or pipeline identity, scoped to least privilege and appropriate short lifetimes.

This lesson belongs to the **CI/CD** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module covers managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on passing the right configuration and secrets to the migration job, ensuring the same artifact is verified before updating each environment.

After completing this lesson, you will be able to:

1. Classify non-secret configuration vs. secrets in a pipeline.
2. Separate development, staging, and production configuration from changelogs and source code.
3. Supply credentials via a CI secret store, secret manager, or workload identity.
4. Pass parameters to Liquibase CLI and Spring Boot without writing secrets into logs.
5. Verify the target database/schema before running update.
6. Govern privileges, masking, artifacts, approvals, rotation, and secret leak incidents.

## 2. Configuration Model of a Migration Run

A Liquibase execution needs enough information to be reproducible and auditable:

| Category | Examples | Typical Source |
|---|---|---|
| Artifact | Commit, image digest, changelog root | Build pipeline/release manifest |
| Connection | JDBC URL or connection alias, driver | Environment configuration |
| Identity | Username, workload identity, certificate | Secret manager/identity provider |
| Schema scope | Default schema, catalog if supported by DBMS | Environment configuration/allowlist |
| Filters | Context, label, DBMS filter | Release configuration |
| Execution | Command, timeout, lock wait, log level | Pipeline definition |
| Verification | DBMS/version, schema state, changeset history | Preflight and postflight |

Overall flow:

~~~text
Built release artifact
          |
          v
Select environment (dev / staging / production)
          |
          +------> Load non-secret configuration
          |
          +------> Authenticate pipeline identity
                         |
                         v
                  Fetch scoped secrets
                         |
                         v
               Spawn controlled Liquibase process
                         |
                         v
             Validate / status / SQL preview
                         |
                         v
                    Approval
                         |
                         v
                      Update
                         |
                         v
              Verify + audit + cleanup
~~~

Developers should never manually type an arbitrary URL and password into a production step. The target connection must be selected by the pipeline from an approved environment, and the secret must be issued specifically for that job.

## 3. Distinguishing Configuration and Secrets

### 3.1. Non-Secret Configuration

Examples:

- Environment name: development, staging, production.
- Target alias: orders-staging or orders-production.
- Changelog root and file paths.
- Allowlisted default schema.
- Contexts/labels approved by the release owner.
- Expected DBMS type/version.
- Policy-defined lock wait and timeout durations.
- Secret reference name, not the secret value itself.

These values can still reveal internal architecture. Classify them according to organizational policy, though they do not require password-level handling if they do not grant access.

### 3.2. Secrets

Examples:

- Database passwords.
- Access tokens used to authenticate to a secret manager.
- Private keys or private certificate contents.
- Static cloud credentials.
- Artifact or deployment system tokens.
- Credentials used for proxies or tunnels.

Never place secrets inside:

- YAML/XML/JSON/SQL changelogs.
- Committed configuration files.
- Dockerfiles or image layers.
- Command-line arguments.
- Build logs, debug logs, or release notes.
- SQL previews, rollback SQL, or changeset comments.
- Test fixtures packaged into artifacts.

A key principle: the changelog describes database changes; secrets grant authority to execute those changes. These two responsibilities must be managed separately.

### 3.3. Do Not Treat Every Environment Variable as a Secret

Environment variables are merely a mechanism for passing values into a process. The variable's name, value, and read permissions determine its sensitivity. For example, DB_SCHEMA may be configuration; DB_PASSWORD is a secret. However, both can be exposed if a pipeline dumps the entire environment.

## 4. Designing Per-Environment Configuration

One way to organize non-secret configuration is in dedicated files:

~~~text
config/
  liquibase/
    common.properties
    development.properties
    staging.properties
    production.properties
db/
  changelog/
    db.changelog-master.yaml
    changes/
~~~

Example staging configuration file containing only non-secret values:

~~~properties
changelog-file=db/changelog/db.changelog-master.yaml
default-schema-name=orders
liquibase-schema-name=migration_control
liquibase-log-level=info
contexts=staging
labels=release
~~~

This example contains no URL or password. It can be stored in the repository if policy permits and its contents do not expose protected details. If URLs are considered internal sensitive information, store them in controlled environment configuration rather than a shared file.

### 4.1. One Authoritative Source per Value

Each parameter should have a single authoritative source:

| Parameter | Recommended Source |
|---|---|
| Environment name | CI/CD deployment environment |
| JDBC URL/target | Approved environment configuration |
| Database username/password | Secret store or workload identity |
| Changelog root | Built artifact |
| Default schema | Service/environment allowlist |
| Context/label | Release manifest |
| Liquibase version | Pinned dependency/toolchain |

Avoid declaring the same value in multiple places with conflicting defaults. If the pipeline, properties file, and command line all set a URL, understand the exact precedence rules of your Liquibase version and integration. An unexpected override can cause a migration to hit the wrong database.

### 4.2. Separating Shared and Environment-Specific Configuration

Shared settings such as the changelog root or log level can be reused. JDBC URLs, schemas, credentials, and contexts vary by environment. Separating them prevents copying an entire file and accidentally leaving a production URL inside staging configuration.

Never create a production properties file containing a password and commit it under the excuse that the repository is private. Git history, clones, caches, and forks can retain copies even after the file is deleted.

## 5. Managing Multiple Environments Without Editing the Changelog

A changelog should describe schema changes applicable across environments. Connection settings and environment parameters are supplied at runtime.

Example non-sensitive property usage:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-orders
      author: orders-team
      changes:
        - createTable:
            schemaName: ${app.schema}
            tableName: orders
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

The pipeline can supply app.schema per environment if property substitution is supported by the Liquibase configuration in use. Schema names must come from an approved allowlist; never accept arbitrary identifiers from user requests or branch names.

Never maintain separate changelogs containing passwords for each environment. Nor should you hardcode a production URL inside a changelog file. The JDBC URL defines the database connection; a schema property defines the object namespace within that connection. Those serve two different purposes.

### 5.1. Contexts and Labels Are Not Secrets

Contexts and labels select groups of changesets by environment or phase. They are not a credential protection mechanism, nor do they isolate DATABASECHANGELOG history automatically.

If a changeset carries a production context, selecting that context only determines whether the changeset is eligible to run under the active configuration; it does not authenticate whether the caller holds production authority. Access control must be enforced by CI/CD environments, identities, and database grants.

### 5.2. Never Put Secrets into Property Substitution

Liquibase property substitution can interpolate values directly into generated SQL. If a property holds a password, token, or personal data, that value can leak into SQL previews, logs, or exceptions. Use properties only for classified, necessary configuration—never use the changelog as a secret store.

## 6. Secret Sources for Pipelines

### 6.1. Built-in CI/CD Secret Store

Many CI/CD platforms scope secrets by repository, project, environment, or deployment. You should:

- Separate development, staging, and production secrets.
- Provide production secrets only to jobs bound to the production environment.
- Restrict who can edit workflows and who can approve deployments.
- Never allow forks or untrusted pull requests to access production secrets.
- Mask values in logs, while still preventing secrets from being printed at the source.
- Revoke secrets when the job completes if the platform supports ephemeral credentials.

Built-in secret stores work well for moderate-scale workflows. For organizations managing many systems, a centralized secret manager handles rotation, auditing, and policy enforcement better.

### 6.2. Centralized Secret Manager

A pipeline can authenticate to a secret manager and fetch credentials scoped to the target environment. Restrict:

- Which job identities are authorized to read which secrets.
- Which secret paths/projects/environments are accessible.
- Token and credential lifetimes.
- Audited operations.
- Revocation procedures if a runner or job is compromised.

Never use a single omnipotent token capable of reading every secret across the organization for all pipelines.

### 6.3. Workload Identity and OIDC

If the platform supports OIDC federation or workload identity, a job can prove its identity to a cloud provider or secret manager without storing long-lived cloud access keys in CI. The provider validates tokens based on configured issuer, audience, repository/project, branch, environment, or custom claims.

Principles:

1. Constrain issuer and audience strictly to the provider.
2. Allow only trusted repositories/projects and branches/environments.
3. Grant read access only to the exact required secret or database credential.
4. Use short-lived tokens.
5. Audit identity claims and access events.

OIDC does not grant database permissions on its own. After authentication, policy still determines which secrets the job can read or which database identity it receives.

### 6.4. Short-Lived Credentials and Certificates

When supported by the DBMS and platform, prefer short-lived tokens or certificates over static passwords. When using TLS:

- Verify the server certificate and hostname.
- Protect private keys.
- Monitor certificate expiration.
- Maintain a rotation workflow prior to expiration.
- Never disable certificate validation to work around connection errors.

Do not assume every JDBC driver or DBMS supports identical token or certificate mechanisms. Check documentation and test with the exact driver/version.

## 7. Passing Secrets to the Liquibase CLI

The Liquibase CLI can accept configuration from defaults files, environment variables, command options, or supported integrations. Variable names, mappings, and precedence depend on the CLI version. Pin the version and verify the documentation or liquibase --help for the active toolchain.

### 7.1. Avoid Passwords on the Command Line

Do not do this:

~~~bash
liquibase --url=jdbc:postgresql://db-host:5432/orders \
  --username=orders_admin \
  --password=real-password \
  update
~~~

Passwords passed directly on the command line can appear in shell history, process lists, command echoes, or runner logs. Do not concatenate secrets into command strings assuming CI masking will catch every occurrence.

### 7.2. Use Liquibase-Supported Environment Variables

Conceptual example for a CLI supporting the corresponding environment variable convention:

~~~bash
export LIQUIBASE_COMMAND_URL="$DB_JDBC_URL"
export LIQUIBASE_COMMAND_USERNAME="$DB_MIGRATION_USERNAME"
export LIQUIBASE_COMMAND_PASSWORD="$DB_MIGRATION_PASSWORD"

liquibase --defaults-file=config/liquibase/staging.properties validate
liquibase --defaults-file=config/liquibase/staging.properties status --verbose
liquibase --defaults-file=config/liquibase/staging.properties update
~~~

The variable names in this example must be verified against your specific Liquibase CLI version. Never assume an older CLI or internal wrapper honors the same convention. Never enable shell tracing around secret-handling blocks, and never print the environment for debugging.

After the process finishes, clear or unset variables within the job scope if runners reuse processes or workspaces. Environment variables can still be read by sufficiently privileged processes or users on the same host; harden runners and restrict host access.

### 7.3. Temporary Defaults Files

Some pipelines must generate a temporary properties file to pass configuration. When doing so:

- Create it inside a job-isolated temporary workspace.
- Restrict read permissions strictly to the user executing the migration.
- Never print its contents to stdout.
- Never upload the file as an artifact.
- Never store the file in a cache.
- Delete it upon completion, even when the job fails.
- Ensure shell tracing does not print expanded contents.

Properties files may require escaping for special characters such as colons, equals signs, or backslashes. Use a tested file-generation helper rather than ad hoc string concatenation; prefer environment variable integration when supported by the CLI.

### 7.4. Avoid Uncontrolled Mixing of Configuration Sources

If the URL sits in a defaults file while username/password come from environment variables, verify that Liquibase actually picks up the intended values. Before running update, log the target alias and verify database identity without printing secrets. Guard against empty environment variables causing the tool to silently fall back to defaults.

## 8. Passing Configuration to Spring Boot

For migrations executed during Spring Boot startup, Liquibase normally uses the application's configured datasource unless the project defines a separate bean/datasource. Configuration can be externalized:

~~~yaml
spring:
  datasource:
    url: ${DB_JDBC_URL}
    username: ${DB_RUNTIME_USERNAME}
    password: ${DB_RUNTIME_PASSWORD}
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    default-schema: ${DB_DEFAULT_SCHEMA}
    liquibase-schema: ${LIQUIBASE_METADATA_SCHEMA}
~~~

Placeholders resolve from environment variables or configured Spring config sources. Never write literal secrets into committed YAML files. When using a separate migration job, the runtime application typically disables Liquibase auto-run via controlled profile configuration, leaving schema updates to the dedicated job.

### 8.1. Runtime Datasource vs. Migration Datasource

In production, the runtime user usually needs only business DML privileges; the migration user needs DDL privileges plus access to history/lock tables. Datasources can be separated:

| Datasource | Principal | Purpose |
|---|---|---|
| Runtime | orders_runtime | Query and write business data |
| Migration | orders_migrator | Run Liquibase and update metadata |

When defining a dedicated migration datasource in Spring, wire the bean using explicit qualifiers and confirm auto-configuration does not instantiate an unintended second Liquibase runner. With a separate CI/CD job, migration credentials are provided solely to the job and never packaged into the application image.

### 8.2. Do Not Confuse Spring Properties with Liquibase Properties

spring.datasource.* configures the application datasource. spring.liquibase.* configures the Liquibase integration. When using multiple datasources or custom beans, the active connection target may differ from default settings. Verify bean wiring and targets in a test environment before running against production.

## 9. Example Pipeline with GitHub Actions

The following example illustrates binding environment secrets to a migration job. Secret names are illustrative; create them in the appropriate environment and restrict who can modify workflows.

~~~yaml
name: database-migration

on:
  workflow_dispatch:

jobs:
  migrate:
    runs-on: ubuntu-latest
    environment: staging
    permissions:
      contents: read
    env:
      LIQUIBASE_COMMAND_URL: ${{ secrets.DB_JDBC_URL }}
      LIQUIBASE_COMMAND_USERNAME: ${{ secrets.DB_MIGRATION_USERNAME }}
      LIQUIBASE_COMMAND_PASSWORD: ${{ secrets.DB_MIGRATION_PASSWORD }}
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Validate changelog
        run: liquibase --defaults-file=config/liquibase/staging.properties validate

      - name: Check pending changesets
        run: liquibase --defaults-file=config/liquibase/staging.properties status --verbose

      - name: Apply migration
        run: liquibase --defaults-file=config/liquibase/staging.properties update
~~~

This is an illustrative example, not a production-complete workflow for every repository. In production, pin actions to reviewed commit SHAs, install pinned Liquibase/JDBC drivers, verify environment variable names for your CLI version, and require approvals on environments. Never interpolate secrets into run expressions or echo commands. For production, add an SQL preview review gate and post-update verification.

### 9.1. Separating Jobs by Environment

You can define distinct staging and production jobs with separate environments:

- Staging receives staging secrets and the staging URL.
- Production receives production secrets after approval.
- Both jobs use the exact same release artifact and changelog.
- Staging jobs must have zero access to production secrets.

Never use one shared DB_PASSWORD variable across all environments when the platform supports scoped secrets. Separating secret scopes improves auditability and lowers the risk of a misconfigured job receiving elevated credentials.

### 9.2. Never Grant Secrets to Untrusted Pull Requests

Pull requests from forks or untrusted branches can alter workflows or scripts to exfiltrate secrets. Never supply production secrets to builds or tests running on unreviewed code. Separate secret-free CI validation from deployment jobs that hold database access.

## 10. Example Pipeline with GitLab CI

Conceptual example:

~~~yaml
stages:
  - validate
  - migrate

liquibase_validate:
  stage: validate
  image: liquibase/liquibase:latest
  script:
    - liquibase --defaults-file=config/liquibase/staging.properties validate
  rules:
    - if: '$CI_COMMIT_BRANCH'

liquibase_migrate_staging:
  stage: migrate
  image: liquibase/liquibase:latest
  environment:
    name: staging
  script:
    - liquibase --defaults-file=config/liquibase/staging.properties status --verbose
    - liquibase --defaults-file=config/liquibase/staging.properties update
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
~~~

In real configurations, connection variables must be defined as masked/protected CI/CD variables scoped to appropriate environments and branches. The latest image tag here is illustrative only; production must pin a verified Liquibase version or image digest. Never assume masking alone prevents all forms of secret leakage.

## 11. Verifying the Right Target Before Running Update

A pipeline can hold valid credentials yet connect to the wrong database. Therefore, verify target identity prior to executing DDL.

### 11.1. Database-Side Verification

PostgreSQL example:

~~~sql
SELECT
    current_database() AS database_name,
    current_user AS database_user,
    current_schema() AS current_schema;
~~~

Compare the output against the environment manifest or target alias. Never log credentials; database name and user may appear in internal logs if policy permits, while full URLs and network topology should be classified appropriately.

For other DBMSs, use their equivalent functions or catalog views. Never run PostgreSQL-specific SQL blindly across all databases.

### 11.2. Allowlist Verification

Before running update, verify:

- The selected environment is an approved environment.
- The target alias exists in the service's allowlist.
- The JDBC host/database matches the target alias.
- The schema appears in the allowed list.
- The DBMS/version matches the release expectation.
- The migration username matches the environment's principal.
- The changelog root and contexts/labels are correct.

If any value is missing or inconsistent, fail the pipeline. Never silently fall back to a default URL or a local database.

### 11.3. Avoid Injecting Arbitrary Identifiers into Changelogs

Schema, table, and catalog names are SQL identifiers, not regular bind values. If property substitution is used for identifiers, accept values strictly from an allowlist or validate them against strict naming rules. Never take a schema name straight from user input or a branch name and interpolate it into SQL.

## 12. Database Privileges and Least Privilege

Migration pipelines require DDL privileges, but they do not necessarily require server-wide administrative authority.

| Principal | Recommended Privileges |
|---|---|
| DB-less CI validate | No database credentials needed |
| CI status/preview | Metadata read privileges as required if the command connects |
| Migration principal | Required DDL/DML within the service's schemas plus Liquibase metadata privileges |
| Runtime principal | Business DML privileges needed by the app, no routine DDL privileges |
| DBA/break-glass | Elevated administrative privileges under approval and audit controls |

Certain changesets may require elevated privileges to create extensions, roles, tablespaces, or database-level objects. Separate privileged provisioning into a controlled DBA step if the migration user does not routinely need those privileges.

Never share a single superuser credential across all services and all environments. If one pipeline is compromised, the credential's blast radius determines the impact.

## 13. Secret Masking and Log Hygiene

CI/CD masking redacts secret values when they appear verbatim in logs, but it is not a complete defense. Secrets can be encoded, concatenated, truncated, or echoed inside exceptions in ways that bypass masking.

Rules to follow:

- Never echo secrets to confirm they were received.
- Never run env, printenv, or dump the full configuration.
- Never enable shell tracing around secret-handling steps.
- Never pass passwords on the command line.
- Never log raw datasource objects or full Liquibase properties dumps.
- Never print SQL previews containing sensitive literals to public consoles.
- Keep debug/trace logging minimal and time-bound.
- Restrict who can view CI logs and artifacts.

### 13.1. What to Log for Auditing

Safe to log:

- Release ID/commit.
- Target alias and environment.
- Liquibase version.
- Changelog path.
- Non-secret contexts/labels.
- Changeset IDs and statuses.
- Start/end timestamps and outcome.
- Artifact digest and approval reference.

Avoid logging:

- Passwords, tokens, or private keys.
- Full environment dumps.
- JDBC URLs containing credentials.
- Bind values or customer records.
- Full SQL previews in broadly accessible logs.

### 13.2. Protecting SQL Previews and Rollback SQL

SQL previews may contain literals from insert/update/loadData or substituted properties. Store them in an access-controlled artifact store with encryption, auditing, and retention policies. If only review proof is needed, archive the hash, metadata, and approval reference rather than leaving raw SQL in an open store.

Rollback SQL can contain recovery data or destructive statements. Apply the same security controls as update SQL.

## 14. Secret Lifecycle Management

### 14.1. Provisioning

Create dedicated credentials for migration pipelines per environment and service. Document owner, scope, target database, privileges, and expiration. Whenever possible, issue short-lived credentials dynamically per job run.

### 14.2. Usage

Provide secrets only to steps that genuinely require them. For example, changelog lint/parse needs no database credentials; validate/status/preview may need connectivity depending on command and config; update needs execution privileges. Splitting jobs reduces how long secrets stay resident on a runner.

### 14.3. Rotation

When rotating a password:

1. Provision the new credential or update the principal per DBMS procedure.
2. Update the secret store.
3. Verify that new jobs connect cleanly in a safe check.
4. Revoke the old credential after all consumers have migrated.
5. Monitor for authentication failures after rotation.

Never rotate a production secret right before a critical migration without verifying jobs, runners, and connection pools against the new credential.

### 14.4. Revocation and Cleanup

After a job completes:

- Terminate the Liquibase process.
- Delete temporary secret-bearing files per policy.
- Revoke short-lived tokens if supported by the platform.
- Never cache credentials.
- Clean up temporary workspaces.
- Retain secret-free audit metadata.

Shared runners must be scrubbed between jobs; never assume job termination alone clears all temporary files and environment state.

## 15. Managing Multiple Databases or Tenants

If a release updates multiple databases, each target requires its own configuration and secret scope:

| Target | Configuration | Secret/Identity | History |
|---|---|---|---|
| orders-staging | Staging URL/schema | Staging migration identity | Staging DATABASECHANGELOG |
| orders-production | Production URL/schema | Production migration identity | Production DATABASECHANGELOG |
| billing-production | Billing URL/schema | Billing migration identity | Billing DATABASECHANGELOG |

Never use one credential holding privileges across all databases when services can be isolated. Never assume a successful update on database A implies database B was updated.

### 15.1. Tenant Schemas

For schema-per-tenant architectures, pipelines may iterate the same changelog across tenants. Define:

- Which tenants are authorized for migration in the batch.
- Schema names from an authoritative registry/allowlist.
- Per-tenant history and lock scope.
- Credentials scoped properly to the tenant.
- Per-tenant checkpoints and results.
- Concurrency limits and error resumption behavior.

Never share a single DATABASECHANGELOG across independent tenants if each tenant tracks independent progress; changesets recorded in a shared history table will be skipped for subsequent tenants.

### 15.2. Partial Failures

If tenants A and B succeed while C fails:

- Persist status independently per tenant.
- Do not blindly re-run against A and B.
- Inspect C's history and objects before retrying.
- Determine whether the application tolerates mixed schema states or whether traffic must pause.
- Resume from the exact per-tenant checkpoint.

## 16. Pre-Migration Configuration Checks

A preflight pipeline should verify:

1. The artifact and changelog root exist.
2. Liquibase and JDBC driver versions match expectations.
3. The selected environment is valid.
4. The URL/target alias is non-empty and allowlisted.
5. Secrets are populated without being printed.
6. Connection succeeds against the right database and user.
7. The target schema exists or has an explicit provisioning step.
8. Contexts/labels match the release.
9. DATABASECHANGELOG and DATABASECHANGELOGLOCK sit in the right scope.
10. The migration principal holds required privileges.

After preflight:

~~~bash
liquibase --defaults-file=config/liquibase/staging.properties validate
liquibase --defaults-file=config/liquibase/staging.properties status --verbose
liquibase --defaults-file=config/liquibase/staging.properties update-sql
~~~

The SQL preview subcommand may be update-sql or updateSQL depending on your CLI version. Use the pinned CLI syntax. Validate checks the changelog within the tool's capabilities; status reveals pending changesets; preview shows the planned SQL. None of these steps independently guarantees zero locking or data correctness in production.

## 17. Keeping Configuration Identical Between Preview and Update

A common mistake is reviewing an SQL preview generated with one URL/schema/context and running update with another set of variables. To prevent this:

- Produce an immutable release manifest for the run.
- Bind target alias, environment, DBMS/version, and schema.
- Bind artifact digest and Liquibase version.
- Bind contexts/labels and non-secret parameters.
- Record the hash of the SQL preview if archived.
- After approval, run with the exact reviewed artifact and configuration.

Secrets may be freshly issued at job runtime, provided the identity and permissions match the approved scope. If target, parameters, or artifact change, require a new review.

## 18. Troubleshooting Configuration and Secret Incidents

### 18.1. Wrong Environment or Wrong Database Target

1. Halt the pipeline and downstream steps.
2. Identify the actual target via connection/audit logs and database catalogs.
3. Determine which changesets executed.
4. Assess impact and application compatibility.
5. Do not manually delete history rows to re-run.
6. Execute a forward-fix or restore plan based on actual state.
7. Harden allowlists and preflight checks to prevent recurrence.

### 18.2. Authentication Failure After Rotation

- Confirm the job fetched the new secret version.
- Verify username, endpoint, and principal grants.
- Confirm the secret has not expired or been revoked.
- Verify the runner is not using stale caches or configs.
- Never print passwords into logs to compare them.

### 18.3. Secret Exposed in Logs or Artifacts

1. Restrict read permissions on logs/artifacts and halt distribution.
2. Identify secret type, scope, and all copies.
3. Rotate or revoke the compromised credential.
4. Review database, CI/CD, and secret manager audit logs.
5. Purge or remediate copies per retention/incident policy.
6. Fix the pipeline, logger, or changelog causing the leak.
7. Re-test to verify outputs no longer expose secrets.

Deleting a single console line is insufficient if the secret already propagated to artifacts, log aggregators, backups, or tickets.

## 19. Hands-On Exercises

### Exercise A — Separating Configuration and Secrets

1. Create a staging properties file containing only the changelog path, schema, and context.
2. Store the JDBC URL, username, and password in your test environment's secret/configuration store.
3. Supply those values to the Liquibase CLI via the mechanism supported by your version.
4. Run validate and status.
5. Confirm console output prints no secrets.
6. Point staging to a second lab database and verify preflight identifies the exact target.

Goal: configuration varies by environment while the changelog stays unchanged.

### Exercise B — Passing Secrets in CI

1. Create a staging CI environment and secrets dedicated to the lab database.
2. Bind secrets to the migration job as environment variables.
3. Do not echo variables or enable shell tracing.
4. Run validate, status, and update on the lab database.
5. Inspect logs/artifacts to verify no credentials appear.
6. Define a simulated production environment and confirm the staging job cannot read its secrets.

Goal: understand secret scoping and per-environment access controls.

### Exercise C — Approval and Artifacts

1. Generate an SQL preview from the changelog.
2. Store the preview in a restricted test artifact store.
3. Review the contents and record the hash.
4. Approve the exact artifact digest.
5. Run update with the identical changelog, parameters, and target.
6. Verify the schema and record the release manifest.

Goal: ensure reviewed SQL matches deployed SQL.

### Exercise D — Rotation

1. Create a new test migration credential.
2. Update the secret store.
3. Run preflight with the new credential.
4. Revoke the old credential.
5. Confirm jobs no longer reference the old secret.

Goal: practice rotation without leaking secret values into logs.

## 20. Pre-Migration Pipeline Checklist

- [ ] Environment is selected from an approved deployment configuration.
- [ ] JDBC target/alias, DBMS, and schema match the environment.
- [ ] Non-secret configuration is separated from credentials.
- [ ] Secrets live in a CI secret store/secret manager, never in the repository.
- [ ] Production secrets are supplied only to authorized jobs/environments.
- [ ] Untrusted pull requests or branches cannot access production secrets.
- [ ] Workload identity/OIDC or short-lived credentials are used where supported.
- [ ] Passwords are never passed directly on the command line.
- [ ] Environment variable names and precedence are verified for the Liquibase version.
- [ ] Shell tracing and full environment dumps are disabled.
- [ ] Migration principal follows least privilege and is separated from runtime principal where appropriate.
- [ ] Changelogs contain no secrets or sensitive production data.
- [ ] Schema/catalog identifiers come from an allowlist.
- [ ] Preflight verifies the exact database/user/schema before update.
- [ ] Validate/status/SQL preview run with identical artifacts and parameters.
- [ ] Preview/rollback SQL files are protected with access controls and retention rules.
- [ ] Production requires approval and produces an audit trail.
- [ ] Postflight verifies schema, data, and DATABASECHANGELOG.
- [ ] Secrets are rotated/revoked and temporary workspaces cleaned up per policy.
- [ ] Incident procedures exist for wrong target, authentication failure, and secret leaks.

## 21. Key Takeaways

A Liquibase pipeline passes two distinct categories of inputs: configuration defines the target environment and execution settings, while secrets authorize connection and execution. Keep non-secret configuration in environment configs or release manifests; obtain credentials from a properly scoped CI secret store, secret manager, or workload identity. Never place passwords inside changelogs, source control, command lines, logs, or SQL artifacts.

Before running update, verify target alias, database identity, user, schema, DBMS/version, context, and artifact. Use the exact changelog and parameters that were previewed and approved. Separate the migration principal from the runtime principal where appropriate, scope permissions per database/tenant, and manage rotation. If a secret leaks, restrict access, revoke credentials, audit copies, and eliminate the source. Combining preconditions, checksums, DATABASECHANGELOG, post-migration verification, and CI/CD approvals keeps every change traceable while safeguarding environment configuration and secrets.
