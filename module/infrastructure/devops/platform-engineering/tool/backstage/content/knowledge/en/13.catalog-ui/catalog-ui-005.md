# Customizing Filters and Entity Name Presentation

> **Chapter: Catalog UI.** In **DEVOPS_BACKSTAGE**, the Software Catalog must help developers find the right service, API, resource, and responsible team among hundreds or thousands of entities. You can configure built-in filters, add filters based on organizational metadata, customize table columns, and display friendly entity names. This lesson focuses on customizing the Catalog UI while keeping entity references stable and search results consistent.

## 1. Learning Objectives

After this lesson, you can:

1. Describe the default Catalog filters and how they combine.
2. Configure initial filters, pagination, and hide unnecessary filters.
3. Distinguish Catalog customization in the new frontend system vs. the old frontend system.
4. Create a custom filter based on entity annotations or labels.
5. Understand the difference between Catalog backend filtering and local frontend filtering.
6. Customize the Catalog table by adding columns, preserving default columns, and displaying extra metadata.
7. Use the Entity Presentation API to render friendly entity names.
8. Keep entity references based on kind, namespace, and name instead of using display names as identifiers.
9. Test filters, pagination, URL state, empty states, and accessibility.
10. Diagnose common issues when filters fail to work or the UI still shows technical names.

## 2. How the Catalog UI Helps Users Discover Entities

The Catalog page typically has a filter panel and a results table. Users combine multiple criteria to narrow the list, then open an entity page to inspect its owner, dependencies, TechDocs, and related plugins.

Common default criteria include:

| Filter | Purpose | Related Data |
|---|---|---|
| Name / Filter | Find entities by name substring | `metadata.name` |
| Kind | Select top-level entity type | `kind` |
| Type | Classification within a kind | `spec.type` |
| Owner | Filter by owning person or group | `spec.owner` / ownership relation |
| Lifecycle | Filter by lifecycle stage | `spec.lifecycle` |
| Tag | Filter by search tags | `metadata.tags` |
| Namespace | Partition entities | `metadata.namespace` |
| Processing Status | Find orphaned or errored entities | Catalog processing status |
| Owned / Starred / All | Choose list scope for the user | User context and starred entities |

The Type option list depends on the selected Kind and the actual types registered. For example, when Kind is Component, types might be `service`, `website`, `library`; when Kind is API, types might be `openapi` or `asyncapi`.

By default, the Catalog may open in the Owned scope so users see entities owned by themselves or their groups. Users can switch to All to explore the entire Catalog or Starred to view bookmarked entities. Initial configuration should match data readiness: a newly deployed Catalog often lacks complete ownership yet, so the Owned filter may display an empty list.

### 2.1 How Do Filters Combine?

When users select multiple criteria, results must satisfy all active conditions. For example:

- Kind = Component
- Type = service or website
- Lifecycle = production
- Owner = `group:default/payments-team`

Logical equivalent:

```text
kind = Component
AND spec.type IN (service, website)
AND spec.lifecycle = production
AND owner = group:default/payments-team
```

In predicate queries, `$all` represents AND, `$any` represents OR, and `$not` represents negation. Common value operators include `$exists`, `$in`, and `$contains`.

Example predicate:

```json
{
  "$all": [
    { "kind": "Component" },
    { "spec.type": { "$in": ["service", "website"] } },
    { "spec.lifecycle": "production" },
    { "spec.owner": "group:default/payments-team" }
  ]
}
```

Each UI filter should reflect the true semantics of the data. For instance, the Owner filter uses full entity references; the Type filter should not use tags or display names in place of `spec.type`.

### 2.2 UI Filters Are Not an Authorization Mechanism

Filters only alter the result set a user is browsing. Hiding an entity from a list using a filter does not protect the data. If an entity or API must be restricted by permissions, the backend must apply the Permission Framework and check authorization on the corresponding endpoints.

For example, hiding another team's entities with a custom filter may improve UX, but it does not replace a permission policy if that data is truly restricted.

## 3. Identifying the Frontend System Before Customizing

Backstage currently has two ways of structuring the frontend:

| Frontend System | How to Customize Catalog | When Encountered in Projects |
|---|---|---|
| New frontend system | Extensions in `app-config.yaml`, `CatalogFilterBlueprint`, frontend modules, and page overrides | Default for new apps |
| Old frontend system | Props on `CatalogIndexPage`, `DefaultFilters`, `EntityFilter`, and routes in `App.tsx` | Apps not yet migrated |

