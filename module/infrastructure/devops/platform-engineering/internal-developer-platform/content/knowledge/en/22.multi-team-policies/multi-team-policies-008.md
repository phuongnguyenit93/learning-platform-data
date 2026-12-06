# Standardizing Ownership, Labels, and Governance Metadata

## 1. Why Are Ownership and Metadata the Foundation of an IDP?

An **Internal Developer Platform (IDP)** is an internal product helping developers self-create services, provision resources, and deploy via **golden paths**. For a platform to operate safely across multiple teams, every service, database, namespace, queue, bucket, deployment, and operation must carry reliable information answering:

- Which organization/product/team does the resource belong to?
- Which service uses it and who is responsible for operating it?
- Who holds permission to create, modify, delete, or transfer it?
- In which environment and data classification does the resource run?
- Which cost center should receive its charges?
- From which template, operation, repository, and policy version was it created?
- When the resource violates a policy or loses its owner, who receives alerts and handles it?

Without standardized ownership and metadata, an IDP struggles with multi-team quotas, chargeback/showback, security, compliance, cleanup, and incident response. An unowned database keeps accruing costs with nobody accountable; a mislabeled Kubernetes namespace receives wrong permissions; a bucket missing data classification may skip retention or residency policies.

The lesson **"Standardizing Ownership, Labels, and Governance Metadata"** belongs to the **Multi-Team Policies** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. It treats metadata as a data contract with provenance, schemas, lifecycles, and enforcement. Labels are valuable when standardized, yet a client-supplied label string alone never proves ownership.

After this lesson, readers can:

1. Distinguish owner, maintainer, consumer, cost owner, data owner, and technical contact.
2. Design identity models for organizations, products, teams, services, environments, and resources.
3. Identify authoritative data sources and metadata synchronization rules.
4. Standardize required labels, annotations, taxonomies, naming, and schema versions.
5. Enforce validation across catalogs, APIs, workflows, IaC, Kubernetes admission, and providers.
6. Manage ownership transfers, service retirements, orphan resources, and metadata drift.
7. Leverage metadata for RBAC/ABAC, quotas, cost allocation, security, compliance, and incident response.
8. Test spoofing, stale owners, missing labels, broken taxonomies, and cross-tenant access.

> **Principle:** Ownership is an authoritative relationship inside a registry; labels and metadata project that relationship to external systems. Never let clients self-declare a label and treat it as proof of ownership.

## 2. Distinguishing Identity, Ownership, Labels, and Metadata

These terms are related yet not interchangeable.

| Concept | Meaning | Example | Role |
| --- | --- | --- | --- |
| Identity | Stable identifier of an entity | `serviceId`, `teamId`, logical resource ID | Unambiguous reference |
| Ownership | Accountability and governance authority | Service owned by `checkout-backend` | Identifies who is accountable |
| Label | Structured classification attribute, often used for filtering/selecting | `environment=staging` | Queries, policy selectors, cost allocation |
| Annotation | Supplemental metadata, usually descriptive or references | Catalog URL, runbook reference | Supports operators |
| Metadata | Full set of descriptive and governance attributes | Owner, tier, data class, `createdBy` | Decision-making and traceability |
| Provenance | Source and creation history of a value | Owner from service registry v12 | Proves where a value came from |
| Attestation | Evidence signed/verified by an authority | Deployment artifact signed by CI | Verifies specific claims |
| Tag | Metadata attachment mechanism in a provider/tool | Cloud resource tags | Integration and allocation |

### 2.1. A Label Is Not an Identity

The label `environment=production` describes an attribute; it does not uniquely identify a resource. Two databases may share the same environment and service while sitting in different regions and provider accounts. Use logical resource IDs or provider external IDs to distinguish them.

### 2.2. Labels Do Not Prove Ownership on Their Own

A request may send `teamId=team-checkout-backend`, yet the backend must verify the actor is authorized to create resources for that team and that the service truly belongs to it. Blindly trusting labels lets a developer attach resources to another cost center or tenant to dodge quotas or skew reports.

### 2.3. Metadata Carries Varying Levels of Trust

For example:

- `tenantId` from identity/resource registry: authoritative.
- `ownerTeamId` resolved from service catalog: authoritative if the catalog has proper governance.
- `description` typed by developer: user-provided.
- `costCenterId` from finance directory: authoritative.
- `dataClassification` confirmed by data owner: governed.
- `observedRegion` from cloud provider: observed fact.
- `complianceStatus` from policy evaluator: derived evidence.

Store both **values and sources**, rather than merging them into an undifferentiated object.

## 3. Entity Model and Ownership Relationships

A multi-team IDP typically spans an organizational tree alongside a resource graph, not a single simple hierarchy.

### 3.1. Core Entities

| Entity | Meaning | Example |
| --- | --- | --- |
| Organization | Highest governance scope | `northstar-retail` |
| Product tenant | Product and quota/cost unit | `checkout` |
| Team | Group accountable for dev/ops | `checkout-backend` |
| Service | Software service with a lifecycle | `checkout-api` |
| Component | Sub-component or capability | `checkout-api-worker` |
| Environment | Deployment scope | `dev`, `staging`, `production` |
| Resource | Provisioned infra or managed asset | Managed PostgreSQL instance |
| Repository | Code and configuration source | `checkout-api` repository |
| Workload identity | Machine principal granted permissions | CI deploy identity |
| Cost center | Cost allocation unit | `cc-checkout` |
| Data asset | Dataset or data with owner/classification | `checkout-orders` |
| Operation | Resource creation/change request | `op-710` |

### 3.2. One Service Can Have Multiple Relationships

A service may have:
- One primary owning team.
- One or more supporting teams.
- One product tenant.
- One default cost center.
- One data owner for sensitive data.
- One on-call group.
- Multiple repositories and runtime resources.
- Multiple consumers/dependencies.

Do not force every responsibility into a single `owner` field. For example, the platform team operates a shared Kafka cluster while `checkout` is the consumer owner of topic `checkout-orders`. Those two relationships differ.

### 3.3. Illustrative Relationship Model

~~~mermaid
flowchart TD
    Org["Organization: northstar-retail"] --> ProductA["Product tenant: checkout"]
    Org --> ProductB["Product tenant: fulfillment"]
    ProductA --> TeamA["Owning team: checkout-backend"]
    ProductA --> ServiceA["Service: checkout-api"]
    TeamA --> ServiceA
    ServiceA --> Env["Environment: staging / production"]
    Env --> Resource["Managed PostgreSQL resource"]
    Resource --> Provider["Cloud account / region / external ID"]
    ServiceA --> Repo["Repository"]
    ServiceA --> Cost["Cost center"]
    Resource --> DataOwner["Data owner / classification"]
~~~

This diagram illustrates one branch. In reality, services, teams, repositories, cost centers, and resources form many-to-many relationships with effective dates and delegations.

### 3.4. Ownership Is Not Solely a Parent-Child Tree

A resource can be owned by the platform team at the infrastructure level while used by product teams. Separate **platform owner**, **service consumer**, and **data owner**. For example, a shared observability backend belongs to the platform team; `checkout` holds write permissions for telemetry and accountability for its own service label quality.

## 4. Ownership Roles to Distinguish

A single `owner` field rarely suffices for real-world operations.

