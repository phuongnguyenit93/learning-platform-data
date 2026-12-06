# Reading Entity Context to Display Content per Software Component

## Learning Objectives

After this lesson in the **Frontend Plugins** chapter, you will be able to:

1. Explain entity context and how the Software Catalog supplies the current entity to the UI.
2. Read an entity's metadata, spec, relations, and annotations in a frontend plugin.
3. Use `useEntity` and `useAsyncEntity` to retrieve an entity along with loading/error states.
4. Distinguish `kind`, `spec.type`, namespace, and entity reference when deciding what content to show.
5. Create an entity card or tab to present Component-specific content.
6. Integrate content into both the legacy frontend system and the new frontend system.
7. Call external APIs by entity reference, handle asynchronous states, and check access permissions.
8. Test plugins in entity context and troubleshoot common errors.

In the **DEVOPS_BACKSTAGE** module, the Software Catalog stores software components, owners, lifecycles, relations, and operational metadata. Frontend plugins can read the current entity to show build status, deployments, security findings, service health, or Component-specific docs. Entity context tells a component which entity it is rendering for without passing the same object down through multiple layers manually.

## 1. What Is Entity Context?

A Catalog entity describes an object in a software system. For example, a `Component` can represent a service, website, library, or application. Entities are commonly declared in `catalog-info.yaml` and processed by the Software Catalog before being displayed.

Example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: invoice-api
  namespace: billing
  title: Invoice API
  description: Invoice management API
  tags:
    - java
    - spring-boot
  annotations:
    backstage.io/techdocs-ref: dir:.
    github.com/project-slug: acme/invoice-api
spec:
  type: service
  lifecycle: production
  owner: group:default/team-billing
  system: billing-platform
```

Once the Catalog processes the entity, the entity details page displays information such as name, description, owner, lifecycle, relations, and annotations. When a plugin is mounted onto this page, the Catalog entity page provides the currently viewed entity via a React context. That context is called **entity context**.

Basic data flow:

```mermaid
flowchart LR
  SRC["catalog-info.yaml"]
  CAT["Software Catalog"]
  PAGE["Catalog Entity Page"]
  CTX["Entity context"]
  PLUGIN["Frontend plugin"]
  UI["Card / tab / content"]
  SRC --> CAT
  CAT --> PAGE
  PAGE --> CTX
  CTX --> PLUGIN
  PLUGIN --> UI
```

For example, when a developer opens `Component: billing/invoice-api`, a Deployment card can read entity context to learn:

- The viewed entity has `kind` `Component`.
- `metadata.name` is `invoice-api`.
- `metadata.namespace` is `billing`.
- `spec.owner` is `group:default/team-billing`.
- `spec.lifecycle` is `production`.
- Annotation `github.com/project-slug` identifies the associated repository.

The plugin uses these values to decide whether to render the card, fetch deployment data for the right service, and build links to the repository.

### Entity Context Is Not a Full Mirror of Every System

Entity context contains the entity provided by the Catalog. It does not automatically contain the latest build status, Pod lists, alerts, or detailed CI/CD data. Dynamic data must be fetched from corresponding APIs, typically via the Backstage backend.

`spec.owner` is also just an entity reference string like `group:default/team-billing`, not a fully embedded Group object. If a plugin needs the owner's display name or members, use the Catalog API or appropriate presentation components to look up the related entity.

## 2. Entity Structure to Read in the Frontend

An entity has the following main fields:

| Field | Purpose | Example |
| --- | --- | --- |
| `apiVersion` | Catalog schema version | `backstage.io/v1alpha1` |
| `kind` | Object category | `Component`, `API`, `System`, `Resource`, `Group`, `User` |
| `metadata.name` | Identifier within the namespace | `invoice-api` |
| `metadata.namespace` | Namespace | `billing` |
| `metadata.title` | Human-friendly display title | `Invoice API` |
| `metadata.description` | Short description | `Invoice management API` |
| `metadata.labels` | Custom labels | `tier: backend` |
| `metadata.annotations` | Key-based extension metadata | `github.com/project-slug` |
| `spec.type` | Specific type of entity | `service`, `website`, `library` |
| `spec.lifecycle` | Lifecycle stage | `experimental`, `production`, `deprecated` |
| `spec.owner` | Entity reference of the owner | `group:default/team-billing` |
| `relations` | Processed Catalog relations | `ownedBy`, `partOf`, `dependsOn` |

### Distinguishing kind and spec.type

`kind` answers "what category of entity is this?". `spec.type` describes the specific subtype within that category.

| Entity | `kind` | `spec.type` |
| --- | --- | --- |
| Invoice API | `Component` | `service` |
| Web portal | `Component` | `website` |
| Shared Java library | `Component` | `library` |
| OpenAPI contract | `API` | `openapi` |
| PostgreSQL database | `Resource` | `database` |

Do not check `spec.type === 'service'` for all Components if the use case also covers websites or libraries. Conversely, `kind === 'Component'` does not guarantee that the entity is a service.

### Entity Reference

An entity reference uniquely identifies an entity by the triplet `kind`, `namespace`, and `name`. Standard string format:

`component:billing/invoice-api`

When calling APIs or constructing cache keys, use the entity reference instead of `metadata.name` alone, because multiple namespaces can contain entities with identical names. You can use `stringifyEntityRef` from `@backstage/catalog-model` to build the reference string from an entity:

```ts
import { stringifyEntityRef } from '@backstage/catalog-model';

