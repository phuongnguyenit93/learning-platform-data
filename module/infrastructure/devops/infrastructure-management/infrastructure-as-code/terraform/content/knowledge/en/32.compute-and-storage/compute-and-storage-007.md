# Managing Data Service Configuration Without Putting Business Data in State

Data resources such as databases, object storage, and message brokers contain two distinct categories of content: infrastructure configuration and business data. Terraform is well-suited for managing the infrastructure portion alongside operational metadata with clear declarative lifecycles. Customer records, transactions, profiles, events, and file contents should be handled by applications, migration tools, or dedicated data pipelines.

This boundary matters because Terraform state stores information the provider needs to track resources. State can retain many configured values and values read from APIs, including values marked `sensitive`. If Terraform is used to read or write business data, that content may be copied into state, plans, logs, or artifacts. A safe design lets Terraform manage data services and publish only necessary metadata, while applications and data systems manage business content.

## 1. Learning Objectives

After completing this lesson, learners can:

- Distinguish data infrastructure configuration from business data stored inside the service.
- Explain why Terraform state can store both input values and provider-returned attributes.
- Understand that `sensitive` controls display output only, and does not strip values from state or plans.
- Choose database/storage/broker attributes appropriate to manage with Terraform.
- Separate schema migrations, data migrations, and business data processing from the infrastructure lifecycle.
- Design secret references and dynamic credentials to keep secret values out of state.
- Recognize risks when using data sources to read secrets or application data.
- Use outputs solely to expose necessary endpoints, IDs, and metadata.
- Understand limitations of ephemeral values and write-only arguments when supported by providers.
- Structure CI/CD to separate infrastructure provisioning, database migrations, and application deployments.

## 2. Distinguishing Service Configuration from Business Data

### 2.1. What Is Infrastructure Configuration?

These are attributes governing how a service is created and operated, for example:

- Database engine, engine version, instance class, and storage type.
- VPC, subnet groups, security groups, and private connectivity.
- Encryption at rest, KMS keys, TLS requirements, and network exposure.
- Backup retention, maintenance windows, high availability, and deletion protection.
- Parameter groups, option groups, logging, and monitoring settings.
- Bucket policies, lifecycle policies, versioning, and replication configuration.
- Queue/broker size, retention policies, encryption, and access policies.
- Resource identifiers, endpoints, ports, ARNs, and metadata required by consumers.

These attributes typically have clear infrastructure lifecycles, can be reviewed in plans, and are managed declaratively as desired state.

### 2.2. What Is Business Data?

Business data is content stored or processed by applications within the service:

- Customer records, identity details, and contact information.
- Orders, payments, balances, transactions, and activity logs.
- File contents, images, documents, and object payloads.
- Events, messages, job payloads, and telemetry containing user data.
- Business records, data tables, and user-generated content.
- Backup contents, exports, or snapshots containing live data.

Such data must be handled by applications, database migration tools, data pipelines, or dedicated services with appropriate data controls.

### 2.3. Metadata May Be Managed Selectively

Not everything inside a database is business data. Certain metadata like database names, schema owners, role names, or migration versions may need management. However, if a provider resource stores passwords, SQL text, query results, or record contents in state, evaluate carefully before bringing it into Terraform.

Rule of thumb: Terraform can manage metadata and configuration with infrastructure lifecycles; business content and operations on data belong to specialized systems.

### 2.4. Responsibility Matrix

| Component | Example | Appropriate Tooling |
|---|---|---|
| Database infrastructure | Instance, subnet group, security group, storage | Terraform |
| Database service configuration | Parameter group, backups, encryption, maintenance | Terraform and provider resources |
| Schema migrations | Creating/altering tables, indexes, constraints | Flyway, Liquibase, Atlas, Sqitch, or app migration framework |
| Business records | Customers, orders, payments, event payloads | Applications and data services |
| Data transformation | ETL, backfills, deduplication, aggregation | Data pipelines or batch jobs |
| Secret values | Passwords, tokens, private keys | Secret manager/Vault and runtime identity |
| Service metadata | Endpoints, resource IDs, secret ARNs/references | Terraform outputs or configuration registry |

## 3. Why Can Terraform State Contain Data?

### 3.1. State Stores More Than Resource IDs

Terraform state maintains bindings between resource addresses and remote objects, and stores attributes needed to plan and manage resources. Depending on the resource/provider, state may hold:

- Configured arguments.
- Attributes read from APIs by the provider.
- Computed attributes and metadata.
- Input values assigned to resource attributes.
- Data source results.
- Root module output values.

Therefore, state is not merely a list of IDs. A resource that manages content can cause that content to be saved inside state.

### 3.2. `sensitive` Does Not Mean Unstored

```hcl
variable "database_password" {
  type      = string
  sensitive = true
}

resource "example_database_user" "application" {
  username = "orders_app"
  password = var.database_password
}
```

`sensitive = true` masks values in many CLI/UI outputs. If a provider resource takes the password as a regular argument and persists it in state, the value can still reside in state snapshots and saved plans.

Do not use the `sensitive` flag as a substitute for keeping secrets out of state. Before using a credential-managing resource, check provider documentation and schemas to learn what gets stored, what gets redacted, and whether write-only arguments are supported.

### 3.3. Data Sources Can Also Write Results into State

Data sources read data from providers during plan/apply. Read attributes can be persisted into state for Terraform to reference in subsequent runs.

Consequently, querying secret values, customer records, or business data with a data source can bring that data into state. Switching from a resource to a data source does not automatically eliminate storage risk.

### 3.4. Plans and Logs Can Also Expose Data

Saved plans, plan JSON, debug logs, CI artifacts, and `terraform show` outputs can contain sensitive values. Some commands mask values in the terminal, while files or JSON structures may retain more detail.

Never commit state, state backups, plan files, or JSON outputs to Git. Restrict artifact download permissions, retention, log access, and debugging verbosity.

## 4. Architectural Boundaries: Terraform, Migrations, and Applications

### 4.1. Terraform Manages the Service Layer

Terraform provisions and configures database services, networking, encryption, backups, parameter groups, monitoring, and access permissions. These changes can generally be reviewed ahead of time via plans.

### 4.2. Migration Tools Manage Schemas

Schema migrations create or alter database structures such as tables, indexes, constraints, stored procedures, and version metadata. Migration tools typically maintain migration history and their own ordering/transactional controls.

Run migrations after the database is ready and credentials are obtained via a secret manager. Do not use Terraform provisioners to execute SQL migrations as a side effect of resource creation.

### 4.3. Applications Manage Business Records

Applications or data pipelines handle reading/writing records, transactions, validation, retention, and data access permissions. Terraform should not import/export data tables or store records in local state.

### 4.4. Responsibility Flow

```text
Terraform configuration
        |
        v
Database service / storage / network / encryption
        |
        +----> Endpoint + resource ID + secret reference
                         |
                         v
                Application deployment
                         |
                         v
                 Runtime secret retrieval
                         |
                         v
                 Schema migration tool
                         |
                         v
                  Business data operations
```

Terraform delivers the service and connection metadata. Runtime identity fetches secrets when needed. Migration tools manage schemas; applications manage business data.

## 5. Managing Database Services with Terraform

### 5.1. Typically Appropriate Attributes

For managed databases, Terraform typically manages:

- Engine, version, and instance class.
- Storage allocation, storage type, and autoscaling limits.
- Subnet groups, security groups, and network exposure.
- Encryption keys, backup retention, and maintenance windows.
- Multi-AZ/high availability and deletion protection.
- Parameter groups and logging settings.
- Tags, monitoring, and service identifiers.

Terraform does not need to manage application records to achieve reproducible infrastructure.

### 5.2. Example: Creating RDS PostgreSQL with Service-Managed Password

The following example uses Amazon RDS's master password management feature. Terraform manages the database instance and delegates secret management to the service; no password value is passed directly in HCL.

```hcl
variable "postgres_engine_version" {
  type = string
}

variable "db_instance_class" {
  type = string
}

variable "database_kms_key_arn" {
  type = string
}

variable "database_subnet_group_name" {
  type = string
}

variable "database_security_group_id" {
  type = string
}

resource "aws_db_instance" "orders" {
  identifier                  = "orders-prod"
  engine                      = "postgres"
  engine_version              = var.postgres_engine_version
  instance_class              = var.db_instance_class
  allocated_storage           = 100
  storage_type                = "gp3"
  storage_encrypted           = true
  kms_key_id                  = var.database_kms_key_arn
  db_name                     = "orders"
  username                    = "orders_admin"
  manage_master_user_password = true
  db_subnet_group_name        = var.database_subnet_group_name
  vpc_security_group_ids      = [var.database_security_group_id]
  parameter_group_name        = aws_db_parameter_group.orders.name
  backup_retention_period     = 14
  multi_az                    = true
  deletion_protection         = true
  apply_immediately           = false

  lifecycle {
    prevent_destroy = true
  }

  tags = {
    Service     = "orders"
    Environment = "prod"
    ManagedBy   = "Terraform"
  }
}
```

