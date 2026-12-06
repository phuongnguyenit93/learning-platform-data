# Declaring Software Owner, Type, and Lifecycle Stage

> **Chapter: System Model.** In **DEVOPS_BACKSTAGE**, the Software Catalog provides a structured map of services, APIs, resources, and responsible teams. The three properties `spec.owner`, `spec.type`, and `spec.lifecycle` answer three foundational questions: who is responsible, what kind of component is this, and what stage of its lifecycle is it in. Consistently declaring these three properties makes the Catalog more useful for discovery, governance, and DevOps self-service.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the meaning and declaration of `owner`, `type`, and `lifecycle` in an entity descriptor.
2. Correctly reference a Group or User as the owner using an entity reference.
3. Distinguish the entity owner from the file creator, code committer, and system access permissions.
4. Design consistent type/lifecycle conventions for the Catalog.
5. Distinguish lifecycle metadata from health, deployment status, and release progress.
6. Verify ownership relations, detect non-existent owners, and remediate data in a controlled manner.
7. Apply metadata to Components and understand when APIs, Resources, and Systems also require owners.

## 2. Three Properties Answering Three Different Questions

In a Component descriptor:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

| Property | Question | Example | Meaning |
|---|---|---|---|
| `spec.owner` | Who is responsible? | `group:default/payments-team` | Reference to the User/Group owning the entity |
| `spec.type` | What type of component is this? | `service` | Classification by nature/technical role |
| `spec.lifecycle` | What stage is the component in? | `production` | Stage in the development/operational lifecycle |

Do not use one field to substitute for the meaning of another. For instance, `production` is not an owner, `backend` is not a lifecycle, and a team name `payments-team` does not indicate whether an entity is a service or a library.

```mermaid
flowchart TD
    E["Component: payments-service"] --> O["owner<br/>group:default/payments-team"]
    E --> T["type<br/>service"]
    E --> L["lifecycle<br/>production"]
    O --> G["Group in Catalog"]
    T --> C["Classification convention"]
    L --> V["Lifecycle convention"]
```

These three values are governance and descriptive metadata. They do not verify whether the service is running, detect whether the team is on call, or grant deployment permissions. Those behaviors require dedicated data sources and authorization mechanisms.

## 3. owner: Identifying the Owner and Accountability

### 3.1 Meaning of owner

`spec.owner` identifies the User or Group responsible for the entity. For a service belonging to a team, reference a Group:

```yaml
spec:
  owner: group:default/payments-team
```

When opening the Component page, the Catalog can display the owner and link to the Group page. Users know from there where to find documentation, discuss the service, or submit support requests.

Owner helps the organization answer:

- Which team is responsible for maintaining the service?
- Who should review changes related to the service?
- Which team should be notified during incidents or ownership changes?
- Which services are missing owner information?

The Catalog only stores and exposes ownership relations. Alert routing, ticket assignment, or approval requirements must integrate further with the corresponding systems.

### 3.2 Group or User?

Backstage supports referencing either a Group or a User as owner. For example:

```yaml
# Responsible team (usually suitable for a team-owned service)
spec:
  owner: group:default/payments-team
```

```yaml
# An individual responsible for a specific entity
spec:
  owner: user:default/alex
```

Use Group when responsibility is shared across a team and membership may change over time. Use User when an individual is genuinely the owner per organizational convention, such as a small library maintained by a specific maintainer. Avoid assigning every service to an individual merely because that person created the repository.

A useful operational principle: owner reflects the **long-term accountable unit**, whereas the commit author, entity creator, or template submitter reflects point-in-time activity. They can be different.

### 3.3 Owner Entity Reference

A full entity reference typically has the form:

```text
<kind>:<namespace>/<name>
```

Examples:

| Reference | Object |
|---|---|
| `group:default/payments-team` | Group `payments-team` in namespace `default` |
| `user:default/alex` | User `alex` in namespace `default` |
| `group:platform/platform-team` | Group `platform-team` in namespace `platform` |

