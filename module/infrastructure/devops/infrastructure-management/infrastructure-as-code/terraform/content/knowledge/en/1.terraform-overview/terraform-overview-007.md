# Recognizing Terraform's Limitations in Managing Applications and Business Data

**Chapter: Terraform Overview**

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, learners practice managing infrastructure with Terraform and HCL, from providers, resources, and modules to the plan/apply workflow and dependency graph. The module also covers protecting state, using backends and locking, detecting drift, testing changes, and integrating CI/CD for controlled infrastructure deployment. To apply those techniques properly, it is necessary to clearly identify what Terraform manages well and where its boundaries lie when work shifts to applications or business data.

Terraform is an Infrastructure as Code (IaC) tool. Operators describe the desired state of resources supported by providers; Terraform compares that description with state and target system status, plans changes, and executes them when approved. This model fits infrastructure resources with relatively clear lifecycles such as networks, virtual machines, access permissions, server clusters, managed database services, DNS, and platform configurations.

The core limitation lies at the boundary of the resource model. Terraform manages the lifecycle of objects represented through providers. It does not itself become a software build tool, application deployment system, business task orchestrator, or data governance platform. Some providers can create or configure objects at the application and database layers, but that capability does not mean Terraform is suitable for controlling every activity inside those systems.

## 1. Distinguishing Infrastructure, Applications, and Business Data

Three layers commonly coexist in a system yet have different management characteristics:

| Layer | Examples | Key Management Questions | Suitable Tools or Mechanisms |
|---|---|---|---|
| Infrastructure | VPCs, subnets, virtual machines, load balancers, Kubernetes clusters, database services | Which resources must exist, how should they be configured, and what do they depend on? | Terraform and matching providers |
| Application | Source code, build packages, release versions, processes, runtime settings | Which version is tested and deployed? How do rollouts or rollbacks happen? | CI/CD, release systems, orchestrators, and configuration tools |
| Business Data | Orders, accounts, balances, customer profiles, table schemas, retention rules | Is the data accurate, consistent, secure, and compliant with business rules? | Applications, migration tools, ETL/ELT systems, data management and backup tools |

The boundary does not always align with product boundaries. For example, a managed database is an infrastructure resource; server parameters and access policies may be platform configuration; tables, indexes, migrations, and order records belong to different layers. Classify objects by purpose and lifecycle rather than relying solely on whether they sit inside the same service.

## 2. Limitations in Managing Applications

### 2.1. Terraform Does Not Replace Software Development and Release Workflows

Terraform does not handle core software lifecycle tasks such as compiling source code, running unit tests, scanning dependencies for vulnerabilities, packaging artifacts, signing images, integration testing, or deciding which version is eligible for release. Those are responsibilities of build and CI/CD workflows.

Terraform can provision infrastructure for applications, such as Kubernetes clusters, VM groups, load balancers, registries, or container services. Some providers even let you declare deployment objects like a Kubernetes Deployment or Helm release. In such cases, Terraform manages the configuration and lifecycle of the provider-modeled object; it still does not replace full testing, release pipelines, health tracking, organization-specific rollout policies, and application incident handling.

For example, Terraform can create a Kubernetes cluster and namespaces. An application pipeline still needs to build images, test them, push them to a registry, and deploy approved versions. If Terraform also manages a Kubernetes Deployment, the operations team must agree clearly on which tool is the source of truth for manifests and image versions. Two controllers modifying the same object can create back-and-forth overwrites or continuous drift.

### 2.2. Terraform Does Not Fully Manage Application Runtime State

A running application has states that change continuously: request counts, queues, user sessions, processes, caches, connections, errors, and resource consumption. These are runtime states. Terraform does not continuously monitor and adjust these states like a runtime controller.

Terraform can set certain platform settings, such as minimum node counts, autoscaling policies, or service configurations. However, reacting to instantaneous load, checking readiness, routing traffic, handling retries, circuit breaking, and self-healing processes belong to orchestrators, application platforms, and observability systems. Re-running plan/apply is not a runtime incident response mechanism.

