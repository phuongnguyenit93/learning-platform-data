# Defining Ownership for Entities, Templates, Plugins, and Documentation

## 1. Why Must Ownership Be Defined in Backstage?

The Backstage Software Catalog aggregates information about services, APIs, resources, systems, teams, and platform components. Software Templates enable developer self-service; plugins connect the portal to DevOps tools; TechDocs brings technical documentation directly to where engineers work. When these assets lack clear owners, the organization struggles to know who is responsible for operations, vulnerability remediation, change approvals, documentation updates, or incident response.

Ownership in Backstage must be governed like an operational contract. Every entity, template, plugin, and documentation set needs a long-term accountable team, contact channels, handover procedures, and evidence of periodic review.

After this lesson, learners will be able to:

- Design an ownership model based on Users and Groups in the Software Catalog.
- Use **spec.owner** and Catalog-generated relations to represent ownership.
- Assign owners to Components, APIs, Resources, Systems, Domains, and Templates according to each entity kind's schema.
- Consistently represent plugin ownership in the Catalog.
- Link TechDocs to entities and their owning teams.
- Distinguish ownership metadata from authorization and approval.
- Establish owner validation rules in CI and Catalog workflows.
- Handle orphaned entities, inactive owners, team handovers, and offboarding.
- Set up RACI, audits, SLAs, and periodic ownership reviews.

## 2. Concepts That Must Be Distinguished

The roles below may be held by the same person or across multiple teams, but should not be conflated into a single concept:

| Concept | Meaning | Example |
|---|---|---|
| Accountable owner | Team ultimately accountable for the asset's lifecycle and outcomes | group:default/payments-team |
| Maintainer | Person directly maintaining code, config, or content | Member of payments-team |
| Technical contact | Channel for technical questions | Slack/Teams channel or issue tracker |
| Business owner | Unit accountable for business objectives | Product group |
| Approver | Person authorized to approve a specific action | Release approver |
| Operator/on-call | Person or team handling alerts and incidents | On-call rotation |
| Requester | Person creating a request or running a template | Developer using the portal |

The person running a Software Template is not automatically the owner of the resulting Component. Similarly, the author of documentation is not automatically responsible for maintaining it after transferring teams.

## 3. Ownership Model in the Software Catalog

### 3.1. Users and Groups

The Backstage Catalog represents people and teams as entities:

- User: **user:default/alex**.
- Group: **group:default/platform-engineering**.

A Group typically represents a team or unit with enduring accountability. A User represents an individual. For production assets, use a Group as the accountable owner so ownership is not lost when an individual leaves or changes teams.

Groups can have parent/child relationships and membership lists. User/Group data sources usually come from an identity provider or a configured catalog provider. Avoid maintaining manual membership lists in multiple places when an identity provider is already the source of truth.

### 3.2. Entity References

An entity reference uniquely identifies an entity by kind, namespace, and name:

~~~text
group:default/platform-engineering
component:default/payments-api
template:default/create-service
~~~

When specifying an owner, use the full entity reference or a shorthand supported by the default schema/namespace. In metadata shared across multiple namespaces, full references prevent ambiguity.

### 3.3. The spec.owner Field

For entity kinds whose schemas support an owner field, `spec.owner` identifies the accountable entity. The Catalog can generate relations such as:

- `ownedBy`: the current entity is owned by the owner entity.
- `ownerOf`: the owner owns the corresponding entity.

Relations are generated from entity data and Catalog processors. You can query relations to view all assets belonging to a Group or the owner of a Component.

Do not arbitrarily add `spec.owner` to entity kinds whose schemas do not define that field. Check the schema for the kind and running Backstage version. Primary ownership should use standard fields where available; custom annotations only supplement roles or metadata not represented by the standard schema.

### 3.4. Ownership Does Not Equal Access Permissions

`spec.owner` is accountability metadata. It does not automatically grant permission to edit repositories, read secrets, trigger deployments, or approve production releases. Authorization must be enforced by the Backstage Permission Framework, target APIs, SCM, CI/CD, and IAM systems.

For example:

- `payments-team` owns `payments-api`.
- Developers may read the Catalog page for `payments-api`.
- Only designated members or service identities are permitted to create releases.
- Production deployments still require approvals per change policy.

Do not treat owner relationships as a sole ACL when systems have security or separation-of-duties requirements.