const entityRef = stringifyEntityRef(entity);
// component:billing/invoice-api
```

Do not concatenate strings from the Component name alone if the app must support different namespaces and kinds.

## 3. Reading the Entity with useEntity

The `@backstage/plugin-catalog-react` frontend library exports the `useEntity` hook. It retrieves the entity from the context provided by the Catalog entity page.

Example:

```tsx
import { useEntity } from '@backstage/plugin-catalog-react';

export function ComponentSummary() {
  const { entity } = useEntity();

  const name = entity.metadata.name;
  const title = entity.metadata.title ?? name;
  const description = entity.metadata.description;
  const owner = entity.spec?.owner;
  const lifecycle = entity.spec?.lifecycle;

  return (
    <section>
      <h2>{title}</h2>
      <p>{description ?? 'No description'}</p>
      <p>Owner: {typeof owner === 'string' ? owner : 'Not specified'}</p>
      <p>Lifecycle: {typeof lifecycle === 'string' ? lifecycle : 'Not specified'}</p>
    </section>
  );
}
```

`useEntity()` returns an object with an `entity` property, so write `const { entity } = useEntity()`. This hook assumes the entity is already loaded and present in context. If called outside `EntityLayout`/entity content, or before the entity loads, it throws an error.

### Reading Annotations and Labels

Annotations often link Catalog entities to external systems. For instance, a Deployment plugin can read repository or cluster metadata:

```tsx
import { useEntity } from '@backstage/plugin-catalog-react';

export function RepositoryInfo() {
  const { entity } = useEntity();

  const repository =
    entity.metadata.annotations?.['github.com/project-slug'];
  const team = entity.metadata.labels?.['platform.example.com/team'];

  return (
    <dl>
      <dt>Repository</dt>
      <dd>{repository ?? 'Repository not configured'}</dd>
      <dt>Platform team</dt>
      <dd>{team ?? 'Team not assigned'}</dd>
    </dl>
  );
}
```

Always use optional chaining and fallbacks for metadata that may be absent. Annotations might be omitted on some entities, so components must not crash simply because a key is missing.

### Displaying Owner and Entity References

An owner is a reference to another entity. You can use `EntityRefLink` to render a Catalog link:

```tsx
import { EntityRefLink, useEntity } from '@backstage/plugin-catalog-react';

export function OwnerLink() {
  const { entity } = useEntity();
  const owner = entity.spec?.owner;

  if (typeof owner !== 'string') {
    return <span>Owner not specified</span>;
  }

  return <EntityRefLink entityRef={owner} />;
}
```

If you need a consistent display name, icon, or tooltip for an entity reference, use `EntityDisplayName` or `useEntityPresentation` instead of manually splitting reference strings.

## 4. Handling Loading and Error States with useAsyncEntity

`useEntity` fits components rendered inside an entity page that already has an entity. If a component needs to explicitly display loading, error, and refresh states, use `useAsyncEntity`.

The hook returns:

| Field | Meaning |
| --- | --- |
| `entity` | The entity once loaded successfully |
| `loading` | Whether the entity is loading |
| `error` | Error encountered while loading the entity |
| `refresh` | Function to reload the entity if provided |

Example:

```tsx
import { useAsyncEntity } from '@backstage/plugin-catalog-react';

