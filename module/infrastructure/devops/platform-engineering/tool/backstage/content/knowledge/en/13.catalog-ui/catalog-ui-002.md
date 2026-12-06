# Reading Entity Pages with Ownership, Links, and Relations

## 1. What Is an Entity Page?

In Backstage, each Software Catalog entity has its own details page. Developers open this page by selecting the name of a Component, API, Resource, System, Domain, Group, or User from the Catalog list. The entity page brings together descriptive metadata, ownership information, links to external tools, and its relations to other entities.

In the **DEVOPS_BACKSTAGE** module, the entity page is a key entry point of the developer portal. Users can find a service, identify the responsible team, open the repository, read TechDocs, inspect the APIs the service provides, and follow dependencies to databases or other services. That information connects the Software Catalog with Software Templates and DevOps plugins into a unified self-service experience.

A useful entity page should quickly answer these questions:

- **What is this?** Name, description, software type, lifecycle, and classification tags.
- **Who is responsible?** Which User or Group is the owner, and which System/Domain does it belong to?
- **Where are the source code and documentation?** Repository, dashboard, runbook, TechDocs, or API definition.
- **What is it related to?** Provided/consumed APIs, Component dependencies, used Resources, and members of the same System.
- **Are there any metadata issues?** Does the entity have processing errors, unresolved relations, or is it orphaned?

An entity page is not a real-time operational record of the service. The Catalog provides ingested metadata and relations; build, deployment, Kubernetes, or monitoring status is typically fetched by the corresponding plugin from the source system.

## 2. Flow from the Catalog List to the Entity Page

Users usually start on the Catalog page, filtering by kind, owner, lifecycle, type, namespace, or tag. When selecting an entity, Backstage navigates to the detail route based on the entity reference. The page renders content appropriate to the entity's kind.

```mermaid
flowchart TD
    A[Catalog index] --> B[Search / filter entities]
    B --> C[Select entity]
    C --> D[Entity reference: kind / namespace / name]
    D --> E[Entity page]
    E --> F[Header + About]
    E --> G[Links]
    E --> H[Relations]
    E --> I[Plugin cards / tabs]
    H --> J[Select related entity]
    J --> E
    I --> K[TechDocs / CI-CD / Kubernetes / API docs]
```

The detail page is built from entity data in the Catalog and UI components assembled by the frontend app/plugins. A Component may have cards for owner, links, dependencies, and APIs; a System may list Components, APIs, and Resources; an API may have a contract definition page alongside a list of Components providing or consuming that API.

Because content depends on the kind and app configuration, two entities of different kinds do not necessarily have the same set of tabs/cards. This is intentional: the UI should present data suited to each entity's model.

## 3. Reading the About Section: Name, Description, Type, Lifecycle, and Owner

The **About** card presents basic descriptive fields so users can identify the entity. For a Component, key fields typically include:

| Field | Example | Meaning on Page |
| --- | --- | --- |
| `kind` | `Component` | Type of entity being viewed |
| `metadata.name` | `payments-api` | Stable identifier name |
| `metadata.title` | `Payments API` | Friendly display name if declared |
| `metadata.description` | `Payment processing API` | Functional description |
| `metadata.namespace` | `default` | Entity namespace |
| `spec.type` | `service` | Software classification |
| `spec.lifecycle` | `production` | Lifecycle stage |
| `spec.owner` | `group:default/payments-team` | Owning entity responsible for it |
| `metadata.tags` | `payments`, `critical` | Search/classification tags |