Do not mix APIs from the two systems in the same example. Before modifying code, check whether the app uses `createApp` with frontend feature discovery or declares `FlatRoutes` and `CatalogIndexPage` using the legacy structure. Packages and Backstage versions must match the integration pattern in use.

This lesson prioritizes the new frontend system, followed by notes for legacy apps.

### 3.1 Quick Reference for the Old Frontend System

Legacy apps can configure props directly on `CatalogIndexPage`. Example:

```tsx
import { CatalogIndexPage } from '@backstage/plugin-catalog';

<Route
  path="/catalog"
  element={
    <CatalogIndexPage
      initialKind="component"
      initiallySelectedFilter="all"
      ownerPickerMode="all"
      pagination={{ mode: 'offset', limit: 20 }}
    />
  }
/>
```

The legacy `CatalogIndexPage` also accepts `filters`, `columns`, `actions`, and `tableOptions`. You can start from `DefaultFilters` and remove or replace individual pickers. These prop configurations apply only to the old frontend system; the new frontend system uses extension config and page overrides as covered below.

## 4. Configuring Default Filters in the New Frontend System

The new frontend system lets you configure Catalog extensions via `app-config.yaml` without rebuilding the entire Catalog page.

### 4.1 Choosing Initial Kind and List Scope

For example, to open the Catalog on Kind Component and display All instead of Owned:

```yaml
app:
  extensions:
    - catalog-filter:catalog/kind:
        config:
          initialFilter: component

    - catalog-filter:catalog/list:
        config:
          initialFilter: all
```

`catalog-filter:catalog/kind` controls the initial Kind filter. `catalog-filter:catalog/list` controls the initial list scope, such as `owned`, `starred`, or `all` depending on configuration/version.

Once the Catalog has reliable ownership data, Owned can be a sensible choice so users focus on their responsibilities. For a new portal, All helps avoid the impression of an empty Catalog during onboarding.

### 4.2 Configuring Pagination

Large catalogs should paginate to reduce the number of entities fetched and rendered in the browser:

```yaml
app:
  extensions:
    - page:catalog:
        config:
          pagination:
            mode: offset
            limit: 20
```

`limit` is the number of entities per page. Choose a value based on table width, API speed, and user experience. If the catalog is very large, check the pagination/cursor capabilities of the deployed Catalog backend version.

Do not load all entities into the browser just to filter or sort them. Use filters pushed down to the backend so the Catalog processes them before returning data.

### 4.3 Hiding Unused Filters

You can disable certain default filters:

```yaml
app:
  extensions:
    - catalog-filter:catalog/lifecycle: false
    - catalog-filter:catalog/tag: false
    - catalog-filter:catalog/processing-status: false
```

Hide a filter only when the organization has confirmed users do not need that criterion or have a clear alternative navigation path. Processing Status is helpful for Catalog administration because it reveals orphaned entities or processing errors; hiding it from regular users does not mean dropping operational tooling for admins.

### 4.4 Configuring Other Filters

Other filters can be configured via their corresponding extensions:

- Kind: Component, API, Resource, System, Domain, Group, User...
- Type: depends on kind and existing data.
- Owner: only owners actively owning entities or all Users/Groups depending on mode.
- Lifecycle: experimental, production, deprecated, or the organization's taxonomy.
- Tag: tags declared in `metadata.tags`.
- Namespace: entity namespace.
- Processing Status: normal, orphaned, or error per Catalog UI/provider.

Extension names and config schemas must be verified against the installed plugin version. Do not add arbitrary config keys to `app-config.yaml` if the extension does not expose them.

## 5. Creating a Custom Filter Based on Organizational Metadata

Default filters meet most discovery needs. However, DEVOPS_BACKSTAGE may need custom criteria, such as:

- Security tier: `gold`, `silver`, `bronze`.
- Criticality: `critical`, `high`, `medium`, `low`.
- Data classification: `public`, `internal`, `confidential`.
- Runtime platform: `kubernetes`, `serverless`, `vm`.
- Compliance scope: `pci`, `sox`, `gdpr`.

Before creating a filter, pick a stable metadata field. For instance, security tier declared as an annotation:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
  title: Payments Service
  annotations:
    company.com/security-tier: gold
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