export function EntityHealthPanel() {
  const { entity, loading, error, refresh } = useAsyncEntity();

  if (loading) {
    return <p>Loading component details...</p>;
  }

  if (error) {
    return (
      <section>
        <p>Could not load entity: {error.message}</p>
        <button onClick={refresh}>Retry</button>
      </section>
    );
  }

  if (!entity) {
    return <p>Entity not found.</p>;
  }

  return <h2>{entity.metadata.title ?? entity.metadata.name}</h2>;
}
```

`useAsyncEntity` still requires an entity context. It does not automatically fetch an arbitrary entity from the URL; it reads the state of the enclosing entity page. If a plugin builds a standalone page, use the Catalog API to fetch the entity by reference or wrap the component in an appropriate provider.

## 5. Displaying Content Based on kind and Component Type

A plugin may apply only to a subset of entities. For example:

- Deployment status applies only to `Component` with `spec.type: service`.
- API contracts apply only to `API`.
- Cluster resources apply only to `Component` with Kubernetes annotations.
- Ownership details may apply to `Group` or `User`.

Define clear visibility criteria and apply the same rule at extension registration as inside the component. This prevents tabs from appearing on unsupported entities only to render an error or blank view.

### Checking Inside the Component

```tsx
import { useEntity } from '@backstage/plugin-catalog-react';

export function DeploymentContent() {
  const { entity } = useEntity();

  const isComponent = entity.kind.toLowerCase() === 'component';
  const componentType = entity.spec?.type;

  if (!isComponent || componentType !== 'service') {
    return <p>This content applies only to service Components.</p>;
  }

  return <p>Deployment for {entity.metadata.name}</p>;
}
```

Checking inside the component is an additional safeguard. Better yet, configure an extension filter so the tab/card never appears for non-matching entities.

### Do Not Confuse Entity Filters with Authorization

Filters control which entities the UI renders an extension for. They are not a data protection mechanism. If the backend returns sensitive deployment information, the backend must verify the user's identity and permissions on every request.

## 6. Integrating into the Legacy Frontend System

In the legacy frontend system, apps typically define the Entity page in `packages/app/src/components/catalog/EntityPage.tsx`. `EntitySwitch` picks a page based on kind; `EntityLayout` creates the entity's routes/tabs.

Component page example:

```tsx
import {
  EntityLayout,
  EntitySwitch,
  isKind,
} from '@backstage/plugin-catalog';
import { Grid } from '@material-ui/core';
import { DeploymentCard } from '@internal/plugin-deployment';

const componentPage = (
  <EntityLayout>
    <EntityLayout.Route path="/" title="Overview">
      <Grid container spacing={3}>
        <Grid item xs={12} md={6}>
          <DeploymentCard />
        </Grid>
      </Grid>
    </EntityLayout.Route>
    <EntityLayout.Route path="/deployment" title="Deployment">
      <DeploymentContent />
    </EntityLayout.Route>
  </EntityLayout>
);

export const entityPage = (
  <EntitySwitch>
    <EntitySwitch.Case
      if={isKind('component')}
      children={componentPage}
    />
    <EntitySwitch.Case>
      {defaultEntityPage}
    </EntitySwitch.Case>
  </EntitySwitch>
);
```

`DeploymentCard` and `DeploymentContent` can call `useEntity` because they render inside the entity layout. When adding a plugin to an existing page, add the card/tab to the existing layout rather than creating a second entity page with conflicting routes.

`defaultEntityPage` in this example refers to the fallback page already declared in the app's `EntityPage.tsx`.

### Rendering Conditionally by Component Type

In a legacy app, `EntitySwitch` can use custom predicates:

```tsx
import type { Entity } from '@backstage/catalog-model';

const isServiceComponent = (entity: Entity) =>
  entity.kind.toLowerCase() === 'component' &&
  entity.spec?.type === 'service';