| Role | Accountability | Typical Permissions |
| --- | --- | --- |
| Accountable owner | Ultimately accountable for resource/service | Receives escalations, confirms lifecycle |
| Owning team | Operates and handles day-to-day changes | Deploys/configures within scope |
| Service maintainer | Maintains code/configs | Edits repositories, template inputs |
| Technical contact | Receives technical notifications | Receives alerts and support tickets |
| On-call group | Incident response team | Incident actions per runbook |
| Product owner | Accountable for product goals | Prioritizes capacity/cost per governance |
| Cost owner | Confirms allocations and budgets | Approves spend within authority |
| Data owner | Classifies and governs data | Decides classification/retention |
| Platform owner | Accountable for shared capabilities | Manages clusters/registries/controllers |
| Security owner | Governs security requirements | Reviews and approves within scope |

### 4.1. Accountability Needs Continuity

If a team dissolves or an owner leaves, services cannot lose ownership. Use group-based ownership, backup contacts, and handover workflows. Avoid binding accountable owners strictly to personal emails.

### 4.2. Ownership Does Not Automatically Grant All Permissions

An owner may be accountable for a resource without holding rights to read every secret, alter org policies, or delete data under retention holds. **Responsibility, authorization, and data access are three separate axes.**

### 4.3. RACI for Metadata Lifecycle

| Activity | Accountable | Responsible | Consulted |
| --- | --- | --- | --- |
| Establish service ownership | Product owner | Team maintainer | Platform |
| Change owning team | Product authority | Service registry operator | Security/finance |
| Confirm data classification | Data owner | Data steward | Security/legal |
| Update cost center | Finance/product authority | Registry integration | Team owner |
| Apply required provider tags | Platform owner | Provisioning adapter | Finance/security |
| Handle orphan resources | Resource governance owner | Platform operations | Product/data owner |
| Retire service | Product owner | Owning team | Consumers/platform |

RACI must fit actual governance. Never allow one integration account to both create metadata and self-approve sensitive changes.

## 5. Source of Truth: Which System Owns Which Field?

A common pitfall is letting the portal, Git, CMDB, HR directory, finance system, and cloud tags all edit the same `owner` field. When values conflict, systems do not know whom to trust.

### 5.1. Assigning Authority by Domain

| Attribute | Suggested Authoritative Source | Consuming Systems |
| --- | --- | --- |
| `organizationId` | Organization directory | IDP, cloud mapping |
| `productTenantId` | Product/tenant registry | Catalog, quotas, policies |
| `teamId` and memberships | Identity/team directory | Catalog, AuthZ, on-call |
| `serviceId` and lifecycle | Service catalog/registry | Portal, deployment, inventory |
| Repository binding | Source control integration/registry | CI, GitOps, catalog |
| `environment` | Environment registry/deployment target | Policy, provider adapter |
| `costCenterId` | Finance directory | Billing, showback |
| `dataClassification` | Governed data catalog/data owner | Security policy, storage |
| Provider account/region | Cloud account registry | Provisioning, inventory |
| `externalResourceId` | Provider response/inventory | Resource registry |
| Operational health | Monitoring/health evaluator | Portal, incident system |
| Compliance status | Policy evaluator with evidence | Governance dashboard |
| Description/docs URL | Service owner, validated | Catalog/search |

This is a sample assignment; organizations must pick whichever system actually holds authority. **Never infer an actual authority solely from a field name.**

### 5.2. One Primary Authority per Field

Copies and projections can exist, yet only one source holds write authority per field. For example:
- Team directory owns membership.
- Service catalog owns a service's `owningTeamId`.
- Finance registry owns `costCenterId`.
- Cloud provider owns external IDs and observed state.

If finance updates a cost center, update the finance authority first and sync down to catalog/providers. Never let a developer edit a cloud tag and treat it as finance approval.

### 5.3. Derived Metadata Must Record Lineage

For example, environment derived from deployment target, risk tier computed from data classification and exposure, or cost allocation computed from tags and billing rules. Store:
- Input/source references.
- Transformation/rule version.
- `evaluatedAt`.
- Confidence/freshness.
- Owner of the derivation logic.

When inputs change, derived fields must recompute or be flagged stale.

### 5.4. Never Use Caches as Authorities

Catalog projections or identity caches speed up reads, yet permission to alter resources must check current authority or bounded cache freshness. Once team membership is revoked, stale caches must not preserve privileges indefinitely.

## 6. Identity and Naming: Stable Identifiers Across Lifecycles

Display names change easily, whereas resources need stable identifiers linking audits, costs, and provider inventory.

### 6.1. Stable IDs vs. Display Names

- `serviceId`: stable, unchanged when services rename.
- `teamId`: ID from team directory, independent of display name.
- `tenantId`: registry ID, never trusting self-asserted slugs as authority.
- `resourceLogicalId`: IDP-issued ID preserved across lifecycle.
- `providerExternalId`: provider ID, which may change on recreate/migration.
- `displayName`: human-friendly, mutable.
- `slug`: used in URLs/labels; requires uniqueness and normalization.

### 6.2. Naming Conventions

A naming standard should specify:
- Character set, casing, and delimiters.
- Provider maximum length limits.
- Environment/region prefixes/suffixes when needed.
- Reserved words.
- Uniqueness scope.
- Rename semantics.
- Collision handling.
- Mapping from display names to provider resource names.

Avoid cramming all metadata into resource names. Names like `checkout-backend-prod-eu-west-postgres-01` grow unwieldy, resist changes, and hit provider character limits.

### 6.3. Never Use Emails as Primary Owner IDs

Emails change, employees leave, and aliases get recycled. Use stable principal/group IDs, resolving emails/display names for UI presentation.

### 6.4. Renaming Is Not Transferring

Renaming a team's display name does not change resource ownership. Moving a service from Team A to Team B is an authorized, audited workflow updating explicit relationships.

## 7. Metadata Schema: Defining Contracts Before Attaching Labels

Metadata requires schema versions, types, requiredness, allowed values, sources, and validation rules.

### 7.1. Illustrative Schema

~~~yaml
apiVersion: platform.example/v1
kind: ResourceMetadataSchema
metadata:
  name: platform-resource-metadata
spec:
  required:
    - organizationId
    - tenantId
    - serviceId
    - ownerTeamId
    - environment
    - resourceClass
    - costCenterId
  fields:
    organizationId:
      type: string
      source: organization-registry
      immutable: true
    tenantId:
      type: string
      source: tenant-registry
      immutable: true
    serviceId:
      type: string
      source: service-catalog
    ownerTeamId:
      type: string
      source: service-catalog
    environment:
      type: enum
      values: [development, staging, production]
      source: deployment-target
    resourceClass:
      type: string
      source: capability-catalog
    costCenterId:
      type: string
      source: finance-registry
    dataClassification:
      type: enum
      values: [public, internal, confidential, restricted]
      source: data-governance
    schemaVersion:
      type: string
      source: platform
~~~

Illustrative schema, not tool-specific standard syntax. Production schemas must specify nullability, defaults, compatibility, enum evolution, deprecation, and validation behavior.

### 7.2. Required, Optional, Derived, and Immutable

| Field Class | Meaning | Example |
| --- | --- | --- |
| Required | Must exist before resource creation | `tenantId`, `serviceId` |
| Optional | May be added later | `description`, documentation URL |
| Derived | Computed from authority/policy | `environment` from target |
| Immutable | Cannot change via routine updates | `organizationId` |
| Mutable by owner | Owner can update within scope | `description`, support URL |
| Governed | Changes require authority/review | `ownerTeamId`, `dataClassification` |
| Observed | Confirmed by provider/observer | `providerRegion`, `lastSeenAt` |
| System-managed | Written only by platform | `resourceLogicalId`, `complianceStatus` |