## 4. Standardizing Ownership by Asset Type

| Asset | Representation | Accountable owner responsibilities |
|---|---|---|
| Component/service | Catalog Component with owner | Code, runtime, SLOs, and lifecycle |
| API | Catalog API with owner if supported by schema | Contract, versioning, compatibility |
| Resource | Catalog Resource with owner if supported by schema | Infrastructure or managed resources |
| System | Catalog System with owner | System boundaries and component coordination |
| Domain | Catalog Domain with owner | Business capability grouping |
| Software Template | Template entity with owner | Template quality, actions, policies, and support |
| Backstage plugin | Represent plugin as a Component or standardized catalog model | Code, releases, permissions, dependencies, and support |
| TechDocs | Documentation attached to a Catalog entity | Content, accuracy, and update schedule of the entity owner |

Not every asset type has its own built-in kind in the Catalog. Specifically, Backstage core does not provide a universal `Plugin` kind to represent every installed plugin. Organizations can represent a plugin as a Component, use a custom kind with a governed schema, or attach metadata to the Component owning the package.

## 5. Defining Ownership for Groups and Users

### 5.1. Groups Must Have Clear Owners and Structure

A Group needs:

- A stable entity reference.
- A display name and description of responsibilities.
- An appropriate type, such as `team` or `department`.
- Synchronized members and parent/child relationships.
- A contact channel or link to a team page if available.
- A process to transfer ownership when the group is renamed or disbanded.

Example Group:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments-team
  namespace: default
  title: Payments Team
  description: Team responsible for payment services
  links:
    - url: https://intranet.example.test/teams/payments
      title: Team handbook
      icon: dashboard
spec:
  type: team
  profile:
    displayName: Payments Team
    email: payments-team@example.test
  children: []
  members:
    - alex
    - sam
~~~

This is an example catalog descriptor. In production systems, membership lists should come from the chosen identity/Group provider. Do not create a manual copy if the provider will overwrite it on the next refresh.

### 5.2. User Entities Should Not Be the Sole Owner of Critical Assets

A User can act as a maintainer or technical contact. For production services, a Group is usually more suitable as the primary owner. If an asset has only a single maintainer, create a backup and handover plan.

### 5.3. Group Membership Must Sync with the Identity Provider

Verify:

- Users resolve to the right entity.
- Group membership updates when personnel change teams.
- Group entities do not retain offboarded members.
- Nested group/parent-child relationships follow policy.
- Entity references in `owner` still point to existing Groups.

Do not use email addresses as entity references. Emails can change; entity names/references should remain stable and have a migration process if renaming is unavoidable.

## 6. Ownership for Components, APIs, Resources, Systems, and Domains

### 6.1. Component/Service

Components are typically the most critical unit in a developer portal. The owner is accountable for the repository, builds, deployments, dependencies, SLOs, on-call, security findings, and service lifecycle.

Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: default
  title: Payments API
  description: API for processing payment transactions
  annotations:
    backstage.io/techdocs-ref: dir:.
    platform.example.com/support-channel: '#team-payments'
    platform.example.com/on-call: payments-primary
    platform.example.com/ownership-review: '2026-12-01'
  tags:
    - backend
    - payments
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  system: payments-platform
  dependsOn:
    - resource:default/payments-database
~~~

The example annotations under the `platform.example.com` namespace illustrate organization-specific conventions. Only use domains controlled by your organization; never use third-party namespaces. `spec.owner` remains the primary ownership field; annotations provide support channels, on-call details, and review dates.

### 6.2. API

An API can be owned by the team providing the contract. Consumers may belong to other teams. The owner must maintain:

- Schema and contract documentation.
- Versioning/deprecation policies.
- Compatibility tests.
- Authentication/authorization requirements.
- SLAs/SLOs and contacts for breaking changes.

If the API schema of your Backstage version supports `owner`, populate it with an entity reference. Otherwise, link the API to the Component/System owner and document the organizational convention; do not arbitrarily extend core schemas.

### 6.3. Resource

Resources represent infrastructure or dependencies such as databases, buckets, queues, clusters, or managed services. The owner is accountable for:

- Capacity, backups, and recovery.
- Access policies and secret rotation.
- Cost allocation.
- Lifecycle and decommissioning.
- Security patching and incident response.