### 2.3. Runtime Configuration and Secrets Require Separate Lifecycles

Terraform can create secrets in a secret management service, create policies granting applications access to secrets, or configure references to secrets. This is useful for setting up initial infrastructure and access permissions.

However, configurations read by applications at startup, configuration changes without redeployment, credential rotation, issuing short-lived secrets, and revoking active secrets typically require dedicated mechanisms such as secret managers, runtime configuration systems, or workload identity. Placing secret values directly into Terraform configurations can expose those values in state, logs, or intermediate pipeline data.

Terraform's `sensitive` attribute helps mask some values in CLI output and UI displays, but does not remove them from state. Therefore, protect the state backend, restrict read access, encrypt stored data, manage versioning, and avoid passing secrets through unnecessary places. Whenever possible, let a secret management service generate and store the value while Terraform only configures the necessary permissions or references.

## 3. Limitations in Managing Databases and Business Data

### 3.1. Provisioning a Database Service Differs from Managing Its Internal Contents

Terraform is well suited for creating a managed database service and configuring provider-supported infrastructure attributes, such as:

- Engine type, version, and resource sizing.
- Networks, subnets, security groups, and access rules.
- Storage encryption, backup settings, or maintenance windows if supported by the provider API.
- Server parameters, monitoring, and integration with a secret manager.

These capabilities create consistent database environments across development, staging, and production. However, creating a PostgreSQL instance does not mean Terraform manages the entire application data system.

Table schemas, migrations, data constraints, query indexes, stored procedures, schema-level permissions, and compatibility across application versions have their own lifecycles. A provider may support certain in-database objects, yet coverage and behavior depend on the provider, versions, APIs, and database engine requirements. For schema changes tied to application versions, dedicated migration tools are generally better because they support migration ordering, execution history, validation, and intentional rollback or remediation flows.

### 3.2. Business Data Is Not an Infrastructure Resource

Records such as orders, payments, balances, customer profiles, and transaction events are data with business value. They are frequently created and modified by applications or data pipelines. They do not have a declarative lifecycle like a subnet or a server instance.

Terraform is not suitable for inserting, editing, deleting, or synchronizing individual business records. Those operations require understanding business rules, validity, uniqueness, transaction ordering, consistency, and actor permissions. An infrastructure configuration change can be planned and applied toward a desired state; a business data change usually requires per-record or transactional validation, partial-failure handling, and audit trails.

Tasks such as initial data seeding, ETL/ELT, data cleansing, reconciliation, classification, time-based retention, deletion on demand, and data quality checks should be implemented using applications, data jobs, or specialized tools. Terraform can create the buckets, databases, roles, queues, and permissions those workflows need, but should not be used as an engine to execute business rules.

### 3.3. Data Sources Are Not Data Synchronization Tools

A data source in Terraform reads information from external systems during planning or configuration evaluation. For example, a data source can look up information about an existing network, image, or service to pass as input to another resource.

Being able to read data does not mean Terraform takes responsibility for synchronizing or guaranteeing the correctness of that data. Data sources typically do not establish lifecycle ownership over the read object. If source data changes, the read result may change on the next plan run; this is not equivalent to a data pipeline with checkpoints, dead-letter handling, ordering guarantees, or quality checks.

### 3.4. Be Cautious with SQL, Provisioners, and External Commands

You may encounter configurations using provisioners like `local-exec` or `remote-exec` to run SQL, invoke scripts, install software, or execute a deployment step. While this can solve a narrow bootstrap situation, it frequently creates several problems:

- Terraform struggles to know the exact state left behind by an external command if it partially executes or is interrupted.
- Commands may not be idempotent: re-running them can create duplicate records, apply migrations repeatedly, or trigger unintended effects.
- Command outputs and errors are not necessarily modeled as resource attributes for Terraform to plan accurately.
- Credentials can leak through environment variables, logs, command lines, or state.
- Relying on the pipeline runner machine reduces reproducibility and complicates handling partial failures.

