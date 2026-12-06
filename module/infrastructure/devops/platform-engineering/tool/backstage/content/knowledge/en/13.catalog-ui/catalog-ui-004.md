# Controlling Content Visibility by Annotation or Integration Capability

## 1. Why Does the Catalog UI Need Conditional Visibility?

In the **DEVOPS_BACKSTAGE** module, the Software Catalog is the discovery hub for Components, APIs, Systems, Resources, Users, and Groups. Each entity may integrate with different tools: GitHub repositories, TechDocs documentation, Kubernetes workloads, CI/CD pipelines, observability dashboards, or ticketing systems.

Not every entity has every integration. A Component might have TechDocs without running on Kubernetes; an API might have an OpenAPI definition without its own repository; a Group might have a profile and members without a pipeline. If the Catalog page always displayed every tab and card, users would encounter empty panels or irrelevant error messages.

Backstage lets you control UI content based on entity metadata and the capabilities supported by integration plugins. For example:

- Show the Docs tab only when the entity has a valid TechDocs configuration.
- Show repository links only when a GitHub annotation is present.
- Show the Kubernetes tab only for entities with a Kubernetes identifier.
- Show an observability dashboard only when the entity has a dashboard ID and backend integration is ready.

The goal is to tailor Catalog pages to each entity, reduce empty UI clutter, and help users locate the right tools. Clearly distinguish **visibility conditions** from **access permissions**: annotations can decide whether a tab is relevant, but they are not an authentication or authorization mechanism.

## 2. Which Metadata Can Control the UI?

An entity descriptor has several metadata sections with different purposes:

| Field | Purpose | Example |
| --- | --- | --- |
| `metadata.name` | Technical identifier | `payment-service` |
| `metadata.title` | Friendly display name | `Payment Service` |
| `metadata.labels` | Classification, search, and entity selection labels | `team: payments` |
| `metadata.annotations` | Supplementary metadata for plugins, integrations, or tools | `github.com/project-slug` |
| `spec.type` | Business/functional classification of entity | `service`, `website`, `library` |
| `spec.lifecycle` | Lifecycle stage | `production`, `experimental` |
| `relations` | Relations computed by the Catalog | `ownedBy`, `dependsOn`, `providesApi` |

An **annotation** is a string key/value map. It is suited for supplying information to plugins, such as a repository slug, TechDocs reference, or Kubernetes workload identifier. Annotations do not automatically create UI; the frontend/plugin must read and interpret the right keys.

Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-service
  namespace: payments
  title: Payment Service
  annotations:
    backstage.io/techdocs-ref: dir:.
    github.com/project-slug: acme/payment-service
    backstage.io/kubernetes-id: payment-service
    backstage.io/kubernetes-namespace: payments
  labels:
    acme.org/team: payments
    acme.org/tier: critical
spec:
  type: service
  lifecycle: production
  owner: group:default/team-payments
~~~

In this example:

- `backstage.io/techdocs-ref` specifies the TechDocs documentation source location.
- `github.com/project-slug` identifies the GitHub repository in `organization/repository` format.
- `backstage.io/kubernetes-id` is the workload identifier used by the Kubernetes plugin to locate matching resources.
- `backstage.io/kubernetes-namespace` restricts the Kubernetes namespace if the plugin and backend config use this key.
- Labels `acme.org/team` and `acme.org/tier` are organization-specific classification conventions.

Use documented plugin/integration annotations whenever possible. For custom annotations, use a namespace under your organization's control, document the value type and meaning, and align how producers and consumers handle them.

## 3. Annotations Are Metadata Signals, Not Integration Guarantees

An annotation answers the question: **has the entity declared a link to this system?** It cannot by itself answer:

- Is the backend plugin installed and registered?
- Does the integration have valid credentials?
- Can the backend reach the external system?
- Does the repository/workload/dashboard still exist?
- Does the current user have permission to view that data?

For example, an entity might have `github.com/project-slug: acme/payment-service`, yet the GitHub integration is unconfigured or its token has expired. The GitHub tab may be appropriate to display, while data loading still fails.

