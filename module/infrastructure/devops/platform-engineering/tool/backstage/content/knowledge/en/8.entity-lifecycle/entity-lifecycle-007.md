# Renaming, Changing Namespaces, or Transferring Ownership with Impact Assessment

> **Chapter: Entity Lifecycle.** In **DEVOPS_BACKSTAGE**, a Software Catalog entity serves as an identifier referenced jointly by Components, APIs, Resources, Groups, Systems, and plugins. Renaming, changing namespaces, or changing the owner can affect multiple entities and integrated tools. Executing changes safely requires understanding entity references, locating all places using that reference, planning the migration, and verifying results after Catalog processing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why changing `metadata.name` or `metadata.namespace` alters entity identity.
2. Distinguish identity changes from ownership changes.
3. Find entities and integrations referencing the entity about to change.
4. Plan migrations for owners, dependencies, Group memberships, links, and external tools.
5. Execute migrations through authoritative data sources, verify Catalog processing, and handle old entities.
6. Design rollbacks, duplicate controls, and migration completion criteria.
7. Recognize that metadata ownership does not automatically synchronize permissions in Git, Kubernetes, CI/CD, or other systems.

## 2. Entity References Are Identifiers Used Across Multiple Components

An entity in the Catalog has a canonical identifier formed from three parts:

```text
<kind>:<namespace>/<name>
```

Examples:

| Entity | Entity reference |
|---|---|
| Component | `component:default/notification-service` |
| Group | `group:default/platform-team` |
| API | `api:default/notification-api` |
| Resource | `resource:default/notification-db` |

In a descriptor:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: notification-service
  namespace: default
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
```

`metadata.name` and `metadata.namespace` define the name and namespace segments of the entity. If namespace is omitted, Backstage typically uses the default namespace `default`. `kind` is also part of the reference: a Component and a Resource with the same name are still two distinct entities.

Entity references are used in many places:

- `spec.owner` references the responsible Group or User.
- `spec.system` references the System containing the Component.
- `spec.subcomponentOf` references the parent Component.
- `spec.dependsOn` references entities the Component depends on.
- `spec.providesApis` and `spec.consumesApis` reference APIs.
- `spec.members` and `spec.children` in a Group describe membership and child group relationships.
- Plugins, routes, links, automation, or external configuration files may store entity references.

Therefore, an entity reference is not merely a string appearing in one YAML file. It is an identity contract relied upon by other parts of the portal and organization.

## 3. Three Types of Changes and Their Impact Scope

| Change | Typically Edited Field | Does Entity Reference Change? | Primary Impact Scope |
|---|---|---|---|
| Rename | `metadata.name` | **Yes** | All references to the old name, URLs, automation, and links |
| Change namespace | `metadata.namespace` | **Yes** | All references using the old namespace |
| Change owner | `spec.owner` | **No** (Component identity unchanged) | Ownership relations, operational workflows, and external system permissions if integrated |

Example:

```text
component:default/notification-service
        |
        | change metadata.name
        v
component:default/messaging-service

component:default/notification-service
        |
        | change metadata.namespace
        v
component:platform/notification-service

component:default/notification-service
        |
        | change spec.owner
        v
component:default/notification-service
  owner: group:default/messaging-team