Example descriptor:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  title: Payments API
  description: Payment processing API for the Commerce Platform
  tags:
    - payments
    - critical
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  system: system:default/commerce-platform
```

When the Catalog ingests the entity, `EntityAboutCard` displays the description, owner, type, lifecycle, and tags according to the layout of the UI version in use. The owner is typically rendered as a link to the User/Group entity so users can navigate directly to the responsible team's page.

`spec.owner` should contain an entity reference, not a display name like `Payments Team`. Display names and machine identifiers serve different purposes. If the Group has not been ingested by the Catalog yet or the reference has an incorrect kind/namespace/name, the page may fail to render the owner link as expected.

### Owner Is a Point of Contact, Not Proof of Authorization

Backstage defines `ownedBy`/`ownerOf` to represent which User or Group is responsible for an entity. This relation helps viewers know whom to contact with questions about a service or to report incidents. Do not assume that only the owner is permitted to access all data or perform actions on the entity; authorization must be enforced separately by the Permission Framework and backend plugins.

## 4. Displaying Links in EntityLinksCard

An entity can provide helpful URLs via `metadata.links`. Example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  links:
    - url: https://github.com/acme/payments-api
      title: Source repository
      icon: github
    - url: https://runbooks.acme.example/payments
      title: Operations runbook
      icon: docs
    - url: https://grafana.acme.example/d/payments
      title: Service dashboard
      icon: dashboard
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

The **Links** card (typically using `EntityLinksCard`) presents these links so users can open the right tools. A good link has a clear title and points to a stable URL specific to the entity being viewed.

Some guidelines:

- Use titles that describe the destination, such as `Source repository`, `Runbook`, `Service dashboard`, `API documentation`.
- Only add links that users can access and the responsible team maintains.
- Do not put tokens, passwords, or URLs containing credentials in `metadata.links`.
- Do not dump every integration URL into a long list; choose destinations important to the service lifecycle.
- Verify URLs after a repository or dashboard is moved.

### How Does `metadata.links` Differ from Annotations?

`metadata.links` are user-facing links that can be displayed directly on the entity page. Annotations typically provide structured metadata for plugins or integrations, for example:

```yaml
metadata:
  annotations:
    github.com/project-slug: acme/payments-api
    backstage.io/techdocs-ref: dir:.
```

The `github.com/project-slug` annotation can be used by the GitHub plugin to identify the repository. `backstage.io/techdocs-ref` specifies the TechDocs documentation source location per configuration. These annotations do not automatically appear as links in `EntityLinksCard`. If you want users to see an explicit link, declare `metadata.links` or use the corresponding plugin's card/tab.

## 5. Reading the Relations Section

The **Relations** section shows which entities the current entity connects to and in which direction. Each relation has:

- Source entity: the entity containing the relation.
- `type`: relation type, such as `ownedBy`, `dependsOn`, `providesApi`.
- `targetRef`: the referenced target entity.

Common relations:

| Relation | Inverse Relation | Meaning |
| --- | --- | --- |
| `ownedBy` | `ownerOf` | Entity is the responsibility of a User/Group |
| `partOf` | `hasPart` | Component/API/Resource belongs to a System or larger Component |
| `dependsOn` | `dependencyOf` | Entity needs another entity to operate |
| `providesApi` | `apiProvidedBy` | Component/System provides an API |
| `consumesApi` | `apiConsumedBy` | Component/System uses an API |
| `memberOf` | `hasMember` | User/Group is a member of a Group |
| `parentOf` | `childOf` | Hierarchical relation between Groups |

Relations are directional. For example, if `payments-api` has `dependsOn` pointing to `payments-db`, then viewing `payments-api` shows that it depends on the database; viewing `payments-db` shows the inverse relation indicating which services depend on that database.

The Catalog typically generates relations from descriptor fields such as `spec.owner`, `spec.system`, `spec.dependsOn`, `spec.providesApis`, and `spec.consumesApis`. The target entity must exist and be recognized by the Catalog for the link to resolve completely.

## 6. Example of a Component and Related Entities

Suppose `payments-api` belongs to Payments Team, resides in Commerce Platform, provides the `payments-http` API, and depends on the `payments-db` Resource:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: Payment processing API
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  system: system:default/commerce-platform
  providesApis:
    - api:default/payments-http
  dependsOn:
    - resource:default/payments-db
```

The target entities have their own descriptors. For example, Group:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments-team
spec:
  type: team
  children: []
```

System:

```yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: commerce-platform
spec:
  owner: group:default/commerce-team
```

Resource:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: payments-db
spec:
  type: database
  owner: group:default/payments-team
  system: system:default/commerce-platform
```

API:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-http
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

The empty `paths` section is only a placeholder to illustrate the structure; a real API descriptor must have a valid definition. After the entities are ingested, the Component page can display the owner, System, provided API, and dependent Resource.