Do not use a single `editable` boolean. Enforce field-level write authority and transition semantics.

### 7.3. Schema Versioning

- Version resource metadata via `schemaVersion`.
- Adding optional fields is usually more compatible than altering existing field semantics.
- Never repurpose an old field with a new meaning.
- Deprecate before removing.
- Provide migrations/backfills for legacy resources.
- Validate both catalog and provider mappings.
- Test old and new clients during rollouts.

### 7.4. Service Metadata Contracts Differ from Resource Metadata

Service metadata describes ownership, lifecycle, docs, dependencies, and tiers. Resource metadata describes provider objects, environments, regions, capacity, and resource classes. Do not force both into one schema when lifecycles and authorities diverge.

## 8. Taxonomy of Labels and Annotations

Labels must be useful, stable, and bounded. Letting each team invent arbitrary keys/values makes catalogs and policy selectors unmanageable.

### 8.1. Recommended Label Groups

| Group | Example Keys | Used For |
| --- | --- | --- |
| Identity | `organization-id`, `tenant-id`, `service-id` | Registry linkage |
| Ownership | `owner-team-id`, `cost-center-id` | Accountability and billing |
| Environment | `environment`, `region`, `deployment-stage` | Policies and inventory |
| Classification | `data-classification`, `criticality`, `exposure` | Security/compliance |
| Resource | `resource-class`, `capability-id`, `tier` | Quotas and operations |
| Lifecycle | `lifecycle-state`, `expires-at`, `managed-by` | Cleanup/reconciliation |
| Provenance | `created-by-operation`, `template-version` | Auditing and support |
| Governance | `policy-bundle-version`, `schema-version` | Decision evidence |

Key names must follow platform taxonomy and provider/Kubernetes limits. Examples here use hyphens for readability; when mapping to Kubernetes labels, conform to exact syntax and length constraints.

### 8.2. How Labels Differ from Annotations

- **Labels:** short, schema-validated values used for selectors, queries, indices, and policies.
- **Annotations:** longer descriptions or references not typically used as selectors.
- **Registry fields:** authoritative data with explicit ownership and lifecycle.
- **Audit events:** change history; never replace with overwritten labels.

Never place long rationales, raw ticket bodies, personal emails, or secrets inside labels.

### 8.3. Cardinality and Sensitive Values

Avoid high-churn labels like request IDs or commit SHAs on every resource if they cause metric cardinality explosions. Use annotations or audit references instead.

Never include:
- Access tokens, sensitive secret names, or credentials.
- Customer identifiers or unnecessary PII.
- Raw emails/user data where group IDs suffice.
- Sensitive ticket or incident descriptions.
- Unvalidated free-form values that might smuggle restricted data.

### 8.4. Controlled Vocabularies

Fields like `environment`, `dataClassification`, `criticality`, and `lifecycleState` need governed enums/taxonomies. Never allow `staging`, `stage`, `stg`, `preprod`, and `nonprod` to overlap ambiguously without mapping.

## 9. Required Labels and Provider Mapping

A resource counts as managed only when required metadata is applied and verified at creation time.

### 9.1. Sample Required Labels

~~~yaml
platform.example/organization-id: org-northstar
platform.example/tenant-id: tnt-checkout
platform.example/service-id: checkout-api
platform.example/owner-team-id: team-checkout-backend
platform.example/environment: staging
platform.example/resource-class: managed-postgres
platform.example/cost-center-id: cc-checkout
platform.example/data-classification: confidential
platform.example/managed-by: internal-developer-platform
platform.example/schema-version: v1
~~~

Keys above illustrate taxonomy only. Verify each provider's tag key/value limits, reserved tags, and naming conventions.

### 9.2. Provider Mapping

A canonical resource model can map to:
- Kubernetes labels/annotations.
- AWS/Azure/GCP resource tags/labels.
- Terraform/Pulumi state metadata.
- Service catalog entity relations.
- Database resource tags or registry mappings.
- CMDB/inventory attributes.
- Billing export labels.

Mappings are not always 1:1. If a provider caps tag length or tag counts, store authoritative metadata in the registry and link via external ID. Never silently drop required fields; flag the resource as unmanaged/non-compliant and open remediation.

### 9.3. Apply Labels Before Granting Usage

If a resource is created first and tagged later, a window opens where costs, access policies, or cleanup fail to resolve properly. Prefer attaching tags inside the creation request where providers support it; otherwise keep the resource pending/quarantined until metadata is verified.

### 9.4. Prevent Tenants from Overriding Reserved Labels

Tenants may add custom labels within permitted namespaces, yet must never alter authoritative `organizationId`, `tenantId`, `ownerTeamId`, `environment`, or `costCenterId`. APIs must distinguish system-owned fields from user-owned fields.

## 10. Provenance: Knowing Where Metadata Came From

Metadata can be entered, derived, observed, or attested. When two sources disagree, provenance determines which value is authoritative.

### 10.1. Provenance Model

~~~json
{
  "field": "ownerTeamId",
  "value": "team-checkout-backend",
  "sourceSystem": "service-catalog",
  "sourceRecordId": "service/checkout-api",
  "sourceVersion": "42",
  "assertedBy": "catalog-controller",
  "verifiedAt": "2026-12-01T09:30:00Z",
  "confidence": "authoritative",
  "schemaVersion": "v1"
}
~~~

User-provided values carry different confidence. Never treat confidence alone as authorization; source authority remains decisive.

### 10.2. Field-Level Provenance

Never track just one provenance record for an entire resource. Owner team may come from the catalog, region from the provider, data classification from the data catalog, and `lastObservedAt` from a scanner. Each field needs its own source and freshness.

### 10.3. Conflict Resolution

If a provider tag says `tenant=checkout` while the registry says `fulfillment`:
1. Never pick a winner blindly by latest timestamp.
2. Check the field's authoritative source.
3. Inspect resource bindings and the latest creation operation.
4. Temporarily flag an ownership conflict/untrusted state.
5. Restrict destructive actions or cross-tenant access.
6. Open a reconciliation task for owner/platform review.
7. Audit and correct the authoritative/projection records.

### 10.4. Observed Metadata Differs from Desired Metadata

Desired `ownerTeamId` may point to the new team post-transfer while provider tags still show the old team. Represent desired, observed, and reconciliation statuses separately. Never overwrite observed with desired just to make dashboards look green.

## 11. API Contract: Server Resolves Ownership, Clients Only Propose

Portal/CLI/CI may send `serviceId`, profile, and select custom labels. The backend must resolve authoritative context.

### 11.1. Sample Request

~~~http
POST /v1/tenants/tnt-checkout/resources HTTP/1.1
Authorization: Bearer <verified-token>
Idempotency-Key: checkout-db-staging-v4
Content-Type: application/json

{
  "serviceId": "checkout/checkout-api",
  "environment": "staging",
  "capabilityId": "managed-postgres",
  "profileId": "postgres-medium",
  "customLabels": {
    "team-purpose": "load-test",
    "migration-batch": "2026-q4"
  }
}
~~~

Backend steps:
- Verify caller holds rights on tenant and service.
- Resolve owning team, cost center, environment, and classification from authorities.
- Validate custom labels against permitted namespaces and schemas.
- Generate `resourceLogicalId` and provenance.
- Construct the effective metadata object.
- Validate policies/quotas before side effects.
- Apply labels via provider adapter and verify post-creation.

### 11.2. Never Trust Sensitive Fields from Requests

