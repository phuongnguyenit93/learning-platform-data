# Organizing Tabs, Cards, and Content by Entity Type

## Learning Objectives

After this lesson, you can:

- Explain the structure of the Catalog index page and entity page in Backstage.
- Distinguish tabs, tab groups, entity cards, entity content, and entity context menu items.
- Organize dedicated content for Component, API, System, Domain, Resource, User, Group, and Template.
- Use entity predicate filters to show only extensions suitable for each entity type.
- Order tab groups, rename them, attach icons, and arrange cards by priority.
- Create entity card/content extensions in the new frontend system.
- Read and customize `EntitySwitch`/`EntityLayout` in legacy applications.
- Design Catalog pages that are scannable, consistent, and useful for development, operations, and self-service workflows.

## 1. The Catalog Has Two Interface Levels

The Software Catalog is more than a table listing software. Users typically start from the list to find the right entity, then open the entity page to view information and perform related tasks.

| Interface Level | Questions the User Needs Answered | Common Components |
| --- | --- | --- |
| **Catalog index page** | What software/resources exist? How do I find the right service? | Search, filters, entity table, columns, row actions, pagination |
| **Entity page** | What is this entity, who owns it, what is it related to, and what can I do next? | Header, tabs, tab groups, cards, plugin content, context menu |

For example, an engineer searches for `checkout-api` in the Catalog index page. Upon opening the entity, they need to know its owner, repository, API contract, deployment status, TechDocs documentation, and dependencies. This content should be split into easy-to-find regions rather than crammed onto a single long page.

The entity page varies by entity type. A Component is buildable/deployable software; an API describes a contract; a System groups collaborating components; a Domain groups Systems within a business area; Group and User describe the organization; a Resource represents an infrastructure resource; and a Template describes a software creation workflow. A shared layout can maintain consistent navigation, while the content must match the meaning of each kind.

## 2. Distinguishing Tabs, Groups, Cards, and Content

These terms are related but not synonymous:

| Component | Role | Example |
| --- | --- | --- |
| **Entity page** | Page frame displaying a single entity | The `component:default/checkout-api` page |
| **Tab** | A content area with its own sub-route on the entity page | Overview, Deployment, Docs |
| **Tab group** | A group of closely related tabs; can appear as one navigation item | Operations containing Deployments and Kubernetes |
| **Entity content** | Page/tab-level content provided by the Catalog or a plugin | API definition, Kubernetes resources, TechDocs |
| **Entity card** | A concise information block placed within the entity page layout | About, Links, Health, Recent builds |
| **Entity context menu item** | Action in the entity's context menu | Open repository, create ticket, run an action |

A tab can contain multiple cards. An entity card usually summarizes information or offers quick actions; entity content suits features needing more space, such as charts, dependency tables, or deployment history.

~~~mermaid
flowchart TD
    E[Entity Page] --> H[Entity Header]
    E --> N[Tabs / Tab Groups]
    N --> O[Overview]
    N --> R[Operations]
    N --> D[Documentation]
    O --> C1[About Card]
    O --> C2[Links Card]
    O --> C3[Ownership Card]
    R --> T1[Deployment Content]
    R --> T2[Kubernetes Content]
    D --> T3[TechDocs Content]
    E --> M[Entity Context Menu]
~~~

## 3. Choosing Content by Entity Type

Before configuring tabs and cards, determine what information makes sense for each kind. Do not attach a deployment card to every entity just because the plugin can render it.

| Entity Kind | Content to Prioritize | Example Tabs/Cards |
| --- | --- | --- |
| **Component** | Service description, owner, repository, APIs, relations, operations | Overview, About, Links, Dependencies, Deployments, Kubernetes, TechDocs |
| **API** | Contract, version, providers, consumers, and related Components | Definition, Implementations, Consuming Components |
| **System** | Components, APIs, and Resources making up the System | Overview, Components, APIs, Resources, Ownership |
| **Domain** | Business purpose, owner, and Systems in the Domain | Overview, Systems, Documentation |
| **Resource** | Resource type, related infrastructure, consuming Components | Overview, Consumed By, Infrastructure Details |
| **Group** | Group profile, members, and software owned by the group | Profile, Members, Owned Entities |
| **User** | User profile, group memberships, and owned software | Profile, Groups, Ownership |
| **Template** | Template description, inputs, creation workflow, and usage permissions | Overview, Template Details, Usage |