```

Changing `metadata.title` or `metadata.description` only alters displayed content without changing the entity reference. This is often the right choice when you only want to change the friendly display name on the portal.

### 3.1 Distinguishing Identity and Ownership

- **Identity** answers: which entity is being referenced?
- **Ownership** answers: who is responsible for that entity?
- **Authorization** answers: which principal is permitted to perform which action?

These three questions are related but not interchangeable. Changing the owner does not automatically transfer repository, cloud account, or Kubernetes namespace access permissions. Changing an entity reference also does not automatically update every plugin or external system.

## 4. Assessing Impact Before Making Edits

Do not begin a migration by immediately editing one file. First compile a list of places using the old entity reference.

### 4.1 Where to Search

| Location | Example Reference | Risk If Missed |
|---|---|---|
| Other Component descriptors | `dependsOn`, `subcomponentOf`, `system` | Incomplete or broken dependency graph |
| API descriptors | `spec.owner`, provider/consumer relations | APIs no longer linked to the right service/team |
| Group descriptors | `members`, `children` | Members/sub-groups fail to resolve |
| System/Domain descriptors | `owner`, `domain` | System structure and accountability diverge |
| Software Templates | Default owner values, parameters, or outputs | Newly created entities still point to the old owner |
| TechDocs and links | Entity URLs or internal links | Links lead to old pages |
| Permission policies | Conditions by entity ref or owner | Permissions computed wrongly or denied |
| CI/CD and automation | Entity refs in configs, webhooks, jobs | Pipelines update the wrong service |
| Dashboards/monitoring | Labels, annotations, or URLs containing refs | Integration pages fail to locate the right entity |
| Documentation and runbooks | Names, URLs, and reference examples | Operators use outdated identifiers |

Not every system uses entity references directly. Some places only store a repository slug, service ID, or URL. Identify the exact keys stored by each integration.

### 4.2 Searching References in Repositories

In repositories containing catalog descriptors and related configurations, search for the old reference strings:

```bash
rg -n -i "notification-service" .
rg -n -i "group:default/platform-team" .
rg -n -i "component:default/notification-service" .
```

Search commands only detect references in files within repository scope. They will not find occurrences in databases, Git providers, permission services, dashboards, ticketing systems, or repositories you lack access to.

Record findings by resource type, file owner, update location, and verification method. In particular, check templates that generate new entities because they can keep producing the old reference after migration finishes.

### 4.3 Building an Impact Map

```mermaid
flowchart TD
  OLD["component:default/notification-service"]
  OLD --> C["Referencing Components / APIs / Resources"]
  OLD --> G["Systems / Groups / Domains<br/>and relations"]
  OLD --> T["Software Templates<br/>and scaffolder outputs"]
  OLD --> P["Permission policies<br/>and automation"]
  OLD --> D["Docs / dashboards / links"]
  C --> PLAN["Migration list"]
  G --> PLAN
  T --> PLAN
  P --> PLAN
  D --> PLAN
  PLAN --> VERIFY["Verify new refs<br/>and handle old refs"]
```

The impact map should specify whether each old reference is replaced by the new reference or intentionally retained. Do not delete the target entity before knowing which consumers still depend on it.

## 5. Renaming an Entity: Changing `metadata.name`

Suppose the current Component is:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: notification-service
  namespace: default
  title: Notification Service
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
```

The product team wants to change its technical identifier to `messaging-service`.

### 5.1 Old and New References

```text
Old: component:default/notification-service
New: component:default/messaging-service
```

Descriptor after the change:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: messaging-service
  namespace: default
  title: Messaging Service
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
```

Changing `metadata.name` produces a different entity reference. Entities currently referencing `component:default/notification-service` do not automatically switch to `component:default/messaging-service`.

### 5.2 Updating Consumer References

Example of another Component depending on the service:

Before:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: customer-portal
spec:
  type: website
  lifecycle: production
  owner: group:default/customer-team
  dependsOn:
    - component:default/notification-service
```

After:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: customer-portal
spec:
  type: website
  lifecycle: production
  owner: group:default/customer-team
  dependsOn:
    - component:default/messaging-service