If a caller submits a `tenantId` different from the URL tenant, or a forged `ownerTeamId` or `costCenterId`, the backend must ignore or reject per contract — never treat them as authoritative. You may return an effective metadata preview showing resolved values.

### 11.3. Response and Provenance

~~~json
{
  "operationId": "op-710",
  "status": "QUEUED",
  "effectiveMetadata": {
    "tenantId": {
      "value": "tnt-checkout",
      "source": "tenant-registry"
    },
    "serviceId": {
      "value": "checkout/checkout-api",
      "source": "service-catalog"
    },
    "ownerTeamId": {
      "value": "team-checkout-backend",
      "source": "service-catalog"
    },
    "costCenterId": {
      "value": "cc-checkout",
      "source": "finance-registry"
    },
    "environment": {
      "value": "staging",
      "source": "deployment-target"
    }
  }
}
~~~

Illustrative response. Omit sensitive evidence or cross-tenant details from payloads.

### 11.4. Idempotency and Ownership

Idempotency keys must scope by principal/tenant/action/target. Same key with altered metadata payload triggers a conflict. If ownership or target binding shifts between request and execution, workers must revalidate prior to side effects.

## 12. Multi-Layer Admission and Enforcement

Standardized metadata must be validated wherever resources can be created or modified.

~~~mermaid
flowchart TD
    Client["Portal / CLI / CI / GitOps"] --> API["IDP API"]
    API --> Auth["Verify actor, tenant and service grant"]
    Auth --> Resolve["Resolve authoritative metadata"]
    Resolve --> Schema["Schema, taxonomy and required-field validation"]
    Schema --> Policy["Policy / quota / data-classification checks"]
    Policy --> Persist["Persist effective metadata + provenance"]
    Persist --> Worker["Workflow worker"]
    Worker --> Provider["Provider adapter with scoped identity"]
    Provider --> Resource["Cloud / Kubernetes / managed resource"]
    Resource --> Verify["Read back labels and external identity"]
    Verify --> Registry["Inventory and reconciliation"]
    Registry --> Audit["Audit / cost / compliance / ownership views"]
~~~

### 12.1. Enforcement Points

| Point | Checks | Error Behavior |
| --- | --- | --- |
| Service catalog | Owner/team/tenant relations, required fields | Do not publish service lacking owner |
| Self-service API | AuthZ, field ownership, schema | Reject invalid/forged metadata |
| Workflow worker | Revalidate owner/target/policy pre-side-effect | Pause/block |
| IaC plan | Required tags, account/region, immutable fields | Do not apply invalid plans |
| GitOps admission | Namespace/service ownership, reserved labels | Deny manifest |
| Kubernetes admission | Required labels, approved values, namespace bindings | Reject object |
| Provider adapter | Tag mappings and provider identity | Halt/reconcile partial creates |
| Runtime observer | Desired vs. observed metadata | Open finding/remediation |

### 12.2. Never Treat Portal Validation as a Security Boundary

A read-only UI field can still be altered via CLI or forged payloads. Backend and provider controls must enforce fields governing security, ownership, or costs.

### 12.3. Unknown Fields and Custom Metadata

Permit custom metadata within controlled namespaces, with schema and size limits. Reject or quarantine unknown reserved keys; never blindly pass through arbitrary provider tags that might overwrite sensitive fields or blow up cardinality.

## 13. Kubernetes Labels, Annotations, and Ownership

Kubernetes labels power selectors, policies, and inventory; annotations fit references and non-selector metadata.

### 13.1. Sample Manifest

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: checkout-staging
  labels:
    platform.example/tenant-id: tnt-checkout
    platform.example/service-id: checkout-api
    platform.example/owner-team-id: team-checkout-backend
    platform.example/environment: staging
    platform.example/cost-center-id: cc-checkout
    platform.example/managed-by: internal-developer-platform
  annotations:
    platform.example/catalog-ref: "service/checkout/checkout-api"
    platform.example/owner-runbook: "https://internal.example/runbooks/checkout"
    platform.example/metadata-schema-version: "v1"
~~~

URLs and values are illustrative. In real clusters, restrict RBAC so tenants cannot create namespaces themselves or edit system-managed namespace labels.

### 13.2. Admission Policies

Admission controllers can:
- Verify which tenant/service owns the namespace.
- Mandate labels on workloads and persistent volumes.
- Block tenants from editing reserved labels.
- Check service accounts and workload identities.
- Enforce resource quotas/limits and data classifications.
- Enforce policies on ingress, storage, and privileged workloads.

### 13.3. Namespace Labels Do Not Replace Ownership Registries

If a namespace label is edited, the registry remains the authority. Observers must catch drift and reconcile toward the authoritative owner. Controllers must not fight over the same field; define explicit field ownership among GitOps, platform controllers, and tenants.

### 13.4. Labels on Child Resources

Pods, services, ingresses, PVCs, and workload objects may need their own labels for querying, billing, and cleanup. Never assume namespace labels automatically propagate to all child resources or providers. Admissions/controllers must propagate and verify deliberately.

## 14. Ownership Lifecycle: From Creation to Retirement

Ownership is not a fill-once field. Services and resources move across teams, change tenants, change cost centers, split/merge, or retire.

### 14.1. Suggested Lifecycle States

- `PROPOSED`: service/resource not yet created.
- `REGISTERED`: identity and owner verified.
- `ACTIVE`: in active use/operation.
- `TRANSFER_PENDING`: awaiting ownership transfer.
- `DEPRECATED`: new usage discouraged, consumers remain.
- `RETIRING`: migrating/cleaning up.
- `RETIRED`: inactive, metadata/audit retained.
- `ORPHANED`: owner cannot be resolved or is no longer valid.
- `QUARANTINED`: restricted due to metadata conflict/risk.

Map states to real lifecycles in the service catalog and providers. Never mark a resource `RETIRED` merely because a tag is missing.

### 14.2. Creating a Service

1. Authenticate requester and product entitlement.
2. Resolve owning team from directory/catalog.
3. Confirm owner group is active with valid contacts.
4. Resolve cost center and environment defaults.
5. Issue a stable service ID.
6. Record repository/deployment relations.
7. Publish catalog entry with provenance.
8. Allow resource provisioning only after required metadata validates.

### 14.3. Transferring Ownership

Ownership transfers require a workflow:
- Requester holds current or product authority.
- Receiving team confirms accountability.
- Consumers/dependencies and on-call are verified.
- Catalog authority updates first or via coordinated workflow/transaction.
- Provider tags/permissions and cost allocation update.
- All linked resources reconcile.
- Effective date and audit are recorded.
- Historical owner records stay intact for traceability.

Never flip cloud owner tags before the receiving team confirms; nor update the catalog while leaving provider resources sitting in the old tenant forever.

### 14.4. Rename, Split, and Merge

- Rename service: preserve service ID; update display name/slug and aliases.
- Split service: issue new IDs; re-allocate resources/dependencies and owners.
- Merge service: designate surviving ID, redirects, and ownership.
- Team transfer: keep history; update access/costs/alerts at effective date.
- Tenant transfer: review cross-tenant data, policies, and provider accounts — never just edit one label.

### 14.5. Retirement

Before retiring:
- Verify zero active consumers remain.
- Handle DNS, secrets, service accounts, and scheduled jobs.
- Delete/archive resources per retention.
- Close quota reservations upon verified provider absence.
- Retain catalog tombstone and audits.
- Transfer ownership of shared dependencies if still consumed.

## 15. Orphan Resources and Metadata Drift