For resources used by a service but operated by the Platform team, distinguish the platform operator from the workload owner via clear metadata/relations. Do not assign every resource to one team merely because they administer the cloud account.

### 6.4. System and Domain

A System groups related Components, APIs, and Resources around a functional area. A Domain describes a broader business capability area. System/Domain owners are accountable for boundaries and coordination, though they do not necessarily replace the operational owners of individual Components.

Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: payments-platform
  namespace: default
spec:
  owner: group:default/payments-team
  domain: commerce
~~~

If a System spans multiple teams, designate a single accountable owner and list contributing/support teams in metadata or governance docs. Avoid assigning multiple primary owners without tie-breaking rules.

## 7. Defining Owners for Software Templates

A Software Template is a platform asset capable of generating many repositories and services. The template owner is accountable for:

- Purpose and supported user groups.
- Input schema and validation.
- Built-in/custom actions invoked.
- Security boundaries and permissions.
- Repository skeleton, default configs, and dependencies.
- Documentation, versioning, and deprecation.
- Template testing and Backstage compatibility checks.
- User support when tasks fail.

### 7.1. The owner Field in a Template Entity

Example:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: create-service
  title: Create platform-standardized service
  description: Initialize repository and register in Catalog
  tags:
    - service
    - platform
spec:
  owner: group:default/platform-engineering
  type: service
  parameters:
    - title: Service information
      required:
        - name
      properties:
        name:
          type: string
          minLength: 3
          maxLength: 40
  steps:
    - id: log
      name: Validate request
      action: debug:log
      input:
        message: 'Creating ${{ parameters.name }}'
~~~

Schemas and API versions must match the organization's Backstage release line. Owner metadata tells users which team maintains the template; it does not grant permission to run the template or its actions.

### 7.2. Distinguishing Template Owner from Generated Component Owner

The template owner is the team maintaining the creation workflow. The owner of the new Component is the team that will operate the generated service. These two teams may differ.

Never hard-code all new services to `platform-engineering` just because the Platform team owns the template. Require requesters to choose an owner from an approved list of Groups or determine ownership via approved onboarding rules.

### 7.3. Controlling Permission-Changing Template Updates

Changes to a template can cause actions to create repositories, grant permissions, or send deployment requests. Require:

- Code review by the template owner.
- Security review when altering permissions, credentials, or side effects.
- Schema and action contract tests.
- Verification of the generated entity's owner.
- Policy checks for production or sensitive resources.
- Versioning/deprecation notices for breaking changes.

## 8. Defining Ownership for Backstage Plugins

### 8.1. Plugins Are Not a Default Catalog Kind

Backstage plugins are typically frontend packages, backend plugins, or modules. The Software Catalog does not provide a default `Plugin` kind for all packages. To govern ownership, choose one consistent representation:

1. Represent each plugin/package with a Component entity.
2. Record package name, repository, runtime, and plugin type via annotations.
3. Link plugin Components to the developer portal's System.
4. Use a custom entity kind only if the organization has the schema, processors, permissions, and tooling to maintain it.

For most Platform Engineering teams, using Component is the easiest way to integrate with Catalog relations and TechDocs.

### 8.2. Example Component Representing a Plugin

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: scaffolder-deployment-plugin
  namespace: default
  title: Scaffolder Deployment Integration
  description: Integrates deployment requests into Software Templates
  annotations:
    platform.example.com/package-name: '@company/backstage-plugin-scaffolder-deployment'
    platform.example.com/plugin-kind: backend-module
    platform.example.com/source-repository: https://github.com/example/backstage-plugins
    backstage.io/techdocs-ref: dir:.
  links:
    - url: https://github.com/example/backstage-plugins
      title: Source repository
spec:
  type: backstage-plugin
  lifecycle: production
  owner: group:default/platform-engineering
  system: developer-portal
~~~

`spec.type` uses an organization-selected taxonomy; it is not a new `Plugin` kind. Annotations must be defined and applied consistently across policies, dashboards, and CI.

### 8.3. Frontend and Backend Packages May Have Different Owners

A plugin may consist of a frontend package, backend plugin/module, API client, and infrastructure. If different teams maintain separate parts, create distinct Components or document contributors/support clearly. There must still be one accountable owner for the overall integration to coordinate compatibility and releases.

### 8.4. Plugin Owner Responsibilities