`company.com/security-tier` is organization-defined data. Teams must agree on the valid value set and update process so the filter does not end up showing near-duplicate values like `Gold`, `tier-1`, and `critical` simultaneously.

### 5.1 Custom Filters in the New Frontend System

The new frontend system uses `CatalogFilterBlueprint` from `@backstage/plugin-catalog-react/alpha` to register filter extensions.

Example creating an extension for the Security Tier filter:

```tsx
import { CatalogFilterBlueprint } from '@backstage/plugin-catalog-react/alpha';

export const securityTierFilter = CatalogFilterBlueprint.make({
  name: 'security-tier',
  params: {
    loader: async () => {
      const { EntitySecurityTierPicker } = await import(
        './EntitySecurityTierPicker'
      );
      return <EntitySecurityTierPicker />;
    },
  },
});
```

Include the extension in a frontend module:

```tsx
import { createFrontendModule } from '@backstage/frontend-plugin-api';
import { securityTierFilter } from './SecurityTierFilter';

export default createFrontendModule({
  pluginId: 'catalog',
  extensions: [securityTierFilter],
});
```

Then register the module in app features:

```tsx
import { createApp } from '@backstage/frontend-defaults';
import catalogCustomizations from './catalog/catalogCustomizations';

const app = createApp({
  features: [
    // Other application features
    catalogCustomizations,
  ],
});

export default app.createRoot();
```

The blueprint places the picker into the Catalog filter layout. The picker component reads current values, displays options, and updates the filter context.

### 5.2 Designing the Filter Component and Filter Model

A custom filter usually has three parts:

1. **Filter model:** stores selected values and describes how to match entities.
2. **Picker component:** renders checkboxes, selects, or search fields for users.
3. **Backend predicate:** translates selections into queries understood by the Catalog backend.

Example filter model for Security Tier:

```ts
import type { Entity } from '@backstage/catalog-model';
import type { EntityFilter } from '@backstage/plugin-catalog-react';

export class EntitySecurityTierFilter implements EntityFilter {
  constructor(readonly values: string[]) {}

  filterEntity(entity: Entity): boolean {
    const tier =
      entity.metadata.annotations?.['company.com/security-tier'];

    return tier !== undefined && this.values.includes(tier);
  }

  getCatalogQuery() {
    return {
      'metadata.annotations.company.com/security-tier': {
        $in: this.values,
      },
    };
  }

  toQueryValue(): string[] {
    return this.values;
  }
}
```

`filterEntity` represents frontend matching when a filter needs to evaluate already-loaded entities. `getCatalogQuery` expresses the same condition so the Catalog backend filters before returning data. `toQueryValue` provides a value format that can be serialized into the filter UI's query state.

For custom filters expressible via metadata fields, prefer backend predicates. Filtering locally after loading a list can break pagination, entity counts, and exports if only a single page was fetched.

### 5.3 Connecting the Picker to EntityList Context

The picker uses `useEntityList` to read active filters and update them on user interaction. Example toggle handler:

```tsx
import { useEntityList } from '@backstage/plugin-catalog-react';

// Place this handler inside EntitySecurityTierPicker.
const { filters, updateFilters } = useEntityList<CustomFilters>();
const selectedTiers = filters.securityTiers?.values ?? [];

function toggleTier(tier: string) {
  const nextValues = selectedTiers.includes(tier)
    ? selectedTiers.filter(value => value !== tier)
    : [...selectedTiers, tier];

  updateFilters({
    securityTiers: nextValues.length
      ? new EntitySecurityTierFilter(nextValues)
      : undefined,
  });
}
```

In a real component, declare a filter type extending `DefaultEntityFilters`:

```ts
import type { DefaultEntityFilters } from '@backstage/plugin-catalog-react';

type CustomFilters = DefaultEntityFilters & {
  securityTiers?: EntitySecurityTierFilter;
};
```

Then use `useEntityList<CustomFilters>()` to retrieve `filters` and `updateFilters`. The picker can render checkboxes for `gold`, `silver`, `bronze`; it should indicate selected state and allow unchecking to clear the condition.

Exact import/type details of the filter API may vary across `@backstage/plugin-catalog-react` versions. Check type definitions in your app's version before finalizing the component.

### 5.4 Predicate Queries and Combination Logic

