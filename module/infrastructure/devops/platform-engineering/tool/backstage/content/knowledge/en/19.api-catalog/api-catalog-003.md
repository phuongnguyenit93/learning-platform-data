# Managing Inline Definitions or Definitions Read from Referenced Sources

## 1. API Definitions in the Software Catalog

In the **DEVOPS_BACKSTAGE** module, the API Catalog helps developers discover the communication contracts that services provide or consume. Backstage models an API as a separate entity of kind `API`. This entity contains metadata to identify and govern the API, along with the `spec.definition` field holding the contract content in a machine-readable format.

An API definition can be stored inline inside `catalog-info.yaml` or read from a referenced file/URL. Both approaches produce an API entity in the Catalog; the difference lies in where the owning team maintains the content and how the Catalog ingests it.

For example, a payment service might expose an OpenAPI contract. The Platform team can:

- Embed the entire OpenAPI document in `spec.definition`.
- Have `catalog-info.yaml` reference `spec/openapi.yaml` in the same repository.
- Use the `$openapi` placeholder so the Catalog ingests the document and resolves nested `$ref` references.
- Read a contract from an external URL if the backend is permitted to access that source.

This lesson explains the structure of an API entity, how to manage inline definitions versus external references, the `$text`, `$json`, `$yaml`, `$openapi`, and `$asyncapi` placeholders, how to configure read permissions for referenced sources, contract validation, and troubleshooting when an API definition fails to load or render properly.

## 2. The API Entity and the Role of spec.definition

`API` is one of the core entities of the Backstage System Model. An API describes the communication boundary between Components. One Component can provide an API for another Component to consume.

Main fields of an API entity:

| Field | Required | Meaning |
| --- | --- | --- |
| apiVersion | Yes | Entity format version, usually backstage.io/v1alpha1 |
| kind | Yes | Must be API |
| metadata.name | Yes | Identifying name of the API within the namespace |
| metadata.namespace | No | Namespace, typically defaults to default |
| metadata.description | No | API description |
| spec.type | Yes | Contract type such as openapi, asyncapi, graphql, grpc |
| spec.lifecycle | Yes | Lifecycle stage such as experimental, production, deprecated |
| spec.owner | Yes | EntityRef of the responsible group/person |
| spec.system | No | System to which the API belongs |
| spec.definition | Yes | Contract content as a string |

Minimal API entity example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
  namespace: default
  description: API for managing payments
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-payments
  system: payment-platform
  definition: |
    openapi: 3.0.3
    info:
      title: Payments API
      version: 1.4.0
    servers:
      - url: https://api.acme.example/payments/v1
    paths: {}
~~~

`spec.definition` holds the API definition content according to the format declared in `spec.type`. It is a string containing OpenAPI, AsyncAPI, GraphQL SDL, Protobuf, or another format per organizational convention.

The Catalog entity's `apiVersion` is not the API contract version. For example:

- `apiVersion: backstage.io/v1alpha1` is the schema version of the API entity in Backstage.
- `info.version: 1.4.0` inside the OpenAPI document is the version of the API contract.

Do not use these two versions interchangeably.

### 2.1. APIs and Relationships with Components

A Component declares the APIs it provides or consumes via `spec.providesApis` and `spec.consumesApis`.

Example of a payment service providing Payments API:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-service
spec:
  type: service
  lifecycle: production
  owner: group:default/team-payments
  providesApis:
    - api:default/payments-api
~~~

Another service can declare the APIs it consumes:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-service
spec:
  type: service
  lifecycle: production
  owner: group:default/team-checkout
  consumesApis:
    - api:default/payments-api
~~~

These references create relationships between Components and APIs in the Catalog graph. As a result, users can find an API, see its owner, identify the providing service, and discover which services consume it.

## 3. Choosing Where to Store the API Definition

There are two common management approaches.

### 3.1. Embedding Directly in catalog-info.yaml