Similarly, having `backstage.io/kubernetes-id` does not mean the Kubernetes plugin is connected to a cluster. The backend might lack cluster config, credentials, RBAC permissions, or label selector configuration.

Therefore, treat annotations as **routing metadata or link declarations**. Plugins should perform backend capability/health checks when needed, and the UI should handle loading, empty, error, and unavailable states.

~~~mermaid
flowchart TD
    E["Catalog entity"] --> A{"Has required annotation?"}
    A -->|No| H["Hide optional content<br/>or show setup guidance"]
    A -->|Yes| B{"Backend integration ready?"}
    B -->|No| U["Show unavailable state"]
    B -->|Yes| P{"User has access permission?"}
    P -->|No| F["Hide or show forbidden"]
    P -->|Yes| D["Render tab/card<br/>and load data"]
~~~

## 4. Using EntitySwitch for Conditional Rendering

Backstage entity pages are commonly configured with `EntityLayout` and routes/tabs. `EntitySwitch` with `EntitySwitch.Case` lets you select content using predicates receiving the current entity.

A predicate can check:

- The entity's kind.
- Whether a specific annotation exists.
- Whether a spec field has a matching value.
- Whether the entity belongs to a specific service type or lifecycle.
- Custom conditions defined by the organization.

### 4.1. Show the TechDocs Tab Only When Docs Exist

TechDocs provides a built-in predicate `isTechDocsAvailable` to determine whether an entity has TechDocs configuration. You can use it to add the Docs route only when needed:

~~~tsx
import { EntityLayout } from '@backstage/plugin-catalog';
import { EntitySwitch } from '@backstage/plugin-catalog-react';
import {
  EntityTechdocsContent,
  isTechDocsAvailable,
} from '@backstage/plugin-techdocs';

export const entityPage = (
  <EntityLayout>
    <EntityLayout.Route path="/" title="Overview">
      <EntityAboutCard />
    </EntityLayout.Route>

    <EntitySwitch>
      <EntitySwitch.Case if={isTechDocsAvailable}>
        <EntityLayout.Route path="/docs" title="Docs">
          <EntityTechdocsContent />
        </EntityLayout.Route>
      </EntitySwitch.Case>
    </EntitySwitch>
  </EntityLayout>
);
~~~

Result:

- Entities with a valid TechDocs reference per the predicate receive the Docs tab.
- Entities without declared documentation do not receive the Docs tab.
- If the reference exists but the TechDocs backend/publisher fails, the tab may still appear and its content must show an appropriate load error.

The predicate determines suitability based on entity metadata; it does not replace checking TechDocs backend availability.

### 4.2. Custom Predicates Based on Annotations

For organization-specific annotations, you can define custom predicates:

~~~tsx
import type { Entity } from '@backstage/catalog-model';
import { EntityLayout } from '@backstage/plugin-catalog';
import { EntitySwitch } from '@backstage/plugin-catalog-react';

const hasGithubProject = (entity: Entity) =>
  Boolean(entity.metadata.annotations?.['github.com/project-slug']);

const isProductionService = (entity: Entity) =>
  entity.kind.toLocaleLowerCase('en-US') === 'component' &&
  entity.spec?.lifecycle === 'production' &&
  entity.spec?.type === 'service';

export const integrationRoutes = (
  <EntitySwitch>
    <EntitySwitch.Case if={hasGithubProject}>
      <EntityLayout.Route path="/repository" title="Repository">
        <RepositoryOverview />
      </EntityLayout.Route>
    </EntitySwitch.Case>

    <EntitySwitch.Case if={isProductionService}>
      <EntityLayout.Route path="/operations" title="Operations">
        <ProductionOperations />
      </EntityLayout.Route>
    </EntitySwitch.Case>
  </EntitySwitch>
);
~~~

`hasGithubProject` checks the annotation; `isProductionService` checks kind and spec. Both only decide whether the route is rendered for the current entity. `RepositoryOverview` and `ProductionOperations` must still fetch data via appropriate APIs and handle errors.

