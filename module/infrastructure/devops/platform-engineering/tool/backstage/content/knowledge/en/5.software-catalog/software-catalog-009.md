# Establishing Shared Organizational Metadata Conventions with Backstage Software Catalog

## 1. Why Does an Organization Need Shared Metadata Conventions?

In the **DEVOPS_BACKSTAGE** module, Backstage provides a developer portal combining **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** into a self-service experience. As the number of services, APIs, libraries, teams, and systems grows, individual teams may declare entities in their own ways. One team uses `team`, another uses `owner-team`; one writes `tier-1`, another writes `critical`; one service uses the `commerce` namespace, while another puts the team name in the namespace. The Catalog can still ingest these descriptors, but the data becomes hard to search, hard to compare, and difficult to use as input for automation.

**Shared metadata conventions** are a set of principles and a data dictionary that help every team describe entities in a common language. The conventions should clearly answer:

- By which name and namespace is an entity identified?
- How does the organization classify Components, APIs, Resources, Systems, and Domains?
- Which kind of entity must owner point to?
- How are type, lifecycle, tier, runtime, and data classification values standardized?
- When should labels, tags, annotations, and `spec` fields be used?
- Who owns the metadata dictionary, who approves changes, and how is non-compliant data detected?

The goal is not to force every team into a massive metadata schema. The goal is to establish a **consistent core** while allowing controlled extensions per domain and integration.

## 2. Design Principles

Good conventions should rest on the following principles:

1. **Clear semantics:** each field answers one specific question; never reuse the same key for multiple concepts.
2. **Value dictionary:** classification fields have defined value sets, explanations, and examples.
3. **Stability over time:** entity identifiers do not change merely because display names or org charts change.
4. **Reliable data sources:** identify who creates, who updates, and which system is the source of truth for each field.
5. **Automatable validation:** conventions are specific enough to write policies, schema checks, or CI validation.
6. **Put data in the right place:** standard Catalog fields belong in `metadata` or `spec`; integration metadata belongs in annotations; discovery keywords belong in tags.
7. **Do not expose sensitive data:** Catalog metadata is widely readable by users; never store tokens, passwords, private keys, or unnecessary personal data.
8. **Governed evolution:** include versioning, migration windows, and deprecation processes for old values.

Conventions should be designed collaboratively with Platform, SRE, Security, domain owners, and developer team representatives. If a single group invents a taxonomy without validating real needs, other teams will often invent custom fields to work around it.

## 3. Dividing Metadata by Layer

Before choosing field names, distinguish four layers of data in an entity descriptor:

| Layer | Where Declared | Question to Answer | Example |
| --- | --- | --- | --- |
| Identity and descriptive info | `metadata` | Who is the entity and how is it displayed? | `name`, `namespace`, `title`, `description` |
| Classification and extensions | `metadata.labels`, `metadata.tags`, `metadata.annotations` | Which category does it belong to, what keywords find it, which tools link to it? | `platform.example.com/tier`, `java`, `github.com/project-slug` |
| Business semantics and relations | `spec` per `kind` | What type, lifecycle, owner, system, and relations does the entity have? | `type`, `lifecycle`, `owner`, `system`, `dependsOn` |
| Management source and Catalog status | Managed by Catalog/providers or generated during ingestion | Where did the entity come from and how is it managed? | Location/origin management annotations maintained by the Catalog |

Do not create a custom annotation to replace an existing standard field. For example, a Component's owner should be declared in `spec.owner`; do not create `metadata.annotations.owner-team` as an out-of-sync duplicate.

## 4. Building a Metadata Dictionary

A metadata dictionary is the organization's authoritative standard document. Each field should document at least:

- **Standard name** and location in the entity descriptor.
- **Business definition:** what the field describes and what it does not describe.
- **Data type:** string, list, entity reference, or map.
- **Required/optional:** which entity kinds or groups it applies to.
- **Valid value set:** allowed values, meanings, and examples.
- **Source of truth:** repository, CMDB, IdP, CI/CD system, or owner.
- **Maintainer:** team authorized to propose and approve changes.
- **Validation rules:** format, relation, and completeness checks.
- **Lifecycle policy:** how values are replaced, deprecated, and removed.