Suppose a user selects `gold` or `silver`. The filter can emit the condition:

```json
{
  "metadata.annotations.company.com/security-tier": {
    "$in": ["gold", "silver"]
  }
}
```

If the user also selects Kind Component and Lifecycle production, `EntityListProvider` combines active filters with AND logic:

```json
{
  "$all": [
    { "kind": "Component" },
    { "spec.lifecycle": "production" },
    {
      "metadata.annotations.company.com/security-tier": {
        "$in": ["gold", "silver"]
      }
    }
  ]
}
```

Predicates can nest `$all`, `$any`, `$not`, and value operators such as `$exists`, `$in`, `$contains`. For example, show only Components that have the security tier annotation and are not tagged experimental:

```yaml
query:
  $all:
    - kind: Component
    - metadata.annotations.company.com/security-tier:
        $exists: true
    - $not:
        metadata.tags:
          $contains: experimental
```

This is the Catalog API's predicate language, not arbitrary filter syntax inside a YAML entity descriptor.

### 5.5 Version Note for getCatalogQuery

In newer versions of `@backstage/plugin-catalog-react`, `EntityFilter` provides the `getCatalogQuery()` method to express backend predicates. `getCatalogFilters()` has been marked deprecated in newer plugin versions; default filters have also migrated to predicate queries.

The Catalog backend must support predicate queries (Backstage 1.49 and later per current release documentation). When frontend and backend versions mismatch or a custom filter implements only the legacy API, queries may not be applied as expected, especially for pagination and exports.

If your app runs an older version, read the documentation for that exact version and use the filter API supported by that package. Do not copy a filter class from an old example and assume it will work unchanged in the latest new frontend system.

## 6. Customizing the Catalog Page and Entity Table

Beyond filters, the Catalog page can be customized to add columns suited to operational needs. For example, the Platform team may want to display security tier, namespace, or service criticality directly in the list.

### 6.1 Creating a Custom Page in the New Frontend System

When you need control over table layout, columns, and actions, the new frontend system allows overriding the `page:catalog` extension via a frontend module.

Example page registration:

```tsx
import {
  PageBlueprint,
  createFrontendModule,
  createRouteRef,
} from '@backstage/frontend-plugin-api';

const customCatalogPage = PageBlueprint.make({
  params: {
    path: '/catalog',
    routeRef: createRouteRef({
      aliasFor: 'catalog.catalogIndex',
    }),
    loader: async () => {
      const { CustomCatalogPage } = await import('./CustomCatalogPage');
      return <CustomCatalogPage />;
    },
  },
});

export default createFrontendModule({
  pluginId: 'catalog',
  extensions: [customCatalogPage],
});
```

In the custom page, you can compose existing building blocks instead of rewriting the Catalog API client and all filter state:

```tsx
import { CatalogTable } from '@backstage/plugin-catalog';
import {
  EntityListProvider,
  CatalogFilterLayout,
  EntityKindPicker,
  EntityTypePicker,
  EntityOwnerPicker,
  EntityLifecyclePicker,
  EntityTagPicker,
  EntityProcessingStatusPicker,
  EntityNamespacePicker,
  UserListPicker,
} from '@backstage/plugin-catalog-react';

export const CustomCatalogPage = () => (
  <EntityListProvider pagination>
    <CatalogFilterLayout>
      <CatalogFilterLayout.Filters>
        <EntityKindPicker />
        <EntityTypePicker />
        <UserListPicker />
        <EntityOwnerPicker />
        <EntityLifecyclePicker />
        <EntityTagPicker />
        <EntityProcessingStatusPicker />
        <EntityNamespacePicker />
      </CatalogFilterLayout.Filters>

      <CatalogFilterLayout.Content>
        <CatalogTable />
      </CatalogFilterLayout.Content>
    </CatalogFilterLayout>
  </EntityListProvider>
);
```

You can add headers, descriptions, support buttons, and custom filters around this structure. If you build the entire page yourself, follow the Catalog changelog because the default page may gain new filters, actions, or accessibility improvements over time.

### 6.2 Adding Columns to CatalogTable

`CatalogTable` accepts a list of columns or a factory function taking `EntityListContext`. You can preserve default columns and append a Label column:

```tsx
import { CatalogTable } from '@backstage/plugin-catalog';
import type { CatalogTableColumnsFunc } from '@backstage/plugin-catalog';

const columns: CatalogTableColumnsFunc = entityListContext => [
  ...CatalogTable.defaultColumnsFunc(entityListContext),
  CatalogTable.columns.createLabelColumn('security-tier', {
    title: 'Security tier',
    defaultValue: 'Not classified',
  }),
];
```

Then pass `columns` to the table:

```tsx
<CatalogTable columns={columns} />
```

The example above uses `metadata.labels.security-tier`. If your organization's data lives in the `company.com/security-tier` annotation, create a custom column reading the annotation or standardize the metadata into labels per convention. Do not declare a filter on one field and create a column from a different field without explaining the relationship.

You can make columns conditional on Kind:

```tsx
const columns: CatalogTableColumnsFunc = context => {
  const defaults = CatalogTable.defaultColumnsFunc(context);

  if (context.filters.kind?.value === 'user') {
    return [
      ...defaults,
      {
        title: 'Email',
        field: 'entity.spec.profile.email',
        render: ({ entity }) =>
          entity.spec?.profile?.email ?? 'Not specified',
      },
    ];
  }

  return defaults;
};
```

`CatalogTableColumnsFunc` should be imported from `@backstage/plugin-catalog`. This example illustrates conditional columns; adjust the `render` signature according to your Catalog UI version's type definitions.

### 6.3 Display Name Columns and Identifier Columns

A table can show a user-friendly name while still providing access to the technical entity reference. Example:

| Displayed Item | Value |
|---|---|
| Friendly name | Payments Service |
| Entity name | `payments-service` |
| Entity reference | `component:default/payments-service` |

Never use `metadata.title` as a key value in dependencies, owners, routes, or APIs. If you want a technical identifier column, use `metadata.name` or the entity ref; displayed names should still use the Entity Presentation API.

## 7. Presenting Friendly Entity Names

### 7.1 metadata.name and metadata.title Serve Different Roles

`metadata.name` is the entity's technical name, used in entity references, URLs, and inter-entity relations. `metadata.title` is an optional display name that can be more readable and is not bound to the strict formatting rules of `name`.

Component example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
  title: Payments Service
  description: Backend processing payment transactions
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

The entity reference remains:

```text
component:default/payments-service
```

`title` is strictly for presentation. Keep titles short, distinguishable, and avoid colliding with another entity's display name. When `title` is absent, the UI typically falls back to the technical name.

### 7.2 Display Names for Users and Groups

Users and Groups can declare display names in `spec.profile.displayName`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments-team
spec:
  type: team
  profile:
    displayName: Payments Team
    email: payments-team@example.com
  children: []
  members:
    - user:default/alex
```

For User:

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: alex
spec:
  profile:
    displayName: Alex Nguyen
    email: alex@example.com
  memberOf:
    - payments-team
```

The Entity Presentation API can derive display names from `metadata.title` and `spec.profile.displayName`, depending on kind and entity data. Therefore, you do not need to manually concatenate `kind + namespace + name` across UI components.

### 7.3 Using EntityDisplayName

This is the simplest option when you need to render an entity name in a React component:

```tsx
import { EntityDisplayName } from '@backstage/plugin-catalog-react';

export const OwnerLinkLabel = () => (
  <EntityDisplayName
    entityRef="group:default/payments-team"
  />
);
```

The component accepts an entity ref, entity object, or compound entity ref; it can render an icon and tooltip from the resolved presentation. If you need plain text without an icon or tooltip, configure props such as `hideIcon` or `disableTooltip`.

Prefer the built-in name column of `CatalogTable` or use `EntityDisplayName` in custom renderers. If a custom column prints only `entity.metadata.name`, it bypasses display titles resolved by the Entity Presentation API.

### 7.4 Using useEntityPresentation

When you need a custom layout, the hook returns presentation data:

```tsx
import { useEntityPresentation } from '@backstage/plugin-catalog-react';

export const EntityHeading = ({ entityRef }: { entityRef: string }) => {
  const { primaryTitle, secondaryTitle, Icon } =
    useEntityPresentation(entityRef);

  return (
    <div>
      {Icon && <Icon />}
      <span>{primaryTitle}</span>
      {secondaryTitle && <small>{secondaryTitle}</small>}
    </div>
  );
};
```