### 4.3. Combining Multiple Conditions

You can combine conditions so a tab appears only when an entity is both a Component and has an annotation:

~~~tsx
const hasKubernetesWorkload = (entity: Entity) =>
  entity.kind.toLocaleLowerCase('en-US') === 'component' &&
  Boolean(entity.metadata.annotations?.['backstage.io/kubernetes-id']);
~~~

If a predicate becomes complex, extract it into a named function and unit test it separately. Avoid embedding long inline conditions in JSX, as it becomes hard to read and hard to diagnose why a tab did not appear.

## 5. Controlling Cards and Content Inside Components

Not every condition requires hiding an entire route. You can hide just a card or display an Empty State inside the page.

Example component reading the entity:

~~~tsx
import { useEntity } from '@backstage/plugin-catalog-react';

export function RepositoryCard() {
  const { entity } = useEntity();
  const projectSlug =
    entity.metadata.annotations?.['github.com/project-slug'];

  if (!projectSlug) {
    return null;
  }

  return <GithubRepositoryCard projectSlug={projectSlug} />;
}
~~~

When the component is used inside an Entity Page, `useEntity` supplies the current entity. If the annotation does not exist, the card renders nothing. The child component simply receives the slug and uses the GitHub integration/API to fetch data.

If you want to explain why the card is not populated, you can use an Empty State:

~~~tsx
export function ObservabilityCard() {
  const { entity } = useEntity();
  const dashboardId =
    entity.metadata.annotations?.['acme.org/observability-dashboard'];

  if (!dashboardId) {
    return (
      <EmptyState
        title="No dashboard linked yet"
        description="The owning team can add the dashboard annotation to the descriptor."
      />
    );
  }

  return <DashboardPanel dashboardId={dashboardId} />;
}
~~~

Hide the card when the content is irrelevant to the entity. Use an Empty State when users need to know the next step to enable an integration. Keep behavior consistent across the portal.

## 6. Common Annotations for Catalog UI Integrations

| Annotation | Example Value | Integration/Meaning |
| --- | --- | --- |
| `backstage.io/techdocs-ref` | `dir:.` | TechDocs documentation source |
| `github.com/project-slug` | `acme/payment-service` | GitHub organization/repository |
| `backstage.io/kubernetes-id` | `payment-service` | Workload identifier for Kubernetes plugin |
| `backstage.io/kubernetes-namespace` | `payments` | Related Kubernetes namespace |
| `backstage.io/kubernetes-label-selector` | `app=payment-service` | Selector to find matching workloads |
| `backstage.io/source-location` | `url:https://github.com/acme/payment-service` | Source code location |
| `backstage.io/managed-by-location` | Location URL | Location managing the entity in the Catalog |
| `backstage.io/managed-by-origin-location` | Origin source URL | Original source managing the entity |

The two annotations `backstage.io/managed-by-location` and `backstage.io/managed-by-origin-location` are management metadata generated by the Catalog in the output entity; do not set them manually in descriptors to control the UI. Plugins can use different annotations and change them across versions. Check the documentation for installed plugins before standardizing keys organization-wide.

### 6.1. TechDocs

The descriptor can declare:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
~~~

`dir:.` typically points to the documentation directory relative to the repository/location containing the descriptor. The TechDocs plugin uses this reference to locate and render documentation. A valid TechDocs structure—such as `mkdocs.yml`—and configured backend builder/publisher are required.

### 6.2. GitHub

The descriptor can declare:

~~~yaml
metadata:
  annotations:
    github.com/project-slug: acme/payment-service
~~~

The GitHub plugin uses this slug to link the Component to its repository. Tabs like Pull Requests, Issues, or Actions are only useful when the corresponding plugins are installed, GitHub integration is active, and the token has the necessary permissions.

### 6.3. Kubernetes

The descriptor can declare:

~~~yaml
metadata:
  annotations:
    backstage.io/kubernetes-id: payment-service
    backstage.io/kubernetes-namespace: payments
    backstage.io/kubernetes-label-selector: app=payment-service
~~~

The Kubernetes plugin uses annotations to associate entities with workloads. The backend must have cluster configuration and credentials with permission to read the required resources. Do not let users arbitrarily edit annotations and use those values as selectors to query any namespace/cluster without scope controls.

## 7. Checking Integration Capabilities at Runtime

Annotations indicate that an entity declares a link. Some integrations also need to verify backend capabilities before displaying data.

For example, an Observability plugin might require:

1. The entity has the `acme.org/observability-dashboard` annotation.
2. The Observability backend plugin is installed and registered.
3. Datasource configuration is valid.
4. The backend can reach the datasource.
5. The user has permission to view the corresponding dashboard.

You can design a dedicated backend capability endpoint, such as `GET /api/observability/capabilities`, returning non-sensitive status:

~~~json
{
  "available": true,
  "features": {
    "dashboards": true,
    "alerts": false
  }
}
~~~

This is an illustrative custom plugin API, not a standard Backstage endpoint. The endpoint should return only capabilities needed by the UI; do not return sensitive internal URLs, credentials, tokens, or secret configurations.

### 7.1. Combining Annotations and Capabilities

The condition for displaying a dashboard could be:

~~~text
show dashboard =
  entity has dashboard-id annotation
  AND backend plugin has configured datasource
  AND capability API reports dashboards enabled
~~~

The annotation binds a specific dashboard to the entity; capability confirms the plugin can serve that content type. When the capability API returns unavailable, the UI should show a temporary notice or hide the card per UX conventions rather than fabricating URLs.

### 7.2. Never Check Capabilities Using Secrets on the Frontend

The frontend must never read client secrets, GitHub tokens, Kubernetes credentials, or datasource passwords to determine integration readiness. The backend holds credentials and exposes authenticated APIs. The frontend calls APIs using `FetchApi` or the corresponding plugin client and handles the response.

Example component checking a capability endpoint:

~~~tsx
import { useEffect, useState } from 'react';
import {
  fetchApiRef,
  useApi,
} from '@backstage/core-plugin-api';

type ObservabilityCapabilities = {
  available: boolean;
  features: {
    dashboards: boolean;
  };
};

export function DashboardCapability({
  dashboardId,
}: {
  dashboardId: string;
}) {
  const fetchApi = useApi(fetchApiRef);
  const [state, setState] = useState<
    'loading' | 'ready' | 'unavailable' | 'forbidden' | 'error'
  >('loading');

  useEffect(() => {
    let cancelled = false;

    fetchApi
      .fetch('/api/observability/capabilities')
      .then(async response => {
        if (response.status === 403) {
          if (!cancelled) {
            setState('forbidden');
          }
          return undefined;
        }
        if (!response.ok) {
          throw new Error(`Capability request failed: ${response.status}`);
        }
        return (await response.json()) as ObservabilityCapabilities;
      })
      .then(capabilities => {
        if (cancelled || !capabilities) {
          return;
        }
        setState(
          capabilities.available && capabilities.features.dashboards
            ? 'ready'
            : 'unavailable',
        );
      })
      .catch(() => {
        if (!cancelled) {
          setState('error');
        }
      });

    return () => {
      cancelled = true;
    };
  }, [fetchApi]);

  if (state === 'loading') {
    return <Progress />;
  }
  if (state === 'forbidden') {
    return <AccessDenied />;
  }
  if (state === 'unavailable') {
    return <EmptyState title="Dashboard is currently unavailable" />;
  }
  if (state === 'error') {
    return <ErrorPanel />;
  }

  return <DashboardPanel dashboardId={dashboardId} />;
}
~~~

`Progress`, `AccessDenied`, `EmptyState`, `ErrorPanel`, and `DashboardPanel` are application UI components that must be implemented or replaced with existing components. The example only illustrates using `FetchApi` and distinguishing states; the capability endpoint must authenticate requests, check permissions, and return no secrets.

