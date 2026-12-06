# Searching and Filtering Entities by Kind, Type, Owner, or Lifecycle

## Learning Objectives

After this lesson, you can:

1. Find an entity in the Software Catalog by name and filter combinations.
2. Distinguish **kind** (entity type), **type** (entity subtype/classification), **owner**, and **lifecycle**.
3. Understand the default Catalog UI filters and why an entity might not appear in the list yet.
4. Use full entity references to filter by User, Group, namespace, and ownership relations.
5. Translate UI filtering operations into Catalog API queries for use in scripts, reports, or plugins.
6. Customize Catalog filters to fit your organization's service discovery needs.

> **DEVOPS_BACKSTAGE Context:** The portal combines the Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience, while integrating DevOps tools, identity management, and secure deployments. When the Catalog holds many Components, APIs, Systems, Groups, and Resources, accurate searching and filtering help developers quickly identify the service, responsible team, maturity level, and resources needing support.

## 1. What Does the Catalog UI Help Find?

The Software Catalog is an inventory of entities describing an organization's software ecosystem. An entity can represent:

- **Component:** a service, website, library, or trackable piece of software.
- **API:** an interface that a Component provides or consumes.
- **System:** a group of Components and Resources working together to perform a function.
- **Domain:** a group of Systems belonging to the same business or technical domain.
- **Resource:** infrastructure or supporting resources.
- **Group and User:** groups and users within the organization.
- **Location:** a registration location or source for entities.
- **Template:** a Software Template used to create new resources.

The exact list of kinds depends on the entity model and plugins installed by the organization. The Catalog can also be extended with custom kinds.

