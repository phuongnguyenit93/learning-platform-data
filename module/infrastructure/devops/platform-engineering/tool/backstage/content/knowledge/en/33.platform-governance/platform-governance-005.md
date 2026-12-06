# Establishing Metadata Standards and Checking Catalog Completeness

In the `DEVOPS_BACKSTAGE` module, the Software Catalog serves as a structured map of software components, APIs, systems, resources, and accountable teams. The Catalog is only useful when its metadata is accurate enough to answer operational questions: which team owns this service, which system does it belong to, who is accountable during an incident, where is the documentation, which repository is the primary source, and which resources does the component depend on.

If every team names fields, owners, lifecycles, tags, and annotations in its own way, the portal will accumulate entities with missing information or broken links. Therefore, the platform team must establish a metadata contract: defining required fields, allowed vocabularies, entity reference rules, conditional annotation rules, automated checks, and an exception-handling workflow. This lesson guides you through building that contract, measuring Catalog completeness, and improving data quality without turning governance into manual bureaucracy.

## 1. Metadata Governance Objectives

After this lesson, you will be able to:

- Define minimum metadata for Components, APIs, Resources, Systems, Domains, and Groups.
- Distinguish fields required by the Backstage model from fields required by internal policy.
- Standardize owners, lifecycles, types, systems, domains, tags, and integration annotations.
- Design reference rules to prevent orphaned owners or dependencies.
- Build a validator that runs in CI before `catalog-info.yaml` is merged.
- Combine syntax/schema checks with organizational policy checks.
- Measure Catalog completeness, freshness, validity, and relationship coverage.
- Establish remediation workflows, exceptions, ownership reviews, and governance dashboards.

The goal is not to force every entity to carry as much metadata as possible. The goal is to have enough accurate data to support ownership, discovery, documentation, dependency mapping, security, and operations.

## 2. The Metadata Contract in the Software Catalog

Backstage stores entities as YAML/JSON descriptors containing `apiVersion`, `kind`, `metadata`, and `spec`. Each kind has its own schema and semantics. Organizational policy should extend the standard model with verifiable rules rather than assuming every field is identically mandatory for every entity.

Example Component:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  title: Payments API
  description: API for processing payments and transaction statuses
  tags:
    - java
    - payments
  annotations:
    backstage.io/techdocs-ref: dir: .
    github.com/project-slug: acme/payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/payment-platform
  dependsOn:
    - resource:default/payments-database