When namespace is omitted in a descriptor, Backstage typically uses the default namespace `default`. Using the full form in `spec.owner` helps readers clearly identify kind and namespace, especially when the organization has multiple namespaces.

The reference name must match `metadata.name` and the namespace of the target entity. `metadata.title` is not the value used in references.

### 3.4 Group Must Exist in the Catalog

Example Group descriptor:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments-team
  title: Payments Team
  description: Team developing and operating the payment system
spec:
  type: team
  profile:
    displayName: Payments Team
    email: payments-team@example.com
  children: []
  members:
    - user:default/alex
```

With the descriptor above, the owner reference is:

```text
group:default/payments-team
```

Groups and Users can be created from YAML or synchronized from an identity system via an appropriate provider. In enterprise environments, the identity sync source is typically the authoritative source. Avoid manually creating Group entities that duplicate groups already managed by an IdP provider.

`spec.members` describes membership relations in the Group model. The actual list may be synced and automatically updated by a provider. If the Group exists but a User has not been ingested or the ref does not match, membership relations may not resolve as intended.

### 3.5 Ownership Is Not Authorization

This is a critical distinction in portal design:

| Ownership in Catalog | Authorization in Application |
|---|---|
| Describes who is accountable for an entity | Decides who is permitted to perform an action |
| Declared via `spec.owner` | Enforced via permission policies / backend permission checks |
| Supports discovery, coordination, and governance | Protects APIs, resources, and sensitive operations |
| Can be a Group or User | Depends on principal, policy, resource, and action |

If a Component specifies `owner: group:default/payments-team`, that does not automatically grant every team member permission to deploy to production or read secrets. The deployment plugin's backend must still perform explicit permission checks. Hiding a Deploy button on the frontend does not replace server-side enforcement.

## 4. type: Classifying the Nature of a Component

### 4.1 Meaning of type

`spec.type` indicates the entity type. For Components, type typically describes the software nature such as service, website, library, worker, or job.

Example:

```yaml
kind: Component
metadata:
  name: payments-service
spec:
  type: service
```

Type values are typically strings following the organization's conventions. Backstage does not enforce a single type list suitable for every enterprise. One organization might use `service`, `website`, `library`; another might add `worker`, `batch-job`, or `mobile-app`.

### 4.2 Designing a Type Taxonomy

Example simple taxonomy for DEVOPS_BACKSTAGE:

| Type | Used For | Example |
|---|---|---|
| `service` | Backend or business logic service | `payments-service` |
| `website` | Web application with a UI | `developer-portal` |
| `library` | Library reused across multiple applications | `auth-client` |
| `worker` | Background process handling tasks | `invoice-worker` |
| `batch-job` | Batch or scheduled task | `daily-reconciliation` |
| `mobile-app` | Mobile application | `customer-mobile` |

This is only a sample convention. Organizations should choose just enough types for useful classification, provide descriptions and examples, and standardize usage across teams.

### 4.3 Do Not Confuse type with tags or kind

Three concepts serve different roles:

- `kind` classifies entities according to the Catalog model: Component, API, Resource, Group...
- `spec.type` classifies more specifically within a kind: service, library, database...
- `metadata.tags` are flexible search labels: java, payments, critical, kubernetes...

Example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
  tags:
    - java
    - payments
    - kubernetes
spec:
  type: service
```

Here `Component` is the kind; `service` is the type; `java`, `payments`, and `kubernetes` are tags. Do not use tags in place of type if you want UI filters, reports, and classification rules to have consistent data.

### 4.4 Type by Kind

`spec.type` also appears on other kinds, though its specific meaning depends on the kind:

```yaml
# Component
kind: Component
spec:
  type: service
```

```yaml
# API
kind: API
spec:
  type: openapi
```

```yaml
# Resource
kind: Resource
spec:
  type: database
```

Therefore, do not mechanically apply the Component taxonomy to APIs or Resources. A Component can be `service`, the API it provides has type `openapi`, and the database it depends on is a Resource of type `database`.

## 5. lifecycle: Software Lifecycle Stage

