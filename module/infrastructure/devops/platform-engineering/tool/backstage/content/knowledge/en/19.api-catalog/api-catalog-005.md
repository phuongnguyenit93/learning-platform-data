# Displaying API Documentation and Customizing Renderers When Needed

## 1. Purpose of API Documentation in Backstage

An API is a contract that one Component provides for another Component to consume. This contract may describe HTTP endpoints, event channels, GraphQL schemas, or gRPC interfaces. When API links are only kept in repositories or wikis, developers have to locate the right documentation themselves, identify the owner, and verify the version before integrating.

Backstage represents contracts as `kind: API` entities in the Software Catalog. The `@backstage/plugin-api-docs` plugin reads the API entity, selects a renderer based on `spec.type`, and renders the definition on the API page or related Component pages. Users can read operations, request/response schemas, and event messages, and trace the Components providing or consuming the API.

In the **DEVOPS_BACKSTAGE** module, the API Catalog connects the Software Catalog with the developer portal: an API has an owner, lifecycle, System, definition, and relations to Components. This lesson focuses on preparing API entities, rendering definitions with the plugin, and extending renderers when an internal format is not supported out of the box.

## 2. Distinguishing API Entity from API Definition

These concepts serve different roles:

| Component | Content | Example |
| --- | --- | --- |
| **API entity** | Metadata and identifier of the API in the Catalog | `api:default/payments-http` |
| `spec.type` | Contract format type | `openapi`, `asyncapi`, `graphql`, `grpc` |
| `spec.definition` | Machine-readable content describing the contract | OpenAPI YAML, AsyncAPI YAML, GraphQL SDL |
| API Docs renderer | Frontend component presenting the definition | OpenAPI viewer, AsyncAPI viewer, GraphQL schema viewer |
| Component relation | Indicates which services provide/consume the API | `providesApis`, `consumesApis` |

The Catalog manages API entities and metadata. Renderers belong to the frontend plugin. Successful ingestion of an API entity does not guarantee the definition is valid or has a suitable renderer; both the Catalog schema and the formats supported by the renderer must be verified separately.

## 3. Structure of an API Entity in the Software Catalog

An API entity uses `apiVersion: backstage.io/v1alpha1` and `kind: API`. Key fields:

| Field | Required? | Meaning |
| --- | --- | --- |
| `metadata.name` | Yes | Identifying name of the API within the namespace |
| `metadata.description` | No | Short description of the API's purpose |
| `metadata.tags` | No | Labels for categorization/search |
| `spec.type` | Yes | Definition format, e.g., `openapi` |
| `spec.lifecycle` | Yes | `experimental`, `production`, `deprecated`, or organizational taxonomy |
| `spec.owner` | Yes | User/Group responsible for the API |
| `spec.system` | No | System to which the API belongs |
| `spec.definition` | Yes | API contract in the declared format |

Example API entity:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-http
  title: Payments HTTP API
  description: API for creating and querying payment transactions
  tags:
    - payments
    - http
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments-team
  system: system:default/commerce-platform
  definition: |
    openapi: 3.0.3
    info:
      title: Payments API
      version: 1.4.0
    servers:
      - url: https://api.example.com/payments/v1
    paths:
      /payments:
        get:
          summary: List payment transactions
          responses:
            '200':
              description: List of transactions
```

`spec.type` must match the actual format of `spec.definition`. If `openapi` is declared while `definition` is GraphQL SDL, the Catalog may still ingest the entity under the general schema, yet the OpenAPI renderer will fail to parse that content.

## 4. Linking a Definition from a Separate File

For long API definitions, do not embed thousands of lines inside `catalog-info.yaml`. Catalog descriptors support `$text`, `$json`, and `$yaml` placeholders to read content from another file.

Example repository:

```text
payments-api/
├── catalog-info.yaml
└── api/
    └── openapi.yaml
```

Descriptor referencing the file:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-http
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments-team
  definition:
    $text: ./api/openapi.yaml
```