The definition is placed directly inside `spec.definition` using a YAML block scalar:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: inventory-api
  description: Inventory lookup API
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-inventory
  definition: |
    openapi: 3.0.3
    info:
      title: Inventory API
      version: 1.0.0
    servers:
      - url: https://api.acme.example/inventory/v1
    paths:
      /items/{itemId}:
        get:
          summary: Get inventory details
          parameters:
            - name: itemId
              in: path
              required: true
              schema:
                type: string
          responses:
            '200':
              description: Inventory details
~~~

Advantages:

- One file contains both Catalog metadata and the API contract.
- Easy to read, review, and update within a single pull request.
- No need to handle referenced files or configure read permissions for other hosts.
- Well-suited for small APIs with short contracts and minimal schema reuse.

Limitations:

- `catalog-info.yaml` can become very long.
- Difficult to share schemas or component definitions across multiple APIs.
- Contract changes and Catalog metadata changes always reside in the same file.
- For large contracts, diff reviews and managing multiple versions become cumbersome.

### 3.2. Reading the Definition from a Referenced File

Place the contract in a separate file, such as `spec/openapi.yaml`, and reference it from `catalog-info.yaml`.

Repository structure:

~~~text
payment-service/
├── catalog-info.yaml
├── spec/
│   ├── openapi.yaml
│   └── components/
│       └── schemas.yaml
└── src/
    └── ...
~~~

`catalog-info.yaml`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
  description: API for managing payments
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-payments
  definition:
    $text: ./spec/openapi.yaml
~~~

Advantages:

- The contract resides in a dedicated file, allowing OpenAPI/AsyncAPI tooling to operate on it directly.
- The API team can organize schemas, examples, and fragments in their own structure.
- `catalog-info.yaml` stays concise, focused on Catalog metadata and relationships.
- Easy to reuse the contract file in CI, code generation, or external documentation outside Backstage.

Limitations:

- The Catalog must be able to read the referenced file.
- Relative paths must match the location of `catalog-info.yaml`.
- Additional resolvers may be needed if the contract contains nested `$ref` entries.
- Read permissions must be controlled when the source lies outside configured integrations.

### 3.3. Comparing the Two Approaches

| Criterion | Inline definition | External reference |
| --- | --- | --- |
| Number of files | Single Catalog file | Catalog file and contract file |
| Descriptor size | Can be large | Usually small |
| Change review | Metadata and contract share one diff | Contract has its own diff |
| Schema reuse | Harder | Easy to split files and reuse |
| CI contract linting | May require extracting content | Runs directly on the source file |
| Nested `$ref` | Can embed a pre-bundled definition | Can use a specialized resolver |
| Read permissions | Follows the descriptor's location | Needs access to referenced sources |
| Best suited for | Small, simple APIs | Large contracts, multiple schemas, or standalone tooling |

For DEVOPS_BACKSTAGE, store API contracts near source code and use file references for large documents. Inline remains appropriate when definitions are short and have few shared components.

## 4. Catalog Descriptor Placeholder Mechanism

Catalog descriptors support placeholders to load content from other files:

| Placeholder | Handling | Result Type |
| --- | --- | --- |
| $text | Reads the entire file as plain text | String |
| $json | Parses the file content as JSON | JSON object/array |
| $yaml | Parses the file content as YAML | YAML object/array |

These placeholders are a substitution mechanism of the Catalog descriptor format. They are not standard YAML syntax and are processed by the Catalog during entity ingestion/processing.

### 4.1. $text: Embedding a File as a String

This is the standard way to read OpenAPI, AsyncAPI, GraphQL SDL, or Protobuf into `spec.definition`.

~~~yaml
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-payments
  definition:
    $text: ./spec/openapi.yaml
~~~

`$text` reads the file content and inserts it verbatim into `spec.definition` as a string. It does not parse OpenAPI and does not resolve `$ref` pointers inside the content.

If the file is JSON, you can still use `$text` to insert the full JSON into `spec.definition`, since OpenAPI supports both YAML and JSON definitions.

### 4.2. $json: Parsing a JSON File into an Object

For example, a descriptor can load JSON data into a field expecting an object:

~~~yaml
metadata:
  links:
    $json: ./metadata/links.json