Resources become orphaned when teams dissolve, catalog entries get deleted, tags are missing, or resources are manually created outside the IDP.

### 15.1. Distinguishing States

| State | Meaning | Action |
| --- | --- | --- |
| Missing metadata | Lacks required fields | Quarantine/repair per risk |
| Unknown owner | Team/service unresolvable | Inventory and verify |
| Conflicting metadata | Registry and provider tags disagree | Halt destructive actions, reconcile |
| Stale metadata | Owner/labels un-updated post-transfer | Refresh from authority |
| Unmanaged resource | Lacks IDP operation/registry binding | Classify and onboard or retire |
| Retired yet present | Catalog retired, provider resource alive | Cleanup/retention review |
| Deleted yet registered | Provider resource gone, registry remains | Reconcile state and quotas |

### 15.2. Reconciliation Loop

~~~mermaid
flowchart TD
    Registry["Authoritative service/resource registry"] --> Desired["Desired metadata snapshot"]
    Provider["Cloud / Kubernetes inventory"] --> Observed["Observed labels and external IDs"]
    Desired --> Compare["Compare identity, owner, tags and lifecycle"]
    Observed --> Compare
    Compare --> Result{"Result"}
    Result -->|"Match"| Healthy["Record verifiedAt and provenance"]
    Result -->|"Missing / stale"| Finding["Create metadata finding"]
    Result -->|"Conflict"| Quarantine["Quarantine risky actions"]
    Finding --> Repair["Resolve from authoritative source"]
    Quarantine --> Review["Owner / platform review"]
    Repair --> Apply["Scoped metadata update"]
    Review --> Apply
    Apply --> Verify["Read back and verify"]
    Verify --> Registry
~~~

### 15.3. Never Resolve Conflicts with Last-Write-Wins

A delayed sync job can overwrite accurate metadata with stale data. Conflicts require authoritative resolution and auditing — especially for tenant, owner, cost center, data classification, and environment.

### 15.4. Safe Orphan Cleanup

Never delete resources merely because an owner group no longer exists. Before cleanup:
- Inventory provider state and external dependencies.
- Check data retention, backups, and legal holds.
- Assess cost/criticality.
- Identify service consumers.
- Escalate to product/platform governance.
- Obtain approvals for destructive actions.
- Verify provider deletion and quota release afterward.

## 16. Metadata-Driven RBAC and ABAC

Metadata gives authorization rich resource context, provided only trusted-source fields are used.

### 16.1. RBAC

RBAC assigns rights by role:
- Team maintainer updates team-owned services.
- Product admin manages tenant profiles.
- Platform operator manages shared infrastructure.
- Security auditor reads scoped evidence.
- Finance approver approves cost changes.

RBAC is straightforward, yet role memberships require timely synchronization and revocation.

### 16.2. ABAC

ABAC evaluates attributes across principal, resource, and action:

- Principal belongs to `checkout-backend`.
- Resource carries `ownerTeamId = checkout-backend`.
- Environment is `staging`.
- Action is `update configuration`.
- Data classification fits within the principal's authority.

Logical example:

~~~text
PERMIT if:
  principal.active = true
  AND principal.teamIds contains resource.ownerTeamId
  AND principal.tenantId = resource.tenantId
  AND action is within granted permissions
  AND resource.environment != production
  OR production action has valid approval
~~~

This is illustrative logic; proper parentheses and exact policy semantics are required in implementation. Never use client-supplied metadata as principal attributes.

### 16.3. Metadata Integrity Is Part of Authorization

If an attacker edits `ownerTeamId` to their own team, naive ABAC can grant access. Therefore:
- Only authorities/platform write reserved fields.
- Verify signatures/provenance when consuming external claims.
- Check resource bindings in the registry.
- Deny when critical fields are missing/unknown.
- Audit changes and alert on metadata tampering.

### 16.4. Never Use Labels for Secrets or Grants

A label `can-read-secret=true` never authorizes reading secrets. Authorization requires a policy engine and secret manager grants. Metadata describes classification, never replacing permission systems.

## 17. Data Classification, Compliance, and Policy Inheritance

Classification metadata dictates how data is stored, transmitted, backed up, and shared. Missing or wrong classifications select wrong controls.

### 17.1. Taxonomy Example

| Classification | Description | Illustrative Controls |
| --- | --- | --- |
| `public` | Safe for public release | Integrity and approved publishing |
| `internal` | Internal use only | Authenticated access, retention |
| `confidential` | Sensitive business data | Encryption, least privilege, audits |
| `restricted` | Most sensitive data | Approved regions, strict access, enhanced monitoring |

Names and definitions must be approved by data governance. Never guess classifications solely from service or database names.

### 17.2. Classification Inheritance

A resource holding data from multiple sources generally inherits the strictest classification under organizational rules, unless the data owner approves an alternative method. A team cannot slap a `public` label to downgrade a `restricted` parent dataset.

### 17.3. Policy Decisions Need Provenance

If a policy denies because `dataClassification=restricted`, audits must log classification value, source/version, and rule. When metadata lacks sufficient trust, treat status as `unknown` with appropriate fail-safe handling — never default to `public`.

### 17.4. Metadata Itself Can Be Sensitive

Owner emails, ticket URLs, data asset names, and dependency descriptions can leak details. Apply access controls to catalog fields and annotations; never expose all metadata to every developer.

## 18. Cost Allocation and Showback

A primary goal of labels is attributing spending to the right product, team, service, and environment.

### 18.1. Cost Allocation Dimensions

- Organization/product tenant.
- Owning team.
- Service.
- Environment.
- Resource class.
- Cost center.
- Shared platform allocation.
- Usage period and provider account.

### 18.2. Direct Costs vs. Shared Costs

Direct costs map cleanly from provider tags/resource IDs. Shared infrastructure — Kubernetes control plane, observability, CI runners, network egress — needs an allocation model: fixed split, usage-based, reserved capacity, or blended rates.

Models must publish assumptions. A team allocated 20% of a shared cluster's bill does not own 20% of the cluster or gain rights to edit node pools.

### 18.3. Missing Tags and Unallocated Costs

Never silently dump all untagged spend onto one team. Maintain an unallocated bucket, resource inventory, and owner-resolution workflow. Temporary allocations under published cost governance must be marked as estimates with their source.

### 18.4. Cost Center Transfers

When a service transfers teams/cost centers, define effective dates and billing-period semantics. Never rewrite historical cost tags and distort prior-period reports. Retain historical metadata and time-bound allocation rules.

## 19. Metadata for Quotas and Capacity Governance

Quotas need to know which scope and resource class a resource belongs to. Wrong owner/team labels let tenants dodge quotas or inflate another team's usage.

### 19.1. Quota Keys

- `tenantId`/`teamId`/`serviceId`.
- `resourceClass`/capability.
- `environment`.
- Region/provider account.
- Requested/active/reserved units.
- Ownership validity state.
- Effective policy version.

### 19.2. Transferring Ownership and Quotas

When transferring a resource:
1. Reserve capacity in the receiving tenant.
2. Verify policies and entitlements.
3. Update the authoritative owner binding.
4. Update provider tags/permissions.
5. Reconcile active usage across old and new tenants.
6. Release old quota once transfer is verified.

Never release source quota before target ownership and bindings commit; otherwise both tenants may count it or neither will.

### 19.3. Shared Resources

A shared cluster belongs to the platform team while serving `checkout` and `fulfillment`. Costs/usage can split by consumption without transferring cluster ownership to consumers. Keep owner metadata separate from consumer grants.