`primaryTitle` is the main name to display; `secondaryTitle` can be used in a tooltip or subtitle; `Icon` is the corresponding icon if available. The hook subscribes to the presentation API and snapshots can update as additional data loads in the background.

### 7.5 Using the Entity Presentation API in Async Code

In loaders or event handlers where you can `await`, use `entityPresentationApiRef` to get the full presentation:

```ts
import type { Entity } from '@backstage/catalog-model';
import type { EntityPresentationApi } from '@backstage/plugin-catalog-react';

async function getEntityDisplayName(
  entity: Entity,
  entityPresentationApi: EntityPresentationApi,
): Promise<string> {
  const presentation = await entityPresentationApi
    .forEntity(entity, {
      defaultKind: 'group',
    })
    .promise;

  return presentation.primaryTitle;
}
```

In a React component, obtain the instance with `useApi(entityPresentationApiRef)` inside the component and pass it to helpers. In loaders or services, retrieve the API from the API registry according to your app structure. Do not call `useApi` at module level or outside React components.

In synchronous functions like sort comparators or column factories, you can use `entityPresentationSnapshot` as a fallback. The snapshot uses cached data; if the entity is not loaded yet, it may only have information extracted from the entity ref.

Avoid calling async APIs inside comparators that run repeatedly. If you need to sort by display name, prepare presentation data beforehand and then sort.

### 7.6 Do Not Use humanizeEntityRef for New Presentation Code

`humanizeEntityRef` and `humanizeEntity` are deprecated in current Entity Presentation documentation. They only shorten entity refs and do not resolve display names from `metadata.title` or `spec.profile.displayName`.

Replacements by context:

| Need | What to Use |
|---|---|
| JSX rendering an entity name | `EntityDisplayName` |
| React component needing text | `useEntityPresentation(entity).primaryTitle` |
| Async loader | `entityPresentationApi.forEntity(entity).promise` |
| Synchronous comparator / column factory | `entityPresentationSnapshot(...)` |

Important: an entity ref is always based on `kind`, `namespace`, and `metadata.name`. `title` and `displayName` never change identity or relations.

## 8. Keeping Filters and Presentation Consistent

Filters and display names serve two distinct needs:

- Filters decide which entities are included in the results.
- Presentation decides which name the user sees for those entities.

For example, a user searches for `payments-service` using the Name filter, while the table displays `Payments Service`. When copying a link or inspecting dependencies, the entity ref remains `component:default/payments-service`.

Useful rules:

1. Use `metadata.name` as a stable, lowercase identifier conforming to entity naming rules.
2. Use `metadata.title` to present Components, APIs, Resources, or Systems when technical names are hard to read.
3. Use `spec.profile.displayName` for Users/Groups per the corresponding schema.
4. Use full entity references in Owner filters, dependencies, and URLs.
5. Standardize tags, labels, types, and lifecycles so filters do not accumulate synonymous values.
6. Do not filter by `title` when business logic actually requires filtering by identity or a stable metadata field.
7. When a custom table column renders an entity reference, use the Entity Presentation API if you want a friendly name.

## 9. Catalog API and Predicate Queries

Default and custom filters can be translated into queries for the Catalog backend. For simple queries, the Catalog API supports field filters; for complex conditions, use predicate queries.

Example `POST /entities/by-query`:

```json
{
  "query": {
    "$all": [
      { "kind": "Component" },
      {
        "spec.type": {
          "$in": ["service", "website"]
        }
      },
      {
        "metadata.annotations.company.com/security-tier": {
          "$exists": true
        }
      },
      {
        "$not": {
          "spec.lifecycle": "experimental"
        }
      }
    ]
  },
  "limit": 20
}
```

This endpoint returns entities matching the query. For large datasets, use API pagination/cursors rather than loading all results into the frontend.

Common operators:

| Operator | Meaning | Example |
|---|---|---|
| `$all` | All conditions must be true (AND) | Kind Component and Lifecycle production |
| `$any` | At least one condition is true (OR) | Type service or website |
| `$not` | Negates a condition | Not a Template |
| `$exists` | Field exists or does not exist | Has security tier |
| `$in` | Value is in a list | Tier gold or silver |
| `$contains` | Array has a matching element | Tags contain `payments` |

In current Catalog versions, `EntityListProvider` combines predicates of active filters into a query sent to the backend. Catalog exports and components using `EntityList` can also respect that query filter if they implement the proper API.