```

Similarly, find and update `subcomponentOf`, `system`, `providesApis`, `consumesApis`, `owner` if the target owner also changed, and any other reference fields present in the schema.

### 5.3 Step-by-Step Migration

1. Confirm the new name is not already used by an entity of the same kind/namespace.
2. Audit the old entity reference across all descriptors, templates, and related configs.
3. Pick a migration window and notify consumer owning teams.
4. Update the authoritative source descriptor and all consumer references in related pull requests.
5. Update plugins, permission policies, automation, and URLs outside the Catalog.
6. Let the Catalog process the changes; inspect the new entity and relations.
7. Verify no valid consumer still depends on the old reference.
8. Handle the old entity per its source management mechanism and confirm the Catalog retains no stale records.

Do not assume the Catalog will always auto-delete the old entity in the same way. Behavior depends on how the entity is supplied: static location, GitHub Discovery, entity provider, or custom provider. Verify source ownership and provider semantics before cleanup.

### 5.4 URLs and User Links

Entity page routes typically include kind, namespace, and name. Changing the name can change the URL. Track down shared entity URLs: documentation, internal chats, tickets, bookmarks, dashboards, and Software Template output links.

If the portal has organization-implemented redirects or aliases, verify that behavior. Do not assume Backstage provides automatic aliases for old entity refs.

## 6. Changing Namespace: Editing `metadata.namespace`

Namespaces partition entity names. Changing namespaces is often done when an organization restructures governance, separates tenants, or moves entities into a different naming scope.

Example:

Before:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: notification-service
  namespace: default
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
```

After:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: notification-service
  namespace: platform
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
```

Entity reference changes:

```text
component:default/notification-service
component:platform/notification-service
```

### 6.1 Checking Namespace-Related References

When changing namespaces, do not just update the Component's URL. Check:

- Every reference prefixed with `component:default/notification-service`.
- Owner/system/API/resource references if those entities themselves are also changing namespaces.
- References that omit an explicit namespace; the default may be interpreted as `default`.
- Templates, automation, permission policies, and configs assuming the entity resides in `default`.
- External integrations storing entity refs as strings.

If the owner Group remains in the `default` namespace, keep `group:default/platform-team`. Change the owner's namespace only if the Group itself is also moving with its own migration plan.

### 6.2 Namespace Is Not Deployment Environment

Do not use Catalog namespaces to replace `dev`, `staging`, `production` unless your organization deliberately models namespaces that way. Namespace is part of entity identity; lifecycle is the software stage; deployment environment is a separate concept.

One Component can have namespace `platform` and lifecycle `production`, yet be deployed across multiple Kubernetes namespaces or regions.

## 7. Transferring Ownership: Updating `spec.owner`

An owner transfer usually does not change entity identity. This is a shift in management accountability, occurring when a service moves from the Platform team to the Messaging team or during organizational restructuring.

Before:

```yaml
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
```

After:

```yaml
spec:
  type: service
  lifecycle: production
  owner: group:default/messaging-team