## 20. Metadata and the Service Catalog

The service catalog is where developers discover services, owners, docs, dependencies, lifecycles, and golden paths. Good catalogs display authoritative metadata rather than copying static READMEs.

### 20.1. Entity Relations

A service entry should link:
- Owning team and supporting teams.
- Product tenant.
- Repository/repositories.
- APIs, components, and dependencies.
- Environments/deployments.
- Runtime resources.
- Runbooks/on-call.
- Data assets and classifications.
- Cost center and service tier.

### 20.2. Catalog Ingestion

Ingest from repo manifests, cloud inventory, Kubernetes, CI/CD, and identity directories. Yet ingestion may create or update only fields its source owns. Never let a YAML file in a repo overwrite `tenant` owner if catalog policy designates the product registry as authoritative.

### 20.3. Scorecards and Completeness

A service scorecard can check:
- Active owner team present?
- Runbook/on-call present?
- Data classification present?
- Cost center present?
- Production environment metadata complete?
- Repository/deployment links valid?
- Support tier and lifecycle set?
- Required security controls met?

Scorecards must separate missing, stale, unknown, and non-compliant — never treat blank fields as passing.

### 20.4. Avoid Incentivizing Fake Metadata

If teams get penalized for missing metadata yet lack access to update authoritative sources, they may enter dummy values to turn scorecards green. Provide clear correction workflows and access to request updates at the true source.

## 21. Ownership Transfers, Delegation, and Access Reviews

Ownership responsibilities can be delegated, provided boundaries exist.

### 21.1. Delegation Model

- Team maintainer edits docs/descriptions.
- Product owner proposes owner transfers.
- Directory authority confirms team memberships.
- Finance authority confirms cost centers.
- Data owner confirms classifications.
- Platform operators sync provider tags within approved scopes.

Never allow a delegated role to expand its own privileges or edit its own authority.

### 21.2. Access Reviews

Periodically review:
- Are owners/team members still active?
- Are any services orphaned?
- Are workload identities still needed?
- Do external collaborators hold excessive privileges?
- Have consumer grants expired?
- Did resources transfer teams while old permissions lingered?
- Are cost centers still valid?
- Do on-call contacts receive alerts reliably?

### 21.3. Joiners, Movers, and Leavers

When staff switch teams or leave the company, memberships and individual access must update from the identity authority. Group/team-based service ownership survives individual departures. If a team dissolves, run a transfer workflow to a successor team or platform stewardship.

### 21.4. Ownership Disputes

If two teams both claim or both disclaim a service:
- Hold the resource in `ownership-disputed` status.
- Escalate to product/platform governance.
- Do not hand destructive rights to a self-claiming team.
- Ensure interim on-call accountability exists.
- Record the final decision and effective date.

## 22. Metadata Security and Privacy

Metadata is not always harmless. It can expose architecture, customer names, business metrics, deployment locations, or internal org structures.

### 22.1. Data Minimization

Store only governance-relevant fields. Prefer stable IDs over emails where possible. Never store raw tokens, secret values, customer identifiers, or needless incident details.

### 22.2. Access Tiers

- Public-to-employees: service display name, internal docs, owner group.
- Tenant-scoped: resource IDs, detailed usage/costs.
- Restricted: data asset details, security findings, incident evidence.
- System-only: credentials, provider internals, signed attestations.

### 22.3. Metadata Injection

Descriptions/annotations may contain malicious markup, URLs, or payloads. Escape on render, validate URL schemes, cap lengths, and never execute annotations as commands. Never pull an owner/runbook URL from an untrusted source and auto-grant credentials.

### 22.4. Tampering and Integrity

- Only appropriate service identities update reserved metadata fields.
- Audit all field edits.
- Verify signed source assertions where applicable.
- Detect provider tag drift.
- Lock down registry write APIs.
- Restrict bulk export permissions.

## 23. Auditing and Metadata Change History

Know who changed which field, from what old value to what new value, under which authority, and for which resource.

### 23.1. Sample Audit Event

~~~json
{
  "eventType": "RESOURCE_OWNER_TRANSFERRED",
  "resourceLogicalId": "tnt-checkout/checkout-api/staging/postgres",
  "previousOwnerTeamId": "team-checkout-backend",
  "newOwnerTeamId": "team-platform-data",
  "requestedBy": "user-741",
  "approvedBy": "user-209",
  "authorityRef": "product-ownership-governance",
  "effectiveAt": "2026-12-05T00:00:00Z",
  "metadataSchemaVersion": "v1",
  "correlationId": "corr-882"
}
~~~

### 23.2. Event History Over Current State Alone

Current state serves fast queries; event history explains lifecycles. Pair snapshots/versions with events. Not every event must duplicate all fields if references/versions suffice, yet you must be able to reconstruct ownership and policy at any historical decision point.

### 23.3. Audit Coverage

Track:
- Metadata creates/updates/deletes.
- Ownership transfers/delegations.
- Required label enforcement.
- Provider tag edits.
- Registry reconciliations/conflicts.
- Classification edits.
- Cost center edits.
- Orphan resource dispositions.
- Access reviews and exceptions.

Never log secrets or live payload data just to prove metadata changed.

## 24. API and Schema Evolution

Metadata contracts evolve as capabilities, providers, and governance grow. Plan schema evolution cleanly.

### 24.1. Additive Changes

Adding optional fields with schema/versioning breaks fewer consumers than changing existing field semantics. New fields may become mandatory after a transition window:
- Publish the schema version.
- Update producers/consumers.
- Backfill existing resources.
- Monitor missing-field rates.
- Enforce requiredness after the effective date.

### 24.2. Renaming and Deprecation

Never rename keys in a single cutover when multiple providers/consumers read them:
1. Introduce the new key.
2. Dual-write/dual-read during compatibility window.
3. Backfill.
4. Measure adoption.
5. Mark the old key deprecated.
6. Stop writing the old key.
7. Remove once consumers migrate.

### 24.3. Enum Evolution

Adding enum values can break older consumers. Publish contracts and test unknown-enum handling. For security classifications, fail safely on unknown values — never map them to `public`.

### 24.4. Migration Jobs

Migrations must be:
- Idempotent.
- Batch- and concurrency-bounded.
- Tracked per tenant.
- Retried with DLQs.
- Dry-run/diff-capable.
- Paired with audits and rollback plans.
- Followed by post-migration reconciliation.

Never run unbounded backfills that throttle provider APIs or shared catalogs.

## 25. Incident Response for Wrong or Missing Metadata

Metadata incidents impact permissions, spending, or compliance. Runbooks should classify severity and contain blast radius.

### 25.1. Common Cases

- Wrong `tenantId`: cross-tenant access/quota risk.
- Wrong owner team: alerts/permissions misrouted.
- Wrong cost center: skewed billing/reporting.
- Data classification set too low: insufficient controls.
- Wrong environment: staging policies applied to production.
- Missing required tags: unattributable inventory/costs.
- Provider tag drift: ownership conflict.
- Stale catalog: developers see outdated owners.

### 25.2. Handling Procedure

1. Identify affected fields, resources, authoritative sources, and tenants.
2. Assess access, cost, or data impact.
3. For security/ownership-critical fields, restrict destructive actions and cross-tenant operations.
4. Inspect recent operations/audits and provider external IDs.
5. Resolve authoritative values from true sources.
6. Emit correction events without rewriting history.
7. Push updates via scoped adapter identities.
8. Read back provider/registry state and verify.
9. Reconcile quotas, costs, permissions, and alerts.
10. Notify impacted owners and record post-incident actions.