const componentPage = (
  <EntitySwitch>
    <EntitySwitch.Case if={isServiceComponent}>
      <ServiceEntityPage />
    </EntitySwitch.Case>
    <EntitySwitch.Case>
      {defaultEntityPage}
    </EntitySwitch.Case>
  </EntitySwitch>
);
```

In production code, place predicates in a dedicated module if reused across files. `EntitySwitch` renders the first matching case; order specific cases before fallback cases.

## 7. Integrating into the New Frontend System

In the new frontend system, entity cards and entity content are registered using Catalog plugin blueprints:

- `EntityCardBlueprint` creates a card on the Overview view.
- `EntityContentBlueprint` creates content for a tab on the entity page.

These blueprints are exported from `@backstage/plugin-catalog-react/alpha` in current supporting docs. Check your installed release and export paths because alpha APIs can change.

### Creating Entity Content

Example Deployment tab shown only for Components:

```tsx
import { createFrontendPlugin } from '@backstage/frontend-plugin-api';
import { EntityContentBlueprint } from '@backstage/plugin-catalog-react/alpha';

const deploymentContent = EntityContentBlueprint.make({
  name: 'deployment',
  params: {
    defaultPath: '/deployment',
    defaultTitle: 'Deployment',
    defaultGroup: 'deployment',
    filter: 'kind:component',
    loader: () =>
      import('./components/DeploymentContent').then(m => (
        <m.DeploymentContent />
      )),
  },
});

export default createFrontendPlugin({
  pluginId: 'deployment',
  extensions: [deploymentContent],
});
```

`DeploymentContent` is a regular React component and reads entity context via `useEntity`. Entity content already renders inside the entity page's router adapter; do not add a second router adapter inside this component as that can break tab route matching.

### Creating an Entity Card

If the content is brief and fits alongside Overview, use `EntityCardBlueprint`:

```tsx
import { createFrontendPlugin } from '@backstage/frontend-plugin-api';
import { EntityCardBlueprint } from '@backstage/plugin-catalog-react/alpha';

const deploymentCard = EntityCardBlueprint.make({
  name: 'deployment-status',
  params: {
    filter: 'kind:component',
    loader: () =>
      import('./components/DeploymentCard').then(m => (
        <m.DeploymentCard />
      )),
  },
});

export default createFrontendPlugin({
  pluginId: 'deployment',
  extensions: [deploymentCard],
});
```

Cards and content are discovered by the Catalog plugin from installed frontend features. App integrators do not need to manually add components into the legacy `EntityPage.tsx` tree once using the new frontend system and extension discovery.

### Adjusting Tab Groups

`defaultGroup` groups tabs under categories such as `overview`, `quality`, or `deployment`. The app can override groups via extension configuration. To display icons in tabs, enable `showNavItemIcons` on the Catalog entity page and use icon IDs registered with the Icons API.

## 8. Using Entity Context to Fetch Dynamic Data from the Backend

Entity context gives metadata identifying the current service. When a plugin needs deployment status, release history, or security findings, send the entity reference to a backend API.

Recommended flow:

1. Frontend reads the entity via `useEntity`.
2. Builds a canonical entity reference with `stringifyEntityRef`.
3. Calls the plugin's Utility API.
4. The Utility API sends a request to the Backstage backend.
5. The backend checks permissions, retrieves server-side credentials, and calls the external system.
6. The frontend renders returned data along with loading/error states.

```mermaid
sequenceDiagram
  participant Page as Catalog entity page
  participant Plugin as Frontend component
  participant API as Plugin Utility API
  participant Backend as Backstage backend
  participant CI as CI/CD service
  Page->>Plugin: Provides entity context
  Plugin->>Plugin: stringifyEntityRef(entity)
  Plugin->>API: getDeploymentStatus(entityRef)
  API->>Backend: HTTP request + entityRef
  Backend->>Backend: Authenticate and authorize user
  Backend->>CI: Call API with server-side credentials
  CI-->>Backend: Deployment status
  Backend-->>API: Authorized result
  API-->>Plugin: Status DTO
  Plugin-->>Page: Render card/tab
```

Do not call provider APIs directly from components if doing so requires secret tokens. Never place tokens in `metadata.annotations`, frontend app config, or variables bundled into JavaScript.

### Querying Related Entities

When fetching owner or system information, use `catalogApiRef` from `@backstage/plugin-catalog-react` instead of calling REST endpoints manually:

```tsx
import { useApi } from '@backstage/core-plugin-api';
import {
  catalogApiRef,
  useEntity,
} from '@backstage/plugin-catalog-react';