```

In this example, `metadata.name` is the entity identifier within its namespace; `spec.owner` is the entity reference of the accountable team; `spec.system` groups the component into a system; `spec.lifecycle` indicates its lifecycle stage; `dependsOn` describes relationships to resources. Annotations connect the entity with tools outside the Catalog.

### 2.1. Backstage Model Fields vs. Internal Policy

Do not label all governance rules as "required by Backstage." Distinguish between:

| Category | Example | Enforcement mechanism |
|---|---|---|
| Entity descriptor/schema | `apiVersion`, `kind`, `metadata.name`, `spec` structure per kind | Catalog model/schema validation |
| Mandatory organizational rules | Production Components must have an owner, system, and repository | Custom CI validator or Catalog policy/processor |
| Conditional rules | Components with TechDocs must declare `backstage.io/techdocs-ref` | Conditional policy by kind/lifecycle |
| Recommended | Description, tags, and dashboard links | Completeness score, lint warnings, or maturity reports |
| Integration-specific | Kubernetes ID, GitHub project slug, pager/on-call reference | Required only when the entity uses the corresponding integration |

Backstage `catalog.rules` primarily controls which kinds are permitted to be ingested from a location; it does not automatically enforce full rules like "a Component must have an owner/system/description." To enforce a metadata contract, use CI validation, custom entity policies/processors, or a governance service suited to your running Backstage version.

## 3. Designing Minimum Metadata by Entity Kind

A practical contract should start small, with clear required fields, and expand as maturity grows.

| Entity kind | Fields the organization should require | Purpose |
|---|---|---|
| Component | `metadata.name`, `metadata.description`, `spec.type`, `spec.lifecycle`, `spec.owner`, `spec.system` | Discover services, understand lifecycle, and identify accountable team |
| API | `metadata.name`, `metadata.description`, `spec.type`, `spec.owner`, `spec.definition` | Find contracts and API maintainers |
| Resource | `metadata.name`, `metadata.description`, `spec.type`, `spec.owner` | Identify managed resources and accountable teams |
| System | `metadata.name`, `metadata.description`, `spec.owner` | Group components/APIs/resources sharing a goal |
| Domain | `metadata.name`, `metadata.description`, `spec.owner` | Partition capabilities or business domains |
| Group | `metadata.name`, `spec.type`, profile/ownership per directory source | Define teams and organizational relationships |

This is a recommended organizational policy, not a uniform mandatory schema across every Backstage installation. Certain fields such as `spec.system`, `spec.lifecycle`, or `spec.owner` may be optional in the core entity model; organizations can elevate them to mandatory for specific groups of entities.

### 3.1. Conditional Rules

Do not apply the exact same field list to every entity:

- A Component with `lifecycle: production` needs an active owner, a system, and a repository path.
- A Component with `lifecycle: experimental` may not yet need an on-call link, but still needs an accountable owner.
- An API needs `spec.definition` pointing to an appropriate OpenAPI/AsyncAPI/GraphQL definition.
- A Component with TechDocs must have a valid `backstage.io/techdocs-ref`.
- A Component running on Kubernetes needs workload-linking rules; a Component not running on Kubernetes does not need that annotation.
- A Component integrated with GitHub Actions needs a valid project slug; a Component using another provider needs corresponding metadata.
- External Resources may require environment, region, or account references per organizational policy.

Write conditions as rules that can be automatically verified. Avoid requiring an annotation merely because it appeared in a sample template.

## 4. Standardizing Owners and Organizational Relationships

`spec.owner` should reference an existing entity, typically a Group or User. Example:

```yaml
spec:
  owner: group:default/payments
```

Corresponding Group:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
  description: Team responsible for the payments platform
spec:
  type: team
  profile:
    displayName: Payments Team
  children: []
```

### 4.1. Owner Rules

- Use an explicit entity reference with namespace/kind/name; do not write a display name like `Payments Team`.
- The owner must resolve in the Catalog after ingestion.
- Production components must not have an empty owner or point to a defunct Group.
- Each entity has one primary owner under the Catalog ownership model; if multiple teams co-operate it, record additional relationships or contact links per internal convention.
- Do not assign `platform` as owner for every service just to pass a CI gate.
- Sync Groups/Users from an official identity source if the organization already operates a directory provider.

### 4.2. Ownership Does Not Equal Authorization

`spec.owner` answers "who is accountable for this entity?" It does not automatically grant permission to view Secrets, access clusters, or deploy. Actual permissions must be enforced by Backstage permission policies, Kubernetes RBAC, cloud IAM, repository permissions, or related systems. Do not rely on owner metadata as sole proof to permit sensitive operations.

## 5. Standardizing Lifecycle, Type, and Taxonomy

Free-form values fragment dashboards: `prod`, `production`, and `live` may all mean the same state yet get counted as three buckets. Define a controlled vocabulary and migration rules for legacy values.

Example lifecycle policy:

| Standard value | Meaning | Governance expectation |
|---|---|---|
| `experimental` | Under experimentation or not yet supported as a production service | Has an owner; may not yet require full on-call/SLOs |
| `production` | Serving live workloads | Active owner, system, operational docs, support channel, and criticality |
| `deprecated` | Not recommended for new use, scheduled for replacement | Has sunset date/owner and migration guide |

The values above are an example vocabulary; the organization must finalize definitions, lifecycle transition workflows, and handling for entities outside these stages. Do not automatically convert all unfamiliar values to `production` or `experimental` just to clean up statistics.