A useful principle is placing frequently needed answers on Overview. Deep-dive information or specialized actions belong in dedicated tabs. For example, latest deployment status can be a small card on Overview; deployment history, logs, and rollback controls belong in the Operations tab.

## 4. Catalog Index Page: Helping Users Find the Right Entity

The Catalog index page includes default filters such as kind, type, owner, lifecycle, tag, namespace, and processing status. For Components, columns typically display Name, System, Owner, Type, Lifecycle, Description, Tags, and Actions.

Example initial filter configuration in the new frontend system:

~~~yaml
app:
  extensions:
    - catalog-filter:catalog/kind:
        config:
          initialFilter: component
    - catalog-filter:catalog/list:
        config:
          initialFilter: all
    - page:catalog:
        config:
          pagination:
            mode: offset
            limit: 20
~~~

`initialFilter: component` starts users on Components; `all` displays entities within their access permissions rather than only entities they own. Choose defaults suited to your organization's common workflows.

You can disable default filters that are no longer useful:

~~~yaml
app:
  extensions:
    - catalog-filter:catalog/lifecycle: false
    - catalog-filter:catalog/tag: false
    - catalog-filter:catalog/processing-status: false
~~~

Only remove filters when your portal's data or workflows do not use them. For example, if operations teams regularly troubleshoot entities with processing errors, the Processing Status filter has diagnostic value.

### 4.1. When Should You Customize Columns and Actions?

If users frequently search for services by System, Owner, or Lifecycle, prioritize those columns. If they need to see deployment state directly in the list, you can add a column via a custom Catalog page or an appropriate extension.

In the new frontend system, deep customization of columns, row actions, and table options is done by overriding `page:catalog` via a frontend module. The custom page can compose `EntityListProvider`, `CatalogFilterLayout`, pickers, and `CatalogTable`.

~~~tsx
import {
  PageBlueprint,
  createFrontendModule,
  createRouteRef,
} from '@backstage/frontend-plugin-api';