`$text` reads the file content and embeds it as a string in `spec.definition`. `$json` and `$yaml` parse the content into their respective data structures; for text-based API definitions, `$text` is usually the clearest choice.

The Catalog also supports `$openapi` in descriptor configuration to load OpenAPI documents and resolve `$ref` links through Catalog mechanisms. Example:

```yaml
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments-team
  definition:
    $openapi: ./api/openapi.yaml
```

When referencing files or URLs outside configured integrations, the backend may require `backend.reading.allow` to restrict allowed hosts and paths. Only allowlist trusted sources; do not grant arbitrary read access to all hosts. If a definition references external schemas, ensure `$ref` entries are resolved within the pipeline/catalog reader according to your organization's network and auth policies.

## 5. API Formats and Renderers

The Catalog accepts any string for `spec.type`, and organizations can define their own taxonomy. Common types include:

| `spec.type` | Definition Content | Use Case |
| --- | --- | --- |
| `openapi` | OpenAPI 2/3 YAML or JSON | HTTP endpoints, parameters, request/response, and schemas |
| `asyncapi` | AsyncAPI 2/3 | Event-driven APIs, channels, operations, and message payloads |
| `graphql` | GraphQL SDL | Types, queries, mutations, subscriptions, and directives |
| `grpc` | Protocol Buffers | Services, RPC methods, and message types for gRPC |
| Custom type | Organization-defined format | SQL schemas, Avro, event schemas, or internal contracts |

Current `@backstage/plugin-api-docs` documentation documents built-in renderers for OpenAPI 2/3, AsyncAPI 2/3, and GraphQL; other formats are rendered as plain text unless an appropriate renderer is added. The Catalog can accept `grpc` as a valid type, so check your installed plugin version to see whether a gRPC renderer is built-in or requires a custom renderer. Do not assume that Catalog type acceptance implies the frontend already includes a widget.

## 6. What Does `@backstage/plugin-api-docs` Do?

The API Docs plugin extends the Catalog UI with the following components:

| Component | Role |
| --- | --- |
| API Explorer page | Standalone page listing and searching API entities |
| API Definition content/card | Renders `spec.definition` based on `spec.type` |
| Providing Components card | Lists Components providing the viewed API |
| Consuming Components card | Lists Components consuming the viewed API |
| Provided/Consumed APIs cards | Displays APIs that a Component provides or consumes |

The plugin uses data from the Catalog. It does not generate OpenAPI/AsyncAPI definitions from source code, nor does it verify that a running service matches its contract. Definitions must be maintained in repositories or canonical sources, then ingested by the Catalog and rendered by the frontend.

## 7. Installing the Plugin and Enabling Extensions in the New Frontend System

Apps created with `@backstage/create-app` usually include the API Docs plugin. If missing, add the dependency:

```bash
yarn --cwd packages/app add @backstage/plugin-api-docs
```

With the **New Frontend System**, the plugin is discovered automatically via feature discovery once the package is installed. You can enable entity cards and content extensions in `app-config.yaml`:

```yaml
app:
  extensions:
    - entity-card:api-docs/providing-components:
        config:
          filter:
            kind: api
    - entity-card:api-docs/consuming-components:
        config:
          filter:
            kind: api
    - entity-content:api-docs/definition
    - entity-content:api-docs/apis
```

Extension IDs and filters control what content appears on entity pages. Inspect the `README-alpha.md` bundled with your exact plugin version for the complete list of extensions, default states, and supported options. API extensions under `/alpha` may change between releases.

## 8. Integrating in the Old/Classic Frontend System

For apps using the classic frontend, wire the API Explorer route in `packages/app/src/App.tsx`:

```tsx
import { ApiExplorerPage } from '@backstage/plugin-api-docs';

// Inside existing FlatRoutes
<Route path="/api-docs" element={<ApiExplorerPage />} />
```