```

Entity ref remains:

```text
component:default/notification-service
```

### 7.1 Verifying the New Group Before Transferring

Ensure `group:default/messaging-team` already exists in the Catalog with the exact name and namespace, is synced from an authoritative identity source, and has the right members.

Do not create a new Group just to make a reference resolve if the organization already has an official Group. If the Group is not synced yet, fix the directory/provider source first.

### 7.2 Handing Over Responsibilities

An owner transfer should involve more than a YAML edit:

| Handover Item | What to Confirm |
|---|---|
| Repository | New team has read/write and review permissions |
| CI/CD | Pipelines, deploy permissions, and secrets handed over |
| Runtime | Access to clusters, cloud accounts, and resources |
| Monitoring | Dashboards, alert routing, and on-call |
| Documentation | Runbooks, TechDocs, incident procedures |
| Dependencies | New team understands related consumers/providers |
| Support | Communication channels and escalation paths |
| Catalog | `spec.owner` points to new Group and relations are updated |

The Catalog reflects the owner after the descriptor is processed. Permissions in Git, Kubernetes, cloud, CI/CD, or monitoring systems must be transferred separately per each platform's workflow.

### 7.3 Permissions and Permission Policies

If permission policies or custom plugins grant access based on ownership, an owner transfer can alter authorization outcomes when policies re-evaluate the entity. However, this depends on the permission system's implementation and caching.

After changing the owner:

1. Check whether policies use owner relations or entity refs.
2. Verify permissions of both the old and new teams on each external system.
3. Revoke old permissions once handover is complete and approved.
4. Re-test sensitive operations at the backend, not just frontend button states.
5. Check audit logs to ensure permission changes are traceable.

Do not automatically grant new permissions merely because a Group appears in `spec.owner`.

## 8. Combining Multiple Changes: Choosing Migration Order

Sometimes a service simultaneously renames, changes namespaces, and changes owners. Do not bundle all changes without a plan, as failures make it difficult to tell which change broke links.

A practical sequence:

1. **Prepare the new owner Group:** ensure the target entity exists and identities are synced.
2. **Build inventory:** find all dependent entity refs, URLs, automation, and policies.
3. **Transfer ownership:** once the new owner is ready, update `spec.owner` and verify relations.
4. **Change name/namespace:** execute the identity change under a clear plan, updating all consumers.
5. **Verify external systems:** Git, CI/CD, runtime, dashboards, TechDocs, and permissions.
6. **Cleanup:** handle old entities/locations after consumers have migrated and the old owning source stops emitting the entity.

The order can vary depending on data sources and organizational processes. What matters is that the new owner exists before the Component references it, and the old entity is cleaned up only after confirming no consumer still needs it.

## 9. Migration Checklist and Impact Tracking Table

Use this table as a change record:

| Item | Old Reference/Value | New Value | Update Owner | Evidence |
|---|---|---|---|---|
| Component descriptor | `component:default/notification-service` | `component:default/messaging-service` | Service team | Catalog entity page |
| Owner | `group:default/platform-team` | `group:default/messaging-team` | Team leads | Owner relation |
| Consumer dependency | Old reference | New reference | Consumer team | Relations tab |
| Template defaults | Old owner/name | New owner/name | Portal team | Test task |
| Permission policy | Old ref/group | New ref/group | Platform security | Authorization test |
| External links | Old URL | New URL | Integration owner | Link verification |
| Monitoring/CI | Old entity ref | New entity ref | DevOps team | Dashboard/job run |

### 9.1 Pre-Migration Checklist

- [ ] Confirm the reason and scope of the change.
- [ ] Identify the old and new entity refs.
- [ ] Verify the new ref is not already used by another entity.
- [ ] Locate all references in repositories and external systems.
- [ ] Identify the authoritative source for the entity.
- [ ] Confirm the new owner Group exists if transferring ownership.
- [ ] Check permission policies and automation depending on ref/owner.
- [ ] Have a rollback plan and designated owner ready.
- [ ] Notify consumer owning teams.

### 9.2 Post-Migration Checklist

- [ ] New entity appears with the right kind, namespace, and name.
- [ ] Entity page shows the new owner and the owner relation resolves.
- [ ] Required `dependsOn`, `system`, `subcomponentOf`, `providesApis`, and `consumesApis` point to the right entities.
- [ ] Templates no longer generate the old reference.
- [ ] Permission policies and backend operations are tested.
- [ ] Repositories, pipelines, dashboards, TechDocs, and links work.
- [ ] No unplanned duplicate or stale entities remain.
- [ ] Old entity is handled per location/provider semantics.
- [ ] Documentation and runbooks are updated.

## 10. Rollback and Incident Handling

Rollback should be prepared before merging. Save the old descriptor, consumer list, policies, and location/provider state prior to the change.

### 10.1 Rollback When Changing Name/Namespace

If the new entity fails to process or many consumers still use the old ref:

1. Halt further changes and pinpoint the error source.
2. Restore the descriptor to the old name/namespace in the authoritative source if rolling back.
3. Restore modified consumer references if they cannot continue using the new entity.
4. Wait for Catalog processing and confirm the old entity ref works.
5. Check whether the new entity still persists via provider/location; clean up per owning source.
6. Verify URLs and external integrations.

Reverting `metadata.name` or `metadata.namespace` is itself an identity change. Do not treat rollback as a simple single-field deletion.

### 10.2 Rollback When Transferring Owner

If the new Group is not ready or permissions have not been handed over:

1. Restore `spec.owner` to the old Group in the authoritative descriptor.
2. Wait for Catalog processing and confirm the owner relation.
3. Check whether permission policies and external system permissions already changed.
4. If Git/cloud/CI permissions were already transferred, roll them back separately per each platform's workflow.
5. Record the root cause and prerequisites to complete before the next transfer attempt.

### 10.3 Symptoms and Causes

| Symptom | Possible Cause | How to Check |
|---|---|---|
| New entity does not appear | Location/provider cannot read new descriptor | Check source URL, provider logs, and processing status |
| Old entity still remains | Old source still emits entity or cleanup incomplete | Check location/provider ownership and mutation semantics |
| Dependency missing | Consumer still references old ref | Search references and inspect Relations |
| Owner fails to resolve | New Group/User does not exist yet or wrong namespace | Check target entity and directory sync |
| Permission denied after owner transfer | Policy relies on owner relation or external permissions not handed over | Check backend policies, ACLs, and audit logs |
| Dashboard/Docs link broken | URL or config still contains old identity | Search links in descriptors, templates, and external systems |
| Two entities represent the same service | Old and new entities coexist during migration | Check owning sources and cleanup plan |
| YAML changed, but Catalog unchanged | Refresh/processing incomplete or provider cache | Check refresh schedule, scheduler, and logs |

## 11. Hands-on Exercise: Renaming and Transferring Ownership of a Service

### Context

Component `notification-service` currently belongs to Group `platform-team`. The service is moving to the `messaging-team` group and changing its technical name to `messaging-service`. Component `customer-portal` declares a dependency on the old service.

### Part A — Inventory

1. Search for `component:default/notification-service` across descriptors.
2. Search for `group:default/platform-team` in owners, Group memberships, and template defaults.
3. List related dependencies, APIs, Systems, TechDocs, dashboards, and automation.
4. Confirm `group:default/messaging-team` is already in the Catalog.

### Part B — Descriptor Changes

Component after migration:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: messaging-service
  namespace: default
  title: Messaging Service
  description: Service for sending notifications to internal applications
spec:
  type: service
  lifecycle: production
  owner: group:default/messaging-team
```

