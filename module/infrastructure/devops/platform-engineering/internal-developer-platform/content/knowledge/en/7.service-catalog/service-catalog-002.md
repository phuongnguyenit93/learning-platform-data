# Registering New Services and Onboarding Existing Services

A service catalog is a structured directory that helps an organization know which software services exist, who is accountable for them, what purpose they serve, what components they depend on, and how they are operated. For an Internal Developer Platform (IDP), the catalog is also the connecting hub between the self-service experience, project templates, resource provisioning, deployment, security, and operations.

A catalog is only useful when its data is trustworthy enough and maintained throughout the service lifecycle. Therefore, an organization needs a process to register a new service as soon as a project is created, while also onboarding existing services that were created earlier without complete metadata or that are managed across multiple systems.

In `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, these two scenarios have different starting points. A new service can be registered right inside the repository creation or provisioning flow. An existing service needs to be discovered, have its identity verified, its owner located, relationships added, and information reconciled before being brought into the catalog. Both require a stable identifier, a clear metadata contract, and mechanisms to maintain data after registration.

## 1. What Problem Does a Service Catalog Solve?

In an organization with multiple development teams, information about services is often scattered across repositories, deployment configuration files, cloud systems, dashboards, tickets, and internal documents. When someone needs to find an API, identify the on-call responder, or assess the impact of a change, they have to piece together information from many places.

A service catalog provides a shared model for finding and understanding services. A service record typically helps answer:

- What are the service's name and identifier? What business purpose does it serve?
- Which team owns the service and where can they be reached?
- Where are the repository, documentation, APIs, and deployment environments?
- Which databases, queues, APIs, or platforms does the service depend on?
- What stage of its lifecycle is the service in?
- Which dashboards, runbooks, alerts, or support processes exist?
- Which standards and policies apply to the service?

The catalog reduces lookup time and supports ownership handovers, dependency analysis, upgrade planning, and service decommissioning. It also feeds self-service capabilities: the platform can know which team and environment a service belongs to and which resources are permitted to be linked.

A catalog does not automatically make a service secure or operable. A record with all fields populated but the wrong owner, wrong repository, or stale information still leads to bad decisions. Catalog quality depends on how data is registered, verified, updated, and governed.

## 2. Registering New Services vs. Onboarding Existing Services

Both flows produce a catalog record, yet they require different approaches.

| Aspect | Registering a New Service | Onboarding an Existing Service |
|---|---|---|
| Starting point | User creates a new project or service | Discovering existing repositories, workloads, or resources |
| Information sources | Service creation form, template, self-service API, and owning team | Repositories, deployment systems, cloud inventory, docs, and owner interviews |
| Initial completeness | Can require mandatory metadata before creation | Often uneven; requires verification and incremental enrichment |
| Identifier | Can issue an ID during the creation workflow | Must reconcile to avoid creating duplicate records |
| Dependencies | Can be declared upfront and supplemented later | Must be discovered from config, telemetry, and team confirmation |
| Primary risks | Creating an inaccurate record or skipping required info | Misidentifying services, unclear owner, missing relations, or stale data |
| Verification approach | Validate inputs and permissions prior to creation | Reconcile multiple sources and confirm with the owner |

New registration can usually be integrated into golden paths so users only declare information once. Onboarding existing services typically requires a discovery and data-cleanup phase. Simply importing a list of repository names should not be considered completed onboarding; the catalog must establish what the actual services are, who is accountable, and which information has been verified.

## 3. The Service Record Model

A catalog record should have a consistent structure yet remain flexible enough to represent different component kinds such as APIs, web applications, workers, libraries, databases, shared platforms, or technical documentation.

### 3.1. Core Metadata Groups

| Field Group | Examples | Purpose |
|---|---|---|
| Identity | `service_id`, `name`, `kind`, `namespace` | Uniquely identify and classify the entity |
| Description | `description`, `domain`, `tags` | Aid search and understanding of purpose |
| Ownership | `owner_team`, `technical_contact`, `support_channel` | Establish accountability and contact channels |
| Source | `repository_url`, `source_metadata_path` | Link to where source code and declared metadata are managed |
| Runtime | `runtime`, `language`, `framework` | Understand the service's technical stack |
| Deployment | `environments`, `deployment_system`, `current_version` | Link to release state and environments |
| Dependencies | `depends_on`, `consumes`, `provides` | Describe relationships with other services and resources |
| Operations | `dashboard_url`, `runbook_url`, `alert_route` | Support monitoring and incident response |
| Governance | `data_classification`, `criticality`, `policy_status` | Specify governance and control requirements |
| Lifecycle | `lifecycle`, `created_at`, `last_reviewed_at` | Track record status and freshness |

Not every entity kind needs every field. A library may not have deployment environments; a database may not have an application repository but needs backup, retention, and operator details. The catalog should use appropriate entity kinds and schemas instead of forcing everything to pretend to be an API service.

### 3.2. Stable Identifiers

Display names can change, so a name should not serve as the unique identifier. Each service needs a stable `service_id`. The ID can be generated by the catalog or an authoritative registry, provided it follows uniqueness rules, is not arbitrarily reused, and can link across systems.

Example:

```yaml
service_id: svc-invoice-api
name: invoice-api
kind: service
namespace: finance
```

If a service is renamed or transfers teams, the ID remains constant so deployment history, dependencies, alerts, and reports are not split across multiple entities. If two records are determined to be the same service, there must be a merge process that preserves necessary aliases or mappings.

### 3.3. Distinguishing Services, Components, and Resources

The catalog should distinguish these concepts:

- **Service:** a unit with a business or technical purpose and an accountable owner.
- **Component:** a constituent part or capability provided by a service, such as an API, worker, frontend, or library.
- **Resource:** a resource provisioned or used, such as a database, bucket, queue, namespace, or load balancer.
- **System / domain:** a group of services related by business or architectural boundaries.

A service can consist of multiple components and use multiple resources. A shared resource can be used by multiple services. Clear relationship modeling prevents the catalog from creating duplicate service records for every pod, container, or instance.

## 4. Determining Data Sources and Metadata Ownership

A catalog can aggregate data from multiple systems, but an authoritative source must be defined for each group of fields. If the same attribute can be edited in multiple places without rules, values will easily conflict.

| Attribute | Possible Authoritative Source | How the Catalog Uses It |
|---|---|---|
| Service ID | Registry or catalog | Stable linking key |
| Description and domain | Owner-declared metadata or catalog | Display and search |
| Owner team | Group directory or verified catalog workflow | Display accountability and check permissions |
| Repository | Source control platform | Link to code and repository status |
| Deployment state | Deployment platform or orchestrator | Display environments, versions, and observed state |
| Resource inventory | Provisioning system or cloud inventory | Link provisioned resources |
| Policy status | Policy engine or governance system | Display evaluation results and timestamp |
| Dashboards and alerts | Observability platform | Link to operational tools |

This is an example allocation. Each organization must decide which systems are authoritative in its environment. The catalog may own some user-declared fields while holding read projections of others. When a field is synced from an external source, the UI should indicate the source and last updated time.

A useful principle is to designate a single official write path per attribute. If owners are managed in a group directory, owner changes must be validated against the directory or an authorized workflow that updates it. The catalog can offer a convenient UI, but it must not silently invent an owner value that contradicts the identity system.

## 5. Flow for Registering a New Service

The new registration flow should occur naturally during service creation. Users should not have to finish creating a repository first and then hunt for a separate form to add it to the catalog if the platform already has the information from step one.

```mermaid
flowchart TD
    A[Select template or service type] --> B[Enter required metadata]
    B --> C[Validate data and permissions]
    C -->|Invalid| D[Display errors and how to fix]
    D --> B
    C -->|Valid| E[Issue service ID]
    E --> F[Create repository and initial structure]
    F --> G[Register catalog record]
    G --> H[Link owner, source, and environments]
    H --> I[Return result and next-step guidance]