Then add the Definition tab to the API entity page in `packages/app/src/components/catalog/EntityPage.tsx`:

```tsx
import {
  EntityApiDefinitionCard,
  EntityConsumingComponentsCard,
  EntityProvidingComponentsCard,
} from '@backstage/plugin-api-docs';

const apiPage = (
  <EntityLayout>
    <EntityLayout.Route path="/" title="Overview">
      <Grid container spacing={3}>
        <Grid item xs={12} md={6}>
          <EntityProvidingComponentsCard />
        </Grid>
        <Grid item xs={12} md={6}>
          <EntityConsumingComponentsCard />
        </Grid>
      </Grid>
    </EntityLayout.Route>
    <EntityLayout.Route path="/definition" title="Definition">
      <Grid container spacing={3}>
        <Grid item xs={12}>
          <EntityApiDefinitionCard />
        </Grid>
      </Grid>
    </EntityLayout.Route>
  </EntityLayout>
);
```

Register the layout for `kind: API` using `EntitySwitch`:

```tsx
export const entityPage = (
  <EntitySwitch>
    <EntitySwitch.Case if={isKind('api')} children={apiPage} />
    <EntitySwitch.Case>{defaultEntityPage}</EntitySwitch.Case>
  </EntitySwitch>
);
```

This is a classic frontend example using `EntityLayout`/`EntitySwitch`; do not place this code into the New Frontend System. If your app uses the newer Backstage UI instead of MUI Grid, replace layout wrappers with your available UI primitives.

## 9. How Is a Renderer Selected?

The API Docs plugin reads `apiEntity.spec.type`, then looks up a matching widget in `defaultDefinitionWidgets()`. Each `ApiDefinitionWidget` has key properties:

- `type`: value that must match `spec.type`.
- `title`: format display name.
- `component`: React component receiving the definition as a string and rendering the content.
- `rawLanguage` (if present): language used when displaying the raw definition.

If no widget is found, the plugin may use plain-text rendering or a fallback depending on the version. Therefore, custom renderers should preserve fallback handling for default types so adding a custom type does not break OpenAPI/AsyncAPI/GraphQL viewing.

## 10. Creating a Custom Renderer for an Internal Format

Suppose your organization stores SQL schemas in API entities with `spec.type: sql`. You can provide a renderer via `apiDocsConfigRef` in classic frontend API factories.

```tsx
import { ApiEntity } from '@backstage/catalog-model';
import { createApiFactory } from '@backstage/core-plugin-api';
import {
  ApiDefinitionWidget,
  apiDocsConfigRef,
  defaultDefinitionWidgets,
} from '@backstage/plugin-api-docs';
import { SqlRenderer } from './components/SqlRenderer';

export const apiFactories = [
  createApiFactory({
    api: apiDocsConfigRef,
    deps: {},
    factory: () => {
      const defaults = defaultDefinitionWidgets();

      return {
        getApiDefinitionWidget: (apiEntity: ApiEntity) => {
          if (apiEntity.spec.type === 'sql') {
            return {
              type: 'sql',
              title: 'SQL Schema',
              component: definition => (
                <SqlRenderer definition={definition} />
              ),
            } as ApiDefinitionWidget;
          }

          return defaults.find(widget => widget.type === apiEntity.spec.type);
        },
      };
    },
  }),
];
```

Register `apiFactories` in the list of API factories used by the classic app. `SqlRenderer` is an organization-authored component; it should parse/validate the definition before rendering, handle malformed inputs gracefully, and never render arbitrary raw HTML.

Example API entity using the custom renderer:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: billing-schema
  description: Billing data schema shared across services
spec:
  type: sql
  lifecycle: production
  owner: group:default/data-platform
  definition: |
    CREATE TABLE invoice (
      invoice_id UUID PRIMARY KEY,
      customer_id UUID NOT NULL,
      total_amount DECIMAL(12, 2) NOT NULL
    );