- Track Backstage compatibility and package dependencies.
- Manage releases, changelogs, and security advisories.
- Maintain permissions and backend routes.
- Manage backend credentials/integration configs.
- Test frontend/backend contracts.
- Maintain docs, examples, and migration guides.
- Monitor usage, errors, and deprecation.
- Handle incidents originating from the plugin.

Do not designate the team that installs the package as its owner if they lack the ability to fix the package's code or resolve its incidents.

## 9. Defining Ownership for TechDocs and Technical Documentation

### 9.1. Documentation Attached to Catalog Entities

TechDocs builds and displays documentation tied to entities in the Software Catalog. Entities typically declare the annotation:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
~~~

Documentation belongs to the entity's repository/source. Therefore, primary ownership generally inherits from the owner of the associated Component, API, or System. TechDocs does not require a separate standalone owner merely to render doc pages.

If a documentation set serves multiple Components, designate an appropriate owning documentation entity or one accountable owner. Never leave shared documentation unowned because each team assumes another is managing it.

### 9.2. Documentation Owner Responsibilities

- Accuracy of architecture docs and runbooks.
- Onboarding and local development guides.
- SLOs, alerts, recovery, and incident procedures.
- API usage, dependencies, and compatibility.
- Data classification and handling of sensitive information.
- Documentation versions and review schedules.
- Broken links, build warnings, and TechDocs publish failures.

### 9.3. Do Not Confuse Public Docs with Authorized Access

`spec.owner` or TechDocs annotations do not automatically protect sensitive content. If docs contain internal architecture details, security designs, or restricted operational procedures, enforce access controls in the portal, storage, reverse proxy, or corresponding auth system.

Never put secrets, private keys, tokens, customer data, or sensitive production configurations into docs sources. Do not assume permissions on a Catalog entity protect every raw file stored in object storage.

### 9.4. Documentation Without a Catalog Entity

If a standalone documentation set is not yet attached to a Component, create a representative entity following organizational taxonomy or fold it into an owned entity. Record the owner, source location, repository, and review date. Avoid tracking ownership solely as a line in a README that cannot be queried centrally.

## 10. Standardizing Custom Annotations

Use standard fields like `spec.owner` wherever available. Custom annotations only supplement metadata that the Catalog schema does not directly express.

Example conventions:

| Annotation | Meaning | Example |
|---|---|---|
| platform.example.com/support-channel | Support channel | #team-payments |
| platform.example.com/on-call | Rotation or service route | payments-primary |
| platform.example.com/business-owner | Entity reference of business owner | group:default/commerce-product |
| platform.example.com/security-contact | Security contact channel | #security-platform |
| platform.example.com/ownership-review | Most recent review date | 2026-12-01 |
| platform.example.com/source-repository | Source repository | Repo URL |
| platform.example.com/data-classification | Data classification label | confidential |

Annotation values are strings. If strongly typed complex data is needed, use schema-supported fields/extensions or a dedicated governance record instead of stuffing arbitrary JSON into annotations.

Naming rules:

- Use a domain namespace owned by the organization.
- Define meanings and allowed values.
- Maintain a shared metadata dictionary.
- Avoid creating near-duplicate annotations.
- Assign an owner for schemas/metadata conventions.
- Version and deprecate old annotations deliberately.

## 11. RACI Model for Ownership

RACI helps distinguish who executes, who is ultimately accountable, who is consulted, and who is informed.

| Activity | Asset owner | Platform team | Security | Developer/requester |
|---|---|---|---|---|
| Register Component owner | A/R | C | I | R |
| Maintain Catalog schema/conventions | C | A/R | C | I |
| Maintain Software Templates | C | A/R | C | I |
| Maintain platform-wide plugins | C | A/R | C | I |
| Update service TechDocs | A/R | C | C | R |
| Approve production access policy | C | R | A | I |
| Transfer owner | A/R | C | I | R |
| Audit owner coverage | R | A | C | I |

This RACI is an example. Each organization must assign exactly one accountable role per decision and agree on rules when an asset has multiple contributors.

## 12. Asset Creation and Owner Assignment Workflow

An asset onboarding workflow may consist of:

1. Developer creates a service via a Software Template.
2. Template requests an owner Group from an approved list.
3. Backend verifies the Group exists and the requester is permitted to propose ownership.
4. Template creates the repository and Catalog descriptor.
5. CI validates the entity schema, owner reference, and required metadata.
6. Catalog ingests the entity and creates ownership relations.
7. Owner Group receives a notification or task to confirm accountability.
8. TechDocs is built/published and linked to the entity.
9. Ownership dashboard displays the new asset.

Never allow users to submit an arbitrary string as an owner without checking entity existence. Likewise, never default templates to assign an admin Group as owner for every service.

### 12.1. Owner Selection in Templates

Forms can display valid Groups or perform backend lookups. Allow only Groups within approved taxonomy:

~~~yaml
parameters:
  - title: Ownership
    required:
      - owner
    properties:
      owner:
        title: Accountable Team
        type: string
        description: Select the Group that will operate the service after creation
        ui:field: OwnerPicker
~~~

`OwnerPicker` in this example is a custom field extension if implemented by the project; it is not installed by default in every Backstage instance. You can use a select field populated from the Catalog API or a custom field validator.

The backend must re-verify the owner before creating resources. Never trust form inputs alone, as task payloads can be submitted directly or tampered with.

## 13. Ownership Validation in CI

CI can block descriptors with missing owners or references to invalid Groups before merge.

Suggested checks:

- YAML parsing and Catalog entity schema validation.
- Properly formatted owner entity reference.
- Owner Group exists in the Catalog snapshot or registry accessible by CI.
- Group has a valid type and is not archived.
- Production Components include required support/on-call metadata.
- Templates have owners and support documentation.
- Plugin packages have source repositories and accountable owners.
- TechDocs sources exist and build cleanly.
- Custom annotations belong to the approved dictionary.

Example validation logic (pseudocode):

~~~typescript
type OwnershipRecord = {
  entityRef: string;
  ownerRef?: string;
  lifecycle?: string;
  kind: string;
};

function validateOwnership(
  entity: OwnershipRecord,
  knownGroups: Set<string>,
): string[] {
  const errors: string[] = [];

  if (!entity.ownerRef) {
    errors.push(`${entity.entityRef}: missing owner`);
  } else if (!knownGroups.has(entity.ownerRef)) {
    errors.push(`${entity.entityRef}: owner does not exist in Catalog`);
  }

  if (
    entity.lifecycle === 'production' &&
    !entity.ownerRef
  ) {
    errors.push(`${entity.entityRef}: production entity must have an owner`);
  }

  return errors;
}
~~~

This is pseudocode illustrating the rule. In a real implementation, read the owner from each kind's schema location, normalize entity references using Backstage utilities, and fetch Group data from a trusted source. Do not assume all kinds share the exact same `spec.owner` structure.

### 13.1. Do Not Turn CI into a Second Source of Truth

CI checks descriptors against a Catalog/identity snapshot. The source of truth for Group membership remains the chosen identity provider or catalog provider. If CI uses an older snapshot, display the sync timestamp and avoid false negatives.

## 14. Enforcement in Catalog and Permission Framework

### 14.1. Validation and Processing

Catalog entities are validated against schemas and processed via processors/providers. Ingestion or CI flows can be extended to catch invalid metadata. Do not assume Catalog core enforces all organization-specific ownership rules out of the box.

### 14.2. Permission Policy

The Backstage Permission Framework allows apps and plugins to evaluate permissions. Policies can use users/groups, entity ownership, resources, and actions. However:

- Rules must be implemented in the permission policy and corresponding plugins.
- Some endpoints/APIs require separate enforcement.
- Hiding UI buttons does not replace backend authorization checks.
- `spec.owner` is only an input to policies, not an automatic policy itself.
- External APIs must still verify their own credentials/service identities and approvals.

For example, a policy might allow `payments-team` members to update `payments-api` metadata, yet should not automatically permit every member to trigger production deployments or read all service secrets.

### 14.3. Separating Ownership and Approval

An owner may be a requester or reviewer, while certain actions require an independent approver. Examples:

- Changing their own ownership.
- Transferring a production service to another Group.
- Altering plugin permissions.
- Granting access to sensitive resources.
- Approving production releases.

Define separation of duties according to risk policy. Never assume every owner holds admin privileges across all connected systems.

## 15. Ownership Handovers

Ownership changes when services transfer teams, products reorganize, the platform team assumes maintenance of a plugin, or documentation moves to another unit.