In this example, `manage_master_user_password` instructs RDS to manage the master password in AWS Secrets Manager. Verify engine/version/region/provider support and required IAM permissions before use. Terraform never needs to read the secret value to provision the database.

`prevent_destroy` is a guardrail in Terraform configuration; it does not replace service deletion protection or backup/restore policies. Storage, class, version, and retention values should fit actual workloads.

### 5.3. Publishing Endpoints and Ports

The root module can expose non-secret metadata needed by consumers:

```hcl
output "database_endpoint" {
  description = "Endpoint of the orders database"
  value       = aws_db_instance.orders.address
}

output "database_port" {
  description = "Connection port of the orders database"
  value       = aws_db_instance.orders.port
}

output "database_resource_id" {
  description = "Resource ID of the orders database"
  value       = aws_db_instance.orders.resource_id
}
```

Endpoints and resource IDs may still be internal details. Share them only with authorized consumers; avoid exposing them in public outputs or uncontrolled logs.

### 5.4. Managing Parameter Groups

Parameter groups are service configuration and are suitable to manage with Terraform:

```hcl
resource "aws_db_parameter_group" "orders" {
  name   = "orders-postgres-parameters"
  family = "postgres16"

  parameter {
    name         = "log_min_duration_statement"
    value        = "1000"
    apply_method = "pending-reboot"
  }

  tags = {
    Service     = "orders"
    Environment = "prod"
  }
}
```

The family must match the chosen major engine version. Before changing parameters, evaluate reboot requirements, performance impact, and application compatibility.

### 5.5. Service Configuration Is Not Data Content

Parameters like `log_min_duration_statement`, backup retention, or encryption are operational configuration. SQL inserts/updates of customer records, importing transaction tables, or running backfills are not infrastructure configuration and belong in migration/data pipelines.

## 6. Avoiding Managing Business Data with Terraform Resources

### 6.1. Avoid Resources Storing Payloads

Some providers offer resources to create records, objects, or documents inside services. If arguments accept business payloads, Terraform may store those values in state and plans.

For example, do not use Terraform to create individual customer records, order rows, or document payloads simply because a provider offers a matching resource. Business record lifecycles rarely align with infrastructure lifecycles and require application-level transactions and validation.

### 6.2. Do Not Use Terraform to Import/Export Business Data

`terraform import` binds a remote infrastructure object into state; it is not a tool for importing table data or business files.

Do not use `local_file`, `templatefile`, `external` data sources, or provisioners to read database dumps, export customer records, or write payloads into state. Results and intermediate files can be captured in workspaces, plans, logs, or artifacts.

### 6.3. Do Not Query Application Data via Data Sources

Do not write data sources to fetch lists of customers, transactions, emails, message payloads, or personal data and pass them as inputs to other resources. Results may be persisted in state, creating extra copies of sensitive data.

If Terraform needs a service identifier attribute, read minimal metadata such as ARNs, endpoints, versions, or resource IDs via appropriate data sources.

### 6.4. Do Not Put SQL Migrations in Provisioners

Provisioners like `local-exec` and `remote-exec` create unpredictable side effects, depend on the execution environment, and lack proper lifecycle semantics for schema/data migrations.

Never use provisioners to dump/import data, run migration scripts, bulk-create business users, or update records. Use a dedicated migration pipeline with versioning, transactions, approvals, and auditing.

## 7. Managing Schema and Data Migrations Outside Terraform

### 7.1. Schema Migrations

Schema migrations evolve database structure by version. Examples:

- Creating tables or indexes.
- Adding/modifying columns and constraints.
- Changing stored procedures or views.
- Adding indexes online/concurrently when supported by the engine.
- Performing expand/contract migrations so old and new applications stay compatible.

Tools like Flyway, Liquibase, Atlas, or Sqitch manage migration files, checksums, history tables, and execution order according to each tool's capabilities.

### 7.2. Data Migrations

Backfills, deduplication, re-encryption, or cross-schema data moves need dedicated jobs/pipelines. Design for batching, checkpointing, retries, idempotency, and rollback/forward-fix capabilities.