~~~

Suppose `metadata/links.json` contains an array of links:

~~~json
[
  {
    "url": "https://admin.acme.example/payments",
    "title": "Payments administration"
  }
]
~~~

After processing, the JSON content is substituted as the corresponding array in `metadata.links`.

`spec.definition` on an API entity requires a string. Therefore, do not use `$json` directly to put an OpenAPI JSON object into `spec.definition`; use `$text` to preserve the document as a string.

### 4.3. $yaml: Parsing a YAML File into an Object

Example:

~~~yaml
metadata:
  links:
    $yaml: ./metadata/links.yaml
~~~

`$yaml` parses the YAML file into a data structure and substitutes it at the placeholder location. For example, `metadata/links.yaml` might contain a list of links:

~~~yaml
- url: https://admin.acme.example/payments
  title: Payments administration
- url: https://status.acme.example/payments
  title: Payments status
~~~

Like `$json`, this is not suitable for `spec.definition`, which expects a string.

### 4.4. Relative Path Rules

Relative paths are resolved relative to the directory containing the `catalog-info.yaml` file where the placeholder appears.

Example:

~~~text
repo/
├── services/
│   └── payments/
│       ├── catalog-info.yaml
│       └── spec/
│           └── openapi.yaml
└── shared/
    └── common.yaml
~~~

In `services/payments/catalog-info.yaml`:

~~~yaml
spec:
  definition:
    $text: ./spec/openapi.yaml
~~~

The Catalog looks for `services/payments/spec/openapi.yaml`, not relative to the backend process working directory or `packages/backend`.

If you need to point to `shared/common.yaml`, calculate the path from the directory containing `catalog-info.yaml`, such as `../../shared/common.yaml`. For OpenAPI contracts with `$ref`, `$ref` paths belong to the OpenAPI document's resolution context; keep referenced files structured so the OpenAPI resolver can access them and test them through the Catalog.

## 5. When to Use $openapi and $asyncapi?

`$text` only reads file contents into a string. For OpenAPI or AsyncAPI documents that rely on multiple `$ref` references, you can use a dedicated module:

`@backstage/plugin-catalog-backend-module-openapi`

This module registers placeholder resolvers for `$openapi` and `$asyncapi`, enabling the Catalog to resolve and bundle nested `$ref` pointers during schema processing.

### 5.1. Installing the Module

From the Backstage root directory:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-openapi
~~~

Register the module in `packages/backend/src/index.ts`:

~~~ts
backend.add(import('@backstage/plugin-catalog-backend-module-openapi'));
~~~

Then restart the backend so the module is loaded.

### 5.2. Using $openapi

In `catalog-info.yaml`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
  description: API for managing payments
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-payments
  definition:
    $openapi: ./spec/openapi.yaml
~~~

Example `spec/openapi.yaml`:

~~~yaml
openapi: 3.0.3
info:
  title: Payments API
  version: 1.4.0
servers:
  - url: https://api.acme.example/payments/v1
paths:
  /payments:
    post:
      summary: Create payment transaction
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: ./components/schemas.yaml#/PaymentRequest
      responses:
        '201':
          description: Transaction created
          content:
            application/json:
              schema:
                $ref: ./components/schemas.yaml#/Payment
~~~

File `spec/components/schemas.yaml`:

~~~yaml
PaymentRequest:
  type: object
  required:
    - amount
    - currency
  properties:
    amount:
      type: number
      minimum: 0
    currency:
      type: string
      minLength: 3
      maxLength: 3
Payment:
  allOf:
    - $ref: '#/PaymentRequest'
    - type: object
      required:
        - id
      properties:
        id:
          type: string
~~~

With the resolver registered, the Catalog can resolve `$ref` pointers and bundle the contents into a processed API definition. This helps when the API Docs viewer or downstream tools need to read a complete, self-contained document.

### 5.3. Using $asyncapi

For event-driven APIs, set `spec.type` to `asyncapi` and use the corresponding placeholder:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payment-events
  description: Payment events