## 8. Loading, Empty, Error, and Unavailable States

A conditional integration typically has multiple states:

| State | Meaning | Appropriate UI |
| --- | --- | --- |
| Missing annotation | Entity has not declared a link | Hide card or show configuration guidance |
| Loading | Checking capability / fetching data | Progress indicator or skeleton |
| Available + has data | Integration is ready | Render card/tab |
| Available + no data | Integration works but no records exist | Empty State |
| Unavailable | Backend/plugin/datasource not ready | Temporary message, contact owner guidance |
| Error | Request failed or invalid | Error panel and retry action |
| Forbidden | User lacks permission | Permission message or hide sensitive content per policy |

Do not treat every error as "missing annotation". If the backend returns 403, the UI must not display an Empty State as if data were unconfigured; that is an access-permission state. If the backend returns 503, users need to know the integrated service is temporarily unavailable.

## 9. Annotations and Permissions Have Different Roles

This is a critical boundary when building Catalog UI:

| Mechanism | Decides | Does It Protect Data? |
| --- | --- | --- |
| Annotation predicate | Whether the entity declares an integration/content | No |
| Kind/spec predicate | What kind or lifecycle the entity has | No |
| Integration capability | Whether the plugin/datasource can serve content | Does not replace authorization |
| Permission Framework | Which actions or resources the user may perform/read | Yes, when backend plugins enforce decisions |
| Backend API authorization | Whether the actual request is allowed to access data | Yes |

For instance, an entity having `github.com/project-slug` does not mean every user can view a private repository. The GitHub backend integration must use valid credentials and appropriate permissions. Likewise, a Kubernetes annotation does not allow every user to view Secrets or Pod logs.

Never use frontend code like:

~~~tsx
if (entity.metadata.annotations?.['acme.org/admin'] === 'true') {
  return <DeleteProductionButton />;
}
~~~

as an authorization mechanism. If you need to conditionally show a Delete button, use the Permission Framework for UX decisions; when the user calls the API, the backend must still check permissions and authorization on the target system.

## 10. Organizing Entity Pages for Multiple Entity Types

Not every entity needs the same layout. You can use `EntitySwitch` to distinguish kinds and conditions:

~~~tsx
import type { Entity } from '@backstage/catalog-model';
import { EntityLayout } from '@backstage/plugin-catalog';
import { EntitySwitch } from '@backstage/plugin-catalog-react';
import {
  EntityTechdocsContent,
  isTechDocsAvailable,
} from '@backstage/plugin-techdocs';

const isComponent = (entity: Entity) =>
  entity.kind.toLocaleLowerCase('en-US') === 'component';

const isApi = (entity: Entity) =>
  entity.kind.toLocaleLowerCase('en-US') === 'api';

export const entityContent = (
  <EntityLayout>
    <EntitySwitch>
      <EntitySwitch.Case if={isComponent}>
        <EntityLayout.Route path="/" title="Overview">
          <ComponentOverview />
        </EntityLayout.Route>
        <EntityLayout.Route path="/dependencies" title="Dependencies">
          <ComponentDependencies />
        </EntityLayout.Route>
      </EntitySwitch.Case>

      <EntitySwitch.Case if={isApi}>
        <EntityLayout.Route path="/" title="Overview">
          <ApiOverview />
        </EntityLayout.Route>
        <EntityLayout.Route path="/definition" title="Definition">
          <ApiDefinition />
        </EntityLayout.Route>
      </EntitySwitch.Case>
    </EntitySwitch>

    <EntitySwitch>
      <EntitySwitch.Case if={isTechDocsAvailable}>
        <EntityLayout.Route path="/docs" title="Docs">
          <EntityTechdocsContent />
        </EntityLayout.Route>
      </EntitySwitch.Case>
    </EntitySwitch>
  </EntityLayout>
);
~~~