### 5.1. Standardizing `spec.type`

Component types might include `service`, `website`, `library`, `worker`, `job`, or `tool`. Choose a small set reflecting how the organization operates. Do not use `type` in place of `lifecycle`: `service` describes what the component is, whereas `production` describes its lifecycle stage.

### 5.2. Standardizing Tags

Tags help with discovery and technical grouping. Define:

- Lowercase and consistent formatting.
- A taxonomy owner and process to introduce new tags.
- Separation between technology tags (`java`, `postgresql`) and capabilities (`payments`, `identity`) if needed.
- Never use tags in place of fields with formal semantics like `owner`, `system`, or `lifecycle`.
- Remove duplicate-meaning tags after mapping and notifying teams.

## 6. Standardizing System, Domain, and Dependencies

A System describes a group of software serving a shared goal; a Domain describes a higher-level capability or business domain. A Component can belong to a System; a System can link to a Domain depending on the organizational model.

Example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Domain
metadata:
  name: commerce
  description: Digital commerce capabilities
spec:
  owner: group:default/commerce-platform
---
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: payment-platform
  description: Payment processing system
spec:
  owner: group:default/payments
  domain: domain:default/commerce
---
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: payments-database
  description: Payment transactions database
spec:
  type: database
  owner: group:default/payments
  system: system:default/payment-platform
```

A Component can declare:

```yaml
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/payment-platform
  dependsOn:
    - resource:default/payments-database
```

### 6.1. Checking Relationships

A relationship is only valuable when the target entity exists and is referenced accurately. Governance checks should detect:

- Unresolved owner references.
- Missing or nonexistent Systems or Domains.
- `dependsOn` pointing to a deleted entity or wrong namespace.
- Production Components not belonging to any system per policy.
- Unusual dependency cycles or stale relationships.

Do not automatically delete broken references. Generate a finding, assign an owner to resolve it, and preserve evidence to avoid erasing valid architectural relationships.

## 7. Standardizing Annotations and Tool Links

Annotations are key/value metadata used to integrate with external systems. Namespace them by provider/plugin and require them only when the integration is enabled.

| Annotation | Purpose | Applicability condition |
|---|---|---|
| `backstage.io/techdocs-ref` | Identifies TechDocs source | Entity has TechDocs documentation |
| `github.com/project-slug` | Links GitHub repository | Repository is hosted on GitHub and plugin requires the slug |
| `backstage.io/kubernetes-id` | Links entity to Kubernetes workloads by ID | Component runs on Kubernetes and plugin uses ID selector |
| `backstage.io/kubernetes-namespace` | Scopes namespace lookups per plugin config | When Kubernetes plugin convention requires namespace annotation |

Example:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir: .
    github.com/project-slug: acme/payments-api
    backstage.io/kubernetes-id: payments-api
    backstage.io/kubernetes-namespace: payments
```

Annotations are not a place to store tokens, passwords, private keys, or confidential data. Annotation values are routinely read from the Catalog and may be visible to portal users; store only non-sensitive identifiers or locators.

### 7.1. Do Not Require Integration Annotations Unconditionally

If a validator forces every Component to have a Kubernetes ID, serverless or SaaS services will be forced to invent fake values. Use conditional rules based on `spec.type`, platform tags/metadata, or a standardized internal field. Rules must be determinable from entity data, not guessed from repository names.

## 8. Defining the Metadata Contract as Policy

A policy should specify fields, scope, conditions, severity, and remediation.