Example excerpt of a shared dictionary:

| Standard Field | Location | Definition | Values/Format | Scope |
| --- | --- | --- | --- | --- |
| Entity name | `metadata.name` | Stable identifier, unique within kind/namespace | Lowercase slug per convention | All entities |
| Namespace | `metadata.namespace` | Naming scope in the Catalog | Organization-managed namespace; defaults to `default` if omitted | All entities |
| Display name | `metadata.title` | Human-readable name | Short string, spaces allowed | Entities needing display |
| Description | `metadata.description` | Core capability and scope | One or a few short sentences, no secrets | Discoverable entities |
| Component type | `spec.type` | Technical/functional form of Component | `service`, `website`, `library`, `worker`, `job` per internal taxonomy | Component |
| Lifecycle | `spec.lifecycle` | Operational stage of Component | `experimental`, `production`, `deprecated` per org policy | Component |
| Owner | `spec.owner` | Responsible team/individual | Entity reference to an appropriate Group or User | Component, API, Resource, and supported kinds |
| Tier | Label `platform.example.com/tier` | Operational criticality level | `tier-1`, `tier-2`, `tier-3` | Criticality-assessed entities |
| Runtime | Label `platform.example.com/runtime` | Primary execution platform | `java`, `nodejs`, `python`, `go`, `dotnet`, `other` | Components with a runtime |
| Data classification | Label `platform.example.com/data-classification` | Sensitivity level of data processed by the service | Values per Security policy | Data-processing entities |
| Repository | SCM annotation | Source repository link | Convention supported by integration | Entities with a source repository |

The values in this table are **taxonomy examples**, not mandatory default Backstage enums. Organizations must align them with actual operational, security, and technology policies. A field should only be made mandatory when teams have a reliable way to obtain the data.

## 5. Standardizing Identity: kind, name, and namespace

### 5.1. Choose the Right kind for the Entity's Nature

Do not use one generic entity type for everything. Agree on how core kinds are used:

| Kind | Used to Describe | Example |
| --- | --- | --- |
| `Component` | Software component that can be owned and developed | API, website, worker, library |
| `API` | Provided communication contract | REST API, GraphQL API, event API |
| `Resource` | Infrastructure/resource used or depended on by software | Database, bucket, queue |
| `System` | Group of Components and APIs delivering a product/business capability | Commerce Platform |
| `Domain` | High-level business area | Commerce, Identity |
| `Group` | Organizational team owning or collaborating | Payments Team, Platform Team |
| `User` | User identity in the Catalog model | User synced from an identity source |

For example, `payments-api` is usually a Component; the HTTP contract it provides is an API; the database it accesses can be a Resource. Do not mark all three objects as Components just for convenience.

### 5.2. Name Conventions

Pick a predictable naming pattern, such as:

~~~text
<capability>-<role>
~~~

| Type | Example |
| --- | --- |
| Component API | `payments-api`, `orders-api` |
| Website | `customer-portal`, `developer-portal` |
| Worker | `invoice-worker`, `notification-worker` |
| Resource | `orders-db`, `events-queue` |
| System | `commerce-platform`, `identity-platform` |
| Domain | `commerce`, `identity` |

Do not include environments like `dev`, `staging`, or `prod` in entity names unless the environment is an independent entity in the Catalog model. Environment-specific deployment info can be represented using resources, relations, or appropriate integration metadata.

### 5.3. Namespace Conventions

Define clearly what a namespace represents. An organization might use namespaces per business unit, subsidiary, or tenant. Avoid using namespaces merely to record the owning team, since owner already has its own relation field.

Examples:

~~~text
component:commerce/payments-api
component:platform/developer-portal
group:commerce/payments-team
system:commerce/commerce-platform
~~~

A full entity reference takes the form `<kind>:<namespace>/<name>`. If namespace is omitted in a descriptor, the Catalog uses the default namespace `default`. Choose one shared convention and apply it consistently; changing namespaces after many referencing relations exist increases migration cost.