### 5.1 Meaning of lifecycle

`spec.lifecycle` describes an entity's stage in the development or operational lifecycle. Common values for Components include:

| Lifecycle | Common Meaning | Example |
|---|---|---|
| `experimental` | Under experimentation, no stability commitment yet | Prototype or proof of concept |
| `production` | Officially in use with operational accountability | Payments Service serving customers |
| `deprecated` | Recommended for retirement, with a replacement roadmap | API/service scheduled for retirement |

The values above are common conventions, not an automated workflow. Organizations can define additional stages such as `development`, `staging`, or `sunset` if there is an agreed process and shared understanding. However, do not turn lifecycle into an arbitrary list of statuses.

### 5.2 Lifecycle Is Not Runtime Status

Distinguish:

| Lifecycle metadata | Runtime/deployment status |
|---|---|
| Governance stage of the software | Running condition at a given point in time |
| E.g., `production` | E.g., healthy, degraded, unavailable |
| Changes through development/operational decisions | Changes based on health checks, metrics, deployments |
| Stored in descriptor/entity | Typically fetched from monitoring, Kubernetes, CI/CD, or plugins |

A service with `lifecycle: production` can still be down. A service with `lifecycle: experimental` can still run fine in a sandbox environment. Do not use lifecycle as a health dashboard.

### 5.3 Lifecycle Transition Workflow

Example simple lifecycle:

```mermaid
stateDiagram-v2
    [*] --> experimental
    experimental --> production: Review and operational acceptance
    production --> deprecated: Decision to replace/discontinue
    deprecated --> [*]: Retirement completed
    deprecated --> production: Cancel retirement plan (with approval)
```

A lifecycle change should have clear criteria:

- **experimental → production:** has owner, runbook, dashboard, testing, deploy/rollback process, support, and accepted operational requirements.
- **production → deprecated:** has replacement plan, consumer notification, migration timeline, and retirement plan.
- **deprecated → retired/removed:** handles dependencies, traffic, data, and Catalog references per organizational process.

These criteria are governance examples, not behavior automatically enforced by Backstage when YAML values change.

## 6. Combining owner, type, and lifecycle in a Component Descriptor

Full example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
  namespace: default
  title: Payments Service
  description: Backend handling payment lifecycle for the online store
  tags:
    - payments
    - backend
    - java
  annotations:
    backstage.io/techdocs-ref: dir:.
    github.com/project-slug: acme/payments-service
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

Reading the descriptor:

1. Entity is a Component named `payments-service` in namespace `default`.
2. Type `service` states this is a service.
3. Lifecycle `production` states the service is in official production operation per organizational convention.
4. Owner `group:default/payments-team` identifies the responsible team.
5. Tags and annotations add searchability and tool integrations.

Entity reference:

```text
component:default/payments-service
```

The owner Group requires a corresponding entity:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments-team
spec:
  type: team
  children: []
```

In systems with identity synchronization, this Group may be created and updated by a provider instead of written manually in YAML.

## 7. Applying owner/type/lifecycle to Other Entities

The three properties can appear on multiple entities, though requirements and meanings depend on the schema:

### 7.1 API

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
  title: Payments API
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments-team
  definition: |
    openapi: 3.0.0
    info:
      title: Payments API
      version: 1.0.0
    paths: {}
```

An API has an owner to identify the team responsible for the contract. Type `openapi` describes the API format; lifecycle `production` indicates the officially supported stage. The contract definition in `spec.definition` must be replaced with actual OpenAPI content.

### 7.2 Resource

```yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: payments-db
  description: Database of the Payments Service
spec:
  type: database
  owner: group:default/payments-team
```

A Resource can represent a database, queue, bucket, or other infrastructure. Owner indicates the team responsible for the resource per organizational convention. If the database is owned by a platform team while the application is owned by the Payments Team, choose owners according to actual responsibility rather than forcing them to match.

### 7.3 System and Group

```yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: payments
  description: Payment processing system
spec:
  owner: group:default/payments-team
  domain: domain:default/commerce
```