```

### 5.1. Collecting Metadata at the Right Time

At project creation time, only require the information needed to establish identity, identify the owner, and apply policies. Fields such as dashboard or production version may not exist yet and can be populated when the service deploys.

Initial information can include:

- Service name and short description.
- Owning team and contact channel.
- Service or component kind.
- Domain or business system.
- Target repository or namespace.
- Runtime or template type.
- Data classification and criticality if required for policies.

Do not ask users to type in details the platform can determine from their identity or template selection. However, fields affecting permissions, data, and accountability must be confirmed from a trusted source.

### 5.2. Pre-Creation Validation

Validate that the name is valid and non-conflicting, the owner exists, the requester has permission to create a service for that team, the service type is supported, and policy-mandated metadata is present. Errors should specify the exact field and cause. For example, "owner team does not exist" is different from "requester does not have permission to create a service in this team."

### 5.3. Generating IDs and Linking Resources

The service ID should be generated once and propagated across repository creation, pipeline setup, resource registration, and deployment. If a later step fails, the system must preserve the request state so the user can resume or retry safely.

A successful repository creation followed by a failed catalog write should not force the user to recreate the whole project. The workflow must support idempotency or check for already-created resources and resume the missing step.

### 5.4. Completing Metadata Across the Lifecycle

Not all metadata exists at creation time. When the first pipeline runs, the platform can add the build link; when deployed to staging, it can register the environment; when dashboards are created, observability links are added. Each update should record the source, timestamp, and owner of the data.

## 6. Flow for Onboarding Existing Services

Service onboarding for existing services is the process of bringing pre-existing services into the catalog with verified identity, owner, metadata, and relationships. This is typically a multi-source discovery effort, because legacy information may be inconsistent or outdated.

### 6.1. Candidate Discovery

Candidate sources can include:

- Repository lists in source control.
- Workloads running in clusters or cloud accounts.
- API gateways, DNS, and load balancers.
- Inventories of databases, queues, buckets, and other resources.
- CI/CD pipelines and deployment history.
- Architecture docs, runbooks, and business system lists.
- Lists provided by product teams.

Not every repository or workload is a separate service. A repository can contain multiple services; a service can be deployed as multiple workloads; a scheduled job may be a component of another service. Entities must be identified at the granularity that has its own owner, purpose, and lifecycle.

### 6.2. Normalization and Deduplication

Before creating a record, compare candidates against the existing catalog using signals such as repository URL, service ID, namespace, endpoints, metadata files, owning team, and deployment relationships. Do not rely solely on name, because services can share names or be renamed.

If two records appear likely to be the same service, verify with the owner or an authoritative source before merging. Preserve old aliases, history, and links so users do not lose their bearings.

### 6.3. Owner Verification

One of the most important steps is identifying the team actually accountable. You can start from CODEOWNERS, repository metadata, recent committers, on-call schedules, deployment info, or documentation. However, these signals are only supporting evidence; the team with the most commits is not necessarily the official owner.

The workflow should require an authorized person or group to confirm ownership. If an owner cannot yet be found, the record can be marked `owner_unknown` or pending verification, along with a temporary steward if organizational policy provides one. Do not arbitrarily assign an owner just to fill a required field.

### 6.4. Collecting Metadata and Relationships

Once the entity and owner are confirmed, populate core fields: description, domain, repository, service type, runtime, environments, documentation, dashboards, runbooks, and data classification. Next, identify relationships such as which services consume its APIs, which databases it uses, which queues it publishes events to, and which platform it runs on.

Relationships can be discovered from configuration or telemetry, but confidence levels must be distinguished. An observed network connection may be a real dependency, or it may be temporary access or a health check. For critical relationships, confirm with the owner.

### 6.5. Reconciliation and Publication

Compare collected metadata with authoritative sources, verify identity and relationships, confirm the owner, and only then publish the onboarded status. If optional fields are missing, the record can be published with an incomplete-metadata status and a list of items to finish. If the owner is missing or it is unclear what the service is, do not mark onboarding complete.

## 7. Onboarding Statuses and Confidence Levels

An onboarding workflow should express progress and trustworthiness. Example statuses:

| Status | Meaning | Transition Condition |
|---|---|---|
| Discovered | Candidate detected from a source | Evidence of an entity or workload exists |
| Candidate | Identified as a service candidate | Obvious duplicate records filtered out |
| Owner pending | Owner not yet confirmed | Team or contact is actively verifying |
| Metadata pending | Owner confirmed, but required info is missing | List of fields to populate exists |
| Validating | Reconciling sources and relationships | Identity, permission, and source checks running |
| Registered | Record published with a valid owner | Minimum criteria met |
| Needs review | Stale data, conflict, or needs reconfirmation | Accountable person assigned to resolve |
| Retired | Service has stopped | Decommission process confirmed |

Not every catalog needs these exact status names. The goal is to distinguish newly discovered records, verified records, and fully registered records. Users should not perceive a service as certified merely because it appears in a list.

Confidence levels can be added per field, such as `verified`, `inferred`, or `stale`. An owner might be confirmed by the directory, while a dependency is only inferred from configuration and needs further verification. Confidence levels tell users what they can rely on when making decisions.

## 8. Metadata Example and Validation Rules

An onboarded service record might look like this:

```yaml
service_id: svc-invoice-api
name: invoice-api
kind: service
domain: finance
description: Invoice processing API
owner:
  team_id: team-finance
  verified: true