spec:
  type: asyncapi
  lifecycle: production
  owner: group:default/team-payments
  definition:
    $asyncapi: ./spec/asyncapi.yaml
~~~

Use `$openapi` only for OpenAPI and `$asyncapi` only for AsyncAPI. Both resolvers come from the extension module; they are not available automatically just because the Catalog supports `$text`.

### 5.4. Choosing the Right Placeholder

| Scenario | Approach |
| --- | --- |
| Simple OpenAPI document without external `$ref` | `$text` or `$openapi` |
| OpenAPI split across multiple schema files requiring `$ref` bundling | `$openapi` |
| AsyncAPI split across multiple files requiring `$ref` bundling | `$asyncapi` |
| GraphQL SDL in a `.graphql` file | `$text` |
| Protobuf `.proto` | `$text` |
| Loading a JSON object into metadata | `$json` |
| Loading a YAML object into metadata | `$yaml` |
| Short definition, no separate file needed | Inline `definition:` |

Do not choose `$json`/`$yaml` simply because the source file ends in `.json`/`.yaml`. Choose the placeholder based on the data type required by the target field.

## 6. Referencing External Sources

Placeholders can read files from a configured integration using an absolute URL, or from URLs outside standard integrations if explicitly permitted by the backend.

Example referencing a contract from a separate host:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: partner-api
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-integrations
  definition:
    $text: https://contracts.acme.example/partner/openapi.yaml
~~~

The backend must be allowed to read that host. Configure the allowlist in `app-config.yaml`:

~~~yaml
backend:
  reading:
    allow:
      - host: contracts.example.com
        paths:
          - /partner/
~~~

You can add multiple hosts or restrict paths. Only add the domains and paths actually needed; avoid opening read permissions to all hosts without a clear requirement.

### 6.1. Integrations and Read Permissions

For GitHub, GitLab, or Bitbucket, the Catalog uses the corresponding integration to read files. Check:

- Is the integration configured in the backend?
- Do the backend credentials have permission to read the repository?
- Does the URL point to the right file and branch/tag?
- Does the file exist at the revision the Catalog is reading?
- Is the host/path blocked by `backend.reading.allow`?

If the source lives in a private repository, a URL might be reachable in a user's browser while the backend still fails to read it due to missing integration credentials or permissions.

### 6.2. Do Not Use type: file to Test Placeholders

Catalog configuration includes a `type: file` location for the local filesystem. This location type is intended for local development, testing, or sample data; it should not be used as a production data source.

Specifically, the Catalog does not support `$text`, `$json`, or `$yaml` placeholders in `type: file` locations. If you need to test placeholder behavior, use a URL location through an integration or configure it to match a real source.

## 7. How the Catalog Processes API Definitions

The flow from source file to API entity can be visualized as follows:

~~~mermaid
flowchart TD
    SRC["catalog-info.yaml<br/>API entity"] --> ING["Catalog ingestion"]
    ING --> READ["Read descriptor and referenced file"]
    READ --> SUB["Resolve $text / $json / $yaml<br/>or $openapi / $asyncapi"]
    SUB --> VAL["Policy and processor validation"]
    VAL --> ST["Entity processing and stitching"]
    ST --> API["Final API entity in Catalog"]
    API --> UI["API Catalog / API Docs viewer"]
~~~

Key steps:

1. The location/provider feeds the raw descriptor into the Catalog.
2. The Catalog reads the descriptor file and loads referenced content via the URL reader/integration.
3. The placeholder resolver replaces the reference with a string or parsed data structure.
4. The Catalog applies policies and processors to validate and process metadata and relations.
5. The processed entity is stitched into the final entity and exposed via the Catalog API.
6. The API Docs plugin reads `spec.type` and `spec.definition` to select the appropriate viewer.

Thus, external references are a way to organize input sources. The final API entity returned by the Catalog contains the resolved `spec.definition` content, not merely an unread path.

If the referenced file is deleted, unreadable, or fails to parse, the Catalog may emit a processing error. The API entity may retain its previously successfully processed version while the new error is surfaced for the owner to investigate; never assume every source file change immediately produces a valid updated entity.