Do not use frontend filters to replace Catalog API filters when you need pagination, accurate total counts, or exports matching the filtered set.

## 10. Testing Catalog UI Customizations

### 10.1 Testing Default Filters

- Changing Kind updates the Type list with options for that kind.
- Owner filter returns entities belonging to the selected owner.
- Lifecycle and Namespace filter entities accurately.
- Processing Status finds orphaned/errored entities when permissions allow.
- Owned, Starred, and All behave properly for the user context.
- Multiple filters combine accurately via AND/OR.
- Clearing filters restores the expected state.
- Query state is restored properly on page refresh or URL sharing if supported by the app.

### 10.2 Testing Custom Filters

For Security Tier:

1. An entity with tier `gold` appears when Gold is selected.
2. An entity with tier `silver` does not appear when only Gold is selected.
3. Selecting Gold and Silver returns both groups when the filter uses `$in`.
4. Deselecting all tiers removes the custom filter condition.
5. An entity missing the annotation does not appear when the filter requires a tier.
6. Combining Security Tier with Kind/Owner/Lifecycle returns the exact intersection of conditions.
7. Pagination and total result count reflect backend filtering.
8. Exports use the same filter set when the extension supports it.

Unit tests should verify `filterEntity`, `getCatalogQuery`, and `toQueryValue`. Integration tests should verify that the query is actually processed by the Catalog backend, rather than only mocking the picker component.

### 10.3 Testing Entity Presentation

- Components with `metadata.title` display the title instead of the name where the Entity Presentation API is used.
- Components without a title fall back to `metadata.name` or an appropriate entity ref.
- Groups/Users display `spec.profile.displayName` when present.
- Entities without a profile displayName still render properly.
- Icons and tooltips do not break keyboard navigation or screen-reader accessibility.
- Entity references in URLs, relations, and APIs continue using technical names.
- Custom table columns do not print raw refs where users expect friendly names.

### 10.4 Testing Accessibility and Responsiveness

- Every checkbox/select has an understandable label.
- Filters are operable by keyboard.
- Selected states are distinguishable without relying solely on color.
- The table displays a clear empty state when no entities match.
- Long columns handle wrapping/truncation and tooltips cleanly.
- Filter/table layouts remain usable on narrow screens.
- Long entity names do not break the table or obscure row actions.

## 11. Common Issues and Resolutions

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Catalog opens to an empty list | Initial filter is Owned while user has no ownership | Switch initial list filter to All or check Group memberships |
| Type filter has no options | Kind not selected or no matching entity types exist | Check kind and `spec.type` |
| Owner filter is missing a Group | Group not ingested yet or owners-only mode active | Check Group entities and owner picker mode |
| Custom filter does not appear | Blueprint/module unregistered or wrong plugin ID | Check `CatalogFilterBlueprint`, frontend module, and app features |
| Custom filter renders UI but does not filter | Component does not call `updateFilters` or filter key/type mismatches | Check `useEntityList` and custom filter model |
| Filter works only on the current page | Filtering locally after loading a single page | Implement backend predicate via `getCatalogQuery` |
| Predicate query is ignored | Catalog backend too old or filter only uses deprecated API | Check backend version and `EntityFilter` API |
| Export differs from displayed list | Custom filter is not expressed as a backend query | Implement query predicate and verify exporter |
| Custom column is always empty | Wrong field path or metadata not declared | Check entity YAML and renderer |
| Table loses default columns | New columns array omits default columns | Merge with `CatalogTable.defaultColumnsFunc` |
| Entity name still shows `component:default/...` | Component renders raw ref or uses legacy helper | Use `EntityDisplayName` or `useEntityPresentation` |
| Title does not appear | Entity lacks `metadata.title` or UI does not use presentation API | Add title and switch rendering component |
| Group/User shows technical name | Missing `spec.profile.displayName` or UI bypasses presentation | Add profile and use Entity Presentation API |
| Query results unstable across pagination | Client-side filtering or sort field missing data | Move filter to backend and ensure valid sort values |
| Filters not restored after refresh | Query values not serialized/restored | Check `toQueryValue` and `queryParameters` |

## 12. Hands-on Exercise: Customizing the Catalog for the Payments Team

### Context

DEVOPS_BACKSTAGE has many Components and APIs. The Platform team wants users to easily find production services, recognize Security Tiers, and read friendly entity names.