source:
  repository: https://git.example.internal/finance/invoice-api
  metadata_path: catalog-info.yaml
runtime: node
environments:
  - staging
  - production
links:
  documentation: https://docs.example.internal/invoice-api
  runbook: https://ops.example.internal/runbooks/invoice-api
lifecycle: production
catalog_status: registered
```

This is an illustrative example, not a mandatory schema. When designing a real schema, define data types, required fields, URL rules, how environment lists are represented, owner identifiers, and schema versions.

Examples of validation rules:

| Field | Rule | Reason |
|---|---|---|
| `service_id` | Unique, stable, not arbitrarily reused | Prevent mislinking and preserve history |
| `name` | Follows naming rules; may repeat in another namespace if allowed | Support display and search |
| `owner.team_id` | References a valid group | Ensure accountability is reachable |
| `repository` | Valid URL and accessible with appropriate permissions | Link to source code |
| `lifecycle` | Within a defined set of states | Keep lifecycle management consistent |
| `dependencies` | References existing entity IDs or marked pending | Avoid orphan relationships |
| `runbook` | Valid link if required for the service kind | Support operations |

Do not validate URLs solely by checking that the string looks like HTTP. Check whether the link is reachable in the appropriate environment, has proper permissions, and points to relevant documentation. Likewise, an owner is not just a non-empty string; verify that the group exists and is eligible to take responsibility.

## 9. Declaring Metadata in Repositories and Automated Sync

To reduce manual entry, services can declare metadata inside their repository using a structured file. For example, `catalog-info.yaml` or an equivalent format is validated in a pipeline and then synced to the catalog.

Advantages of metadata-as-code:

- Metadata changes alongside the code review workflow.
- Change history is stored in version control.
- Schema and rules can be validated before merging.
- Owning teams can update descriptions, tags, and relationships using a familiar workflow.
- The catalog can be rebuilt or synced from versioned declarations.

However, not every field should be self-declared by the repository. Actual deployment state should come from the deployment system; owner may need verification against the directory; policy status should come from the policy engine. A metadata file can declare intended information, but should not self-attest that a control is satisfied without evidence.

A pipeline can perform these steps:

1. Detect the metadata file in the repository.
2. Validate schema and version.
3. Verify `service_id`, owner, and references.
4. Evaluate permissions of the author modifying the file and sensitive fields.
5. Submit accepted metadata to the catalog API.
6. Record the source version and sync result.

The catalog API should handle repeated updates safely. If the pipeline runs again on the same metadata version, it must not create another duplicate record. If two sources update a field, ownership rules must decide which source is authoritative.

## 10. Batch Onboarding and Managing Large Catalogs

When an organization has hundreds or thousands of services, onboarding one service at a time through a manual form is time-consuming. A batch workflow using discovery, import, verification, and owner assignment can be used.

One approach:

1. Collect candidates from source control, cloud inventory, orchestrators, and deployment platforms.
2. Normalize names, URLs, tags, and source identifiers.
3. Match candidates against existing catalog records to detect duplicates.
4. Group by domain, namespace, or technical team to assign verification.
5. Send lists to teams to confirm owners and purposes.
6. Create records in a pending state for unverified fields.
7. Run quality checks and publish records that meet criteria.
8. Track completion rates and remind teams to fill in missing data.

Batch import needs dry-run preview capabilities before writing, reporting new records, updated records, duplicates, and conflicts. Never automatically merge or overwrite critical data based solely on name inference.

For large catalogs, prioritize onboarding by risk and value: critical production services, services with many consumers, services handling sensitive data, or services with frequent incidents should be verified first. Less critical components can be onboarded in later waves with appropriate metadata requirements.

## 11. Updates, Freshness Checks, and Data Governance

Registration is only the starting point. Metadata goes stale when teams change owners, repositories move, endpoints change, services split, or environments are decommissioned.

The catalog must define update mechanisms:

- Owners update team-owned fields via the portal or repository.
- Fields managed by other systems are synced from authoritative sources.
- Critical fields track the timestamp of last verification.
- Records unconfirmed for too long can transition to `needs_review`.
- When an owner or team ceases to exist, an ownership handover process is required.
- All significant changes must have history or an audit trail.

Some metadata can have review expirations. For example, the owner and runbook of a production service may require periodic confirmation; low-risk descriptions can be reviewed upon change. Frequency should be based on risk and rate of change.

Do not assume an un-updated field is accurate merely because it is non-empty. The UI should display the sync or verification timestamp, especially for owner, deployment status, policy, and support information.

## 12. Dependencies and Architectural Impact

A catalog becomes far more valuable when it models relationships among services, components, resources, and systems. For example:

- `invoice-api` **depends on** database `invoice-db`.
- `invoice-api` **publishes to** queue `invoice-events`.
- `billing-portal` **consumes** the API provided by `invoice-api`.
- `invoice-api` **runs on** a Kubernetes workload in the staging environment.
- `invoice-api` **is owned by** `team-finance`.

These relationships support impact analysis when changing an API, upgrading a database, retiring a queue, or altering the platform. However, declared relationships must be distinguished from observed relationships. A dependency declared in config might not yet be used; an observed network connection might be temporary access.

Store the relationship type, direction, evidence source, and update timestamp. For critical dependencies, require owner confirmation. When a relationship is found to no longer exist, update it or mark it for review rather than silently deleting history.

## 13. Security and Permissions in the Registration Workflow

The catalog contains potentially sensitive information such as internal topology, endpoints, owners, operational document paths, and dependencies. Therefore, the registration workflow must control both write and read access.

- Only authorized users may register a service for a team or namespace.
- Prevent users from assigning another team as owner without confirmation permission.
- Validate metadata inputs to prevent malicious content, unsafe URLs, or spoofed links.
- Never store secrets, tokens, private keys, or credentials in catalog metadata.
- Classify fields and apply role-based visibility when needed.
- Audit creation, owner changes, identifier changes, relationship updates, and service retirement.
- Use least-privilege service accounts or tokens for automated synchronization.
- Prevent a repository metadata file from overwriting fields that only another authoritative source may update.

The catalog should not store credentials to access dashboards or databases. It can store links and instructions, redirecting users to the target system with its own authentication mechanism.

## 14. Handling Edge Cases

### 14.1. No Owner Found

Do not guess and assign an owner. Mark the record as needing verification, preserve the evidence searched, and escalate to the appropriate governance contact. For high-risk production services, the organization may need to assign a temporary owner to receive alerts and coordinate verification.

### 14.2. One Repository Contains Multiple Services

Create separate service records if the components have independent purposes, owners, or lifecycles; link them to the same repository or system. Do not create a single record solely because they share a repository.

### 14.3. One Service Spans Multiple Repositories

The catalog can store multiple source or component links. Identify which repository holds the application, deployment configs, shared libraries, or docs. Avoid a single-valued `repository_url` field when reality requires multiple sources.

### 14.4. Service Exists but Is Not Currently Running

Verify with the owner and operational history before marking it retired. The service may be paused, run on a schedule, or operate only seasonally. Being inactive at one point in time does not automatically prove the service has reached end-of-life.

### 14.5. Two Sources Disagree

Do not mechanically pick the newest value by timestamp. Determine the authoritative source for that attribute, log the conflict, and escalate to the owner if needed. Timestamps assess freshness, not data ownership.

### 14.6. Owner Refuses Ownership of the Service

Record the reason and determine whether the owner changed, the service belongs to another team, or the entity was misidentified. If no team accepts responsibility, the record must remain unverified and enter the catalog governance process.

## 15. Measuring Registration and Onboarding Quality

Measure both registration speed and post-completion data quality. A catalog with many records that lack owners or have wrong relationships is not a good outcome.

| Metric | How to Measure | Meaning |
|---|---|---|
| Registration completion rate | Completed new registration requests / total valid requests | Evaluates the service creation flow |
| Onboarding coverage | Onboarded services / total identified candidates | Evaluates catalog coverage |
| Owner verification rate | Services with a verified owner / total services | Evaluates accountability |
| Metadata completeness | Required fields with valid values / total required fields | Evaluates data completeness |
| Duplicate record rate | Detected duplicate records / total records | Evaluates identifier and import quality |
| Time to register | Time from valid request to published record | Evaluates self-service speed |
| Time to onboard existing service | Time from candidate discovery to verified owner and core metadata | Evaluates onboarding effort |
| Stale metadata rate | Records exceeding verification or sync SLA | Evaluates freshness |
| Dependency coverage | Critical services with declared or confirmed dependencies | Evaluates impact analysis readiness |
| Manual intervention rate | Onboarding cases needing manual catalog-team handling | Identifies automation bottlenecks |

Metrics must clearly define denominators and completion criteria. For instance, coverage should not count an unconfirmed candidate as an onboarded service. Metadata completeness must also distinguish fields required per service kind from inapplicable fields.

Do not chase record count at all costs. One record with a verified owner, identity, and purpose is worth far more than many auto-imported records with nobody accountable.

## 16. Rollout Roadmap in an IDP

A practical rollout can be divided into phases:

1. **Define the catalog model:** specify entity kinds, service IDs, schemas, relationships, and field ownership.
2. **Design the new registration flow:** integrate the catalog API into templates or self-service workflows; validate owner and identity before creation.
3. **Select a pilot group of services:** test the new creation flow end-to-end and verify data after deployment.
4. **Discover existing services:** gather candidates from repositories and inventories, deduplicate, group, and verify owners.
5. **Onboard by priority:** start with critical production services and high-dependency components.
6. **Automate synchronization:** use metadata-as-code, APIs, or events for appropriate fields; maintain clear per-attribute ownership.
7. **Establish data governance:** define review schedules, owner transfers, conflict resolution, retirement, and auditing.
8. **Measure and improve:** track coverage, owner verification, stale data, duplicate records, and onboarding time.

Do not wait for a perfect catalog before putting it into use. You can publish groups of services with clear statuses and confidence levels, then iterate by priority. What to avoid is presenting unverified records as official data.

## 17. Checklist

### Registering a New Service

- [ ] Has an entity kind and stable `service_id`.
- [ ] Name, description, domain, and owner are validated.
- [ ] Requester is authorized to register a service for that team.
- [ ] Initial metadata is collected at the appropriate time.
- [ ] Repository, template, and catalog are linked.
- [ ] Workflow supports retry and idempotency if a step fails.
- [ ] Metadata is enriched as environments, deployments, and operations take shape.

### Onboarding Existing Services

- [ ] Candidates are discovered from appropriate sources.
- [ ] Repositories, workloads, and services are distinguished.
- [ ] Duplicate records are checked prior to creation.
- [ ] Owner is verified against a trusted source or authorized contact.
- [ ] Metadata and dependencies are reconciled.
- [ ] Inferred, unverified, or stale fields are clearly marked.
- [ ] Records are marked registered only upon meeting minimum criteria.

### Maintaining the Catalog

- [ ] Each field has an authoritative source and update path.
- [ ] Review schedules or stale-data detection mechanisms exist.
- [ ] Significant changes are audited.
- [ ] Read and write permissions are controlled.
- [ ] Processes exist for owner transfer, record merging, and service retirement.
- [ ] Metrics track completeness, freshness, duplicates, and owner quality.

## 18. Practice Exercise

Choose one new service and one already-running service in your organization. For the new service, describe the fields to collect, how the `service_id` is generated, how the owner is validated, and how catalog registration integrates into the repository creation flow. For the existing service, identify discovery sources, how duplicates are detected, evidence for owner verification, and dependencies to add.

Next, design an onboarding state machine for each service, specifying the criteria to be considered `registered`. Choose three metrics to monitor quality and explain how to handle cases where the owner is unverified or two data sources disagree.

## Conclusion

Registering new services and onboarding existing services are the two key workflows for building a trustworthy service catalog. New registration should be embedded into service creation and capture core metadata upfront. Onboarding existing services requires discovery, deduplication, owner verification, source reconciliation, and publishing confidence levels. When stable identifiers, data ownership, dependencies, and lifecycles are clearly managed, the catalog becomes an information foundation capable of supporting self-service, operations, and architectural decisions.