## 8. API Definitions and API Docs Viewers

`spec.type` tells Backstage and plugins how to interpret the contract. The Catalog accepts string types; the organization must standardize a taxonomy so APIs are not classified arbitrarily.

Common values:

| spec.type | Content |
| --- | --- |
| openapi | OpenAPI/Swagger 2 or 3 |
| asyncapi | AsyncAPI 2 or 3 |
| graphql | GraphQL schema |
| grpc | Protocol Buffers/gRPC IDL |
| Custom value | Internal format requiring conventions and a custom renderer for specialized UI |

By default, the API Docs plugin includes viewers for OpenAPI 2/3, AsyncAPI 2/3, and GraphQL. Other formats may appear as plain text. You can extend support with a custom API definition renderer through `apiDocsConfigRef` and `defaultDefinitionWidgets`.

For instance, if an organization uses `spec.type: grpc` to describe protobuf, the Catalog still stores the API entity, but displaying services, messages, and RPC methods in a structured Protobuf UI requires building a custom renderer or integrating a dedicated tool.

### 8.1. Enabling API Docs in the Frontend

In Backstage apps using extension configuration, API Docs provides entity content and cards:

~~~yaml
app:
  extensions:
    - entity-content:api-docs/definition
    - entity-content:api-docs/apis
    - entity-card:api-docs/providing-components:
        config:
          filter:
            kind: api
    - entity-card:api-docs/consuming-components:
        config:
          filter:
            kind: api
~~~

Exact extensions can vary depending on the frontend system and plugin version. If your app uses legacy configuration, inspect the README/API of the installed `@backstage/plugin-api-docs` package before adding configuration.

### 8.2. Declaring the API Base URL

OpenAPI/AsyncAPI definitions should declare the real endpoint in the contract:

OpenAPI 3:

~~~yaml
servers:
  - url: https://api.acme.example/payments/v1
~~~

Swagger/OpenAPI 2:

~~~yaml
swagger: '2.0'
host: api.acme.example
basePath: /payments/v1
schemes:
  - https
~~~

AsyncAPI:

~~~yaml
servers:
  production:
    host: events.acme.example
    protocol: kafka
~~~

Without an appropriate base URL, some widgets may fall back to Backstage's base URL. This causes Try It Out or example requests to target the portal instead of the API service.

## 9. Repository Organization and Source of Truth Management

With external references, clearly establish which file is the canonical source and who is responsible for maintaining it.

A suggested layout:

~~~text
payment-service/
├── catalog-info.yaml
├── api/
│   ├── openapi.yaml
│   ├── asyncapi.yaml
│   └── components/
│       ├── payment.yaml
│       └── error.yaml
├── src/
└── .github/
    └── workflows/
        └── validate-api-contract.yml
~~~

Conventions:

- `catalog-info.yaml` contains the API entity, owner, lifecycle, system, and contract path.
- API definitions live in `api/` or `spec/`.
- Shared schemas are placed in `components/`.
- All contract changes go through pull requests and code reviews by the API owner.
- CI validates source files before merging.
- Catalog locations track the specific branch/tag/revision published by the organization.

### 9.1. Same Repository or Separate Repository?

| Pattern | When Appropriate | Notes |
| --- | --- | --- |
| Contract beside `catalog-info.yaml` | Service owns and releases the API | Easy to keep code, descriptor, and contract in sync |
| Contract in `api/` within same repository | Multiple schema files, examples, and generated docs | Use relative references to avoid external host dependencies |
| Contract in a central repository | API governed by an architecture/API governance team | Must clearly define owners and read permissions |
| Contract in an artifact registry | Contract published on an independent release cadence | Should reference immutable versions/tags |
| Contract from vendor/partner URL | Externally managed API | Must control allowlists, availability, and unexpected changes |

### 9.2. Pinning Referenced Sources

If using an absolute URL to raw Git content, avoid pointing to mutable branches like `main` when reproducible releases are required. You can reference a tag or commit:

~~~yaml
spec:
  definition:
    $text: https://raw.githubusercontent.com/acme/api-contracts/v1.4.0/payments/openapi.yaml
~~~

Tags should be protected by the repository's release workflow. When the contract changes, publish a new version/tag rather than mutating the contents of an already published release.

The `raw.githubusercontent.com` example assumes the backend already has permission to read that host via an integration or `backend.reading.allow`, along with appropriate network access.

With relative references in the same repository, the Catalog reads files at whichever location revision is being tracked. Ensure descriptors and contracts are committed in sync.

## 10. Managing API Versions and Lifecycles

APIs involve multiple version layers that need to be distinguished:

| Version | Example | Meaning |
| --- | --- | --- |
| Catalog entity API version | backstage.io/v1alpha1 | Schema of the API entity in the Catalog |
| Contract version | info.version: 1.4.0 | Version published inside OpenAPI/AsyncAPI |
| Endpoint version | /payments/v1 | Version in the URL or protocol path |
| Source release | Git tag v1.4.0 | Revision containing the API definition |

These versions may relate to one another, but they do not automatically match. For example, contract version `1.4.0` may be served at endpoint `/v1`, while the Catalog entity still uses `backstage.io/v1alpha1`.

`spec.lifecycle` expresses the API lifecycle in the Catalog:

- `experimental`: API under experimentation, subject to frequent changes.
- `production`: API actively maintained and ready for use.
- `deprecated`: API reaching end-of-life and subject to removal.

The Catalog accepts lifecycle values defined by the organization; standardize the taxonomy and change policy across teams.

When releasing a new contract version:

1. Update the API definition in the source of truth.
2. Run validation and compatibility checks.
3. Document the changelog and breaking changes.
4. Update the contract version.
5. Review API entity metadata and owner.
6. Merge or publish the source revision.
7. Wait for the Catalog to process the new location and verify the API Docs viewer.
8. Update lifecycle/deprecation policies if the older version is being retired.

If two API contracts with independent lifecycles must be maintained in parallel, consider creating separate API entities for each contract/version rather than overwriting the content of a single entity.

## 11. Validating API Definition Quality

An API definition must be valid under its declared format and contain enough information for consumers to understand how to use it.

### 11.1. Validating API Entity Structure

- [ ] `apiVersion` is the proper schema version.
- [ ] `kind` equals `API`.
- [ ] `metadata.name` is valid and unique within the namespace.
- [ ] `spec.type` is in the organizational taxonomy.
- [ ] `spec.lifecycle` is declared.
- [ ] `spec.owner` points to an existing Group/User in the Catalog.
- [ ] `spec.definition` resolves to a string after placeholder substitution.
- [ ] `spec.system` is declared if the API belongs to a System.

### 11.2. Validating OpenAPI

- [ ] Valid `openapi` or `swagger` version is present.
- [ ] `info.title` and `info.version` are present.
- [ ] `servers` (OpenAPI 3) or `host`/`basePath`/`schemes` (Swagger 2) are present.
- [ ] Paths, methods, parameters, and responses have valid schemas.
- [ ] `$ref` entries point to existing and accessible files.
- [ ] Security schemes and authentication requirements are described.
- [ ] No real credentials appear in examples or default values.

### 11.3. Validating AsyncAPI/GraphQL/gRPC

- AsyncAPI must declare version, info, servers, and channels matching the specification.
- GraphQL SDL must parse cleanly and define required types/queries/mutations.
- Protobuf must validate packages, messages, services, imports, and compatible compiler/runtime versions.
- For types without a built-in viewer, verify plain-text rendering or a custom renderer.

### 11.4. Validating in CI

You can run linting/validation before merging:

~~~bash
# OpenAPI
npx @redocly/cli lint api/openapi.yaml

# AsyncAPI
npx @asyncapi/cli validate api/asyncapi.yaml
~~~

CLI versions should be pinned in the project or CI image for reproducible results. For OpenAPI specs using multiple `$ref` entries, CI should also verify that all referenced files exist and can be bundled.

## 12. Troubleshooting