The example illustrates conditional structure by kind and TechDocs. `ComponentOverview`, `ApiOverview`, `ApiDefinition`, and `ComponentDependencies` are app components that need to be implemented or replaced by real components/plugins. Imports and route placement must be verified against the `@backstage/plugin-catalog` version in use.

### 10.1. Organizing Tabs by Capability

A Component page might include:

| Tab/Card | Suggested Condition |
| --- | --- |
| Overview | All Components |
| Docs | TechDocs predicate returns true |
| Repository | Has `github.com/project-slug` |
| Kubernetes | Has Kubernetes identifier and supporting plugin |
| CI/CD | Has pipeline identifier and configured CI plugin |
| Observability | Has dashboard ID and dashboard capability |
| API | Has `providesApi` or `consumesApi` relations |

Prefer built-in components from Backstage and official plugins when they meet your needs. Write custom predicates and cards only when your organization has specialized metadata or workflows.

## 11. Designing Custom Annotations for Your Organization

When internal integrations lack standard annotations, you can define custom conventions. Example:

~~~yaml
metadata:
  annotations:
    acme.org/observability-dashboard: payments-prod
    acme.org/ci-pipeline: payments-service-main
    acme.org/runbook-ref: docs://payments/runbook
~~~

A good convention needs:

- A prefix controlled by your organization, such as `acme.org/`.
- Functional key naming, not tightly coupled to React component names.
- Defined value types and formats.
- Identification of which producers are allowed to write the annotation.
- Identification of which consumers/plugins read the annotation.
- Defined behavior when the annotation is missing, malformed, or points to a non-existent resource.
- No storage of credentials, tokens, passwords, sensitive personal information, or secrets.

If an annotation contains a URL, never render arbitrary URLs inside an iframe or make blind backend calls to them. Validate scheme, hostname, and allowlists to prevent open redirects, SSRF, and malicious content. For dashboards, it is generally safer to store an ID/slug and have the backend map it to a URL from trusted configuration.

### 11.1. Validating Annotation Data

You can validate formats directly in your pipeline or in a custom entity processor. Example:

~~~ts
function getDashboardId(entity: Entity): string | undefined {
  const value =
    entity.metadata.annotations?.['acme.org/observability-dashboard'];

  if (!value || !/^[a-z0-9][a-z0-9-]{0,62}$/.test(value)) {
    return undefined;
  }

  return value;
}
~~~

This example accepts only lowercase slugs with letters, digits, and hyphens. Actual rules must match the dashboard system's IDs. If a value is invalid, do not generate arbitrary links; show an invalid configuration status and log appropriately on the backend.

## 12. Testing Visibility Conditions

Every predicate should have tests covering presence and absence of metadata:

~~~ts
describe('hasGithubProject', () => {
  it('returns true when the GitHub project annotation exists', () => {
    const entity = {
      apiVersion: 'backstage.io/v1alpha1',
      kind: 'Component',
      metadata: {
        name: 'payment-service',
        annotations: {
          'github.com/project-slug': 'acme/payment-service',
        },
      },
    };

    expect(hasGithubProject(entity)).toBe(true);
  });

  it('returns false when the annotation is missing', () => {
    const entity = {
      apiVersion: 'backstage.io/v1alpha1',
      kind: 'Component',
      metadata: { name: 'payment-service' },
    };

    expect(hasGithubProject(entity)).toBe(false);
  });
});
~~~

Beyond predicates, test:

1. Entity has a valid annotation, but the backend integration is unconfigured.
2. Annotation exists, but the external resource has been deleted.
3. Backend integration returns 401/403/429/503.
4. Users with and without permission to access the resource.
5. Entity has a malformed annotation or a hostname outside the allowlist.
6. A different entity kind accidentally carries an annotation with the same name.
7. An entity's annotations are updated after it already appears in the Catalog.

Predicate tests only prove visibility logic. Integration tests or API tests are needed to prove backend plugins and permissions operate correctly.

## 13. Troubleshooting