```

`spec.type: sql` is only meaningful once the app registers the corresponding renderer. If the app lacks a matching widget, the definition may simply render as plain text.

## 11. Overriding the Default OpenAPI Renderer

You do not always need to write a renderer from scratch. You can take the default widgets and replace the component for type `openapi`. For instance, restricting the HTTP methods permitted in **Try It Out**:

```tsx
import {
  OpenApiDefinitionWidget,
  apiDocsConfigRef,
  defaultDefinitionWidgets,
} from '@backstage/plugin-api-docs';
import { createApiFactory } from '@backstage/core-plugin-api';

export const apiFactories = [
  createApiFactory({
    api: apiDocsConfigRef,
    deps: {},
    factory: () => {
      const supportedSubmitMethods = ['get', 'post'];
      const widgets = defaultDefinitionWidgets().map(widget => {
        if (widget.type !== 'openapi') {
          return widget;
        }

        return {
          ...widget,
          component: definition => (
            <OpenApiDefinitionWidget
              definition={definition}
              supportedSubmitMethods={supportedSubmitMethods}
            />
          ),
        };
      });

      return {
        getApiDefinitionWidget: (apiEntity: ApiEntity) =>
          widgets.find(widget => widget.type === apiEntity.spec.type),
      };
    },
  }),
];
```

Passing an empty array `supportedSubmitMethods: []` disables Try It Out completely. This is useful when the portal may only display contracts and should not send live requests to APIs.

## 12. Configuring the Base URL for OpenAPI Try It Out

An OpenAPI definition must declare the API base URL in `servers`. Without `servers`, Swagger UI may fall back to `window.location.origin`—the host of the Backstage page—rather than the real API host.

Correct example:

```yaml
openapi: 3.0.3
info:
  title: Payments API
  version: 1.4.0
servers:
  - url: https://api.example.com/payments/v1
paths:
  /payments:
    get:
      summary: List transactions
      responses:
        '200':
          description: Success
```

OpenAPI 2.0 uses `host`, `basePath`, and `schemes`; OpenAPI 3.x uses `servers`. AsyncAPI also uses `servers` to describe corresponding brokers/servers. Never put dummy URLs or localhost in production contracts, as Try It Out and consumers could target the wrong endpoint.

## 13. Controlling Try It Out, OAuth, and Request Interceptors

Try It Out can send live requests to the described API. Before enabling it, determine which users are allowed to invoke it, whether the API has proper CORS headers, whether OAuth is needed, and which HTTP methods are allowed.

Options:

- Render the definition read-only and pass `supportedSubmitMethods: []` to disable Try It Out.
- Allow only read methods such as `get` if the portal does not need data mutations.
- Use OpenAPI `securitySchemes` to describe OAuth2/API security schemes matching the API.
- Use `requestInterceptor` to inject headers only when truly necessary, never embedding a shared admin token in the frontend.
- Register OAuth clients with accurate redirect URIs, grant types, and scopes; check CSP if using the Swagger UI OAuth redirect page.

OpenAPI 3 OAuth2 Authorization Code example:

```yaml
components:
  securitySchemes:
    oauth:
      type: oauth2
      flows:
        authorizationCode:
          authorizationUrl: https://identity.example.com/oauth2/authorize
          tokenUrl: https://identity.example.com/oauth2/token
          scopes:
            payments:read: Read transactions
            payments:write: Create transactions
security:
  - oauth:
      - payments:read