Namespace is a naming scope within the Catalog, **not an authorization boundary or tenant isolation mechanism**. If an organization needs to restrict who can view or edit entities, design Catalog permissions and access controls at the appropriate layer rather than relying on namespace separation to protect data.

## 6. Standardizing type, lifecycle, and ownership

### 6.1. spec.type: Functional Category

For a Component, `spec.type` describes what kind of Component it is. For example, an organization might define:

| Value | Meaning | Example |
| --- | --- | --- |
| `service` | Backend service or API runtime | `payments-api` |
| `website` | Web/frontend application | `developer-portal` |
| `library` | Library shared by multiple packages | `auth-client` |
| `worker` | Background process handling jobs/tasks | `invoice-worker` |
| `job` | Scheduled or batch task | `billing-reconciliation` |

This is an organization-managed taxonomy. Avoid creating overlapping values such as `backend`, `api-service`, and `server` if they represent the same category of Component without distinct definitions.

### 6.2. spec.lifecycle: Lifecycle Stage

A common convention is:

- `experimental`: under experimentation, not yet committed to run as an official service.
- `production`: actively used in official production operations.
- `deprecated`: scheduled for retirement or replacement; migration path should be specified.

Lifecycle is not synonymous with deployment environment. A Component may be running in production while its lifecycle is deprecated because the organization is replacing it. Never use lifecycle to record `dev`, `test`, `staging`, or `prod`.

If additional stages such as `sunset` or `maintenance` are needed, agree on their semantics and how automation handles them before adding new values.

### 6.3. spec.owner: Responsibility Must Point to an Entity

Ownership rules should require Components to have a clear owner pointing to a Group/User recognized by the Catalog. For team-operated services, prefer Group:

~~~yaml
spec:
  owner: group:commerce/payments-team
~~~

Do not write free-form names like `Payments Team`, arbitrary emails, or Slack channels into `spec.owner`. Owner data must be an entity reference. If the team does not exist yet, sync or declare the Group first, then link the Component.

An ownership policy should specify:

- Who has permission to create and modify Groups?
- Which Group is the official owner of a service?
- How are services without owners or from dissolved teams handled?
- Are Users allowed as direct owners, or only Groups?
- Who is responsible for updating owner during service handovers?

## 7. Domain and System Model

To give the Catalog a business-level view, organizations can use:

- **Domain**: broad business area, e.g., Commerce or Identity.
- **System**: collection of Components/APIs serving a product or capability, e.g., Commerce Platform.
- **Component**: concrete software unit, e.g., Payments API or Orders Worker.

Typical relationships:

~~~mermaid
flowchart TD
  Domain["Domain: commerce"]
  System["System: commerce-platform"]
  API["Component: orders-api"]
  Worker["Component: invoice-worker"]
  DB["Resource: orders-db"]
  Contract["API: orders-http-api"]
  Domain --> System
  System --> API
  System --> Worker
  API -->|"dependsOn"| DB
  API -->|"providesApi"| Contract
~~~

Concise descriptor examples:

~~~yaml
# system.yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: commerce-platform
  namespace: commerce
  title: Commerce Platform
spec:
  owner: group:commerce/commerce-team
  domain: commerce
~~~

~~~yaml
# component.yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  namespace: commerce
spec:
  type: service
  lifecycle: production
  owner: group:commerce/orders-team
  system: commerce-platform
  dependsOn:
    - resource:commerce/orders-db
  providesApis:
    - orders-http-api
~~~

In the example, System links to Domain via `spec.domain`; Component links to System via `spec.system`. Referenced entities such as Domain, Group, Resource, and API must be registered and resolve properly. Do not add a `spec.domain` field to Component if that kind's schema does not define it.

## 8. Standardizing labels, tags, and annotations

### 8.1. Labels for Controlled Classification Attributes

Organizations should pick a domain prefix they control, such as `platform.example.com/`, and publish a key catalog:

| Label key | Example values | Meaning |
| --- | --- | --- |
| `platform.example.com/tier` | `tier-1`, `tier-2`, `tier-3` | Operational importance level |
| `platform.example.com/runtime` | `java`, `nodejs`, `python`, `go` | Primary runtime |
| `platform.example.com/criticality` | `critical`, `high`, `medium`, `low` | Impact level if the service is disrupted |
| `platform.example.com/data-classification` | `public`, `internal`, `confidential`, `restricted` | Data classification per Security policy |
| `platform.example.com/compliance-scope` | `pci`, `none`, or defined scope codes | Compliance control scope |

Not every entity needs every label. The dictionary must state applicable entity kinds, data sources, and value rules. For instance, a data classification label only applies to entities processing or storing data; never attach it arbitrarily to a Group.

Do not create two keys representing the same thing—such as `tier` and `criticality`—unless the organization clearly defines how they differ. If tier measures operational priority while criticality measures business impact, document separate definitions, criteria, and owners.

### 8.2. Tags for Discovery

`metadata.tags` is a list of keywords helping users discover entities. Tags like `customer-facing`, `event-driven`, `payments`, or `data-platform` work well. Tags should not replace structured fields when values must be controlled or enforced in policies.

Tag conventions should include:

- Lowercase format with hyphens for readability.
- Avoid unnecessary singular/plural variants.
- Do not include personal information or secrets in tags.
- Free-form keywords can be allowed, though common tags should have a recommended list to minimize synonyms.

### 8.3. Annotations for Integrations

Annotations contain metadata for plugins or other systems. Prefer conventions published by Backstage or integrations:

~~~yaml
metadata:
  annotations:
    github.com/project-slug: acme/orders-api
    backstage.io/techdocs-ref: dir:.
~~~

If the organization needs custom annotations, use a domain prefix owned by the organization, e.g. `platform.example.com/service-id`. Documentation must state which consumer reads that key and what happens if the value is missing or invalid.

Do not overwrite Catalog-managed annotations, such as annotations related to managed location/origin or orphan status. Never put tokens, passwords, kubeconfigs, or private keys in annotations.

## 9. Complete Standardized Example for a Component

The example below combines identity, description, taxonomy, integrations, and relations:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  namespace: commerce
  title: Orders API
  description: API receiving and managing commercial order lifecycles
  tags:
    - customer-facing
    - order-management
  labels:
    platform.example.com/tier: tier-1
    platform.example.com/runtime: java
    platform.example.com/criticality: high
    platform.example.com/data-classification: confidential
  annotations:
    github.com/project-slug: acme/orders-api
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:commerce/orders-team
  system: commerce-platform
  dependsOn:
    - resource:commerce/orders-db
  providesApis:
    - orders-http-api
~~~

Before using this template, teams must verify that `group:commerce/orders-team`, `system:commerce/commerce-platform`, `resource:commerce/orders-db`, and the corresponding API already exist or have a registration flow. If a value such as tier or data classification has not yet been determined, do not guess a plausible-looking value; obtain it from the organization's designated source of truth.

## 10. Sources of Truth and Update Responsibilities

Metadata conventions only work when everyone knows who is responsible for the data. Establish an ownership matrix:

| Data | Suggested Source of Truth | Responsible Party | Sync Mechanism |
| --- | --- | --- | --- |
| Entity name and descriptor | Component repository or official catalog source | Development team/owner | Pull request, Catalog ingestion |
| Group and User | Identity provider or organizational directory | IAM/People Operations | Catalog provider/sync job |
| Owner | Relation in descriptor or agreed ownership source | Platform team and service owner | Metadata review, validation |
| Domain/System | Business architecture taxonomy | Domain owner/Architecture | Registration and approval workflow |
| Tier/criticality | SRE policy and business assessment | SRE/Product/Service owner | Periodic review or pipeline |
| Runtime | Manifest/build metadata or service owner declaration | Development team | CI or descriptor |
| Data classification | Data governance/Security | Data owner/Security | Approved classification process |
| Repository/TechDocs reference | SCM and documentation structure | Development team/Platform | Annotation in descriptor |

Avoid allowing the same field to be edited independently in multiple systems without precedence rules. For instance, if owner is synced from a CMDB, clarify whether the descriptor is permitted to override it. If the repository is the source of truth, pull request reviews must ensure the author is authorized and understands the new owner's responsibilities.

## 11. Governing Convention Changes