Never embed datasets in Terraform variables or state to move data between environments.

### 7.3. Deployment Sequence

A typical workflow includes:

1. Terraform provisions or updates database infrastructure.
2. Verify endpoints, networking, encryption, backups, and monitoring.
3. Grant runtime identities and secret access permissions.
4. Run schema migrations in a controlled pipeline.
5. Deploy applications compatible with the new schema.
6. Run backfills or data migrations if needed.
7. Check health, query behavior, and data integrity.
8. Revoke temporary migration permissions if no longer needed.

For changes requiring backward compatibility, follow expand/contract: add new schema elements, deploy code supporting both, backfill, switch reads/writes, and finally drop the old schema.

### 7.4. Ownership and Rollback

The infrastructure team owns service configuration and lifecycle. Database/application teams own schema migrations and business data semantics. Define who runs migrations, who approves destructive changes, and who restores backups.

Terraform destroying or recreating a database is not a migration rollback. Backups/point-in-time recovery, schema rollbacks, and application rollbacks are distinct workflows.

## 8. Secret Values and Secret References

### 8.1. Distinguishing Values from References

A secret value is the actual password/token/private key. A secret reference is the ARN, resource ID, or path enabling a workload to retrieve the secret under its own permissions.

Terraform usually only needs to manage the reference or enable a service's secret management feature. The application retrieves the value at runtime using its granted identity.

### 8.2. Avoiding Passing Secret Values Through Terraform

Keep secret values out of:

- Committed HCL literals or `.tfvars` files.
- `-var` flags on the command line or shell history.
- `random_password` if the goal is to keep passwords completely out of state.
- `aws_secretsmanager_secret_version.secret_string` if the provider saves the secret string in state.
- `data.aws_secretsmanager_secret_version.secret_string` to pull secret values into configuration.
- Root outputs, `terraform_remote_state`, or pipeline artifacts.

`random_password` generates strong random passwords, yet the resource value is stored in Terraform state. A secret manager should be the store and distributor of actual secrets.

### 8.3. Using Managed Secrets

For services supporting self-managed master passwords, enable that feature so the service generates, stores, and rotates secrets natively. Terraform manages service configuration and secret reference metadata without reading the password.

### 8.4. Using Dynamic Credentials

Where supported by the platform, workloads can receive short-lived credentials via IAM authentication, workload identity, or Vault dynamic secrets. Credentials expire automatically and are issued per identity, reducing the need for static passwords.

Terraform can create IAM roles/policies or configure trust relationships. Runtime workloads use their identity to obtain tokens/credentials; Terraform does not need to store those credentials in state.

### 8.5. Do Not Read Secrets Just to Mark Them Sensitive

For instance, reading `SecretString` via a data source and marking the output sensitive can still place the value in state. If only an ARN is needed, read secret metadata rather than the secret version/value.

### 8.6. Rotation

Secret rotation must coordinate with connection pools and applications. When a password changes, applications must fetch the new version or refresh connections safely.

Do not feed rotated passwords back into Terraform inputs and apply just to sync state. Keep the secret manager and runtime retrieval as the source of truth for secret values.

## 9. Ephemeral Values and Write-Only Arguments

### 9.1. Purpose

Recent Terraform versions offer ephemeral values, and certain provider resources offer write-only arguments. Their goal is to pass temporary data in supported contexts without storing those values as standard attributes in state/plans.

### 9.2. Not Every Resource Supports Them

Support for ephemeral values depends on expression types, resource/provider schemas, and the Terraform version. Write-only arguments must be explicitly implemented by the provider; you cannot turn an ordinary argument into write-only simply by setting `sensitive = true`.

### 9.3. Checking Compatibility

Before using them:

- Confirm the Terraform CLI version supports the feature.
- Check provider version and resource schema for matching write-only arguments.
- Verify the value is not written into state by another resource/data source.
- Inspect plan/log behavior and ephemeral context constraints.
- Test to prove secrets do not appear in state/plan artifacts.

### 9.4. Secret Managers Are Still Necessary

Ephemeral/write-only mechanisms reduce certain storage risks in Terraform, but do not replace secret managers, IAM, TLS, auditing, or runtime controls. Values can still leak via shells, process environments, provider logs, or downstream systems if designed unsafely.

## 10. Data Sources: Read Only Needed Metadata

### 10.1. Appropriate Data Sources

Use data sources to retrieve infrastructure metadata such as:

- ARN or ID of an approved KMS key.
- VPC/subnet IDs owned by the platform team.
- Secret ARNs or metadata, without reading secret values.
- AMI IDs or service endpoints.
- Current account ID and region.

### 10.2. Data Sources Are Not Channels for Querying Business Data

Never use data sources to query rows, message payloads, customer lists, or object contents. Data source results can be saved in state and retained longer than the lifecycle of a single query.

### 10.3. Exercise Caution with the `external` Data Source

The `external` data source executes an external program and reads JSON output. Terraform uses that output as a data source result and may save it in state. Do not use `external` data sources to return secrets or business data.

External programs also run inside CI environments with elevated permissions. Treat executables, inputs, environment variables, logs, and source code as part of your supply chain.

## 11. Outputs and Sharing Data Between Root Modules

### 11.1. Exposing Minimal Metadata

Root outputs can supply endpoints, ports, resource IDs, ARNs, or secret references required by consumers. Never output passwords, customer records, or database query results.

### 11.2. `sensitive` Does Not Protect Remote State

Marking an output sensitive masks values in some interfaces, but values can still sit in state snapshots. Anyone with state read access can retrieve more data than output consumers see.

### 11.3. Choosing Publishing Channels

| Value to Share | Appropriate Channel |
|---|---|
| Database endpoint/port | Controlled outputs or configuration registry |
| Database resource ID/ARN | Outputs or service registry |
| Secret ARN/path | Metadata output or registry; value read from secret manager |
| Passwords/tokens/private keys | Secret manager/Vault via runtime identity |
| Business records | API/application/data pipeline |
| Schema migration version | Migration history table or release metadata |

When using `terraform_remote_state`, recognize that backend read permissions can expose the entire state snapshot. If a consumer only needs a single endpoint, Parameter Store or a path-scoped registry may be more appropriate.

## 12. Protecting State, Plans, and Execution Environments

### 12.1. Remote Backends

Use managed remote backends with encryption at rest, TLS, access control, locking, and versioning/backups. Never share local state through Git, chat, or public folders.

### 12.2. Least Privilege

Separate backend and provider permissions:

- Plan jobs need only state read access and required provider read permissions, plus lock permissions if required by the backend.
- Apply jobs need state write access and provider permissions to execute approved changes.
- Migration jobs need separate database permissions, without Terraform state write permissions.
- Application runtimes need only permissions to read secrets and access the database for their task.

### 12.3. Artifacts and Logs

Never commit state, plans, `terraform show -json`, database dumps, or migration outputs to repositories. Restrict artifact downloads, retention, log access, and debug verbosity.

### 12.4. Avoid Printing Sensitive Data

Avoid running `terraform output -json` on everything or dumping state for CI debugging. When inspection is required, select only non-sensitive metadata and mask any values that could leak secrets.

### 12.5. Backups and Restores

Database backups holding business data must follow data retention, encryption, residency, and access policies. Terraform state backups are a distinct artifact type that also requires protection.

Never treat state backups as database backups. Restoring a database recovers data contents; restoring Terraform state recovers infrastructure management metadata. The two workflows have different purposes and effects.

## 13. CI/CD Separating Infrastructure and Data Lifecycles

### 13.1. Infrastructure Pipeline

The Terraform pipeline should focus on:

- Formatting, validation, testing, and planning.
- Reviewing changes to database instances, networking, storage, encryption, and backups.
- Policy checks for security, availability, and tagging.
- Applying under approvals and protected identities.
- Publishing non-sensitive endpoints/IDs/secret references.

### 13.2. Database Migration Pipeline

The migration pipeline should:

- Use versioned migration files.
- Obtain database credentials via secret manager or dynamic identity.
- Verify database readiness and backup/restore strategy.
- Run migrations with minimal database privileges.
- Record migration version and outcomes.
- Have appropriate retry/rollback or forward-fix plans.

### 13.3. Application Pipeline

The application receives endpoints and secret references from deployment configuration. Runtime identity retrieves secret values when needed, connects to the database, and processes business records.

Do not pass secret values through Terraform outputs or build artifacts. Terraform does not need to run whenever a new business transaction or data batch arrives.

### 13.4. Ordering and Compatibility

The infrastructure pipeline runs before migrations; migrations run before or in compatibility phases alongside application releases. For breaking schema changes, use expand/contract and monitored rollouts.