For schema changes, use a migration tool and a controlled pipeline step. For business data, use jobs or applications with validation, result logging, and appropriate recovery mechanisms. Only use provisioners for small initialization tasks with a clear rationale, safe idempotency, and no better dedicated provider mechanism.

## 4. Limitations Imposed by Providers, State, and the Execution Model

### 4.1. Terraform Only Manages What Providers Model

A provider is the layer connecting Terraform to a platform or service API. Providers define resources, data sources, attributes, update rules, and how state is read from the API. If an API does not expose a capability, the provider has not implemented it, or the installed version does not support it, Terraform may not be able to manage the object as desired.

Even when a matching resource exists, behavior still depends on the target API. Some attributes update in place; others force resource replacement. Some APIs exhibit eventual consistency delays, rate limits, or return errors after applying partial changes. Therefore, read provider documentation and test plans in an appropriate environment before applying to production.

### 4.2. State Is a Resource Management Record, Not a Business Database

Terraform state links resource addresses in configuration to real object identifiers and stores attributes needed for planning. State helps Terraform know which resources are managed by the configuration, but it is not a transactional datastore, business log, or complete system backup.

State can contain sensitive values returned by providers or supplied by configuration. Remote backends, encryption, least-privilege access, versioning, and state locking help protect and coordinate operations. State locking prevents concurrent writes to the same state on locking-capable backends; it does not lock application transactions and does not prevent users from modifying data inside a database.

Do not place record lists, customer contents, balances, or transaction data into Terraform outputs or resources just to store them in state. Doing so misuses state, expands sensitive data exposure, and makes plan/apply unpredictable.

### 4.3. Plan/Apply Is Not an Atomic Transaction Across Multiple Systems

Terraform builds a dependency graph to determine creation, update, and deletion order for resources. The graph orders operations based on references between resources; the `depends_on` attribute can add a dependency relationship when needed.

However, a single apply can execute many independent API calls. If one operation fails after earlier ones succeeded, the system may be left in a partially modified state. Terraform updates state according to results reported by providers, and subsequent runs must re-read and evaluate a new plan. This workflow does not provide ACID transactions spanning multiple services, does not guarantee full rollback, and does not understand the business semantics of individual steps.

Accordingly, do not bundle an application release workflow, data migration, and infrastructure change into a single Terraform command sequence assuming the whole chain can roll back like a transaction. Split the workflow into stages with explicit conditions, checks, and recovery points.

### 4.4. Drift Detection Does Not Replace Operational Monitoring

Drift occurs when actual resource state differs from configuration or state tracked by Terraform—for instance, an operator edits a security group directly in the console. A plan can detect some differences when refreshing information from providers. However, Terraform does not automatically detect all operational problems: failed requests, corrupt data, slow queries, backed-up queues, or application errors may not alter resource attributes managed by providers.

Use periodic Terraform plans to check infrastructure drift. Combine them with metrics, logs, traces, health checks, alerts, and data validation to observe application and business behavior. Each type of state needs an appropriate monitoring mechanism.

## 5. Decision Matrix: Where Should Terraform Be Used?

| Task | Suitability | Recommended Approach |
|---|---|---|
| Creating networks, VMs, load balancers, and access permissions | Highly suitable | Declare with resources and modules; inspect plan before apply |
| Creating managed database services and infrastructure settings | Highly suitable | Use providers; manage backups, encryption, and networking per service capabilities |
| Creating secret stores, policies, and workload identities | Suitable | Let a secret manager handle secret values and lifecycle |
| Declaring certain Kubernetes or Helm objects | Conditionally suitable | Agree on a single source of truth with deployment pipelines; check ownership conflicts |
| Building, testing, packaging, and releasing applications | Not primary role | Use CI/CD and release systems |
| Health monitoring, runtime rollouts, and incident handling | Not suitable | Use orchestrators, observability, and operational runbooks |
| Database schema migrations | Usually not suitable | Use migration tools tied to application versions |
| Inserting, updating, deleting, and reconciling business records | Not suitable | Use applications or data pipelines with validation and auditing |
| ETL/ELT, data quality, and data retention | Not suitable | Use data processing and governance platforms |
| Data backup and restoration | Infrastructure settings only | Use backup services and tested restore procedures |