| Rule ID | Scope/condition | Check | Severity |
|---|---|---|---|
| CAT-001 | All entities | `metadata.name` is valid and stable | Error/schema |
| CAT-002 | All Components | Has `spec.owner` and owner resolves | Error |
| CAT-003 | Production Components | Has `spec.system` and system resolves | Error |
| CAT-004 | Components | `spec.type` and `spec.lifecycle` are in vocabulary | Error |
| CAT-005 | Production Components | Has a helpful description | Warning or Error by adoption phase |
| CAT-006 | Components with TechDocs | `backstage.io/techdocs-ref` points to a valid source | Error for release gate |
| CAT-007 | GitHub-managed Components | `github.com/project-slug` is well-formed and repo exists | Error |
| CAT-008 | Kubernetes workloads | ID/namespace mapping is valid and matches workload | Warning/Error by integration criticality |
| CAT-009 | Components | `spec.system` and `dependsOn` do not point to orphaned entities | Error |
| CAT-010 | All entities | No credentials or secrets in metadata | Security block |

### 8.1. Enforcement Layers

- **Schema validation:** checks descriptor structure and entity kind schema.
- **Policy validation:** checks internal rules, vocabulary, owner, and annotations.
- **Catalog ingestion:** confirms the entity is accepted by the Catalog and relationships resolve.
- **Operational reconciliation:** verifies metadata still matches actual repositories, workloads, teams, and identity sources.

A descriptor may be valid YAML yet violate policy; it may also pass CI yet fail Catalog ingestion due to location permissions or missing target entity references. Keep these check layers distinct and report clearly which layer failed.

### 8.2. Metadata Enforcement Flow

```mermaid
flowchart TD
    A[Developer updates catalog-info.yaml] --> B[Pull request CI]
    B --> C[Schema validation]
    C --> D[Metadata policy checks]
    D --> E{Pass?}
    E -->|No| F[Finding + remediation guidance]
    F --> A
    E -->|Yes| G[Merge and Catalog ingestion]
    G --> H[Resolve owner/system/dependencies]
    H --> I{Relationships valid?}
    I -->|No| J[Catalog finding / owner action]
    I -->|Yes| K[Completeness dashboard]
    K --> L[Periodic reconciliation]
```

This flow separates early pull-request checks from post-ingestion verification. CI prevents new errors; reconciliation detects metadata that became stale or inaccurate after source systems changed.

## 9. Building a CI Validator

A CI validator prevents invalid metadata from being merged into the main branch. The example below uses Node.js and the `yaml` package to parse files and apply internal rules. Pin package versions in the repository lockfile and add tests for the validator.

```javascript
// scripts/validate-catalog-metadata.mjs
import { readFileSync } from 'node:fs';
import { parseDocument } from 'yaml';

const allowedKinds = new Set([
  'Component', 'API', 'Resource', 'System', 'Domain', 'Group'
]);
const allowedLifecycle = new Set([
  'experimental', 'production', 'deprecated'
]);
const allowedComponentTypes = new Set([
  'service', 'website', 'library', 'worker', 'job', 'tool'
]);

let failed = false;

function report(file, message) {
  console.error(`${file}: ${message}`);
  failed = true;
}

for (const file of process.argv.slice(2)) {
  const document = parseDocument(readFileSync(file, 'utf8'), {
    uniqueKeys: true,
  });

  if (document.errors.length > 0) {
    for (const error of document.errors) report(file, error.message);
    continue;
  }

  const entity = document.toJS();
  if (!entity || !allowedKinds.has(entity.kind)) {
    report(file, `unsupported kind: ${entity?.kind ?? 'missing'}`);
    continue;
  }

  const metadata = entity.metadata ?? {};
  const spec = entity.spec ?? {};

  if (!metadata.name) report(file, 'metadata.name is required');
  if (!metadata.description?.trim()) {
    report(file, 'metadata.description is required by platform policy');
  }

  if (entity.kind === 'Component') {
    if (!spec.owner) report(file, 'spec.owner is required');
    if (!/^group:[a-z0-9-]+\/[a-z0-9-]+$|^user:[a-z0-9-]+\/[a-z0-9-]+$/.test(spec.owner ?? '')) {
      report(file, 'spec.owner must be a qualified group/user entity ref');
    }
    if (!spec.type || !allowedComponentTypes.has(spec.type)) {
      report(file, `spec.type must be one of: ${[...allowedComponentTypes].join(', ')}`);
    }
    if (!spec.lifecycle || !allowedLifecycle.has(spec.lifecycle)) {
      report(file, `spec.lifecycle must be one of: ${[...allowedLifecycle].join(', ')}`);
    }
    if (spec.lifecycle === 'production' && !spec.system) {
      report(file, 'production Component requires spec.system');
    }
  }

  const annotations = metadata.annotations ?? {};
  if (entity.kind === 'Component' && annotations['backstage.io/techdocs-ref'] === '') {
    report(file, 'techdocs-ref must not be empty');
  }

  const serialized = JSON.stringify(entity);
  if (/(password|token|secret|private[_-]?key)\s*[:=]\s*["'][^"']+/i.test(serialized)) {
    report(file, 'possible credential found in entity metadata');
  }
}

if (failed) process.exit(1);
console.log('Catalog metadata policy checks passed.');
```