```

The plugin documentation describes adding `oauth2-redirect.html` into `app/public/` when using the OAuth Authorization Code flow in Swagger UI and updating Content Security Policy with the static file's hash. Follow the instructions matching your plugin version; do not loosen CSP broadly or add `unsafe-inline` just to make the OAuth redirect work.

If using `requestInterceptor`, only inject credentials provided by the user/session per a well-designed security flow. Never hardcode API keys, bearer tokens, or shared cookies in the frontend bundle; any user can inspect the source bundle and browser requests.

## 14. Custom Resolvers for External References in AsyncAPI

An AsyncAPI definition can reference external schemas via `$ref`. Under the API Docs plugin's default configuration, external references are not automatically resolved in every scenario. References to an entire external document may show a placeholder; references to fragments inside an external document may fail.

When resolving schemas from an internal registry, you can supply `resolvers` to `AsyncApiDefinitionWidget` via a custom `apiDocsConfigRef` renderer. A resolver defines which schemas/URIs can be read and how to fetch their contents, adding auth headers if the registry requires them.

Before enabling a resolver:

- Only allow approved schema registry schemes/hosts.
- Never fetch arbitrary URLs from definitions without validation, to prevent SSRF from browser/backend contexts.
- Do not place long-lived credentials or broad read privileges in the frontend.
- Set timeouts, enforce response size limits, and handle resolver errors.
- Keep source schemas versioned and change-controlled so API definitions remain reproducible.

If schemas can be bundled into the API definition during CI, publishing a self-contained definition is often simpler than relying on multiple external resolvers when users open the page.

## 15. Displaying Relationships Between APIs and Components

An API entity becomes much more useful when linked to Components in the Catalog. Components declare `providesApis` when providing an API and `consumesApis` when consuming an API.

Example Component providing an API:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api-service
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  providesApis:
    - api:default/payments-http
```

Example Component consuming an API:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-service
spec:
  type: service
  lifecycle: production
  owner: group:default/commerce-team
  consumesApis:
    - api:default/payments-http
```

The Catalog creates `providesApi`/`apiProvidedBy` and `consumesApi`/`apiConsumedBy` relations. API Docs cards display these Components directly on the API page, allowing the API owner to see which consumers could be impacted by contract changes.

## 16. API Explorer, Filtering, and Pagination

The API Explorer page offers a standalone list of API entities outside individual entity pages. Users can search APIs by name, description, type, owner, or tag depending on Catalog/search configuration.

In the classic frontend, `ApiExplorerPage` supports configuring pagination, for example:

```tsx
<Route
  path="/api-docs"
  element={<ApiExplorerPage pagination={{ mode: 'offset', limit: 20 }} />}