Update `customer-portal`'s dependency:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: customer-portal
spec:
  type: website
  lifecycle: production
  owner: group:default/customer-team
  dependsOn:
    - component:default/messaging-service
```

### Part C — Verification

- Open the new entity `component:default/messaging-service`.
- Confirm the owner is `group:default/messaging-team`.
- Open `customer-portal` and check the dependency.
- Verify the old Group is no longer the service's owner after Catalog processing.
- Search for old references across repositories, templates, and related configurations.
- Test TechDocs, dashboard, and pipeline links.
- Determine how to clean up the old entity based on the actual owning source.

### Completion Criteria

- New entity reference is accurate and conflict-free.
- Consumer references are updated.
- New owner exists and ownership relations resolve.
- Permissions and external system access are verified separately.
- No old references remain except those intentionally retained.
- Evidence of rollback readiness and cleanup exists.

### Self-Check Questions

1. Why does changing `metadata.name` alter the entity reference?
2. Does changing namespace affect the owner reference if the owner Group stays in the `default` namespace?
3. Why does changing `metadata.title` typically not require migrating entity references?
4. When renaming a Component, which relation fields in consumers need auditing?
5. Why does changing `spec.owner` not automatically transfer permissions in Git or Kubernetes?
6. When is it safe to clean up an old entity managed by a provider?
7. If both old and new entities appear after migration, which source should you inspect first?

## 12. References

- [Software Catalog — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Software Catalog — Entity References](https://backstage.io/docs/features/software-catalog/references/)
- [Software Catalog — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/)
- [Software Catalog — The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)
- [Software Catalog — Configuration](https://backstage.io/docs/features/software-catalog/configuration/)

> **Version note:** How entities are updated and cleaned up depends on the supply source (static location, SCM discovery, or custom Entity Provider), provider ownership, and Catalog configuration. Do not assume all sources share identical entity deletion semantics. Check the documentation of your running Backstage instance and internal governance workflows. This lesson focuses on impact assessment and migration planning; dedicated Content QA review has not yet been performed.