export function OwnerDetails() {
  const { entity } = useEntity();
  const catalogApi = useApi(catalogApiRef);
  const ownerRef = entity.spec?.owner;

  // Use ownerRef as the key to call catalogApi.getEntityByRef(...)
  // and manage loading/error states in a dedicated component hook.
  return <span>{typeof ownerRef === 'string' ? ownerRef : 'Unknown owner'}</span>;
}
```

This snippet only demonstrates obtaining the API and owner reference; in a full component, run async queries inside a hook/effect with cleanup or use the app's data-fetching utility. Do not call `getEntityByRef` directly during render because each render would issue a new request.

## 9. Testing Components with Entity Context

Components using `useEntity` must be rendered inside a provider during tests. You can use `EntityProvider` from the Catalog React package to supply a sample entity:

```tsx
import { render, screen } from '@testing-library/react';
import { EntityProvider } from '@backstage/plugin-catalog-react';
import { ComponentSummary } from './ComponentSummary';

const entity = {
  apiVersion: 'backstage.io/v1alpha1',
  kind: 'Component',
  metadata: {
    name: 'invoice-api',
    namespace: 'billing',
    title: 'Invoice API',
  },
  spec: {
    type: 'service',
    lifecycle: 'production',
    owner: 'group:default/team-billing',
  },
};