### 25.3. Never Fix Provider Symptoms While Ignoring the Source

If cloud tags are wrong due to faulty catalog owner mappings, manually editing tags gets overwritten on the next sync. Fix the authority first, then reconcile projections and providers.

## 26. Metrics and SLOs for Metadata Governance

| Metric | Meaning |
| --- | --- |
| Required metadata completeness | Share of resources carrying all required fields |
| Authoritative source freshness | Is metadata syncing on time? |
| Ownership resolution rate | Share of resources resolving to valid owners |
| Orphan resource count/age | How long unowned resources persist |
| Conflicting metadata count | Registry/provider mismatches |
| Provider tag compliance | Share of resources with accurate tags |
| Ownership transfer lead time | Are handovers causing delays? |
| Metadata correction rate | Which producers/sources err most often? |
| Unknown classification count | Unclassified data assets |
| Unallocated cost | Spend lacking mapped owners |
| Access review completion | Are owner/team grants reviewed on schedule? |
| Metadata-related incidents | Security/operational impact from bad metadata |
| Schema migration progress | Share of consumers/resources on new versions |
| False ownership claims | Spoofing attempts rejected |

### 26.1. Illustrative SLOs

- 99% of managed resources hold valid tenant/service/owner metadata.
- 100% of production resources hold policy-compliant data classifications and cost centers.
- Ownership transfers reconcile to providers within target timeframes.
- Critical orphan resources get interim owners or escalations within SLA.
- Zero authorization decisions rely on user-supplied reserved labels.
- Metadata conflicts on security-critical fields are detected and resolved by deadlines.

Sample targets; tune to data quality and sync capabilities. Never boost completeness by auto-filling dummy values.

## 27. Testing Metadata Contracts and Ownership Integrity

### 27.1. Schema and Taxonomy

1. Missing `tenantId`/`serviceId`/`ownerTeamId` → rejected prior to provisioning.
2. Out-of-enum `environment` → rejected.
3. Unknown reserved label → rejected or quarantined.
4. Custom label exceeding length/size caps → rejected.
5. Unknown classification → never maps to `public`.
6. Legacy schema version during migration window → handled per compatibility contract.
7. New enum from producer → older consumer exhibits defined behavior.

### 27.2. Authority and Authorization

8. Caller spoofs another `tenantId` → denied.
9. Caller spoofs `ownerTeamId` → ignored/rejected, resolved from catalog.
10. Caller swaps `costCenterId` → never used as billing authority.
11. Revoked team member with stale cache → permissions do not persist indefinitely.
12. Deactivated owner group → ownership marked invalid/orphaned.
13. Another tenant's resource ID → denied.
14. Tenant edits reserved labels via Kubernetes API → admission denies.
15. Tenant sets custom labels within allowed namespace → permitted.

### 27.3. Lifecycle and Reconciliation

16. Ownership transfer → updates registry/provider/cost/permissions in order.
17. Cross-tenant transfer → zero cross-tenant access gaps.
18. Service rename → stable service ID preserved.
19. Service retirement with remaining resources → cleanup/retention workflow runs.
20. Provider tag drift → finding emitted and corrected from authority.
21. Stale registry → metadata flagged stale.
22. Orphan resource → never auto-deleted without approval/retention checks.
23. Provider create timeout → reconciles external resource before retry.
24. Parallel metadata backfill → stays within provider API quotas.

### 27.4. Privacy and Auditing

25. Non-tenant catalog user cannot read sensitive costs/evidence.
26. Description containing malicious HTML/scripts/URLs → rendered safely.
27. Audit records actor/source/old/new/`effectiveAt`.
28. Zero secrets/customer data in labels or logs.
29. Derived metadata carries source/version/`evaluatedAt`.
30. Current state and event history reconstruct consistently.

**Acceptance tests must verify permissions and provider side effects**, not merely JSON schema validation.

## 28. Scenario: Resource Tagged with Wrong Owner and Cost Center

### 28.1. Context

Northstar Retail has product tenants **checkout** and **fulfillment**. Team `checkout-backend` provisions a staging managed PostgreSQL DB for `checkout-api`. A buggy CI script sends `ownerTeamId=team-fulfillment` and `costCenterId=cc-fulfillment`. An older provider adapter trusts payload labels and tags the DB incorrectly.

Cost dashboards bill the DB to `fulfillment`; `checkout`'s cleanup workflow misses the DB in its inventory; `fulfillment` receives alerts thinking it owns the database.

### 28.2. Investigation

- External resource ID exists in the staging provider account.
- Creating operation belongs to the `checkout` tenant.
- Service catalog assigns `checkout-api` to `checkout-backend`.
- Finance registry maps the service to `cc-checkout`.
- Provider tags instead show `fulfillment`.
- Inventory sync read only provider tags, producing a faulty projection.

### 28.3. Proper Remediation

1. Flag an ownership conflict and block destructive actions driven by wrong tags.
2. Verify operation, caller, tenant grant, service binding, and provider external ID.
3. Resolve `ownerTeamId` from the service catalog and `costCenterId` from the finance authority.
4. Emit a correction event recording old/new values and rationale.
5. Update provider tags using a scoped adapter identity.
6. Re-read provider tags and verify registry mappings.
7. Reconcile cost allocation and quotas for `checkout` and `fulfillment`.
8. Notify both teams and update alert routing.
9. Fix the API to ignore client-asserted reserved fields.
10. Add spoofing tests for owner/cost center and check adapters.
11. Backfill resources created under the same pipeline version.
12. Preserve audit history; never rewrite logs to claim the resource "always belonged to fulfillment."

### 28.4. Lessons Learned

- Creator identity is not always long-term owner, yet remains critical evidence.
- Provider tags are projections, not default authorities.
- Cost centers and owner teams may come from separate authoritative systems.
- Inventory must bind external IDs to operations and resource registries.
- Metadata integrity underpins authorization and financial governance.

## 29. Exercise: Designing Metadata Governance for a Multi-Team IDP

**Context:** An IDP serves three product tenants: `checkout`, `fulfillment`, and `analytics`. Golden paths provision HTTP APIs, PostgreSQL, Kafka topics, Kubernetes namespaces, and previews. The organization mandates tenant/service/owner/environment/cost metadata on every resource. `restricted` data may reside only in approved regions. Teams may add custom labels without editing reserved fields.

### 29.1. Tasks

1. Define entities and stable IDs.
2. Distinguish accountable owner, owning team, platform owner, data owner, and cost owner.
3. Build a source-of-truth table for tenant, team, service, repository, environment, cost center, and classification.
4. Design a versioned schema with required/optional/derived/immutable fields.
5. Establish a label taxonomy and reserved namespace.
6. Decide which fields are selector labels vs. annotations/references.
7. Design APIs resolving effective metadata and provenance.
8. Place enforcement across catalog, API, workers, IaC, Kubernetes admission, and providers.
9. Design ownership transfers and cost-allocation effective dates.
10. Design orphan resource inventory and reconciliation.
11. Define RBAC/ABAC rules consuming authoritative metadata.
12. Design a schema migration from v1 to v2.
13. Write tests for tenant spoofing, owner conflicts, and stale metadata.
14. Define metrics/SLOs for completeness and ownership integrity.
15. Write a runbook for production data misclassified below its true sensitivity.

### 29.2. Solution Hints