Define dependencies and approvals across pipelines while keeping ownership separate: Terraform does not become a data transaction tool simply because it provisions the database.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Storing business records via Terraform resources | Content can enter state/plans and lifecycle becomes hard to manage | Use applications/APIs/data pipelines |
| Reading secrets via data sources then marking sensitive | Secret values may still end up in state | Read only secret references; runtime fetches values |
| Using `random_password` and persisting resource value | Password is stored in Terraform state | Use managed/dynamic secret mechanisms |
| Putting SQL migrations into provisioners | Hard-to-repeat side effects, retries, and rollbacks | Use dedicated migration tools/pipelines |
| Using `terraform import` to import data tables | Confuses resource import with business data import | Use database/data migration tooling |
| Assuming `sensitive` encrypts state | Values still reside in state/plans | Use backend encryption and access control |
| Using `external` data source to return customer data | Results can be saved into state | Call APIs in applications/data jobs |
| Outputting database passwords | Secrets spread to state and consumers | Output secret ARN/path instead of value |
| Granting database admin permissions to app runtime | Expands blast radius if app is compromised | Grant minimal role/schema permissions |
| Mixing database backups with state backups | Restoring the wrong data category | Separate runbooks and retention |

## 15. Data Service Configuration Review Workflow

1. Classify resources as infrastructure metadata, service configuration, secrets, or business data.
2. List which attributes the provider writes into state and plans.
3. Exclude business records, payloads, dumps, and query results from Terraform inputs/data sources.
4. Select appropriate resources managing databases/storage/networking/backups/encryption.
5. Use managed secrets or dynamic credentials; avoid passing secret values unless necessary.
6. Publish minimal endpoints, IDs, and secret references.
7. Verify outputs, data sources, and remote state do not leak data.
8. Review plans for replacements, destroys, storage changes, encryption, and backup behavior.
9. Run schema/data migrations using dedicated pipelines.
10. Verify runtime identity, connectivity, secret rotation, and data integrity.
11. Protect state, plans, logs, backups, and artifacts.
12. Document clear owners and runbooks for infrastructure, migrations, and business data.

## 16. Review Checklist

- [ ] Terraform manages only infrastructure and service metadata with clear declarative lifecycles.
- [ ] No customer records, transaction rows, message payloads, or file contents in HCL inputs.
- [ ] No data sources/external providers used to read business data.
- [ ] Provider/resource attributes persisted to state are understood.
- [ ] `sensitive` is not treated as a mechanism to omit or encrypt values in state.
- [ ] Database encryption, networking, backups, retention, and deletion protection are reviewed.
- [ ] Schema migrations run via separate tooling/pipelines.
- [ ] Data backfills and business data transformations run outside Terraform.
- [ ] Secret values reside in a secret manager/Vault.
- [ ] Runtimes use least-privilege identities to retrieve secrets and connect to services.
- [ ] Outputs expose only necessary endpoints, IDs, ARNs, or references.
- [ ] `terraform_remote_state` is evaluated against full-state read access.
- [ ] Ephemeral/write-only features are used only where clearly supported by CLI and providers.
- [ ] State backend enforces encryption, locking, versioning, and access policies.
- [ ] Plans/state/logs/artifacts are never committed or shared publicly.
- [ ] Database backups and Terraform state backups have separate runbooks.
- [ ] CI separates infrastructure apply, schema migrations, and application releases.
- [ ] Owners and audit trails exist for every change layer.

## 17. Self-Assessment Questions

1. How does database configuration differ from business data?
2. Why can Terraform state store values beyond resource IDs?
3. What does `sensitive = true` protect, and what does it not protect?
4. Why can data sources introduce secrets or business data into state?
5. Which database attributes are typically suitable to manage with Terraform?
6. Why should customer records or order rows not be created with Terraform?
7. How does `terraform import` differ from database data imports?
8. Why should schema migrations run in a separate pipeline?
9. How does a secret value differ from a secret reference?
10. Why should `random_password` not be treated as a way to keep secrets out of state?
11. What support prerequisites do ephemeral values and write-only arguments require?
12. How can a database endpoint be shared without sharing the password?
13. Why do database backups and Terraform state backups need separate procedures?
14. How should CI separate infrastructure, migrations, and application deployments?

Learners are ready to manage data services safely when they can use Terraform to provision and configure services, keep secrets and business records inside specialized systems, isolate schema/data migrations from state, and expose only required metadata to consumers.