| Symptom | Common Cause | How to Check and Fix |
| --- | --- | --- |
| API entity does not appear | Descriptor not ingested or processing error | Check Catalog location, entity status, and backend logs |
| spec.definition is not a string | Used `$json` or `$yaml` directly in the definition field | Use inline block scalar, `$text`, `$openapi`, or `$asyncapi` appropriately |
| Referenced file not found | Relative path miscalculated from the directory of `catalog-info.yaml` | Check repository layout and fix the path |
| Backend cannot read external URL | Host/path not in allowlist | Add minimal necessary `backend.reading.allow` entry |
| Cannot read private Git URL | Integration missing credentials or repository permissions | Check Git integration and backend read permissions |
| `$text` loads file but viewer errors on `$ref` | `$text` does not resolve nested OpenAPI references | Use `$openapi` and register the OpenAPI module |
| `$openapi` does not work | `catalog-backend-module-openapi` not installed/loaded | Check package and `backend.add(...)` |
| Placeholders do not work with `file` location | Using Catalog `type: file` | Use URL location/integration for placeholders |
| API Docs displays plain text | `spec.type` lacks a built-in viewer | Check type; build a custom renderer if needed |
| Try It Out calls wrong Backstage URL | Missing API base URL in definition | Declare `servers` or `host`/`basePath`/`schemes` |
| Catalog shows stale contract | Location not refreshed or source revision not read | Check branch/tag, refresh location, and inspect processing status |
| Circular or unresolvable `$ref` | Wrong reference, missing file, or circular dependency | Inspect each `$ref`, file structure, and bundle output |
| YAML parse error | Incorrect indentation or invalid block scalar | Validate YAML and check indentation |
| API not linked to Component | Wrong EntityRef in `providesApis`/`consumesApis` | Check API kind, namespace, and name |
| Owner not displayed | `spec.owner` does not point to a valid entity | Check Group/User in the Catalog |

### 12.1. Checking Source Readability

When the Catalog reports it cannot read a contract:

1. Copy the URL or path used in the placeholder.
2. Determine whether the descriptor is loaded from a URL location or `type: file`.
3. If it is a relative path, recalculate it from the directory containing `catalog-info.yaml`.
4. If it is an absolute URL, inspect integrations and `backend.reading.allow`.
5. Verify backend credentials have read access to the repository/host.
6. Confirm the file exists at the exact branch/tag/commit.
7. Read the Catalog processing error to identify which step failed.

Do not test the URL only in a personally logged-in browser; the backend may use different credentials and network routes.

### 12.2. Checking Definition Content

If the API entity exists but the viewer does not render:

1. Verify `spec.type` matches the actual format.
2. Verify `spec.definition` is a valid OpenAPI/AsyncAPI/GraphQL string.
3. Check the API base URL in the contract.
4. Check `$ref` links and test bundling/linting standalone.
5. Check the `@backstage/plugin-api-docs` plugin and viewer extensions.
6. If using a custom format, verify the custom renderer is registered.

## 13. Security Principles When Reading Definitions from Referenced Sources

API contracts typically do not contain secrets, yet having the backend read external files can introduce network and supply-chain risks.

- Restrict hosts and paths in `backend.reading.allow`.
- Prefer files in organization-controlled repositories.
- Do not allow user-supplied arbitrary URLs as definition sources.
- Do not open read permissions to localhost, private networks, or metadata endpoints without specific need and controls.
- Use Git integration credentials with minimum read privileges.
- Pin external sources to immutable tags/commits when auditing is required.
- Review contract changes via pull requests and owner approvals.
- Never embed API keys, passwords, bearer tokens, or private keys in OpenAPI examples.
- Verify `$ref` links do not unexpectedly point to hosts outside the allowlist.
- Monitor Catalog processing errors and changes to referenced sources.

Allowlisting hosts/paths and blocking access to sensitive network ranges helps mitigate Server-Side Request Forgery (SSRF) risks when the Catalog fetches referenced URLs. `backend.reading.allow` is one layer of control over which URLs the backend can read; it does not replace network egress policies, credential management, or contract source review workflows.