```mermaid
flowchart TD
    TEAM[Group: payments-team] -->|ownedBy / ownerOf| COMP[Component: payments-api]
    SYS[System: commerce-platform] -->|hasPart / partOf| COMP
    COMP -->|providesApi| API[API: payments-http]
    COMP -->|dependsOn| DB[Resource: payments-db]
```

The diagram illustrates logical relations; when viewing a specific entity, the page can show relations from that entity's perspective. Not all relations are grouped into a single default card; you need to assemble the corresponding cards or use a general relations card depending on the frontend system in use.

## 7. Common Cards on a Component Page

In the classic frontend, `EntityPage` is typically configured to assemble cards in the Overview tab. A generally useful set of cards:

| Card | Content |
| --- | --- |
| `EntityAboutCard` | Description, owner, type, lifecycle, and tags |
| `EntityLinksCard` | Links to repository, runbook, dashboard, and documentation |
| `EntityDependsOnComponentsCard` | Components the service depends on |
| `EntityDependsOnResourcesCard` | Resources such as databases, buckets, queues |
| `EntityHasSubcomponentsCard` | Subcomponents if there is a hierarchical structure |
| Cards from API Docs plugin | API definition, Components providing or consuming APIs |
| TechDocs card | Status/navigation to technical documentation |
| Cards from CI/CD or Kubernetes plugins | Builds, deployments, clusters, and workloads per configured integrations |

You do not need to add every card to every kind. For example, a Group page should focus on profile, members, and owned Components; an API page should focus on the API definition and Components providing/consuming the API.

## 8. Composing EntityPage in the Classic Frontend

For apps using the **old/classic frontend system**, the entity page is usually configured in `packages/app/src/components/catalog/EntityPage.tsx` or an equivalent path. `EntityLayout` creates tabs; `EntitySwitch` selects the layout by kind.

Minimal Component page example:

```tsx
import {
  EntityAboutCard,
  EntityDependsOnComponentsCard,
  EntityDependsOnResourcesCard,
  EntityHasSubcomponentsCard,
  EntityLayout,
  EntityLinksCard,
  EntitySwitch,
  isKind,
} from '@backstage/plugin-catalog';

const componentPage = (
  <EntityLayout>
    <EntityLayout.Route path="/" title="Overview">
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))',
          gap: 16,
        }}
      >
        <EntityAboutCard />
        <EntityLinksCard />
        <EntityDependsOnComponentsCard />
        <EntityDependsOnResourcesCard />
        <EntityHasSubcomponentsCard />
      </div>
    </EntityLayout.Route>
  </EntityLayout>
);

export const entityPage = (
  <EntitySwitch>
    <EntitySwitch.Case if={isKind('component')} children={componentPage} />
    <EntitySwitch.Case>{defaultEntityPage}</EntitySwitch.Case>
  </EntitySwitch>
);
```

This is a classic structure example illustrating how to assemble cards; `defaultEntityPage` represents the fallback layout declared in the app. Some Backstage versions change package exports and UI primitives. In particular, newer versions have migrated many catalog cards from MUI to Backstage UI and removed some legacy props like `variant`. Use the API of the version pinned in your repository.

You can add routes such as `/docs`, `/api`, or `/operations` to `EntityLayout` to split long content into tabs. Only add a tab when it has a clear group of content; avoid creating empty tabs or duplicating Overview information.

## 9. Distinguishing the Classic Frontend and the New Frontend System

Backstage currently has two ways to compose the entity page UI:

| System | How Entity Page Integrates | When Appropriate |
| --- | --- | --- |
| Classic/old frontend system | App composes `EntitySwitch`, `EntityLayout`, and `EntityLayout.Route` directly | Legacy repositories or apps using classic composition |
| New frontend system | Plugins provide `EntityCardBlueprint` and `EntityContentBlueprint` | New apps or plugins migrated to extension blueprints |

The `Integrate into the Software Catalog` documentation is currently marked **Legacy Documentation**. It remains useful for understanding how `EntityLayout` works, but new plugins for the frontend system should use the corresponding blueprints. Do not port a classic code snippet directly to the new frontend system without adapting the API.

### Adding a Tab with EntityContentBlueprint

With the new frontend system, a plugin can contribute content to the entity page using `EntityContentBlueprint`:

```tsx
import { createFrontendPlugin } from '@backstage/frontend-plugin-api';
import { EntityContentBlueprint } from '@backstage/plugin-catalog-react/alpha';

const deploymentContent = EntityContentBlueprint.make({
  params: {
    path: 'deployment',
    title: 'Deployment',
    loader: () =>
      import('./components/DeploymentEntityContent').then(m => (
        <m.DeploymentEntityContent />
      )),
  },
});

export default createFrontendPlugin({
  pluginId: 'deployment',
  extensions: [deploymentContent],
});
```

When the plugin is installed, the extension can contribute a Deployment tab to the entity page without directly editing the app's `EntityPage.tsx` file. `EntityCardBlueprint` is used for cards displayed on the entity page; `EntityContentBlueprint` is used for tab-based content.

APIs under the `/alpha` entrypoint may change between versions. Pin your Backstage version and check release notes before upgrading. See [Common Extension Blueprints](https://backstage.io/docs/frontend-system/building-plugins/common-extension-blueprints/).

## 10. Reading the Entity in a Custom Card or Tab with useEntity

A plugin that needs to know which entity is currently displayed can use the `useEntity` hook from `@backstage/plugin-catalog-react`. The hook reads the entity from the context provided by the Catalog page:

```tsx
import { EntityRefLink, useEntity } from '@backstage/plugin-catalog-react';

export const OwnershipSummary = () => {
  const { entity } = useEntity();
  const owner = entity.spec?.owner;

  if (typeof owner !== 'string') {
    return <p>Entity has not declared an owner.</p>;
  }

  return (
    <p>
      Owner: <EntityRefLink entityRef={owner} />
    </p>
  );
};
```

The component above must be rendered inside an entity page where the `useEntity` context exists. If using the hook in a standalone route outside the Catalog, provide an appropriate entity context or use the Catalog API to load the entity by reference.

You can read metadata links and relations from the entity:

```tsx
import { useEntity } from '@backstage/plugin-catalog-react';

export const EntitySummary = () => {
  const { entity } = useEntity();

  const links = entity.metadata.links ?? [];
  const relations = entity.relations ?? [];

  return (
    <section>
      <h2>{entity.metadata.title ?? entity.metadata.name}</h2>
      <p>{entity.metadata.description ?? 'No description available'}</p>

      <h3>Links</h3>
      <ul>
        {links.map(link => (
          <li key={`${link.title}-${link.url}`}>
            <a href={link.url} target="_blank" rel="noreferrer">
              {link.title ?? link.url}
            </a>
          </li>
        ))}
      </ul>

      <h3>Relations</h3>
      <ul>
        {relations.map((relation, index) => (
          <li key={`${relation.type}-${relation.targetRef}-${index}`}>
            {relation.type}: {relation.targetRef}
          </li>
        ))}
      </ul>
    </section>
  );
};
```

This is an illustrative example of reading data, not a replacement for standard cards regarding accessibility, localization, entity links, and loading/error states. When rendering metadata-provided links, the organization should have conventions for allowed sources and safe URL handling. For relation data, prefer `EntityRefLink` or the corresponding Catalog component so users can navigate to the target entity.

## 11. Navigating by Relations and Catalog Graph

The entity page helps users drill into the system model by selecting a relation. For example:

- From a Component, open the Group owner to find the responsible team.
- From a Component, open the System to see other software in the same system.
- From a service, open a Resource to understand dependencies on databases or queues.
- From an API, open the providing Component or consuming Components.
- From a Group, open member Users or Components owned by the group.

When the relation graph is large, card lists may not be intuitive enough. **Catalog Graph** provides a way to view entities and relations on a graph, allowing filtering by kind, relation, and depth. The `@backstage/plugin-catalog-graph` plugin can be integrated into the entity page according to the frontend system in use.

In the new frontend system, the plugin can provide a graph extension/card enabled via app configuration. Some graph extensions are currently marked alpha; check the README and version before production use. Do not assume custom relations appear automatically in the graph if the Catalog has not generated the corresponding relations yet.

## 12. Understanding Missing Data, Unresolved Relations, and Orphans

When an entity page is missing an owner or relation, the cause usually lies in metadata or ingestion rather than just the UI.

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| About does not show owner | `spec.owner` is missing or malformed | Open the source descriptor and check the field |
| Owner cannot open Group/User | Owner entity not ingested yet or wrong reference | Search for the target entity in Catalog, check kind/namespace/name |
| Links card is empty | No `metadata.links` or malformed link | Check YAML and URL |
| Dependency relation does not appear | `spec.dependsOn` missing, wrong reference, or target entity not ingested | Check both descriptors and relations after ingestion |
| Component does not belong to System | `spec.system` missing or System entity does not exist | Check System descriptor and reference |
| Entity page has processing warning | Descriptor/processor encountered an error | Open processing errors and check the failing source |
| Entity is marked orphan | Source location no longer manages the entity | Check catalog location/provider and source repository |

**Orphan does not mean missing owner.** The Catalog can mark an entity as orphan with the `backstage.io/orphan` annotation when the entity is no longer managed by a valid origin location. Orphan pertains to the entity's management/registration source; missing owner is an ownership metadata issue. An entity with a valid owner can still become orphaned if its origin location is deleted. Conversely, an entity can be ingested normally without having declared an owner.

If data is wrong, fix it at the source of truth such as `catalog-info.yaml`, identity directory, or source provider, then wait for or trigger ingestion per your workflow. Do not directly edit records already processed by the Catalog as a root fix; such changes may be overwritten on the next sync.

## 13. Ownership, Relations, and Security

Owner and relation information helps users understand the software model, but does not replace the permission system.

- `spec.owner` indicates the responsible team/individual; it does not automatically grant permission to edit the entity or access the repository.
- The `ownedBy` relation is Catalog model data, not a runtime policy granting permissions in external systems.
- A link to Grafana, GitHub, or a cloud console does not guarantee the user has permissions in the target system; the target system must still authenticate and authorize.
- Do not put tokens, passwords, secrets, or sensitive internal information in descriptions, tags, links, or annotations displayed on the page.
- Plugins displaying CI/CD, Kubernetes, or cloud data must enforce permissions on the backend and only return data the user is permitted to view.

An entity page may be visible to many users across the organization. Treat displayed metadata as information accessible to groups with Catalog read permissions. If a field requires restricted access, design it in a backend/service with proper authorization instead of placing it in public entity metadata.

## 14. Organizing Entity Pages by Kind

You should not use one generic layout with identical cards for every kind. Suggested layouts:

| Kind | Main Information | Cards/Tabs to Consider |
| --- | --- | --- |
| Component | Description, owner, lifecycle, type, links, dependencies | About, Links, Dependencies, API, TechDocs, CI/CD |
| API | API type, owner, lifecycle, contract definition | About, API Definition, Providing Components, Consuming Components |
| Resource | Resource type, owner, System, using Components | About, Links, Dependency/Dependent Components |
| System | Owner, Domain, member Components/APIs/Resources | About, Has Components, Has APIs, Has Resources, Graph |
| Domain | Business scope, owner, Systems | About, Has Systems, Subdomains |
| Group | Profile, members, Components owned by the group | Group Profile, Members, Ownership |
| User | Profile and Group membership | User Profile, Membership, Owned entities |

For example, a Component page might have Overview, Docs, and Operations. An API page might have Overview and Definition. A Group page should prioritize members and ownership. Tab organization should be based on the questions users need to answer, not on the number of installed plugins.

## 15. Testing Entity Pages

Entity pages should be tested for both normal content and missing data:

1. **Complete metadata:** title, description, owner, type, lifecycle, and tags render accurately.
2. **Owner link:** selecting the owner opens the right User/Group entity.
3. **Metadata links:** titles and URLs are accurate, open the right destinations, and do not leak credentials.
4. **Relations:** relations point in the right direction, and `targetRef` resolves to the target entity.
5. **Kind-specific layout:** Component, API, System, Resource, Group, and User display appropriate cards/tabs.
6. **Optional fields:** missing description, owner, tags, or links do not crash the page.
7. **Processing error/orphan:** users see appropriate warnings and can identify the source to fix.
8. **Permissions:** backend APIs reject unauthorized requests, even when called directly outside the UI.
9. **Responsive/accessibility:** cards and tabs work across screen sizes and support keyboard navigation and screen readers.

For custom entity cards or tabs, use the Catalog React/frontend system test utilities to provide a mocked entity context. Tests should cover at least one complete entity, one entity missing optional metadata, and one entity with an unresolved relation. For plugins calling external APIs, mock the API and test loading/error states instead of depending on live services in unit tests.

## 16. Hands-on Exercise

Practice with a test Component in a Backstage development environment:

1. Create `catalog-info.yaml` for `payments-api`, declaring title, description, tags, `spec.type`, lifecycle, owner, and System.
2. Add `metadata.links` for repository, runbook, and dashboard.
3. Declare `providesApis` and `dependsOn` to link to an API and Resource already ingested by the Catalog.
4. Register the necessary descriptors and wait for Catalog processing.
5. Open the Component page; verify About and Links render accurately.
6. Select owner, System, API, and Resource from relations to navigate back and forth.
7. If using the classic frontend, configure `EntityLayout` with suitable cards; if using the new frontend system, install the corresponding entity card/content extensions.
8. Create a custom tab using `useEntity` to display deployment info or a summary relevant to the entity.
9. Try removing `spec.owner` or referencing a non-existent Group to observe the difference between missing metadata and an unresolved relation.
10. Restore the valid descriptor, confirm ingestion completes, and verify the page no longer has unnecessary warnings.

Record results:

| Item | Result to Confirm | Notes |
| --- | --- | --- |
| About | Name, description, type, lifecycle, and owner are accurate | ... |
| Links | Repository, runbook, and dashboard open properly | ... |
| Relations | Owner, System, API, Resource navigate properly | ... |
| Layout | Cards/tabs match kind and frontend system | ... |
| Custom content | `useEntity` reads entity context properly | ... |
| Missing data | Page handles missing fields and broken relations | ... |
| Security | Metadata contains no secrets, backend enforces permissions | ... |

## 17. Checklist and Completion Criteria

Before putting an entity page into production use, verify:

- [ ] Entity has a stable identifier name and an understandable description.
- [ ] `spec.owner` points to an existing User/Group entity in the right namespace.
- [ ] `EntityAboutCard` or equivalent card accurately presents type, lifecycle, owner, and tags.
- [ ] `metadata.links` contains only helpful URLs with clear titles and no secrets.
- [ ] Annotations are used for integrations; annotations are not confused with displayed links.
- [ ] Relations `ownedBy`, `partOf`, `dependsOn`, `providesApi`, `consumesApi` accurately reflect the model.
- [ ] Target entities are ingested and relations are navigable.
- [ ] Layouts/cards are chosen by kind; unrelated cards are not displayed.
- [ ] Classic vs. new frontend system has been identified and the corresponding APIs are used.
- [ ] Custom plugin content uses `useEntity` inside the entity context.
- [ ] Processing errors and orphans are distinguished, displayed, and fixed at the source of truth.
- [ ] Ownership/relations are not used in place of authorization; backend plugins enforce permissions.
- [ ] The page has been tested with complete data, missing optional fields, and broken relations.

A learner completes the **Catalog UI — Reading Entity Pages with Ownership, Links, and Relations** topic when they can read About fields, understand `metadata.links`, follow Catalog relations, configure cards/tabs by kind, and use `useEntity` to develop custom content. This skill helps **DEVOPS_BACKSTAGE** turn Catalog metadata into a navigable software map supporting ownership, documentation, and daily DevOps operations.

## References

- [Backstage — Viewing the Catalog](https://backstage.io/docs/getting-started/viewing-catalog/)
- [Backstage — Viewing Entity Relationships](https://backstage.io/docs/getting-started/viewing-entity-relationships/)
- [Backstage — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/)
- [Backstage — Integrate into the Software Catalog (Legacy Frontend)](https://backstage.io/docs/plugins/integrating-plugin-into-software-catalog/)
- [Backstage — Common Extension Blueprints](https://backstage.io/docs/frontend-system/building-plugins/common-extension-blueprints/)
- [Backstage — Catalog Customization](https://backstage.io/docs/features/software-catalog/catalog-customization/)
- [Backstage — Catalog React API](https://backstage.io/api/next/modules/_backstage_plugin-catalog-react.html)