| Symptom | Common Cause | How to Resolve |
| --- | --- | --- |
| Docs tab does not appear | Missing `backstage.io/techdocs-ref` or predicate rejects entity | Check annotation and TechDocs helper |
| GitHub tab appears but fails to load data | Missing integration/token or wrong repository slug | Check GitHub integration and API permissions |
| Kubernetes tab is empty | Wrong identifier/namespace/selector or backend cannot reach cluster | Check annotations, cluster config, and RBAC |
| Card hidden despite annotation present | Misspelled key, predicate checks wrong kind or value | Log entity metadata in dev and test the predicate |
| Tab appears despite broken integration | Predicate only checks annotation | Add capability/readiness state and error handling |
| UI displays sensitive data | Relying on annotations instead of permissions | Enforce authorization in backend and target systems |
| Link opens unexpected host | Unvalidated annotation URL rendered | Use IDs/slugs, host allowlists, and scheme validation |
| UI flickers on load | Loading state unmanaged | Show skeleton/loading state or defer rendering |
| All errors turn into Empty State | Merging 403/503 with missing-data cases | Distinguish forbidden, unavailable, error, and empty |

## 14. Design Principles for DEVOPS_BACKSTAGE

1. **Use documented annotations:** prefer standard plugin keys; custom annotations must have conventions and an owner.
2. **Simple, named predicates:** every visibility condition should be readable and testable.
3. **Render only relevant content:** do not create empty tabs for integrations an entity does not use.
4. **Separate metadata from capability:** annotations declare entity links; the backend verifies whether plugins and datasources are genuinely ready.
5. **Handle all states thoroughly:** loading, empty, unavailable, error, and forbidden must be distinct.
6. **Do not treat annotations as permissions:** UI gating serves UX only; backend APIs must enforce permissions.
7. **Never place secrets in metadata:** annotations/labels may appear in Catalog APIs and the UI.
8. **Validate URLs and identifiers:** prevent open redirects, SSRF, and out-of-scope resource queries.
9. **Reuse official plugins:** use built-in predicates/cards before writing custom integration UIs.
10. **Test across entity types:** Components, APIs, Systems, Groups, and entities with incomplete metadata.

## 15. Guided Hands-on Exercise

Customize the entity page for a `payment-service` Component in DEVOPS_BACKSTAGE:

1. Add `backstage.io/techdocs-ref: dir:.` to declare TechDocs.
2. Add `github.com/project-slug: acme/payment-service` to link the repository.
3. Add Kubernetes annotations matching the running workload.
4. Use `isTechDocsAvailable` so the Docs tab appears only when the entity has TechDocs.
5. Write the `hasGithubProject` predicate and show the Repository tab only when the slug is present.
6. Write a Kubernetes predicate and handle the case where the annotation exists but the backend is not connected to a cluster yet.
7. Create a custom annotation `acme.org/observability-dashboard` and validate the ID format.
8. Create a capability endpoint for the Observability plugin; show the dashboard in the UI only when the entity has an ID and capability is enabled.
9. Verify loading, empty, error, unavailable, and forbidden states.
10. Call the backend API directly as an unauthorized user to verify that annotations do not grant access.
11. Write unit tests for predicates and integration tests for the API/plugin.

**Expected outcome:** learners can design flexible Entity Pages, use annotations and capabilities to decide relevant content, leverage EntitySwitch/predicates, and maintain the proper boundary between UI visibility and data protection.

## References

- [Backstage – Customizing the Entity Page](https://backstage.io/docs/features/software-catalog/catalog-customization/)
- [Backstage – Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage – Entity References and Metadata](https://backstage.io/docs/features/software-catalog/references/)
- [Backstage – TechDocs: Add to Entity Page](https://backstage.io/docs/features/techdocs/adding-techdocs-to-the-entity-page/)
- [Backstage – Kubernetes Plugin](https://backstage.io/docs/features/kubernetes/)
- [Backstage – GitHub Integration](https://backstage.io/docs/integrations/github/locations/)
- [Backstage – Frontend Authorization](https://backstage.io/docs/permissions/frontend-integration/)