A Group is an entity representing an organization/team; a System is a group of software components forming a system. Do not confuse `spec.type: team` of a Group with `spec.type: service` of a Component.

## 8. Ownership Relations in the Catalog

When a Component declares `spec.owner` and the corresponding Group is ingested, the Catalog can generate bidirectional ownership relations for display:

```mermaid
flowchart TD
    G["Group<br/>payments-team"] -->|"owns"| C["Component<br/>payments-service"]
    G -->|"owns"| A["API<br/>payments-api"]
    G -->|"owns"| R["Resource<br/>payments-db"]
    C -->|"provides"| A
    C -->|"depends on"| R
```

Displayed relations depend on entity descriptors, processors, and target entities processed by the Catalog. One Group can own multiple entities. An entity has one primary owner in the standard ownership model; if multiple parties share responsibilities, represent secondary roles with appropriate metadata/processes instead of stuffing multiple owners into a single field.

Owner relations are typically derived from the owner field and appear in `relations` of the processed entity. Do not manually write `relations` in `catalog-info.yaml` to describe standard relations.

## 9. Data Governance Conventions for DEVOPS_BACKSTAGE

For the Catalog to remain useful at multi-team scale, enforce consistent conventions instead of letting every repository invent its own owner/type/lifecycle values.

### 9.1 Ownership Rules

- Prefer a Group representing the team holding long-term accountability for the service.
- Use a User when individual accountability is accepted by the organization.
- Use full entity references and verify namespaces.
- Synchronize Groups/Users from the authoritative identity system whenever possible.
- Do not leave owner empty on entities requiring operational accountability.
- Establish an ownership transfer workflow when teams dissolve, rename, or hand off services.
- Review owner changes as real ownership changes, not merely text edits.

### 9.2 Type Rules

- Maintain a recommended type list with brief definitions for each type.
- Distinguish kind from type; do not use type to represent tags.
- Choose types reflecting entity nature, not programming languages or runtime environments.
- Avoid creating too many near-synonymous types; standardize singular/plural naming.
- If custom types are needed, update documentation and filters/reports so every team interprets them identically.

### 9.3 Lifecycle Rules

- Define clear criteria for each lifecycle, especially conditions for transitioning to production and deprecated.
- Do not use lifecycle as a health check, deployment status, or sprint progress indicator.
- Designate an owner responsible for updating lifecycle when operational decisions change.
- Define a review and migration workflow before marking deprecated.
- If the organization adds lifecycle values, update documentation and dependent dashboards/policies.

### 9.4 Metadata Quality Checks

A Catalog quality report can track:

| Metric | Interpretation |
|---|---|
| Owner coverage | Percentage of entities requiring ownership that have a valid owner |
| Unresolved owner refs | Number of unresolved owner references |
| Type coverage | Percentage of Components with a type matching the taxonomy |
| Lifecycle coverage | Percentage of lifecycle-managed entities that declare lifecycle |
| Deprecated without successor | Deprecated entities lacking replacement information per convention |
| Stale ownership | Owners that no longer exist or are no longer accountable |

Metrics must be calculated over appropriate entity sets with clear exclusion policies. Do not evaluate all kinds using the exact same criteria when schemas and governance needs differ.

## 10. Safely Updating Ownership, Type, and Lifecycle

Example of a service transferring from the Platform team to the Payments Team and moving into production:

Before:

```yaml
spec:
  type: service
  lifecycle: experimental
  owner: group:default/platform-team
```

After:

```yaml
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

Recommended workflow:

1. Confirm the new Group exists and accepts accountability for the service.
2. Agree on handoff scope: repository, dashboards, runbooks, on-call, CI/CD, secrets, and dependencies.
3. Update owner in the descriptor via a reviewed pull request.
4. Evaluate production readiness criteria per organizational standards before changing lifecycle.
5. Merge the change and wait for Catalog processing.
6. Open the entity to confirm the new owner resolves and lifecycle displays properly.
7. Check automations/integrations relying on the old owner; changing Catalog metadata does not automatically transfer permissions in external systems.

If owner and lifecycle change in the same PR, the review should clearly document the reason for each change. Do not change lifecycle solely because a service changed teams.

## 11. Common Issues and Remediation

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Owner has no link | Group/User not yet ingested or incorrect ref | Check target entity, kind, namespace, and name |
| Wrong team displayed as owner | Wrong entity ref used or stale Group data | Cross-check identity source and descriptor |
| Members do not appear in Group | Users not yet synced or membership not updated | Check provider / Group membership |
| Component missing type | Descriptor does not declare it or schema/policy does not enforce it | Add type per organization taxonomy |
| Inconsistent types | Teams use free-form near-synonymous names | Standardize taxonomy and update descriptors |
| Lifecycle misrepresents reality | Confused lifecycle with health/deployment | Redefine lifecycle criteria and separate runtime sources |
| Lifecycle value rejected | Internal policy/schema restricts allowed values | Check applied schema and conventions |
| Owner change not visible yet | Catalog not refreshed yet or processing error | Check source location and processing status |
| Entity changed owner but permissions stayed unchanged | Ownership does not sync authorization automatically | Update permissions/ACLs in the target system |
| Entity deprecated but still used | Consumers/dependencies not migrated yet | Create retirement plan and track consumers |

### 11.1 Verification Workflow

1. Open the entity page and inspect metadata/spec processed by the Catalog.
2. Confirm `spec.owner` is a valid entity reference.
3. Open the target Group/User to check the entity and membership.
4. Verify `spec.type` and `spec.lifecycle` against taxonomy/workflows.
5. If YAML changed but UI did not update, check location refresh and Catalog processing logs.
6. If access permissions were expected to change, inspect separate permission/ACL systems rather than stopping at the Catalog.

## 12. Hands-On Exercise

### Task

Declare a Component with an appropriate owner, type, and lifecycle, then transfer ownership in a sandbox environment.

### Part A — Create Initial Data

Create Group:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: platform-team
spec:
  type: team
  children: []
```

Create Component:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: notification-service
  title: Notification Service
  description: Service sending notifications to users
  tags:
    - backend
    - messaging
spec:
  type: service
  lifecycle: experimental
  owner: group:default/platform-team
```

Register both descriptors following your environment's Catalog workflow.

### Part B — Verify

- Search for `component:default/notification-service`.
- Verify type `service` and lifecycle `experimental`.
- Open owner `group:default/platform-team`.
- Check ownership relations on the entity page if displayed by the portal.

### Part C — Transfer Ownership

Create or select a registered Group `payments-team`, then update the Component:

```yaml
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

Only transition lifecycle to production once production criteria in the sandbox have been met. Register the update and re-verify the entity.

### Completion Criteria

- Owner reference points to an existing Group.
- Type is selected per the agreed taxonomy.
- Lifecycle accurately reflects the stage and is not used to represent runtime status.
- Ownership changes are reviewed with handoff evidence.
- Able to explain why Catalog ownership does not automatically grant deployment permissions.

### Self-Check Questions

1. When should you choose a Group as owner instead of a User?
2. Why is the repository creator not necessarily the Component owner?
3. What is the difference between `kind`, `spec.type`, and `metadata.tags`?
4. Does `production` guarantee a service is healthy?
5. When an owner Group is deleted or changes namespace, how should referencing Components be handled?
6. Why does changing owner in the Catalog not automatically change permissions on Git or Kubernetes?
7. Which criteria should be checked before changing lifecycle from experimental to production?

## 13. References

- [Software Catalog — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Software Catalog — System Model](https://backstage.io/docs/features/software-catalog/system-model/)
- [Software Catalog — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/)
- [Software Catalog — Concepts and Entity References](https://backstage.io/docs/features/software-catalog/)

> **Version note:** schemas, processors, identity providers, and permission policies may be extended by plugins or internal configuration. Check the documentation and conventions of the Backstage instance in use. This lesson focuses on the meaning and governance of owner/type/lifecycle; a specialized Content QA review pass has not yet been performed.