This is a sample validator focusing on a subset of fields. In production, add relationship resolution checks, repository existence checks, TechDocs source path checks, duplicate `entityRef` detection, provider-specific annotations, approved exceptions, and test fixtures. The secret-matching regex is only a preliminary check; use a dedicated secret scanner to protect the entire repository.

### 9.1. Running the Validator in CI

```bash
npm ci
node scripts/validate-catalog-metadata.mjs \
  catalog-info.yaml \
  components/payments-api/catalog-info.yaml \
  components/refunds-worker/catalog-info.yaml
```

In a real pipeline, gather the changed files from the pull request or scan all descriptors on a schedule. For changes to entity references, run checks across a broader scope to detect impacted dependent entities.

Example GitHub Actions workflow:

```yaml
name: Catalog metadata policy

on:
  pull_request:
    paths:
      - '**/catalog-info.yaml'
      - 'scripts/validate-catalog-metadata.mjs'
      - 'package-lock.json'

permissions:
  contents: read

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: '20'
          cache: npm
      - run: npm ci
      - run: node scripts/validate-catalog-metadata.mjs catalog-info.yaml
```

The example above passes only a single root file for readability. Repositories with multiple descriptors should add a step that discovers all changed descriptor files and passes each path to the validator; do not assume every component lives at the root.

## 10. Checking the Catalog After Ingestion

CI validates source descriptors. The Catalog backend validates entities after ingestion and builds relationships. After registering a location or updating a source, verify:

- The entity appears with the right `entityRef`.
- `spec.owner` resolves to the intended Group/User.
- System/Domain/dependency links appear properly in the graph.
- Annotations are preserved after processors run.
- No processing errors or location errors are reported.
- Entity refresh reflects the latest commit.

You can use the Catalog UI to open the entity and inspect metadata/relations. For automated checks, use the Catalog API according to your Backstage instance's auth configuration. Example query endpoint:

```text
GET /api/catalog/entities/by-query?filter=kind=component
```

Endpoints and filter syntax depend on the Catalog API version; verify the API reference for your running Backstage version. Never call internal APIs with user tokens inside frontend code or pipeline logs.

### 10.1. Checking Relationships and Owner Resolution

A file may state `spec.owner: group:default/payments` even though the Group has not been ingested yet. In that case, the descriptor may still parse, yet the owner relation fails to resolve. Governance processes should distinguish:

- **Syntactically valid:** valid YAML and entity schema.
- **Policy valid:** required fields and vocabularies conform.
- **Catalog resolved:** owner/system/dependencies exist and relationships are established.
- **Operationally verified:** the owner is genuinely accountable and the linked repository/workload is accurate.

## 11. Measuring Catalog Completeness

Do not measure completeness with a single aggregate number without knowing what it represents. Build a multi-dimensional dashboard.

### 11.1. Core Metrics