it('renders the current entity from context', () => {
  render(
    <EntityProvider entity={entity}>
      <ComponentSummary />
    </EntityProvider>,
  );

  expect(screen.getByText('Invoice API')).toBeInTheDocument();
});
```

For entity page or extension discovery tests, use Catalog frontend test utilities such as `createTestEntityPage` where appropriate for your release. Tests should cover:

- Component receives the right entity reference when switching from entity A to entity B.
- Entities missing description, owner, annotations, or labels still render safely.
- Entities of non-matching kind/type do not display the card/tab.
- `useAsyncEntity` renders loading, error, and empty states properly.
- Backend requests pass the full entity reference.
- Users without permissions cannot view sensitive data.
- When unmounting or switching entities, stale requests do not overwrite newer results.

## 10. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `useEntity` reports missing entity context | Component rendered outside `EntityLayout`/entity content or context not yet loaded | Place component inside an entity page; use `useAsyncEntity` if loading state is needed |
| `useEntity` throws on a standalone page | Page lacks a Catalog entity provider | Load the entity via the Catalog API or provide an `EntityProvider` |
| Owner renders as `undefined` | Entity omits `spec.owner` or field is not a string | Use optional chaining and fallbacks |
| Plugin shows on API/User instead of Component | Extension filter does not restrict kind | Add a filter and guard inside the component |
| Tab exists but content is blank | Component reads wrong field or missing annotation | Check entity YAML and add fallbacks for optional fields |
| Deployment data from another service appears | API cache key uses only `metadata.name` or stale state not reset | Use full entity reference including kind/namespace/name |
| Entity card missing in new frontend app | Plugin feature not installed/discovered or filter mismatches | Check feature discovery, package exports, and filter |
| Tab lacks an icon | `showNavItemIcons` not enabled or icon ID unregistered | Check Catalog page config and Icons API |
| API returns 401/403 | Backend authentication/permission mismatch | Check identity, policy, and token scope |
| UI displays stale data | Stale request completed after entity switch or cache key omitted entity ref | Clean up requests, reset state, and key by full ref |
| Entity reference cannot find owner | Owner reference has wrong namespace/kind or Group not ingested | Check Catalog entity and relation processing |

## 11. Production Deployment Checklist

- [ ] Component resides inside Catalog-provided entity context.
- [ ] Hook uses proper API shape: `const { entity } = useEntity()`.
- [ ] Uses `useAsyncEntity` when loading/error/refresh state is required.
- [ ] Optional fields are read with optional chaining and fallbacks.
- [ ] Distinguishes `kind` from `spec.type`.
- [ ] Builds full entity references using Catalog Model helpers.
- [ ] Card/tab filters accurately match supported entity kinds/types.
- [ ] Correct integration method chosen: legacy `EntityLayout` or new `EntityContentBlueprint`/`EntityCardBlueprint`.
- [ ] Component does not instantiate a second router adapter inside entity content.
- [ ] Dynamic data is fetched via appropriate APIs and cache keys include entity references.
- [ ] Credentials reside on the backend; frontend contains no secrets.
- [ ] Backend enforces permissions; UI filters are not treated as security boundaries.
- [ ] Loading, error, empty states, and request cleanup are implemented.
- [ ] Unit tests supply entity context and integration tests verify entity pages.
- [ ] Access permissions tested across multiple user roles.

## 12. Practice Exercise

**Context:** The Platform team wants to add a Deployment panel to every service's Catalog page. The panel needs to display deployment environments, the latest release version, and deployment status. Each Component may point to a different repository.

**Requirements:**

1. Create a sample `Component` entity with `metadata.name`, `namespace`, `spec.type`, `spec.owner`, and a repository annotation.
2. Build a React component reading the entity with `useEntity`.
3. Display title, description, owner, and lifecycle; handle missing metadata safely.
4. Show the panel only for Components with `spec.type: service`.
5. Create an entity content tab using `EntityContentBlueprint`, or integrate into `EntityLayout` if using the legacy frontend system.
6. Build a full entity reference and call a Utility API to fetch deployment status for that service.
7. Have the backend authenticate the user, check permissions, and call the CI/CD API using server-side credentials.
8. Add loading, error, empty states, and handling when switching to another entity.
9. Write tests with an entity provider for service, website, entity missing owner, and unauthorized user.
10. Verify the tab/card appears on matching entities and does not leak data from other services.

**Completion Criteria:** The panel renders accurate data for the current entity; kind/type filters work; optional owner and metadata have fallbacks; backend requests pass full entity references; permissions are enforced on the backend; tests cover loading/error/entity switching and unauthorized users.

## 13. Self-Check Questions

1. Which Software Catalog component provides entity context?
2. What data structure does `useEntity` return?
3. When should you use `useAsyncEntity` instead of `useEntity`?
4. Why does `kind: Component` not imply `spec.type: service`?
5. Why should `metadata.name` alone not be used as a cache key?
6. Which component attaches plugin views to entity pages in the legacy frontend system?
7. Which blueprints create cards and tabs in the new frontend system?
8. Why should entity content not add a second router adapter?
9. How does an entity filter differ from authorization?
10. Why must deployment data and credentials go through the backend?

**Hints:** Catalog entity page provides context; `useEntity` returns `{ entity }`; `useAsyncEntity` provides loading/error/refresh; `kind` is the entity category while `type` is the specific subtype; entity references include kind/namespace/name; legacy uses `EntityLayout`/`EntitySwitch`; new frontend uses `EntityCardBlueprint`/`EntityContentBlueprint`; content is already inside the entity page's route adapter; filters control UI visibility only; the backend handles authentication, authorization, and holding secrets.

## References

- [Backstage – Integrate into the Software Catalog](https://backstage.io/docs/plugins/integrating-plugin-into-software-catalog/) — entity context, `useEntity`, `EntitySwitch`, and `EntityLayout` in the legacy frontend system.
- [Backstage – Building Frontend Plugins](https://backstage.io/docs/frontend-system/building-plugins/) — frontend plugin structure and creating extensions.
- [Backstage – Common Extension Blueprints](https://backstage.io/docs/frontend-system/building-plugins/common-extension-blueprints/) — `EntityCardBlueprint`, `EntityContentBlueprint`, filters, and tab groups.
- [Backstage – useEntity API](https://backstage.io/api/stable/functions/_backstage_plugin-catalog-react.index.useEntity.html) — return values and usage conditions for the hook.
- [Backstage – useAsyncEntity API](https://backstage.io/api/stable/functions/_backstage_plugin-catalog-react.index.useAsyncEntity.html) — loading, error, and refresh states.
- [Backstage – Entity Presentation](https://backstage.io/docs/features/software-catalog/entity-presentation/) — `EntityDisplayName`, `useEntityPresentation`, and rendering entity references.
- [Backstage – Catalog API](https://backstage.io/api/stable/interfaces/_backstage_plugin-catalog-react.index.CatalogApi.html) — entity lookup, entity references, and Catalog APIs.

New frontend system blueprints and some Catalog React exports currently reside in alpha entry points. Verify the API for the exact Backstage release your portal uses before implementing.