Taxonomies evolve as organizations adopt new technologies, split/merge domains, or revise policies. Publish a change process:

1. **Proposal:** requester describes the need, new field/value, applicable entities, and why existing values are insufficient.
2. **Review:** taxonomy owner checks for duplication, scope, data sources, and impact on policies/integrations.
3. **Approval:** Platform team together with relevant domain/Security/SRE stakeholders confirm the change.
4. **Update dictionary:** add definitions, examples, validation, and effective date.
5. **Migration:** plan replacement of old keys/values, updating entities and automation.
6. **Deprecation:** mark deprecated, announce deadlines, and remove only when consumers no longer depend on it.

Do not change the meaning of a label while keeping the same key. For example, if `tier-1` previously meant criticality but later shifts to SLA, create a new field or taxonomy rather than silently redefining it. If a key must be renamed, support a parallel transition period, migration, and consumer checks.

### Example Migration Table

| Old Value | Standard Value | Action |
| --- | --- | --- |
| `backend`, `api-service` | `service` | Update `spec.type` per new definition |
| `prod`, `live` | `production` | Normalize `spec.lifecycle` |
| `critical` in old key | `tier-1` or standard criticality | Clarify meaning before migrating |
| `owner-team` in annotation | `spec.owner` | Resolve Group and update entity reference |
| `node` | `nodejs` | Normalize runtime label if specified by dictionary |

Never run bulk string replacements without verifying the semantics of each value. The same word `critical` might be used for operational tier or data classification; migrations must rely on context and authoritative sources.

## 12. Validating and Enforcing Conventions

Multiple validation layers can be applied, from lightweight to strict:

| Layer | Check | Timing |
| --- | --- | --- |
| YAML/descriptor | Syntax, schema, and entity kind | Commit/CI or Catalog ingestion |
| Naming conventions | Name, namespace, and entity reference per policy | Pull request/CI |
| Completeness | Owner, type, lifecycle, and required fields per entity type | CI/Catalog policy |
| Taxonomy | Values of labels/tags/type/lifecycle exist in dictionary | CI or backend policy |
| Relationships | Owner, System, API, Resource references resolve | Catalog processing and periodic audits |
| Security | No disallowed secrets/PII, proper classification | Secret scanning and governance |
| Freshness | Key metadata updated on schedule | Periodic reporting |

Backstage Catalog has mechanisms to validate entities and process data through processors/providers; organizations can also extend validation/policies depending on their Backstage version and backend architecture. Valid YAML syntax does not mean internal conventions are satisfied. Place policies at the right layer and provide clear feedback so owners know which fields need fixing.

### Conceptual Validation Rule Example

~~~text
IF entity.kind == Component:
  REQUIRE metadata.name
  REQUIRE spec.type IN component_type_dictionary
  REQUIRE spec.lifecycle IN lifecycle_dictionary
  REQUIRE spec.owner resolves to an approved Group
  IF entity handles customer or regulated data:
    REQUIRE platform.example.com/data-classification
  IF entity is production-critical:
    REQUIRE platform.example.com/tier
~~~

This is a pseudo-rule illustrating policy intent, not runnable Backstage configuration syntax. When implementing, pick a policy mechanism suited to your Backstage version and organizational enforcement needs.

### Avoiding Turning Conventions into Bottlenecks

- Require only essential fields that the organization can sustainably maintain.
- Allow an `unknown` or unclassified value only with a clear definition, owner, and remediation deadline; avoid turning it into an indefinite default.
- Distinguish merge-blocking errors from warnings requiring follow-up.
- Provide templates and examples so teams declare things right from the start.
- Track the percentage of entities with valid owners, complete metadata, and compliant taxonomies rather than merely counting fields.

## 13. Embedding Conventions into Software Templates and TechDocs

Conventions are adopted much more effectively when built into service-creation workflows:

**Software Templates**

- Include standard metadata fields in Component creation forms.
- Pre-generate `catalog-info.yaml` with `kind`, `name`, `namespace`, `owner`, `type`, `lifecycle`, and appropriate labels.
- Populate Group/Domain/System lists from trusted data sources instead of free-text user input.
- Do not auto-assign tier or data classification before approved data exists.