| Metric | Suggested formula | Meaning |
|---|---|---|
| Required-field completeness | Entities with all required fields / total in-scope entities | Minimum metadata fulfillment |
| Owner resolution | Entities with resolved owners / entities requiring an owner | Routable ownership |
| System coverage | Components in a valid system / in-scope Components | System grouping coverage |
| Description coverage | Entities with policy-compliant descriptions / total entities | Understandability during discovery |
| TechDocs coverage | Docs-required entities with valid sources / docs-required entities | Documentation readiness |
| Relationship validity | Resolved relationships / total declared relationships | Dependency graph quality |
| Freshness | Entities refreshed within SLA / total auto-ingested entities | Metadata currency |
| Annotation validity | Valid integration annotations / in-scope annotations | Tooling integration health |

Example:

\[
Completeness = \frac{Entities\ passing\ all\ required\ checks}{Entities\ in\ scope}\times100\%
\]

Out of 200 production Components, if 184 have resolved owners, owner resolution is 92%. Do not include `experimental` entities that do not require a system in the denominator of production system coverage when the policy defines clear scopes.

### 11.2. Separating Hard Gates from Maturity Scores

An entity might achieve a 90% maturity score while missing an owner. For a production component, missing an owner is a critical failure and should not be masked by populated optional fields.

Display two separate outputs:

- **Compliance gate:** PASS/FAIL for mandatory fields and relationships.
- **Maturity score:** progress score for recommended metadata such as descriptions, dashboards, runbooks, support links, and dependency details.

Never merge both results into a single green indicator.

### 11.3. Freshness and Sources of Truth

Metadata can be accurate at creation time yet turn stale when teams rename, repositories move, or services retire. For each field, designate the source of truth:

| Metadata | Suggested source of truth |
|---|---|
| User/Group | Identity provider or directory |
| Repository | Git provider / repository settings |
| Owner | Directory/team ownership process and Catalog reviews |
| Lifecycle | Service owner/release governance |
| Kubernetes workload | Cluster metadata and deployment conventions |
| TechDocs reference | Repository documentation layout |
| System/Domain | Platform/business architecture governance |

When multiple sources exist, define precedence and conflict resolution. Never allow pipelines to silently overwrite an owner that a team manually updated without synchronization rules.

## 12. Remediation and Exception Workflows

Governance is effective only when entity authors know how to fix errors and have a clear path for exceptions.

### 12.1. Remediation Workflow

1. The validator detects an error and identifies the file, `entityRef`, rule ID, field, and fix instructions.
2. CI reports the result on the pull request or creates a finding for existing entities.
3. The Catalog owner receives the task to fix metadata.
4. The team updates the descriptor or authoritative data source.
5. CI re-runs policy checks.
6. The Catalog ingests/refreshes and verifies relationships.
7. The dashboard updates status once the new data is confirmed.

Messages must be specific. Example: "CAT-002: `default/component/payments-api` is missing `spec.owner`; add an entity reference to an existing Group, e.g., `group:default/payments`." Avoid vague messages like "Catalog incomplete."

### 12.2. Time-Bound Exceptions

Some legacy or vendor-managed entities cannot meet the contract immediately. Exceptions should record:

- `entityRef` and the exempted rule ID.
- Technical/business justification.
- Accountable owner.
- Approver.
- Temporary mitigating controls.
- Expiration date and remediation plan.

Exceptions must not be written as arbitrary annotations unrecognized by validators. Store them in an audited governance system or controlled schema; CI must verify that the exception is still valid. Once expired, the policy gate reverts to mandatory enforcement.

### 12.3. Phased Enforcement by Adoption Stage

| Phase | Execution |
|---|---|
| Discover | Scan current Catalog, report findings, do not block merges |
| Assist | CI warnings and provide templates/safe auto-fixes |
| Enforce new | Block new entities violating hard rules |
| Migrate existing | Assign remediation by owner and deadline |
| Enforce all | Block changes making compliant entities invalid; handle legacy via time-bound exceptions |

Do not enable hard gates across the entire Catalog before measuring a baseline and preparing migration support; doing so can block multiple teams' releases over pre-existing metadata issues unrelated to their current changes.