"Conditionally suitable" means the provider can model the object, but the team must explicitly decide which tool owns the object and is responsible for subsequent changes. If two tools manage the same attribute, changes from one can be overwritten by the other.

## 6. Example: Deploying an Order Service

Suppose an order system uses an API running on Kubernetes and a managed PostgreSQL database. Work can be divided as follows:

1. **Terraform** creates networks, the Kubernetes cluster, namespaces, the PostgreSQL service, access rules, backup policies, secret stores, and workload permissions.
2. **Application CI/CD** tests source code, builds images, scans images, pushes images to a registry, and deploys the approved API version.
3. **Migration tool** checks the current schema version and applies migrations compatible with the new application version.
4. **Application and data pipelines** create, update, validate, and reconcile orders according to business rules.
5. **Observability and data operations** track API latency, errors, database capacity, slow queries, backups, and data quality.

An illustrative Terraform configuration might manage the database service layer as follows. This example uses the AWS provider and requires adding networking, subnet group, engine version, policies, and variables appropriate for the actual environment before use:

~~~hcl
resource "aws_db_instance" "orders" {
  identifier                  = "orders-prod"
  engine                      = "postgres"
  instance_class              = "db.t4g.medium"
  allocated_storage           = 100
  storage_encrypted           = true
  manage_master_user_password = true
  username                    = "orders_admin"
}
~~~

The resource above describes a database service and several foundational settings. It does not define the `orders` table, transfer order data, verify whether an order is valid, or replace the migration workflow. Those steps require dedicated tools and access controls.

If an apply needs to change the instance class or an attribute that forces database replacement, operators must read the plan carefully. For valuable data, verify backup policies, restore capability, downtime impact, and cutover plans before approving the change. Do not assume Terraform will automatically preserve all data simply because the resource keeps the same name or identifier.

## 7. Designing Safe Boundaries in CI/CD Workflows

A practical pipeline can be organized into these stages:

1. **Infrastructure changes:** run `fmt` and `validate`, generate a plan, save the plan for review, inspect permissions and replacement/deletion impacts, then apply upon approval.
2. **Release preparation:** build and test artifacts; verify application version compatibility with infrastructure and schemas.
3. **Migration:** verify pre-run conditions, confirm backups or recovery options, apply migrations with a dedicated tool, and record execution history.
4. **Application deployment:** release via rollout strategy, verify health/readiness checks, and monitor post-deployment errors.
5. **Data and operational verification:** check technical metrics, perform necessary data reconciliation, and monitor alerts.

Not every system requires five strictly separate stages, but every change must have an owner, execution preconditions, and a proper recovery path. For instance, backward-compatible schema expansion migrations can run before deploying a new application version; dropping old columns may need to wait until no running application version uses those columns.

Before bringing an object into Terraform, ask yourself:

- Is this object a foundational resource with a clear declarative lifecycle?
- Does the provider fully support the attributes and behaviors to be managed?
- Could attribute changes cause replacement, data loss, or service disruption?
- What secrets or sensitive data might state store?
- Is there a specialized tool better suited for application, schema, or data lifecycles?
- Which tool is the single source of truth for the object and who is authorized to change it?

If the answers indicate the object is a business record, runtime state, or a process requiring understanding of data semantics, delegate responsibility to the application layer or data platform. Terraform can still provision the underlying infrastructure and permissions those components require.

## 8. Conclusion

Terraform excels when managing infrastructure resources modeled by providers, using declarative configurations, state, a dependency graph, and a controlled plan/apply workflow. When the scope moves to software builds and releases, runtime state, schema migrations, or business data, use specialized tools capable of understanding the lifecycle and rules of that layer.

Recognizing the right boundaries prevents placing sensitive business data into state, prevents multiple tools from claiming ownership of the same object, and prevents treating a single apply as an all-or-nothing rollback transaction. Good design uses Terraform to provide a stable foundation and connects that foundation to appropriate application pipelines, migration tools, data systems, and observability mechanisms.