The Catalog index page typically has a filter panel alongside the list and a results table in the content area. Developers can combine name search with criteria such as kind, type, owner, lifecycle, namespace, tag, and processing status. [Filtering the Catalog](https://backstage.io/docs/getting-started/filter-catalog/).

```mermaid
flowchart TD
    USER[Developer opens Catalog] --> NAME[Search by name]
    USER --> FILTER[Select filters]
    FILTER --> KIND[kind]
    FILTER --> TYPE[type]
    FILTER --> OWNER[owner]
    FILTER --> LIFE[lifecycle]
    FILTER --> EXTRA[namespace / tag / processing status]
    NAME --> QUERY[Catalog query]
    KIND --> QUERY
    TYPE --> QUERY
    OWNER --> QUERY
    LIFE --> QUERY
    EXTRA --> QUERY
    QUERY --> RESULT[Matching entities list]
    RESULT --> DETAIL[Entity detail page]
    DETAIL --> REL[Relations / Links / TechDocs / plugin actions]
```

Each filter answers a different question. Using the wrong field or misunderstanding a filter's meaning can result in missing entities or returning an unintended list.

## 2. Understanding the Four Main Filters

### 2.1. Kind: Which Entity Class Does It Belong To?

**kind** defines the type of entity the Catalog is describing. It is the top-level entity class, declared in the descriptor:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
spec:
  type: service
```

In this example:

- **kind: Component** indicates that this is a Component.
- **spec.type: service** indicates that this Component is of type service.

Common kinds in the Catalog:

| Kind | Meaning | Usage Examples |
| --- | --- | --- |
| Component | Deployable or usable software | payment-api, customer-portal |
| API | API contract | payments-http-api |
| System | Group of Components/Resources serving a function together | checkout |
| Domain | Group of Systems by business domain | commerce |
| Resource | Infrastructure or supporting resource | payments-database |
| Group | Organizational group | platform-engineering |
| User | User | jane.doe |
| Location | Entity registration source | payments-catalog |
| Template | Resource creation template | create-node-service |

When **Kind = Component** is selected, the Catalog only displays Components. If you are looking for an API contract or a Group, switch to the corresponding kind before adjusting the remaining filters.

### 2.2. Type: Which Classification Does the Entity Belong To?

**type** is a more specific classification, usually declared at **spec.type**. Type values depend on the kind and organizational conventions.

Examples for Component:

| Type | Common Meaning | Example |
| --- | --- | --- |
| service | Backend service, usually providing an API | payment-api |
| website | Website or frontend application | customer-portal |
| library | Software library | payment-sdk |

Organizations can define additional types fitting their architecture, such as worker, cli, mobile-app, or data-pipeline. These values are organizational metadata conventions; check the actual descriptors and schemas to know which types are in use.

The Type list in the UI depends on the currently selected kind and the types already registered for that kind. Therefore:

- Selecting **Kind = Component** may show types such as service, website, library.
- Switching to **Kind = API** may change the Type list.
- If an entity does not declare **spec.type**, it may not appear when filtering for a specific type value.

**Do not confuse kind with type:** Component is the entity class; service is a way of classifying a Component.

### 2.3. Owner: Who Is Responsible for the Entity?

**owner** identifies the User or Group responsible for the entity. In the descriptor, this is typically declared at **spec.owner**:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
spec:
  type: service
  owner: group:default/platform-engineering
```

Here, payment-api is the responsibility of the platform-engineering Group in the default namespace.

An owner can be a User or a Group. For accurate filtering, the corresponding User/Group entity must exist in the Catalog and the reference must be valid. A full entity reference takes the form:

```text
<kind>:<namespace>/<name>
```

Examples:

- group:default/platform-engineering
- group:default/payments
- user:default/jane.doe

In the Catalog UI, the Owner picker allows selecting an owning person or group. The list may include special filters **Owned**, **All**, and specific owners.

- **Owned:** shows entities within the ownership scope of the signed-in user, based on Backstage identity and ownership references.
- **All:** shows entities across all owners that the user can view.
- **A specific Group/User:** shows only entities owned by the selected owner.

**Owned is not a value declared in spec.owner.** It is a UI convenience option based on the current user's identity. If user membership has not been synced or the resolver does not emit the proper ownership references, the Owned list may not reflect the teams the user expects.

### 2.4. Lifecycle: Which Stage Is the Entity In?

**lifecycle** describes the lifecycle stage or maturity level of an entity. For a Component, common values are:

| Lifecycle | Meaning | How to Use |
| --- | --- | --- |
| experimental | Under experimentation, subject to change, or without full operational commitment | Find experimental services to evaluate |
| production | Put into production, has an owner, and is maintained | Find services actively serving users |
| deprecated | Being phased out or discouraged from new usage | Plan migrations and replacements |

Example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
```

Lifecycle is organization-managed metadata. It is not automatically inferred from deployment status, CI/CD status, or service availability.

**Lifecycle differs from Processing Status:**

- **lifecycle** describes the product/software lifecycle.
- **processing status** indicates whether the Catalog processed the entity normally or if it is orphaned/in error.

A production Component can still have a processing error. Conversely, an experimental entity can still be processed completely normally by the Catalog.

## 3. Starting a Search in the Catalog UI

### 3.1. Understanding Default Filters

In a standalone Backstage application, the Catalog typically starts with the following default selections:

| Filter | Typical Initial Value | Effect |
| --- | --- | --- |
| Kind | Component | Shows only Components |
| Type | All | Does not restrict type |
| Owner | Owned | Shows only entities within the user's ownership scope |
| Lifecycle | Lifecycle values present in the Catalog | Allows selecting a stage |
| Processing Status | normal | Hides orphaned entities or entities with errors |
| Namespace | Depends on the namespace selected in the UI | Restricts by namespace |

These defaults can be customized. If you open the Catalog and do not see a service, check **Owner = Owned** and **Processing Status = normal** before concluding the entity is not registered. [Viewing the Catalog](https://backstage.io/docs/next/getting-started/viewing-catalog/).

### 3.2. Searching by Name

The **Filter** box lets you enter a contiguous substring of the entity name. As you type, the list filters out entities whose names do not contain that substring.

Examples:

- Enter payment to find entities whose names contain payment.
- Enter api to narrow down the list to entities whose names contain api.
- Clear the Filter box to remove the name condition.

Searching by name is useful when you already know part of a Component or API name. If you want to search by description, annotation, or other metadata fields, use the Catalog API with the full-text filter and explicitly specify the fields to search.

### 3.3. Combining Filters

A typical search workflow:

1. Select **Kind = Component**.
2. Select **Type = service**.
3. Select **Owner = group:default/payments**.
4. Select **Lifecycle = production**.
5. Enter payment in the Filter box if you want to restrict by name.
6. Review the results, open the matching entity, and inspect its details.

When combining multiple criteria, the goal is to narrow the entity set by all active conditions. If there are no results, remove conditions one by one to identify which filter is excluding the target entity.

## 4. Practical Examples in DEVOPS_BACKSTAGE

Suppose the organization's Catalog contains these entities:

| Entity | Kind | Type | Owner | Lifecycle |
| --- | --- | --- | --- | --- |
| payment-api | Component | service | payments | production |
| payment-worker | Component | worker | payments | production |
| customer-portal | Component | website | customer-experience | production |
| payment-sdk | Component | library | platform-engineering | experimental |
| legacy-payment-api | Component | service | payments | deprecated |
| payments-http-api | API | openapi | payments | — |

### 4.1. Finding Backend Services Running in Production

Goal: find services owned by the payments group and in the production lifecycle.

Select:

- Kind: Component
- Type: service
- Owner: group:default/payments
- Lifecycle: production

Expected result: payment-api.

payment-worker is excluded because its type is worker; legacy-payment-api is excluded because its lifecycle is deprecated; payments-http-api is excluded because its kind is API.

### 4.2. Finding Entities Needing Migration

Goal: identify deprecated services to plan replacements.

Select:

- Kind: Component
- Type: service
- Lifecycle: deprecated

You can then select a specific Owner to scope the migration by responsible team.

### 4.3. Finding a Team's Assets

Goal: inventory all entities that platform-engineering is responsible for.

Select:

- Owner: group:default/platform-engineering
- Kind: All or select each kind to inspect in turn.
- Lifecycle: unrestricted if you want to inventory across all lifecycle stages.

After opening each Component, inspect relations to Systems, APIs, Resources, and dependent services. The Owner list only helps identify responsibility; it does not show the full system topology.

### 4.4. Searching by Name Without Remembering the Entity Type

If you only remember the keyword payment without knowing whether it is a Component or an API:

1. Select Owner = All.
2. Remove the Kind restriction or try relevant kinds one by one.
3. Search payment in Filter.
4. Observe the Kind and Type columns to identify the entity to open.

This approach is useful when service names, API contracts, and docs share a common prefix.

## 5. Reading Results and Verifying Entities

After filtering, review the Catalog table columns before opening the details page.

For Components, common columns include:

| Column | Meaning |
| --- | --- |
| Name | Component name |
| System | System the Component belongs to |
| Owner | Responsible User or Group |
| Type | Component classification |
| Lifecycle | Lifecycle stage |
| Description | Short description |
| Tags | Discovery keywords |

Columns can vary depending on kind, frontend version, and organizational configuration. [Viewing the Catalog](https://backstage.io/docs/next/getting-started/viewing-catalog/).

When opening an entity, check:

- **About:** description, owner, tags, lifecycle, domain, and metadata.
- **Relations:** related entities such as owner, System, API, Resource, or dependency.
- **Links:** links to repository, dashboard, runbook, or documentation.
- **TechDocs:** technical documentation if the Component is configured and docs have been built/published.
- **Actions:** actions such as viewing the descriptor, editing metadata, or plugin-provided actions.

If Owner in the table is not what you expect, check spec.owner in the descriptor and the referenced User/Group entity. If Lifecycle is empty, the entity may not declare spec.lifecycle; do not infer lifecycle from deployment status.

## 6. Searching with the Catalog API

The Catalog UI is suited for day-to-day discovery. For reports, scripts, automation, or plugins, you can use the Catalog REST API to reuse the same filter conditions.

### 6.1. Entity Query Endpoint

The currently recommended endpoint for querying entities is:

```text
GET /api/catalog/entities/by-query
```

In a local environment, the Catalog backend typically has the base URL:

```text
http://localhost:7007/api/catalog
```

In production, the base URL is typically based on the organization's backend.baseUrl plus /api/catalog. Some endpoints require a Backstage Bearer token; use a token issued by the Backstage identity API, not a GitHub access token as a substitute. [Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/).

### 6.2. Filter Syntax

Each filter set contains comma-separated conditions:

- Conditions within the same filter set are combined with **AND**.
- Multiple filter parameters form multiple filter sets; matching just one set returns the entity (**OR** across sets).
- Each condition has the form key=value or just key to check field existence.
- Filter matching is case-insensitive.

Example: find all Components with type service:

```text
/api/catalog/entities/by-query?filter=kind=component,spec.type=service
```

Find Users and Groups in the default namespace using two filter sets:

```text
/api/catalog/entities/by-query?filter=kind=user,metadata.namespace=default&filter=kind=group,metadata.namespace=default
```

The second example means (kind=user AND namespace=default) OR (kind=group AND namespace=default).

### 6.3. Filtering by Owner and Lifecycle

Owner is commonly represented in the ownedBy entity relation. To find Components owned by the payments Group and in production:

```text
/api/catalog/entities/by-query?filter=kind=component,spec.type=service,relations.ownedBy=group:default/payments,spec.lifecycle=production
```

Conditions in the same filter set must all hold simultaneously.

You can find entities by relation to a User or Group using the full entity reference. Do not use only the short name payments, because multiple entities may share the same name across different namespaces or kinds.

### 6.4. Full-Text Search by Name

The API supports case-insensitive substring matching across entity fields. Explicitly specify the fields to search using fullTextFilterFields, and avoid assuming it searches all fields by default.

Example finding Components whose name contains payment:

```text
/api/catalog/entities/by-query?filter=kind=component&fullTextFilterTerm=payment&fullTextFilterFields=metadata.name
```

Search by name or title:

```text
/api/catalog/entities/by-query?filter=kind=system&fullTextFilterTerm=platform&fullTextFilterFields=metadata.name,metadata.title
```

Combine text search with an owner condition:

```text
/api/catalog/entities/by-query?filter=kind=component,relations.ownedBy=group:default/platform-engineering&fullTextFilterTerm=api&fullTextFilterFields=metadata.name
```

### 6.5. Terminal API Call Example

Bash example using environment variables to avoid putting tokens directly in the command:

```bash
curl --get "$BACKSTAGE_URL/api/catalog/entities/by-query" \
  --data-urlencode "filter=kind=component,spec.type=service,relations.ownedBy=group:default/payments,spec.lifecycle=production" \
  --data-urlencode "limit=100" \
  --data-urlencode "orderField=metadata.name,asc" \
  -H "Authorization: Bearer $BACKSTAGE_TOKEN"
```

Where:

- BACKSTAGE_URL is the base URL of the portal/backend according to the deployment topology.
- BACKSTAGE_TOKEN is a validly issued Backstage identity token.
- filter combines kind, type, owner, and lifecycle.
- limit limits the number of entities returned in one response.
- orderField sorts by name ascending.

The API returns a list of entities along with pagination information. If limit is not passed, the current endpoint defaults to returning at most 20 entities per page. If there are more results, handle nextCursor to fetch the next page. According to current API documentation, full-text filtering using fullTextFilterTerm/fullTextFilterFields cannot be combined with cursor pagination: when a cursor is sent, full-text filter parameters are ignored. If you need to paginate a large text search result set, verify the query capabilities of your Backstage version and design an appropriate search flow.

### 6.6. When to Use UI vs. API?

| Need | Suitable Approach |
| --- | --- |
| Developer quickly finding a service | Catalog UI |
| Viewing entities belonging to one's team | Owner = Owned |
| Inventorying a team's production services | UI or Catalog API |
| Generating recurring reports for multiple teams | Catalog API and script |
| Building a custom dashboard or plugin | Catalog API |
| Finding entities across multiple metadata fields | Catalog API full-text filter |
| Processing large entity lists | Catalog API with pagination |

## 7. Customizing Catalog Filters for the Organization

Default filters fit many portals, but an organization may want to open the Catalog on a different kind, show all entities from the start, or add filters for internal metadata.

### 7.1. Configuring Default Filters in the New Frontend System

In the new frontend system, the Catalog index page and filters are configured through extensions in app-config.yaml.

Example opening the Catalog with Kind set to domain and the default Owner list set to all:

```yaml
app:
  extensions:
    - catalog-filter:catalog/kind:
        config:
          initialFilter: domain
    - catalog-filter:catalog/list:
        config:
          initialFilter: all
```

This configuration changes the initial UI state. It does not change Catalog data, grant extra access permissions, or cause new entities to appear automatically.

### 7.2. Hiding Unnecessary Filters

You can disable certain default filters in the new frontend system:

```yaml
app:
  extensions:
    - catalog-filter:catalog/lifecycle: false
    - catalog-filter:catalog/tag: false
    - catalog-filter:catalog/processing-status: false
```

Only hide filters when the organization has a clear UX reason. For example, removing Processing Status can make it harder for operators to spot orphaned entities or entities with errors. Removing Lifecycle can make it harder for developers to recognize deprecated services.

### 7.3. Creating a Custom Filter

When you need to filter by custom metadata, such as spec.securityTier, you can create a custom filter using CatalogFilterBlueprint from @backstage/plugin-catalog-react/alpha.

Implementation idea:

1. Define a metadata field with a clear schema and convention.
2. Create a picker for users to select values.
3. Create a Catalog filter extension using CatalogFilterBlueprint.
4. Register the extension via the Catalog plugin's frontend module.
5. Test the filter with entities missing the field, invalid values, and multiple namespaces.

CatalogFilterBlueprint belongs to the alpha API; check the Backstage version in use before adopting it. Current Catalog Customization documentation describes how to register custom filters and configure extensions. [Catalog Customization](https://backstage.io/docs/features/software-catalog/catalog-customization/).

### 7.4. Old vs. New Frontend System

Current customization documentation is written for the **new frontend system**. If the app still uses the old frontend system, customizing CatalogIndexPage, table columns, and filter layout may differ.

Do not copy new frontend system extension examples verbatim into an old app. Identify the repository's frontend system and use the corresponding documentation. If rebuilding the entire Catalog page, track changes in the Catalog plugin to prevent customizations from drifting from default functionality over time.

## 8. Diagnosing When Entities Are Not Found

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Cannot see a service even though name is known | Kind is not Component or Filter box still has old keyword | Select All or the right kind, clear Filter |
| Only seeing part of the services | Owner is set to Owned | Switch Owner to All or select a specific Group |
| Cannot see production service | Lifecycle is restricted or entity does not declare lifecycle | Clear Lifecycle filter, check spec.lifecycle |
| Type dropdown lacks expected value | Selected Kind does not match or type is not used/registered | Check spec.type in entities of that kind |
| Entity has owner but does not appear when selecting Group | spec.owner has wrong entity reference or Group is not in Catalog | Check spec.owner, namespace, and Group entity |
| Newly registered entity does not appear yet | Catalog has not finished processing or Location/provider errored | Check entity status and backend processing errors |
| Cannot see orphaned/error entities | Processing Status is set to normal | Select orphaned or in error status |
| Results differ between UI and API | UI still has default filters or API query has different conditions | Compare Kind, Owner, Namespace, Lifecycle, and filter sets |
| Search payment but cannot find description containing that word | UI Filter box primarily searches by name | Use Catalog API full-text filter and specify fields |
| Selected right owner but results are empty | Membership/ownership relation not synced yet or wrong namespace selected for owner | Check User/Group entity and ownedBy relation |

When diagnosing, remove filters one by one in the order: **Owner → Lifecycle → Type → Kind → Namespace → Processing Status → name**. When the list reappears, you have identified the condition excluding the entity.

## 9. Hands-on Exercise: Finding and Inventorying Payment Services

**Context:** DEVOPS_BACKSTAGE has a Catalog containing many services, websites, libraries, APIs, and Groups. The payments team needs to inventory production backend services, identify deprecated services, and review entities with processing errors.

**Tasks:**

1. Open the Catalog UI and record the initial filter values.
2. Switch Owner from Owned to All, and confirm the entity count changes.
3. Filter Kind = Component, Type = service, Owner = group:default/payments, Lifecycle = production.
4. Search for services whose name contains payment.
5. Switch Lifecycle to deprecated and list services needing migration.
6. Select Processing Status to find orphaned or in error entities; record the owner and source of each entity.
7. Open a Component and inspect About, Relations, Links, and TechDocs.
8. Write the Catalog API query matching the payments team's production service filter.
9. Add a full-text search condition on metadata.name and sort by name.
10. Explain why Owned might not show all entities of a team when membership or identity claims are not yet synced.
11. Propose useful default filters and custom filters for the Platform Engineering team.

Notes template:

```markdown
# Catalog search exercise

- Catalog URL: ...
- Initial Kind: ...
- Initial Owner: ...
- Initial Processing Status: ...

Search objective:
- Kind: Component
- Type: service
- Owner: group:default/payments
- Lifecycle: production
- Name contains: payment

Results:
| Entity | Owner | Type | Lifecycle | Processing status |
| --- | --- | --- | --- | --- |
| ... | ... | ... | ... | ... |

API query:
- Endpoint: ...
- Filter set: ...
- Full-text fields: ...
- Pagination: ...

Troubleshooting:
- Missing entities: ...
- Ownership mapping: ...
- Lifecycle metadata: ...
- Processing errors: ...

Recommended Catalog defaults:
- Kind: ...
- Owner: ...
- Custom filters: ...
```

### Self-Assessment Criteria

- Correctly explain the difference between kind and type.
- Use the proper entity reference when filtering by owner.
- Distinguish Owner = Owned from the owner declared in spec.owner.
- Do not confuse lifecycle with processing status or CI/CD health.
- Know how to clear default filters when results are empty.
- Write an API query with accurate AND/OR conditions.
- Determine when a custom filter is needed versus when default filters suffice.

## 10. Connecting to DEVOPS_BACKSTAGE Capabilities

Searching and filtering the Catalog is the starting point for developers to discover other capabilities:

- **Software Catalog:** find Components, APIs, Systems, Resources, and relationships between them.
- **Ownership metadata:** identify the responsible team and services belonging to a group.
- **Software Templates:** find suitable Templates to create new services or resources.
- **TechDocs:** open technical documentation from a discovered entity.
- **DevOps plugins:** navigate from a Component to pipelines, deployments, dashboards, or repositories.
- **Platform operations:** filter production, deprecated, orphaned, or processing-error entities to plan maintenance.

A useful Catalog requires consistent metadata. If spec.type, spec.owner, and spec.lifecycle are declared arbitrarily, filters cannot produce reliable results. Therefore, the Platform Engineering team needs to define metadata conventions, synchronize Users/Groups, validate entities, and guide teams to update descriptors through their Git workflows.

## References

Official Backstage documentation:

- [Filtering the Catalog](https://backstage.io/docs/getting-started/filter-catalog/): searching by name, kind, type, owner, lifecycle, processing status, and namespace.
- [Viewing the Catalog](https://backstage.io/docs/next/getting-started/viewing-catalog/): default filters, information columns, and entity details page.
- [Catalog Customization](https://backstage.io/docs/features/software-catalog/catalog-customization/): configuring filter extensions, custom filters, and customizing the Catalog page in the new frontend system.
- [Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/): entities/by-query endpoint, filter sets, full-text search, ordering, and pagination.
- [Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/): entity structure, spec.type, spec.owner, and spec.lifecycle.
- [Entity References](https://backstage.io/docs/features/software-catalog/references/): entity reference syntax with kind, namespace, and name.