## 14. Recommended Workflow for DEVOPS_BACKSTAGE

An API definition management workflow can be implemented as follows:

~~~mermaid
flowchart TD
    A["API owner updates contract"] --> B["Choose inline or file reference"]
    B --> C["Validate YAML / OpenAPI / AsyncAPI"]
    C --> D{"Contract valid?"}
    D -->|No| E["Fix errors and re-run CI"]
    E --> C
    D -->|Yes| F["Pull request review"]
    F --> G["Merge source revision"]
    G --> H["Catalog ingests and resolves placeholders"]
    H --> I{"Processing succeeded?"}
    I -->|No| J["Check path, allowlist, integration, and $ref"]
    J --> H
    I -->|Yes| K["API entity updated"]
    K --> L["API Docs viewer and Component relations"]
    L --> M["Consumers inspect contract"]
~~~

Responsibilities:

| Role | Responsibility |
| --- | --- |
| API owner | Maintain contract, version, and changelog |
| Component owner | Declare provided/consumed APIs |
| Platform Engineering | Configure Catalog, integrations, and placeholder modules |
| API governance | Define taxonomy, lint rules, and compatibility policies |
| Consumer team | Review contracts and inspect integration-impacting changes |

### 14.1. Release Checklist

- [ ] API entity has clear owner and lifecycle.
- [ ] Inline or external reference selected based on contract size and structure.
- [ ] `spec.type` matches the format.
- [ ] `spec.definition` resolves to a valid string.
- [ ] Relative path or absolute URL has been verified.
- [ ] External hosts/paths outside integrations are minimally allowlisted.
- [ ] `$openapi`/`$asyncapi` module is registered if `$ref` bundling is needed.
- [ ] CI contract lint/validation passes.
- [ ] API base URL and server environment are declared.
- [ ] Source revision/tag and contract version are traceable.
- [ ] Component relations use accurate API EntityRefs.
- [ ] API Docs viewer renders the format accurately.
- [ ] Processing errors are resolved before announcing the release.

## 15. Guided Practice Lab

Suppose DEVOPS_BACKSTAGE has `payment-service` providing the Payments API. The OpenAPI contract contains shared schemas in `spec/components/`.

Perform the following:

1. Create API entity `payments-api` with kind `API`, `spec.type: openapi`, owner, and lifecycle.
2. Author a short inline version of `spec.definition` to understand YAML block scalars.
3. Move the full contract to `spec/openapi.yaml`.
4. Replace the inline definition with `$text: ./spec/openapi.yaml` and verify the Catalog reads it.
5. Add a `$ref` to a schema inside `spec/components/`.
6. Install and register `@backstage/plugin-catalog-backend-module-openapi`.
7. Switch the placeholder to `$openapi` and verify nested `$ref` resolution/bundling.
8. Test using `$json` with `spec.definition`, observe the data type mismatch, and explain why `$text` or `$openapi` must be used.
9. Configure `backend.reading.allow` for a test contract host and verify the rejection case when not allowlisted.
10. Declare `servers` with a real API base URL.
11. Link `payment-service` using `providesApis` and another Component using `consumesApis`.
12. Run lint/validation in CI and inspect the API Docs viewer.
13. Update the contract version, changelog, and Catalog source revision.
14. Intentionally break a relative path or `$ref`, then read the processing error and fix it.

**Expected Outcome:** learners can select an appropriate way to store API definitions, manage content inline or via referenced files/URLs, properly distinguish `$text` from `$openapi`/`$asyncapi`, configure source read permissions, and maintain discoverable, verifiable, and traceable API entities in DEVOPS_BACKSTAGE.

## References

- [Backstage – Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage – Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
- [Backstage – System Model](https://backstage.io/docs/features/software-catalog/system-model/)
- [Backstage – API Documentation Plugin](https://backstage.io/api/stable/modules/_backstage_plugin-api-docs.html)
- [Backstage – Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/)
- [Backstage – The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html)
- [AsyncAPI Specification](https://www.asyncapi.com/docs/reference/specification/latest)