**TechDocs**

- Publish the metadata dictionary, entity descriptor examples, and naming rules.
- Document who can modify the taxonomy and how to propose new values.
- Maintain migration guides and deprecated fields alongside convention docs.

**Software Catalog**

- Use owner and Domain/System relations to route accountability.
- Display useful labels/annotations for users and corresponding plugins.
- Monitor entities missing owners, violating taxonomy, or lacking clear management sources.

In this way, the Catalog consumes standardized data, Templates generate standardized data, and TechDocs publishes the definitions and governance processes.

## 14. Organizational Rollout Roadmap

A practical rollout can proceed in phases:

1. **Survey:** gather existing descriptors, group synonymous values, and identify fields currently consumed by plugins/automation.
2. **Core design:** standardize kind, name, namespace, owner, type, lifecycle, Domain/System, and essential labels.
3. **Pilot:** select one domain and apply the dictionary and templates to a representative group of Components.
4. **Automate:** add validation, non-compliance reporting, and reference checks.
5. **Scale:** publish conventions, onboard remaining domains, and integrate into pull request workflows.
6. **Iterate:** track quality, collect feedback, and govern taxonomy evolution.

You do not need to standardize every entity before starting to use the Catalog. Begin with fields delivering immediate value such as name, namespace, owner, type, and lifecycle; expand the taxonomy once consumers and stewards are ready.

## 15. Practice Exercise

**Scenario:** An organization has three domains: Commerce, Identity, and Developer Platform. Each domain has multiple Components and dedicated owning teams. Currently the Catalog has inconsistent values: `prod`, `production`, `live`; `backend`, `api-service`; owners are sometimes team names and sometimes personal emails.

**Requirements:**

1. Propose kind, name, and namespace conventions for the three domains.
2. Build a dictionary for `spec.type`, `spec.lifecycle`, and tier/runtime/data-classification labels.
3. Specify whether owner must be an entity reference to a Group or User; identify the Group sync source.
4. Define Domains/Systems and Component-to-System relations.
5. Categorize existing metadata into `metadata`, `spec`, labels, tags, or annotations.
6. Create a migration table for legacy values and set transition timelines.
7. Design at least three validation rules executable in CI or Catalog processing.
8. Embed required fields into a Software Template and publish the dictionary in TechDocs.

**Completion criteria:** Two different teams can create descriptors for the same type of Component while using identical definitions, keys, value sets, entity references, and validation checks. Key data has clear sources of truth and owners; new values follow an approval process.

## 16. Checklist for Catalog Administrators

- [ ] A published metadata dictionary exists with designated owners.
- [ ] Kind, name, and namespace follow consistent conventions.
- [ ] Owner uses entity references backed by reliable Group/User sources.
- [ ] Type and lifecycle have definitions and approved value sets.
- [ ] Domain/System are used consistently to represent business structure.
- [ ] Labels have clear prefixes, definitions, values, and entity scopes.
- [ ] Tags are used for discovery, not as substitutes for structured taxonomies.
- [ ] Annotations follow consumer conventions and contain no secrets.
- [ ] Catalog-managed annotations are never overwritten.
- [ ] Validation, completeness reporting, and relation checks are in place.
- [ ] Software Templates generate compliant metadata.
- [ ] TechDocs publishes the dictionary, change workflow, and migrations.
- [ ] Deprecated values have transition plans and end-of-life dates.

## 17. Key Takeaways

Shared metadata conventions must combine **a data dictionary, taxonomy, sources of truth, ownership, and validation**. Use standard Catalog fields for identity and relations; use `spec` for kind-specific semantics; use labels for controlled classification, tags for discovery, and annotations for integrations. When conventions are embedded into Software Templates, automated checks, and TechDocs, teams can produce consistent Catalog data without memorizing scattered rules.

## References

- [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/)
- [Backstage — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage — Well-known Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/)
- [Backstage — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/)
- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
- [Backstage — Software Templates](https://backstage.io/docs/features/software-templates/)
- [Backstage — TechDocs](https://backstage.io/docs/features/techdocs/)