Handover process:

1. Identify the asset and all related dependencies.
2. Confirm the receiving Group exists and has active members.
3. Old and new teams align on scope of responsibilities.
4. Hand over repositories, pipelines, alerts, dashboards, runbooks, secret references, and access.
5. Verify the new team has permissions to operate and respond to incidents.
6. Update `spec.owner` and custom ownership metadata in the source of truth.
7. Review/merge per policy and wait for Catalog ingestion.
8. Verify the new `ownedBy`/`ownerOf` relations.
9. Update TechDocs, support channels, and on-call routing.
10. Revoke the previous team's permissions when no longer needed.
11. Record an audit entry and effective date.

Do not merely update `spec.owner` while forgetting alert routing, repository permissions, or operational docs. Ownership metadata and actual operational access must remain synchronized.

## 16. Offboarding, Group Dissolution, and Inactive Owners

Common scenarios:

- A Group is deleted or renamed.
- A team has no active members left.
- A User owner has offboarded.
- A team disbands after restructuring.
- A plugin/package loses its maintainer.
- A template remains in use after its authoring team transfers responsibilities.

Resolution process:

1. Detect unresolved owner references or Groups lacking members.
2. Compile a list of affected assets.
3. Identify a replacement accountable Group.
4. Assess incident/on-call and security impacts during the transition.
5. Transfer repository, pipeline, cloud resource, and docs permissions.
6. Update ownership in the source of truth.
7. Refresh the Catalog and verify relations.
8. Revoke obsolete identities/credentials.
9. Log an exception with an explicit expiry if a new owner has not yet been assigned.

Do not bulk-reassign assets to a catch-all default Group just to clear orphan alerts. When unowned, flag the status as needing remediation and escalate to platform governance.

## 17. Orphaned Entities and Ownership Health

An entity is considered orphaned or needing review when:

- It lacks an owner in the schema.
- The owner reference fails to resolve.
- The owner Group is no longer active.
- The Group lacks appropriate members.
- The support channel or on-call rotation does not exist.
- The review date is overdue.
- The repository is inactive while lifecycle remains `production`.
- The TechDocs source is missing or builds fail repeatedly.

### 17.1. Ownership Health Score

You can build a dashboard with these metrics:

| Metric | Meaning |
|---|---|
| Owner coverage | Percentage of required entities with an owner |
| Owner resolution | Percentage of owner references that resolve |
| Active group coverage | Percentage of owner Groups with active members |
| Contact coverage | Percentage of production entities with support/on-call |
| Review freshness | Percentage of ownership reviewed on schedule |
| Handover completeness | Percentage of transfers with complete evidence |
| TechDocs freshness | Percentage of docs building cleanly and within review window |

Do not rely solely on one aggregate score. Dashboards should list specific assets, risk levels, current owners, and required actions.

### 17.2. Remediation SLAs

Example policy:

- Production entity missing an owner: high priority, resolve within one business day.
- Unresolved owner Group: triage within two business days.
- Overdue production TechDocs runbook: owner confirms update schedule.
- Plugin lacking a maintainer: freeze new integrations until an owner is assigned.

Exact numbers must be approved by the organization based on operational capacity; these are policy suggestions, not Backstage defaults.

## 18. Governance for Plugins and Integrations

Plugins may access the Catalog, SCM, CI/CD, cloud, secrets, or deployment APIs. Tie ownership to permissions and risks:

- Owners are responsible for packages, dependencies, and releases.
- Security reviewers evaluate permissions, inputs, outputs, and data exposure.
- The Platform team owns compatibility with the Backstage runtime.
- Integration owners manage credentials, quotas, and external API contracts.
- On-call routes identify who handles plugin/backend failures.

Before installing or upgrading a plugin:

1. Identify the source repository and maintainers.
2. Verify package provenance and release cadence.
3. Review permission scopes and secret handling.
4. Check frontend/backend compatibility.
5. Assign an owner and escalation contact.
6. Record the plugin Component or metadata registry entry per convention.
7. Add operational and rollback documentation.

Do not use one generic owner for the entire plugin ecosystem when responsibilities differ per plugin. However, a Platform Portal owner must coordinate overall compatibility.

## 19. Governance for TechDocs

Documentation needs an owner accountable for its content, not just an owner for the build pipeline.