## 13. Providing Templates for Correct-by-Default Metadata

Software Templates can pre-generate `catalog-info.yaml` matching the contract. Templates should:

- Require an owner from a valid Group list or directory source.
- Require name, description, system, and component type.
- Choose an appropriate default lifecycle, without marking every new service `production`.
- Generate provider-matching repository annotations.
- Generate TechDocs references when the template creates docs.
- Generate Kubernetes IDs and manifest labels when the template creates Kubernetes workloads.
- Include a CI validation workflow and an owner guide README.
- Never generate credentials or secrets inside descriptors.

Example template metadata:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ parameters.name }}
  description: ${{ parameters.description }}
  annotations:
    github.com/project-slug: ${{ parameters.repoSlug }}
    backstage.io/techdocs-ref: dir: .
spec:
  type: ${{ parameters.componentType }}
  lifecycle: experimental
  owner: ${{ parameters.owner }}
  system: ${{ parameters.system }}
```

This is an illustrative template snippet. In real Software Templates, `catalog-info.yaml` typically lives in a skeleton and values are substituted using template variables from the `parameters` schema; ensure forms include validation and owner/system pickers list only valid entities.

## 14. Catalog Governance Dashboard

Dashboards should serve both the platform team and individual domains/teams.

| Panel | Question to answer |
|---|---|
| Catalog inventory | How many entities exist by kind, domain, system, and lifecycle? |
| Required-field compliance | Which entities lack owner/system/type/lifecycle? |
| Owner resolution | Which entities have unresolved owners or inactive Groups? |
| Orphan relationships | Which dependencies point to nonexistent entities? |
| Documentation coverage | Which production Components lack valid TechDocs? |
| Source freshness | Which entities missed refresh SLAs or have failing locations? |
| Integration validity | Which GitHub/Kubernetes/CI annotations are wrong or unused? |
| Exceptions | Which exceptions are expiring soon or overdue? |
| Remediation aging | Which findings remain unresolved by owner/team? |

Each finding needs an `entityRef`, rule ID, severity, owner, detected time, last seen, and remediation link. Aggregate by Group/System/Domain so teams understand their scope of accountability.

### 14.1. Example Operational Targets

Sample targets for a production Catalog:

- 100% of production Components have resolved owners.
- 100% of production Components belong to a valid System.
- 95% of production Components have valid TechDocs sources if required by policy.
- 99% of auto-ingested entities refresh within SLA.
- Zero credentials in entity metadata.
- Expired exceptions resolved within one governance cycle.

These figures are illustrative targets, not universal defaults. Set targets based on your organization's baseline, scale, and remediation capacity.

## 15. Lab Exercise: Standardizing the Catalog for Payments Platform

### Scenario

The Catalog currently contains three entities:

| Entity | Current metadata | Issue |
|---|---|---|
| `payments-api` | Has owner, missing system; lifecycle set to `prod` | Insufficient owner/system relations; lifecycle outside vocabulary |
| `refund-worker` | Has system, missing owner and description | Accountability cannot be routed |
| `payments-database` | Resource has owner, missing system relationship | Dependency graph lacks link |

### Step 1 — Finalize the Contract

1. Choose lifecycle vocabulary: `experimental`, `production`, `deprecated`.
2. Choose Component types: `service`, `worker`, `job`, `library`, `website`, `tool`.
3. Verify Group `payments` and System `payment-platform` exist.
4. Specify that production Components require owner, system, description, and TechDocs per policy.
5. Document rule IDs, severities, and remediation for each violation.

### Step 2 — Fix Descriptors

Example `refund-worker`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: refund-worker
  description: Worker for processing refund requests
  annotations:
    github.com/project-slug: acme/refund-worker
    backstage.io/techdocs-ref: dir: .
spec:
  type: worker
  lifecycle: production
  owner: group:default/payments
  system: system:default/payment-platform
  dependsOn:
    - resource:default/payments-database
```