/>
```

In the New Frontend System, the API Docs page/extension is managed via plugin discovery and app configuration. Check the extension reference for your plugin version before changing routes or pagination settings.

To keep the API list useful, standardize taxonomies for `spec.type`, lifecycle, and tags. Avoid mixing synonymous values such as `rest`, `REST`, `http-api`, and `open-api` if all represent OpenAPI contracts; a consistent taxonomy makes filters and renderers behave predictably.

## 17. Managing Versions, Lifecycle, and Contract Quality

`spec.lifecycle` reflects the maturity of the API entity in the Catalog. It is metadata to communicate API status; it does not replace contract versions inside the definition or actual versioning policies.

Principles to follow:

- Use explicit contract versions in `info.version` for OpenAPI or the equivalent field in AsyncAPI.
- Keep the API entity name stable for a given logical API; if parallel major versions are needed, establish a clear entity/version naming convention.
- Set `lifecycle: experimental` for APIs without stability guarantees, `production` for maintained APIs, and `deprecated` once a retirement plan is announced.
- Update the definition in the same pull request that modifies service/API implementation.
- Check for breaking changes using lint/diff tools in CI before merging.
- Keep `servers`, authentication schemes, error responses, and examples synchronized with the running API.
- Attach an owner and System so consumers know who to contact and the architectural scope.

The Catalog does not verify whether a runtime service matches its definition. If contract testing is needed, use a dedicated pipeline (e.g., schema linting, compatibility checks, consumer-driven contract tests) and surface status via an appropriate integration/plugin.

## 18. Security and Governance for API Documentation

API definitions can contain server URLs, internal schemas, examples, authentication metadata, and external references. Before publishing:

- Never embed tokens, passwords, private keys, cookies, or real production data in examples.
- Do not include admin/private endpoints in an API definition if Catalog readers are not permitted to know about them.
- Restrict external `$ref` pointers to allowlisted hosts; prevent the backend from reading arbitrary URLs.
- Control `Try It Out` and HTTP methods; disallow write/delete operations if the portal is strictly for reading contracts.
- Never hardcode credentials in `requestInterceptor` or frontend custom renderers.
- Use minimal OAuth scopes and exact redirect URIs when enabling Swagger UI OAuth.
- Custom renderers must escape/sanitize content, validate inputs, and avoid executing arbitrary HTML/JavaScript from definitions.
- Protect API source repositories via owners/reviews/CODEOWNERS and validate definitions in CI.
- Enforce Catalog and API docs read access via the portal's security model; never assume hiding a tab controls data access.

If an API is restricted to a specific group of users, enforce permissions at the data source, Catalog/backend, and target API system. The API Docs renderer is a presentation layer, not an authorization mechanism for live endpoints.

## 19. Troubleshooting Renderers and API Definitions

| Symptom | Possible Cause | How to Check/Fix |
| --- | --- | --- |
| API entity missing from Catalog | Descriptor not ingested or wrong `kind`/location | Check Catalog location, processing errors, and `catalog-info.yaml` |
| Entity appears but Definition is empty | Missing `spec.definition` or placeholder failed to resolve | Check `spec.definition`, `$text`/`$openapi`, and source file |
| OpenAPI renders as plain text | Wrong `spec.type` or widget not registered | Verify `spec.type: openapi`, plugin, and `defaultDefinitionWidgets()` |
| OpenAPI parser error | Invalid definition or wrong OpenAPI version/schema | Validate YAML/JSON with an OpenAPI linter and inspect parser errors |
| Try It Out targets Backstage host | OpenAPI missing `servers` | Add `servers` with the proper API base URL |
| Try It Out hits CORS/errors | API does not permit Backstage origin or auth is misconfigured | Check CORS, OAuth client, scopes, and browser network tab |
| Component missing from Providing Components | Component lacks `providesApis` or API reference is wrong | Check `providesApis` and entity reference |
| Consumer missing | Component lacks `consumesApis` or relation not ingested | Check `consumesApis` and Catalog processing |
| Custom renderer not selected | `apiDocsConfigRef` not registered or type mismatch | Check API factory, `spec.type`, and widget `type` |
| Custom renderer breaks default OpenAPI | Did not fall back to `defaultDefinitionWidgets()` | Preserve fallback for default widgets |
| AsyncAPI `$ref` errors | External refs are not resolved by default | Configure allowlisted resolvers or bundle schemas |
| Renderer ignores config changes | App not reloaded/rebuilt or wrong frontend system used | Identify classic vs. new frontend and check extensions/API factories |

Follow this investigation order: **Catalog entity → `spec.type`/`spec.definition` → source/reference resolution → plugin/version → renderer registration → frontend integration → browser request/CORS/OAuth**. This separates data issues from UI rendering issues and runtime API issues.

## 20. Practice Lab

Integrate API Docs for `payments-http` in a Backstage development environment:

1. Create API entity `api:default/payments-http` with `spec.type: openapi`, lifecycle, owner, and System.
2. Put the OpenAPI definition in `api/openapi.yaml` and reference it with `$text` or `$openapi`.
3. Add `servers` pointing to a test base URL; do not use a production endpoint to test Try It Out.
4. Register the API entity in the Catalog and confirm the definition is ingested.
5. Install or verify `@backstage/plugin-api-docs` is present in the app.
6. If using the New Frontend System, enable `entity-content:api-docs/definition` and required API cards.
7. If using the classic frontend, wire `/api-docs`, the API entity layout, and `EntityApiDefinitionCard`.
8. Create Component `payments-api-service` declaring `providesApis` pointing to the API entity.
9. Create Component `checkout-service` declaring `consumesApis` pointing to the API entity.
10. Open the API page and check the definition along with providing/consuming component lists.
11. Create a `sql` API entity and custom renderer `SqlRenderer`; confirm OpenAPI/AsyncAPI fallbacks still work.
12. Test disabling Try It Out with `supportedSubmitMethods: []` and verify no requests are sent.
13. Intentionally misconfigure `servers` or `$ref` to observe the error, then fix the contract.
14. Run linter/compatibility checks on the definition in CI and document the review workflow.

Verification log table:

| Item | Result to Confirm | Notes |
| --- | --- | --- |
| API entity | Kind, type, lifecycle, owner, and definition valid | ... |
| Definition source | `$text`/`$openapi` reads the right file | ... |
| Built-in renderer | OpenAPI renders properly | ... |
| Entity page | Definition tab/card displays | ... |
| API Explorer | Listing page opens | ... |
| Relations | Providers and consumers appear accurately | ... |
| Custom renderer | Type `sql` renders via custom component | ... |
| Try It Out | Methods/base URL/CORS/auth are controlled | ... |
| Security | No secrets or sensitive endpoints in definition | ... |

## 21. Checklist and Completion Criteria

Before putting the API Catalog and renderers into service, confirm:

- [ ] APIs are modeled as `kind: API` entities with `apiVersion: backstage.io/v1alpha1`.
- [ ] `metadata.name`, `spec.type`, `spec.lifecycle`, `spec.owner`, and `spec.definition` have valid values.
- [ ] `spec.type` matches the actual definition format and a renderer supported by the app.
- [ ] Definitions are managed inline or referenced via `$text`/`$openapi` appropriately.
- [ ] External sources/`$ref` links are restricted through integrations and `backend.reading.allow`.
- [ ] The API Docs plugin is installed and extensions/pages are enabled for the frontend system in use.
- [ ] Classic frontends properly wire `ApiExplorerPage`, `EntityApiDefinitionCard`, and entity layouts.
- [ ] New frontend systems use extension IDs matching the plugin version.
- [ ] Custom renderers are registered via `apiDocsConfigRef` in the appropriate app and retain default fallbacks.
- [ ] OpenAPI definitions declare `servers` accurately so Try It Out does not target the Backstage host.
- [ ] `supportedSubmitMethods` is properly restricted; use `[]` if Try It Out must be disabled.
- [ ] OAuth redirect/CSP/scopes are configured per plugin documentation when OAuth2 is required.
- [ ] AsyncAPI external refs only use controlled resolvers/hosts.
- [ ] Components properly declare `providesApis`/`consumesApis` so API relations appear.
- [ ] API versions, lifecycles, deprecation, and ownership have clear governance conventions.
- [ ] CI validates schemas, lint rules, and compatibility before merging definitions.
- [ ] No tokens, secrets, production data, or sensitive endpoints exist in definitions/examples.
- [ ] Custom renderers handle malformed input, escape content, and never execute arbitrary HTML/JavaScript.

Learners complete the **API Catalog — Displaying API Documentation and Customizing Renderers When Needed** topic when they can create API entities, link definitions, enable the API Docs plugin, display contracts on entity pages, connect APIs with provider/consumer Components, and write custom renderers for custom types. This capability empowers **DEVOPS_BACKSTAGE** to turn API contracts into governed assets with owners, lifecycles, discoverability, and a unified reading experience in the developer portal.

## References

- [Backstage — Descriptor Format: Kind API](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage — API Docs Plugin](https://backstage.io/api/stable/modules/_backstage_plugin-api-docs.html)
- [Backstage — API Docs Plugin README](https://github.com/backstage/backstage/blob/master/plugins/api-docs/README.md)
- [Backstage — API Docs Extension Reference](https://github.com/backstage/backstage/blob/master/plugins/api-docs/README-alpha.md)
- [Backstage — Catalog Configuration and URL Reading](https://backstage.io/docs/features/software-catalog/configuration/)
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html)
- [AsyncAPI Specification](https://www.asyncapi.com/docs/reference/specification/latest)