| Documentation type | Primary owner | Review trigger |
|---|---|---|
| Service overview | Component owner | Architecture or capability changes |
| API reference | API provider/owner | Contract/version changes |
| Runbook | Service on-call owner | Alert, recovery, or dependency changes |
| Plugin integration guide | Plugin owner | Package/API/config changes |
| Template guide | Template owner | Input/action/output changes |
| Security procedure | Security owner with asset owner | Policy/threat model changes |

CI can check:

- `mkdocs.yml` exists and is valid.
- TechDocs source annotation points to the right location.
- Build completes without errors.
- Internal links and images exist.
- No secrets or credentials are present.
- Owner/review metadata complies with conventions.
- Critical runbooks include a review date.

A passing TechDocs build does not prove content accuracy. Owners must still confirm accuracy and freshness.

## 20. Audits and Ownership Evidence

Every ownership change should record:

- Entity reference.
- Previous and new owner.
- Change/PR ID.
- Requester and reviewer/approver.
- Reason for transfer.
- Effective timestamp.
- Catalog refresh result.
- Transferred repository/integration permissions.
- New on-call/support channels.

Do not rely solely on current Catalog state to investigate history. Retain Git history, PR reviews, audit events, and change records per retention policy.

Example change record:

~~~yaml
changeId: GOV-2026-0042
entityRef: component:default/payments-api
previousOwner: group:default/commerce-platform
newOwner: group:default/payments-team
requestedBy: user:default/alex
approvedBy: user:default/platform-lead
reason: Service ownership transferred after team reorganization
effectiveAt: '2026-12-01T09:00:00Z'
verification:
  catalogRelationUpdated: true
  repositoryAccessTransferred: true
  onCallRoutingUpdated: true
  techDocsReviewed: true
~~~

This is an illustrative change record structure, not a Catalog entity schema. Store records in your organization's change management system or Git workflow.

## 21. Querying and Checking Ownership

You can use the Catalog UI or the Catalog API/Client to inspect entities and relations.

Example using the Catalog API client:

~~~typescript
const entities = await catalogApi.getEntities({
  filter: {
    kind: 'Component',
  },
});

const missingOwner = entities.items.filter(entity => {
  const spec = entity.spec as Record<string, unknown> | undefined;
  return !spec?.owner;
});
~~~

This snippet only illustrates checking Components. In production, account for each kind's schema, normalize owner references, handle pagination, and distinguish entities where owner is optional from those missing required metadata. Never fetch the entire Catalog in a single request when datasets are large.

To inspect a specific Group, fetch the entity by reference and confirm:

- The Group exists.
- Entity status/processing shows no errors.
- Membership is synced.
- Owned entities display matching relations.
- Support channels and on-call rotations remain active.

## 22. Lab Exercise: Building an Ownership Policy for a Developer Portal

### Scenario

The portal contains:

- 12 production Components.
- 4 APIs.
- 3 Systems.
- 2 Software Templates.
- 5 Backstage plugins/integrations.
- TechDocs for each Component.

Several entities lack owners; a deployment plugin has an individual owner who left the team; a service creation template assigns all new Components to the platform team; and several runbooks are overdue for review.

### Part A — Inventory and Classification

1. Export the entity list from the Catalog.
2. Group by Component/API/System/Template and plugin Components.
3. Record owner reference, lifecycle, support channel, and review date.
4. Identify orphans, unresolved owners, and inactive Groups.
5. List TechDocs lacking clear sources or owners.

**Deliverable:** ownership inventory and risk list.

### Part B — Standardize Owners

1. Select an accountable Group for each asset.
2. Verify Group entities and memberships.
3. Identify business owners, maintainers, approvers, and on-call contacts.
4. Propose custom annotations for supplemental metadata.
5. Do not use annotations instead of `spec.owner` where supported by the schema.

**Deliverable:** ownership matrix and metadata dictionary.

### Part C — Update Templates/Plugins/Docs

1. Update the template to require the generated Component's owner.
2. Verify the backend validates owner references.
3. Represent plugins as Components or via an approved convention.
4. Attach TechDocs to entities via source annotations.
5. Confirm documentation includes owners, support contacts, and review dates.

**Deliverable:** catalog descriptors and template change proposal.

### Part D — Validation and Enforcement