### Step 3 — Run the Validator

Run the validator against all three descriptors. Verify:

- `payments-api` has its lifecycle fixed and system added.
- `refund-worker` has an owner and description.
- `payments-database` is linked to the proper system.
- Owner/system references resolve after Catalog ingestion.
- No secrets or tokens appear in annotations.

### Step 4 — Check the Catalog After Ingestion

Open each entity in the Catalog, inspect About/Relations, and verify TechDocs/repository links work. Compare Catalog results against the validator report; passing CI without successful entity ingestion is incomplete.

### Step 5 — Measure Completeness

Calculate required-field completeness before and after remediation. Separate the hard gate from the maturity score; track findings by Group and resolution time.

### Step 6 — Set Up Remediation and Exceptions

Create findings with owners and deadlines for legacy entities that cannot be fixed immediately. If an exception is needed, record rule ID, approver, expiry, and mitigation. Verify CI accepts active exceptions and blocks expired ones.

## 16. Anti-Patterns to Avoid

- **Requiring every annotation on every entity:** forces workloads that do not use an integration to invent fake metadata.
- **Using free-text owners:** fails to resolve Groups/Users and hampers incident routing.
- **Assigning one default owner to everything:** makes dashboards look complete while accountability is wrong.
- **Using tags instead of lifecycle/type/system:** strips taxonomy of semantics and breaks queries.
- **Counting non-empty fields without checking references:** owners/systems may point to nonexistent entities.
- **Validating only YAML syntax:** misses internal policies and Catalog relationships.
- **Using `catalog.rules` instead of custom metadata policies:** confuses kind allowlisting with field validation.
- **Using a single completeness score:** a high score can mask missing owners or inaccurate data.
- **Blocking the entire Catalog immediately:** legacy metadata stalls adoption and releases.
- **Exceptions without expiry:** temporary exemptions become permanent.
- **Putting secrets into annotations:** data may be exposed through the Catalog API/UI.
- **Lacking a source of truth:** multiple systems overwrite owners/lifecycles/annotations over one another.

## 17. Metadata Governance Setup Checklist

### Contract and Taxonomy

- [ ] Schema/policies defined per entity kind.
- [ ] Backstage core fields distinguished from internal required fields.
- [ ] Controlled vocabulary for lifecycle, type, tags, and domain.
- [ ] Owner references use namespace/kind/name and resolve properly.
- [ ] System/Domain/dependency rules defined.
- [ ] Annotations required conditionally based on integrations.
- [ ] No credentials or sensitive data stored in metadata.

### Validation and Ingestion

- [ ] CI validates YAML/entity schema and duplicate keys.
- [ ] CI checks required fields, vocabulary, and conditional rules.
- [ ] CI includes fixtures for valid and invalid entities.
- [ ] Catalog ingestion is verified post-merge.
- [ ] Owner/System/Domain/dependency relationships resolve.
- [ ] Integration annotations are reconciled against actual providers.

### Completeness and Remediation

- [ ] Dashboard separates compliance gates from maturity scores.
- [ ] Metrics track owner resolution, system coverage, docs coverage, and freshness.
- [ ] Findings include `entityRef`, rule ID, severity, owner, and remediation.
- [ ] Exceptions include approver, mitigation, expiry, and auditing.
- [ ] Phased adoption plan from discover to enforce.
- [ ] Software Templates generate contract-compliant metadata.
- [ ] Scheduled reviews for owners, lifecycles, and source freshness.

Establishing metadata standards turns the Software Catalog into a trustworthy source for discovery and operations. Start with a small contract per entity kind, enforce consistent owner/entity references and controlled vocabularies, validate both schemas and relationships, and measure completeness with hard gates separated from maturity scores. CI and Software Templates prevent bad data from entering; Catalog ingestion and reconciliation verify real-world state; time-bound remediation and exceptions help the organization improve steadily without turning governance into a barrier for developers.