const customCatalogPage = PageBlueprint.make({
  params: {
    path: '/catalog',
    routeRef: createRouteRef({ aliasFor: 'catalog.catalogIndex' }),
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
~~~

This is a route override skeleton. `CustomCatalogPage` will contain the table, filters, columns, and actions suited to the app's needs. When rebuilding the Catalog index page yourself, monitor Catalog plugin changes so customizations do not drift from default behavior after upgrades.

## 5. Entity Predicate Filters: Deciding Where Extensions Appear

In the new frontend system, many entity content and entity card extensions support a `filter` property. The filter decides whether an extension is attached to the current entity page.

An entity predicate query is a minimal JSON/YAML expression. Keys use full paths within the entity, such as `kind`, `spec.type`, `metadata.namespace`, or `metadata.annotations.<key>`.

Basic filter:

~~~yaml
filter:
  kind: component
  spec.type: service
~~~

The condition above matches only Components whose `spec.type` is `service`.

Use `$in` when an extension serves multiple types:

~~~yaml
filter:
  kind: component
  spec.type:
    $in: [service, website]
~~~

Use `$all` and `$any` to combine logic:

~~~yaml
filter:
  $all:
    - kind: component
    - $any:
        - spec.type: service
        - spec.type: website
~~~

Another filter can check annotations:

~~~yaml
filter:
  kind: component
  metadata.annotations.backstage.io/kubernetes-id:
    $exists: true
~~~

Common operators:

| Operator | Meaning | Example |
| --- | --- | --- |
| `$all` | All sub-expressions must be true | kind is component and type is service |
| `$any` | At least one sub-expression must be true | service or website |
| `$not` | Negates an expression | Any kind except template |
| `$exists` | Checks whether a field exists | Has Kubernetes annotation |
| `$in` | Value belongs to a list | type is in service/website |
| `$contains` | Array contains an element matching expression | relations has matching targetRef |

In configuration, filters use entity predicate queries. When defining extensions in code, you can use predicate functions or queries. Prefer short filters that clearly express business conditions and are testable.

### 5.1. Example: Show Kubernetes Only for Annotated Components

~~~yaml
app:
  extensions:
    - entity-content:kubernetes/kubernetes:
        config:
          group: operations
          filter:
            kind: component
            metadata.annotations.backstage.io/kubernetes-id:
              $exists: true
~~~

Thanks to the filter, the Kubernetes tab only appears for Components that declare the Kubernetes identifier annotation. Entities that do not use Kubernetes will not get an empty tab or unnecessary errors.

## 6. Organizing Tab Groups in the New Frontend System

The new frontend system is the default in new Backstage apps. The entity page is configured via the `page:catalog/entity` extension in `app-config.yaml`.

Example organizing Overview, Operations, and Documentation:

~~~yaml
app:
  extensions:
    - page:catalog/entity:
        config:
          showNavItemIcons: true
          defaultContentOrder: title
          groups:
            - overview:
                title: Overview
                icon: dashboard
            - operations:
                title: Operations
                icon: verified
            - documentation:
                title: Documentation
                icon: description

    - entity-content:catalog/overview:
        config:
          group: overview

    - entity-content:kubernetes/kubernetes:
        config:
          group: operations

    - entity-content:techdocs/reader:
        config:
          group: documentation
~~~

`groups` is an ordered list. When declaring a custom group list, it replaces the default groups; you must re-declare any groups you want to keep. `groups: []` disables all default groups. A group containing only one tab may be rendered as a regular tab.

### 6.1. Content Ordering Within a Group

By default, content items in a group are sorted case-insensitively by title. `defaultContentOrder` supports:

- `title`: sort by title; this is the default.
- `natural`: preserve the natural discovery/registration order of extensions.

You can override per group:

~~~yaml
app:
  extensions:
    - page:catalog/entity:
        config:
          defaultContentOrder: title
          groups:
            - operations:
                title: Operations
                contentOrder: natural
~~~

`natural` fits when tab order reflects a workflow, such as Deployments before Kubernetes and then Logs. Tabs outside any group retain their natural order.

### 6.2. Moving a Tab or Removing Its Group

An entity content extension can declare a default group in code. App configuration can override that group:

~~~yaml
app:
  extensions:
    - entity-content:example/deployment-history:
        config:
          group: operations

    - entity-content:example/raw-metadata:
        config:
          group: false
~~~

`group: false` makes the tab standalone without attaching it to a group. You can use `aliases` to rename or merge groups without editing individual extensions:

~~~yaml
app:
  extensions:
    - page:catalog/entity:
        config:
          groups:
            - develop:
                title: Development
                aliases:
                  - development
~~~

Extensions declaring group ID `development` will be placed into the `develop` group.

### 6.3. Icons for Tabs and Groups

You can declare icons for groups or entity content. For icons to appear:

- The entity page must enable `showNavItemIcons: true`.
- The icon ID must exist in the icon bundles installed/registered in the app.
- Icons are resolved via `IconsApi`.

Do not use icons purely as decoration. Choose symbols that help users recognize functional areas, such as operations, quality, or documentation.

## 7. Attaching Cards by Entity Type

An entity card is a small information block on the entity page. In the new frontend system, `EntityCardBlueprint` lets plugins create cards and set entity filters.

Example of a deployment info card appearing only on Components:

~~~tsx
import React from 'react';
import { EntityCardBlueprint } from '@backstage/plugin-catalog-react/alpha';

export const deploymentHealthCard = EntityCardBlueprint.make({
  name: 'deployment-health',
  params: {
    filter: 'kind:component',
    type: 'peek',
    loader: async () => {
      const { DeploymentHealthCard } = await import('./DeploymentHealthCard');
      return <DeploymentHealthCard />;
    },
  },
});
~~~

You can restrict further by Component type or annotation. For example, a filter applying only to Components of type service with a Kubernetes ID declared:

~~~yaml
filter:
  kind: component
  spec.type: service
  metadata.annotations.backstage.io/kubernetes-id:
    $exists: true
~~~

### 7.1. Three Card Types: info, peek, and full

In versions supporting the new card layout, entity cards have three types:

| Card Type | Position in Default Layout | Suitable Content |
| --- | --- | --- |
| `info` | Fixed right-hand area | Important metadata, owner, links, frequently used actions |
| `peek` | Above the main content area | Quick signals like health, latest deployment, build status |
| `full` | Main content area, below peek cards | Information-rich cards, charts, or summary tables |

Example changing the About card to `info`:

~~~yaml
app:
  extensions:
    - entity-card:catalog/about:
        config:
          type: info
~~~

If `type` is not declared, the card keeps the layout's default rendering. You can set `type` when creating the extension or override it via app config.

Choose the card type based on priority and information volume. A `peek` card should answer a single question at a glance; long content with multiple filters or deep actions belongs in its own tab.

### 7.2. Suggested Overview Layout for a Component

For a backend service, Overview can be arranged as follows:

~~~text
+--------------------------------------------------------------+
| Component: checkout-api          Owner: team-checkout         |
+-----------------------------+--------------------------------+
| INFO                        | PEEK                           |
| About / Lifecycle / Links    | Health / Latest Deployment     |
| Repository / API references | Build status / Alerts          |
+-----------------------------+--------------------------------+
| FULL: Dependencies / Subcomponents / Recent activity          |
+--------------------------------------------------------------+
~~~

Identity and ownership information should be prominent. Health/deployment are high-value operational signals suited for the peek area. Dependency lists or longer activity histories fit the full area or a dedicated tab.

## 8. Creating an Entity Content Extension for a Dedicated Tab

When a plugin needs to provide a full content view on the entity page, use `EntityContentBlueprint`. The extension can declare:

- `defaultPath`: sub-route of the entity page.
- `defaultTitle`: tab title.
- `defaultGroup`: default group ID.
- `filter`: supported entity types.
- `loader`: loads the component rendering the content.

Example Deployment tab for Components:

~~~tsx
import React from 'react';
import { EntityContentBlueprint } from '@backstage/plugin-catalog-react/alpha';

export const deploymentContent = EntityContentBlueprint.make({
  name: 'deployment',
  params: {
    defaultPath: '/deployments',
    defaultTitle: 'Deployments',
    defaultGroup: 'operations',
    filter: 'kind:component',
    loader: async () => {
      const { DeploymentContent } = await import('./DeploymentContent');
      return <DeploymentContent />;
    },
  },
});
~~~

Register the extension in a frontend module:

~~~tsx
import { createFrontendModule } from '@backstage/frontend-plugin-api';
import { deploymentContent } from './deploymentContent';

export default createFrontendModule({
  pluginId: 'deployment',
  extensions: [deploymentContent],
});
~~~

Entity content is page content rendered inside an entity page that already has a router. You do not need to add a second page router for this tab. If the component depends on plugin APIs or contexts, keep that logic inside the content component and let the extension handle attaching it to the Catalog.

### 8.1. One Plugin, Multiple Kinds

A plugin can provide multiple extensions with separate filters:

~~~tsx
export const apiDefinitionContent = EntityContentBlueprint.make({
  name: 'definition',
  params: {
    defaultPath: '/definition',
    defaultTitle: 'Definition',
    defaultGroup: 'overview',
    filter: 'kind:api',
    loader: async () => {
      const { ApiDefinitionContent } = await import('./ApiDefinitionContent');
      return <ApiDefinitionContent />;
    },
  },
});

export const componentConsumersContent = EntityContentBlueprint.make({
  name: 'consumers',
  params: {
    defaultPath: '/consumers',
    defaultTitle: 'Consumers',
    defaultGroup: 'overview',
    filter: 'kind:component',
    loader: async () => {
      const { ComponentConsumersContent } = await import(
        './ComponentConsumersContent'
      );
      return <ComponentConsumersContent />;
    },
  },
});
~~~

API Definition appears only on API entities; Consumers appears only on Components. This keeps the page clean and avoids irrelevant content.

## 9. Custom Layouts for Tabs Containing Multiple Cards

The default layout suits many applications. When a group of entities needs a dedicated structure, the new frontend system provides `EntityContentLayoutBlueprint` in `@backstage/plugin-catalog-react/alpha`.

A custom layout receives a list of cards, each having:

- `element`: React element to render.
- `type`: `info`, `peek`, `full`, or unspecified.

Example layout strategy:

1. Create a right-hand area for `info` cards.
2. Place `peek` cards at the top of the main content area.
3. Place `full` cards below.
4. Adjust responsive layout for narrow screens.

Custom layouts can be scoped by kind, for instance applying only to Templates or Components. Only create a custom layout when the default structure cannot express your needs. If you only need to move a card, change its `type` or `group` first.

Version note: `info`/`peek`/`full` card types and `EntityContentLayoutBlueprint` were introduced in the release line containing `@backstage/plugin-catalog` 1.28. Confirm that your app's packages support this API; exports under `/alpha` may change before stabilizing.

## 10. Organizing Entity Pages by Kind in the Legacy Frontend System

Apps using the old frontend system typically build entity pages in `packages/app/src/components/catalog/EntityPage.tsx`. The common pattern uses `EntitySwitch` to select a page by kind, then uses `EntityLayout` to declare tabs with `EntityLayout.Route`.

Abbreviated example:

~~~tsx
import {
  EntityLayout,
  EntitySwitch,
  isKind,
} from '@backstage/plugin-catalog';
import Grid from '@material-ui/core/Grid';
import {
  EntityAboutCard,
  EntityLinksCard,
  EntityHasComponentsCard,
  EntityHasResourcesCard,
  EntityHasApisCard,
} from '@backstage/plugin-catalog';

const componentPage = (
  <EntityLayout>
    <EntityLayout.Route path="/" title="Overview">
      <Grid container spacing={3}>
        <Grid item md={6}>
          <EntityAboutCard />
        </Grid>
        <Grid item md={6}>
          <EntityLinksCard />
        </Grid>
      </Grid>
    </EntityLayout.Route>
    <EntityLayout.Route path="/dependencies" title="Dependencies">
      <Grid container spacing={3}>
        <Grid item md={6}>
          <EntityHasComponentsCard />
        </Grid>
        <Grid item md={6}>
          <EntityHasResourcesCard />
        </Grid>
      </Grid>
    </EntityLayout.Route>
  </EntityLayout>
);

const systemPage = (
  <EntityLayout>
    <EntityLayout.Route path="/" title="Overview">
      <Grid container spacing={3}>
        <Grid item md={6}>
          <EntityAboutCard />
        </Grid>
        <Grid item md={6}>
          <EntityHasComponentsCard />
        </Grid>
        <Grid item md={6}>
          <EntityHasApisCard />
        </Grid>
        <Grid item md={6}>
          <EntityHasResourcesCard />
        </Grid>
      </Grid>
    </EntityLayout.Route>
  </EntityLayout>
);

export const entityPage = (
  <EntitySwitch>
    <EntitySwitch.Case if={isKind('component')} children={componentPage} />
    <EntitySwitch.Case if={isKind('system')} children={systemPage} />
    <EntitySwitch.Case>{defaultEntityPage}</EntitySwitch.Case>
  </EntitySwitch>
);
~~~

`EntitySwitch` selects the layout by kind; `EntityLayout.Route` creates tabs and sub-routes; Grid determines card placement. You can add branches for `api`, `domain`, `resource`, `group`, `user`, or `template` as needed.

In the legacy frontend system, plugins commonly export card components to import directly into `EntityPage.tsx`. That is the standard extension mechanism for legacy apps. In the new frontend system, prefer blueprints like `EntityCardBlueprint` and `EntityContentBlueprint` instead of converting new extensions via compatibility converters.

## 11. Designing Content Around the User Journey

A useful entity page should support questions in order:

1. **Identity:** What is this entity? What are its description, kind, type, and lifecycle?
2. **Responsibility:** Who owns and operates it?
3. **Connections:** What are the related repository, APIs, System, dependencies, and Resources?
4. **Status:** What is its current health, build, deployment, or processing status?
5. **Documentation:** Which guides do I need to read to develop or troubleshoot incidents?
6. **Actions:** Where can I create, update, deploy, or request support?

From these questions, a consistent structure can be designed:

| Group | Content Usually Placed Here |
| --- | --- |
| Overview | About, Owner, Links, Relations, API summary |
| Development | Repository, API definition, source metadata, templates |
| Operations | Deployments, Kubernetes, health, alerts, dependencies |
| Documentation | TechDocs, runbooks, architecture documents |
| Governance | Ownership, lifecycle, compliance, security posture |

Not every entity needs every group. An API can prioritize Definition and Consumers; a Group prioritizes Members and Ownership; a Template prioritizes Inputs and Usage. Filters ensure only appropriate extensions are attached.

## 12. Common Design Mistakes

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Every kind has the same cards | Many empty areas or irrelevant info | Use filters by kind/type |
| Too many cards placed on Overview | Users must scroll far to see key info | Prioritize info/peek; move deep content to tabs |
| Inconsistent group names across plugins | Tabs scattered or appearing as standalone tabs | Standardize group IDs and use aliases when renaming |
| Group order not declared | Unpredictable navigation | Declare `groups` in journey order |
| Overriding `groups` and forgetting default groups | Some tabs disappear from old groups | Remember custom list replaces defaults |
| Filter too broad | Broken cards or empty tabs on unsupported entities | Check kind, type, and annotations |
| Filter too narrow | Needed content does not appear | Check entity data and predicates |
| Using a card for very long content | Hard-to-read card, heavy Overview page | Use entity content / dedicated tab |
| Using a tab for a single short metric | Users must open multiple pages to see status | Use a peek card |
| Using an icon not in the bundle | Icon does not appear | Check IconsApi and icon bundles |
| Copying entire Catalog page for minor tweaks | Easy to drift from plugin updates | Override minimally and follow changelog |
| Using `/alpha` APIs without checking version | Build breaks on upgrade | Cross-check versions and changelogs |

## 13. Implementation Workflow

### Step 1 — List Kinds and Information Users Need

Create a table of kinds in the Catalog and key questions for each type. Identify which info is shared metadata and which info is provided by other plugins.

### Step 2 — Sketch Groups and Tabs

Select groups such as Overview, Development, Operations, Documentation, or Governance based on actual workflows. Assign stable IDs, clear titles, and priority ordering.

### Step 3 — Choose Card vs. Content

- Cards for short data, quick statuses, or frequent actions.
- Tabs/content for multi-step workflows, large tables, charts, or deep documentation.
- Context menu for entity-bound actions.

### Step 4 — Set Filters by Entity

Use `kind`, `spec.type`, annotations, or other properties to scope extensions. Test with entities both having and lacking the corresponding data.

### Step 5 — Configure Order and Layout

Set group order, `defaultContentOrder`, icons, and card types. Add a custom layout only when the default layout cannot meet requirements.

### Step 6 — Test Responsiveness and Empty Data

Inspect the page on wide and narrow screens; verify loading states, API errors, entities missing annotations, and entities without relations. Avoid leaving blank cards without explanation.

### Step 7 — Verify Permissions and Actions

Show/hide actions according to appropriate permissions, while still enforcing them on the backend. Ensure cards do not leak sensitive data just because the entity page can render them.

## 14. Practice Exercises

### Exercise A — Design an Entity Page for a Component

An organization has hundreds of backend services. Each Component has `owner`, `system`, `lifecycle`, a Git repository, API references, and a Kubernetes annotation.

Requirements:

1. Select the cards that should appear on Overview.
2. Select content that should reside in Operations and Documentation.
3. Write a filter showing Kubernetes content only when the annotation exists.
4. Decide which cards are `info`, `peek`, or `full`.
5. Explain which information should be placed at the top of the page so owners can act quickly.

### Exercise B — Organize Tabs Across Multiple Kinds

The portal has Component, API, System, Group, and User. Build a tab/card matrix for each kind:

1. Component has Deployments and Dependencies.
2. API has Definition and Consuming Components.
3. System has Components, APIs, and Resources.
4. Group has Members and Ownership.
5. User has Profile and Owned Entities.

Write at least three entity predicate filters and identify which groups are shared across kinds.

### Exercise C — Configure Groups and Ordering

Create an `app-config.yaml` configuration with three groups:

- Overview first.
- Operations second, using natural order.
- Documentation third.

Enable icons for tabs/groups. Move Kubernetes content into Operations and ungroup a dedicated Debug tab.

### Exercise D — Migrate a Legacy Tab to the New Frontend System

A legacy app currently declares:

~~~tsx
<EntityLayout.Route path="/deployments" title="Deployments">
  <DeploymentHistoryCard />
</EntityLayout.Route>
~~~

Requirements:

1. Convert the content into an `EntityContentBlueprint`.
2. Show it only for Components.
3. Place the tab into the Operations group.
4. Declare default path and title.
5. Explain why a second page router is unnecessary for entity content.

## 15. Takeaways

The entity page is where the Catalog turns metadata into a contextual working experience. **Tabs/groups** organize content flows; **cards** summarize key information; **entity content** provides deep functional views; **filters** ensure each extension appears only for suitable entities.

In the new frontend system, use `page:catalog/entity`, `EntityCardBlueprint`, and `EntityContentBlueprint` to configure groups, cards, and content. In legacy apps, `EntitySwitch` and `EntityLayout.Route` remain the familiar model. Regardless of which system you use, start with the kind and user questions before deciding on tabs, cards, and placement.

## Official Reference Documentation

- [Catalog Customization](https://backstage.io/docs/features/software-catalog/catalog-customization/)
- [Viewing the Catalog](https://backstage.io/docs/getting-started/viewing-catalog/)
- [Common Extension Blueprints](https://backstage.io/docs/frontend-system/building-plugins/common-extension-blueprints/)
- [EntityLayout API Reference](https://backstage.io/api/stable/functions/_backstage_plugin-catalog.index.EntityLayout.html)
- [Backstage v1.37 Release Notes](https://backstage.io/docs/releases/v1.37.0-changelog/)