1. Write a CI check detecting missing or unresolved owners.
2. Test permission policies with users inside and outside the owner Group.
3. Verify owners do not automatically receive production permissions.
4. Verify the template prevents requesters from assigning arbitrary Groups.
5. Design an owner coverage and review freshness dashboard.

**Deliverable:** validation report, policy test results, and dashboard specification.

### Part E — Handover and Audit

1. Transfer plugin ownership from an offboarded individual to a new Group.
2. Hand over repositories, credential references, on-call, and docs.
3. Update the Catalog source and wait for ingestion.
4. Verify updated relations and revoke old permissions.
5. Log a change record with approvers and evidence.

**Deliverable:** handover record and audit trail.

## 23. Sample Ownership Inventory

| Entity reference | Kind | Owner | Owner active? | Support/on-call | Docs | Review date | Action |
|---|---|---|---|---|---|---|---|
| component:default/payments-api | Component | group:default/payments-team | Yes | payments-primary | TechDocs | 2026-12-01 | Keep |
| template:default/create-service | Template | group:default/platform-engineering | Yes | platform-help | Guide | 2026-11-15 | Review |
| component:default/deployment-plugin | Component | user:default/former-maintainer | No | Missing | TechDocs | 2026-06-01 | Transfer |

Rows are sample data. Real inventories must be pulled from the active Catalog and identity sources.

## 24. Evaluation Criteria

| Criterion | Points | Evidence |
|---|---:|---|
| Accurate User/Group model and entity references | 10 | Group/User descriptors |
| Ownership for Components/APIs/Resources/Systems/Domains | 15 | Catalog metadata and relations |
| Ownership for Software Templates and generated Components | 15 | Template descriptors and policies |
| Proper plugin ownership modeling | 10 | Plugin Component/metadata conventions |
| TechDocs linked to entities with active owners | 10 | Source annotations, docs reviews |
| CI validation and permission enforcement | 15 | Test results and validation reports |
| Handover/offboarding/orphan remediation | 15 | Handover records and audits |
| Inventory/dashboard/checklist | 10 | Ownership health report |
| **Total** | **100** | |

**Failure conditions:** using an individual user as the sole owner for all production assets without a backup plan; confusing owner metadata with authorization; assuming `Plugin` is a built-in core kind; or assuming a TechDocs annotation automatically protects sensitive documentation.

## 25. Ownership Governance Checklist

### Catalog Entities

- [ ] Entities specify owners per their kind schema.
- [ ] Owner references resolve to valid Users/Groups.
- [ ] Production assets have accountable Groups.
- [ ] Group memberships sync from the identity source.
- [ ] Support channels/on-call info are up to date.
- [ ] System/Domain relations reflect accountability structure.

### Software Templates

- [ ] Template has an owning Group responsible for maintenance.
- [ ] Template owner is distinguished from generated component owner.
- [ ] Owner inputs are validated in the backend.
- [ ] Actions/permissions/security policies have appropriate reviewers.
- [ ] Documentation, tests, and deprecation processes exist.

### Plugins

- [ ] Plugins are represented per approved conventions.
- [ ] Accountable owners and maintainers are assigned.
- [ ] Packages/repositories/versions are traceable.
- [ ] Permissions, credentials, and integrations are reviewed.
- [ ] Compatibility, support, and rollback guides exist.

### TechDocs

- [ ] Docs are linked to appropriate Catalog entities.
- [ ] Source annotations point to the right repositories/paths.
- [ ] Entity owners are accountable for content.
- [ ] Runbooks and security docs have review dates.
- [ ] No secrets or sensitive data are included.
- [ ] Access control is enforced at the appropriate system layer.

### Governance Lifecycle

- [ ] Onboarding, handover, and offboarding processes exist.
- [ ] Orphaned/unresolved owners are detected.
- [ ] Exceptions have temporary owners and expiries.
- [ ] Ownership changes are reviewed and audited.
- [ ] Dashboards track coverage and freshness.
- [ ] SLAs and escalations are defined for production assets.

**Key takeaway:** Every asset needs a clearly accountable, reachable team. Use Groups as accountable owners, Catalog fields/relations to represent ownership, custom annotations for supplemental data, and CI/permission policies for enforcement. Templates, plugins, and TechDocs require owners aligned with their respective lifecycles; every handover must update metadata, operational permissions, documentation, and audit evidence.