### Part A — Standardizing Entity Metadata

Update the sample Component:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
  title: Payments Service
  description: Backend processing payments
  tags:
    - payments
    - backend
  labels:
    security-tier: gold
  annotations:
    company.com/security-tier: gold
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

Ensure other Components use the same security tier taxonomy and valid owner references.

### Part B — Configuring Catalog Filters

1. Set initial Kind to Component.
2. Set initial list filter to All if ownership is incomplete.
3. Enable pagination with an appropriate limit.
4. Keep Owner, Lifecycle, Tag, and Namespace filters.
5. Disable filters that do not serve user personas if alternative admin workflows exist.

### Part C — Creating the Security Tier Filter

1. Create a filter model for the `company.com/security-tier` annotation.
2. Create a picker with options Gold, Silver, Bronze.
3. Use `useEntityList` to store selections and update filter context.
4. Implement the backend predicate using `getCatalogQuery`.
5. Register `CatalogFilterBlueprint` via a frontend module.
6. Combine the Security Tier filter with Kind and Lifecycle.
7. Verify pagination and exports.

### Part D — Presenting Friendly Names

1. Add `metadata.title` for Components.
2. Add `spec.profile.displayName` for Groups/Users.
3. Use `EntityDisplayName` in the Owner column or linking components.
4. Use `useEntityPresentation` if custom layouts are needed.
5. Verify entity refs and URLs continue using technical names.

### Part E — Customizing the Table

1. Keep the default columns.
2. Add the Security Tier column from the agreed label or annotation.
3. Add an Email column when Kind is User if business rules allow displaying that data.
4. Configure empty states and truncation/tooltips for long values.
5. Test the table on desktop and mobile screens.

### Results to Verify

| Item | Expected Result |
|---|---|
| Initial Kind | Component |
| Initial list filter | All or Owned depending on data readiness |
| Security Tier filter | Accurately filters Gold/Silver/Bronze |
| Combined filters | Kind + Lifecycle + Owner + Tier work together |
| Pagination | Matching entities on later pages are not lost |
| Custom columns | Accurately displays tier and supplementary info |
| Entity display | Payments Service shown instead of payments-service in presentation positions |
| Entity reference | Remains `component:default/payments-service` |
| Accessibility | Picker has labels and keyboard support |

### Completion Criteria

- Distinguish the new frontend system from the old frontend system.
- Configure default filters and pagination.
- Create custom filters based on stable metadata.
- Implement backend predicates for custom filters when pagination is needed.
- Preserve default table columns and add new columns.
- Render entity names through the Entity Presentation API.
- Avoid replacing entity references with titles.
- Include unit/integration tests for filters and presentation.
- Never use UI filters as an authorization mechanism.

### Self-Check Questions

1. Why might a newly deployed Catalog open to an empty Owned list?
2. How does the Kind filter affect the Type list?
3. What is the difference between local filtering and backend predicates?
4. Why is `getCatalogQuery` better suited for large catalogs and pagination?
5. When should you use `CatalogFilterBlueprint`?
6. Why must you keep `CatalogTable.defaultColumnsFunc` when adding columns?
7. How does `metadata.title` differ from `metadata.name`?
8. Which kinds typically benefit from `spec.profile.displayName`?
9. Why is `EntityDisplayName` better than printing raw entity refs directly?
10. Why must changing display names never alter entity references?

## 13. References

- [Backstage — Catalog Customization](https://backstage.io/docs/features/software-catalog/catalog-customization/)
- [Backstage — Entity Presentation](https://backstage.io/docs/features/software-catalog/entity-presentation/)
- [Backstage — Filtering the Catalog](https://backstage.io/docs/getting-started/filter-catalog/)
- [Backstage — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage — Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/)
- [Backstage — Catalog Customization (Old Frontend System)](https://backstage.io/docs/features/software-catalog/catalog-customization--old/)
- [Backstage — Release v1.56.0](https://backstage.io/docs/releases/v1.56.0/)

> **Version Note:** `CatalogFilterBlueprint` is in the alpha API of `@backstage/plugin-catalog-react`; filter predicates and the Entity Presentation API depend on frontend/backend versions. The new frontend system examples reflect current Backstage documentation; apps using the old frontend system should follow the corresponding guide. This lesson focuses on configuring and implementing UI customization; a formal Content QA pass has not yet been performed.