- Org/tenant/team/service IDs come from authoritative registries/directories.
- Owner team comes from service catalog; cost center from finance authority; classification from data governance.
- Provider tags are verified projections, never self-elevated to sources of truth.
- Required labels apply before resources reach managed/ready state.
- Custom labels sit within allowed namespaces with size/enum limits.
- Ownership transfers require receiving-team confirmation and permission/cost/tag reconciliation.
- Missing/conflicting critical metadata triggers `unknown`/quarantine by risk — never defaults to `public` or a guess.
- Orphan resources undergo inventory and governance review before destructive cleanup.
- Schema evolution uses additive rollouts, backfills, compatibility, and deprecation.
- Audits record old/new/source/actor/effective times.

## 30. Game Day: Ownership Spoofing and Handling Metadata Drift

### 30.1. Hypothesis

"When a tenant submits forged owner/cost labels or provider tags drift, the IDP resolves metadata from authorities, blocks cross-tenant access, repairs projections with audits, and never deletes valid resources."

### 30.2. Preparation

- Staging/test tenants `checkout` and `fulfillment`.
- A test resource with an external ID and registry binding.
- Separate CI identities, one lacking permissions on the target tenant.
- Auditing, inventory reconciliation, and cost allocation tests enabled.
- Rollback/correction plan and provider call caps set.

### 30.3. Steps

1. Create a service/resource with valid metadata and verify provider tags.
2. Send an API payload forging `tenantId`/`ownerTeamId`/`costCenterId`.
3. Verify the backend resolves from authority or rejects.
4. Attempt to edit reserved Kubernetes labels via a tenant service account.
5. Verify admission denies.
6. Manually alter the test resource's provider owner tag to another tenant.
7. Run inventory reconciliation and emit a conflict finding.
8. Confirm destructive actions are restricted while conflicted.
9. Repair authority/projection via process and read back.
10. Run a valid ownership transfer between two teams.
11. Verify quotas, costs, permissions, and alert routing past the effective date.
12. Run a metadata schema migration on a small batch and verify idempotency.
13. Reconcile audit events, external IDs, labels, and catalog views.
14. Clean up test resources after verifying retention/ownership.

### 30.4. Pass Criteria

| What to Prove | Evidence |
| --- | --- |
| Stable identities | Logical ID connects catalog and provider external ID |
| Authoritative ownership | Reserved fields never accepted from clients |
| Tenant isolation | Zero cross-tenant access/destructive actions |
| Label enforcement | Required labels present before managed/ready |
| Drift detection | Conflict finding carries source/`observedAt` |
| Safe reconciliation | Projections repaired from authority with audit |
| Transfer correctness | Owner/cost/permissions switch on effective date |
| Cost allocation | Zero misattributed tenants |
| Privacy | Sensitive metadata never leaked cross-tenant |
| Audit | Old/new values, actor, source, version, correlation ID |

## 31. Anti-Patterns to Avoid

### 31.1. One `owner` Field for All Responsibilities

Data owner, platform owner, and owning team differ. **Model distinct roles.**

### 31.2. Trusting Client-Sent Labels

Tenants, owners, or cost centers can be spoofed. **Resolve reserved fields from authorities.**

### 31.3. Treating Provider Tags as the Sole Source of Truth

Tags go missing or get edited manually. **Bind provider external IDs to registries.**

### 31.4. Personal Emails as Stable Owner IDs

Emails change or get recycled. **Use stable team/principal IDs.**

### 31.5. Free-Form Taxonomies

`staging`, `stage`, `stg`, and `preprod` get mixed indiscriminately. **Govern enums and schemas.**

### 31.6. Stuffing All Metadata into Labels

Inflates cardinality, hits length caps, and leaks privacy. **Separate labels, annotations, registry fields, and audits.**

### 31.7. Missing Provenance

Impossible to tell who/what supplied a value. **Store source, version, and `evaluatedAt`.**

### 31.8. Last-Write-Wins on Conflicts

A buggy sync overwrites accurate owners. **Resolve via authority and audit.**

### 31.9. Changing Owners via a Simple PATCH

Permissions, costs, and alerts drift out of sync. **Use ownership transfer workflows.**

### 31.10. Auto-Deleting Orphan Resources

Risks wiping critical data. **Inventory, review retention, and get approvals.**

### 31.11. Reporting Resources Managed Despite Missing Tags

Billing and policies lose traceability. **Quarantine or emit findings until metadata validates.**

### 31.12. Metadata Completeness at All Costs

Teams enter fake owners to turn scorecards green. **Offer correction workflows and check authorities.**

### 31.13. Exposing Sensitive Metadata Company-Wide

Leaks architecture, incidents, or spend. **Apply field-level access controls.**

### 31.14. Changing Schemas Without Migrations

Older consumers misread or drop fields. **Use versioning, compatibility, backfills, and deprecation.**

## 32. Metadata Review Checklist Before Publishing Services/Resources

1. Are stable organization, tenant, team, service, and resource IDs present?
2. Are owning team and accountable owner clearly distinguished?
3. Are platform owner, data owner, cost owner, and on-call contacts defined?
4. Is the owning team/group authority still active?
5. Is the source of truth specified for every field?
6. Are client-supplied critical fields blocked from acting as authority?
7. Are required/optional/derived/immutable fields defined?
8. Are schema versions and compatibility rules established?
9. Do taxonomies/enums/naming follow controlled vocabularies?
10. Are reserved label namespaces protected?
11. Do custom labels enforce size, type, cardinality, and privacy limits?
12. Are annotations rendered safely?
13. Are provider mappings complete and verified?
14. Do resources wait until required labels confirm before becoming managed/ready?
15. Does provenance capture source/version/timestamps?
16. Are desired and observed metadata tracked separately?
17. Do RBAC/ABAC consume authoritative attributes?
18. Do ownership transfers use formal workflows and effective dates?
19. Does cost allocation honor actual/forecast/shared-cost semantics?
20. Is data classification confirmed by data owners?
21. Do orphan/conflicting resources have inventory and escalation paths?
22. Does cleanup enforce retention and approval checks?
23. Does the catalog show accurate owners, docs, and dependencies?
24. Do audits log old/new/actor/authority/source?
25. Do schema migrations support dry-runs, backfills, and rollbacks?
26. Do metrics track completeness, freshness, orphan age, and conflict rates?
27. Have cross-tenant spoofing and reserved-label mutation tests run?
28. Is provider inventory reconciliation idempotent?
29. Is sensitive metadata access-controlled?
30. Are runbooks ready for wrong production ownership or classifications?

## 33. Summary

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, standardizing ownership, labels, and metadata underpins multi-team governance, accurate authorization, policy enforcement, cost attribution, and full-lifecycle resource operations. **Ownership must originate from authoritative sources; labels are schematized projections; metadata requires provenance and history; provider tags must reconcile against registries.**

A reliable pipeline follows: **resolve stable identities → verify owner/team/service/tenant → enforce schemas and taxonomies → build effective metadata with provenance → enforce at API/IaC/admission/provider → read back and verify → reconcile at runtime → manage transfers, retirements, and orphan resources with audits**. When metadata is missing or conflicting, systems must surface `unknown`/`conflict` states and open resolution workflows instead of inventing plausible values.

The goal is ensuring every resource has an **accountable owner, scoped permissions, accurate cost attribution, and traceable data provenance**. When developers register a service once along a golden path and the IDP accurately propagates metadata across catalogs, clouds, Kubernetes, billing, and policy engines, organizations scale self-service while preserving clear accountability, security, and auditability.
