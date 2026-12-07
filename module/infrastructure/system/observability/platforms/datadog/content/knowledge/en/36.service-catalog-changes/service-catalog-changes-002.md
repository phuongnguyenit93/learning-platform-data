# Declaring services, systems, APIs, and dependencies using a supported schema

Catalog is useful when, starting from a failing service, operators know which system it belongs to, who is responsible, which API it implements, and which components may be involved. For that to work, entity names, entity kinds, and relationships must carry consistent meaning; readable YAML containing unsupported fields does not yet produce a reliable model.

In current Datadog documentation, Catalog lives inside the Internal Developer Portal and uses Entity Definitions to store metadata. This lesson uses the **schema v3** structure for `service`, `system`, `api`, and the relationships expressed in the public schemas. Before applying it, check which schema, entity kinds, and ingestion channels your organization's Datadog site supports; current documentation notes v3 limitations on corresponding Gov sites. [Entity Model](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/)

The example entities, teams, and URLs below are illustrative data. They do not create services, emit telemetry, or deploy APIs. The goal of this lesson is to write structurally valid definitions and know how to verify that Catalog represents the intended model.

## 1. Separating service, system, and API by role

| Entity kind | What it represents in the example | Operational questions typically answered |
|---|---|---|
| `service` | Processing component such as `checkout-api` | What does it do, who owns it, and where are errors observed and handled? |
| `system` | Group of components collaborating for an ordering capability | Which components make up this system? |
| `api` | Communication contract such as the order creation API | Which endpoints form the contract and which service implements it? |
| `datastore` | Data store such as `orders-postgres` | Which services depend on the data here? |

Datadog describes a system as a group of entities collaborating for a broader function; an API is a logically related set of endpoints, which may be described with OpenAPI. Service and API therefore do not have to be one-to-one. [Native Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/native_entities/)

One service can implement multiple APIs. One API can also be implemented by multiple services together. A system groups components along operational or functional boundaries; it is not itself a process with its own requests, CPU, and logs.

### Model boundary example

In an ordering system:

- `system:ordering` contains two services, one API, and one datastore.
- `service:checkout-api` receives order requests, calls the payment service, and writes order data.
- `service:payments-api` handles payment processing within its scope.
- `api:orders-v1` describes the contract callers use; the implementing service is `checkout-api`.
- `datastore:orders-postgres` is an explicitly declared data component to indicate a dependency.

```mermaid
flowchart TB
    subgraph S[system:ordering]
        A[api:orders-v1]
        C[service:checkout-api]
        P[service:payments-api]
        D[datastore:orders-postgres]
        A -->|implementedBy| C
        C -->|dependsOn| P
        C -->|dependsOn| D
    end
```

The system box represents membership; the arrows represent two different relationship kinds. Do not interpret sharing a system as all components calling one another directly.

## 2. Choosing the schema before choosing fields

Schema v3 uses `apiVersion: v3`, `kind`, `metadata`, and a kind-specific `spec` section. The base schema requires `apiVersion`, `kind`, and `metadata`; metadata requires `name`. Many parts of the schema restrict allowed fields via `additionalProperties: false`. [Entity schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/entity.schema.json), [Metadata schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/metadata.schema.json)

The minimal skeleton for a service is:

```yaml
apiVersion: v3
kind: service
metadata:
  name: checkout-api
```

This skeleton is not yet good enough for operations even though it shows the required fields of the basic model. Owner, description, links, and relationships need to be added according to actual functionality.

### Do not mix v2.x and v3 syntax

In older definitions, readers may encounter `schema-version`, `dd-service`, `team`, and `application`. When moving to v3, change the structure to match the version rather than editing only a single version line. Datadog's migration documentation illustrates turning an application into a separate system and linking services to that system. [Migrate Your Service Definitions to v3](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/v3_migration/)

| Meaning | Common form in v2.x | Form used in v3 examples |
|---|---|---|
| Definition version | `schema-version: v2.2` | `apiVersion: v3` |
| Service name | `dd-service` | `metadata.name` of `kind: service` |
| Owner | `team` | `metadata.owner` |
| Application group | `application` | `kind: system` entity and membership relation |
| Technical attributes | Fields per v2.x schema | Corresponding fields under `spec` if supported by kind |

The table is a guide to reading structural changes, not a mechanical rename rule for every field. With multiple services, an old application may need reorganization before converting into a system.

The version number in the API path also differs from the schema version. Catalog API uses paths such as `/api/v2/catalog/entity` to accept `apiVersion: v3` entity definitions; do not change the payload to schema v2 just because `/v2/` appears in the endpoint. [Create or update entities](https://docs.datadoghq.com/api/latest/software-catalog/create-or-update-entities/)

## 3. Stable identity is the link between metadata and telemetry

`metadata.name` is the name used to identify the entity within the model's kind/namespace scope; `displayName` is a convenient display name. `metadata.id` is a Datadog-generated, read-only value; do not invent a UUID in the definition to force Catalog to recognize a different entity. [Metadata schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/metadata.schema.json)

Example:

```yaml
metadata:
  name: checkout-api
  displayName: Checkout API
  description: Receives order requests and returns processing status to callers.
  owner: checkout-team
```

Changing `displayName` for readability is different from changing `name`. Renaming an identifier can break references and telemetry correlation; treat it as a model change, not just a display text tweak.

To automatically correlate with telemetry, Datadog requires the name in the definition to match the data's primary identifier exactly. For most services, that is the `service` tag under Unified Service Tagging. [Set Up Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/)

For example, a service emitting `service:checkout-api` should have a service definition with the same name. An organizational tag `team:checkout` in metadata cannot fix a definition named `checkout-service` when telemetry carries `checkout-api`.

Do not attach deployment versions to the entity name just to reflect each release if the service retains the same role. Keep the service identity stable and use appropriate deployment signals to investigate versions. Likewise, do not add the environment to the name when telemetry sources still use the shared service name; first determine the identity convention and scope Catalog actually uses.

## 4. Using the right relationship fields for each kind

The `spec` section does not share one uniform set of fields across all entities. The table below follows the public JSON Schemas specific to each kind:

| Kind | Field used in this lesson | Meaning |
|---|---|---|
| `service` | `spec.dependsOn` | List of components the service depends on |
| `service` | `spec.componentOf` | List of components or systems the service is part of |
| `system` | `spec.components` | List of components belonging to the system |
| `system` | `spec.componentOf` | This system is part of a larger component |
| `api` | `spec.implementedBy` | Service(s) implementing the API contract |
| `api` | `spec.interface` | Source describing the API interface |
| `api` | `spec.componentOf` | Component or system containing the API |

Relationship lists on service and system accept string elements. API also uses strings in `implementedBy` and `componentOf`. [Service schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/service.schema.json), [System schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/system.schema.json), [API schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/api.schema.json)

### Membership does not mean dependency

Two common ways to express membership are:

```yaml
# Excerpt from a kind: system entity
spec:
  components:
    - "service:checkout-api"
    - "service:payments-api"
```

```yaml
# Excerpt from a kind: service entity
spec:
  componentOf:
    - "system:ordering"
```

The first example looks from the system to its components. The second looks from a component to its system. If an organization maintains both ends in definitions, there must be a way to keep them consistent. Do not treat a service being in a system as proof it calls every other service in that system.

Dependency relationships have their own direction:

```yaml
# Excerpt from service checkout-api
spec:
  dependsOn:
    - "service:payments-api"
    - "datastore:orders-postgres"
```

This states that `checkout-api` depends on `payments-api` and `orders-postgres`. Do not declare the reverse direction just because diagrams have both upstream and downstream concepts. The reverse direction makes a different architectural claim and can create nonexistent dependency cycles.

### An API is implemented by a service

```yaml
# Excerpt from a kind: api entity
spec:
  type: openapi
  implementedBy:
    - "service:checkout-api"
```

This is an API contract implementation relationship, distinct from a service calling a dependency. Do not swap `implementedBy` with `dependsOn` and treat the two names as equivalent. With `api.schema.json` chosen in this lesson, use the API fields declared in that schema; do not copy `components` from system onto API just because both share the idea of “grouping parts”.

### Be careful with colons in YAML

The shorthand reference format in examples is a string such as `service:payments-api`. Using quotes makes the data type intent clearer.

Correct string element type:

```yaml
dependsOn:
  - "service:payments-api"
```

An easy-to-make mistake:

```yaml
dependsOn:
  - service: payments-api
```

The second line is an object with key `service`, not a reference string. A YAML parser can parse both, but a schema requiring strings will distinguish them. “Valid YAML” therefore does not automatically mean “valid entity definition”.

If your environment uses full references with namespaces, take the format from the organization's model and standard values. Do not arbitrarily add `metadata.namespace` or custom keys just because you saw them in another catalog system; check the actual schema of the ingestion path in use.

## 5. A consistent set of v3 definitions

The following illustrative set declares the main reference targets in the ordering model. Membership relationships are listed from the system side for readability; there is no need to repeat `componentOf` in every entity of the example.

```yaml
apiVersion: v3
kind: system
metadata:
  name: ordering
  displayName: Ordering System
  description: Group of components receiving and processing order requests.
  owner: checkout-team
  tags:
    - "domain:commerce"
  links:
    - name: Ordering architecture
      type: doc
      url: https://docs.example.com/ordering/architecture
spec:
  lifecycle: production
  tier: "1"
  components:
    - "service:checkout-api"
    - "service:payments-api"
    - "api:orders-v1"
    - "datastore:orders-postgres"
---
apiVersion: v3
kind: service
metadata:
  name: checkout-api
  displayName: Checkout API
  description: Receives order creation requests and coordinates processing steps.
  owner: checkout-team
  contacts:
    - name: Checkout team contact
      type: email
      contact: checkout-team@example.com
  links:
    - name: Checkout runbook
      type: runbook
      url: https://docs.example.com/ordering/checkout-runbook
spec:
  lifecycle: production
  tier: "1"
  type: http
  languages:
    - java
  dependsOn:
    - "service:payments-api"
    - "datastore:orders-postgres"
---
apiVersion: v3
kind: service
metadata:
  name: payments-api
  displayName: Payments API
  description: Processes payment logic according to the published contract.
  owner: payments-team
spec:
  lifecycle: production
  tier: "1"
  type: http
---
apiVersion: v3
kind: api
metadata:
  name: orders-v1
  displayName: Orders API v1
  description: Contract for receiving order creation requests from callers.
  owner: checkout-team
spec:
  type: openapi
  implementedBy:
    - "service:checkout-api"
  interface:
    definition:
      openapi: 3.0.3
      info:
        title: Orders API
        version: "1.0.0"
      paths:
        /orders:
          post:
            operationId: submitOrder
            responses:
              "202":
                description: Order creation request has been accepted.
---
apiVersion: v3
kind: datastore
metadata:
  name: orders-postgres
  displayName: Orders PostgreSQL
  description: Stores order state for the ordering system.
  owner: database-team
spec:
  lifecycle: production
  tier: "1"
  type: postgres
```

The `---` separator divides independent YAML documents; each document is one entity. Datadog supports registering multiple definitions in a single file using separated documents like this through the appropriate integration path. [Create Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/)

Key points to read from this definition set:

- The system has four components, not four dependencies of a single process named `ordering`.
- `checkout-api` has two declared dependencies. `payments-api` has no dependency list in the example; this does not prove that service has no actual dependencies.
- API `orders-v1` is implemented by `checkout-api`. The API name does not replace the service name in traces and logs.
- The datastore has its own owner. Belonging to the checkout system does not mean the checkout team automatically owns all database operations.
- HTTP 202 in the illustrative contract indicates request acceptance, not proof that all order processing has completed.

The datastore schema also has its own specification for data types, membership, and supported dependency relationships. Do not change a database to `kind: service` just to avoid reading the datastore schema. [Datastore schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/datastore.schema.json)

## 6. Choosing one OpenAPI description source

With the API schema used here, `spec.interface` supports one of two sources: `definition` as an inline description object, or `fileRef` as a reference URI. The schema's `oneOf` constraint requires choosing one branch; do not fill in both just to have a “backup copy”. [API schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/api.schema.json)

If using a referenced file, replace the `interface` section in the example API with:

```yaml
interface:
  fileRef: https://api.example.com/contracts/orders-v1.openapi.yaml
```

The URL above is illustrative. In a real deployment, you need to know which source is authoritative, which document version is in use, and whether the ingestion mechanism can read that source. A syntactically valid URI does not prove the file exists, is readable, or is the right contract version.

If using inline, Catalog may store the object, yet you still need to validate the OpenAPI specification with an OpenAPI-appropriate tool. Entity schema validation answers “do the fields match Catalog structure?”; API contract validation answers “is the API definition valid and consistent with published behavior?”. These two checks complement each other.

Do not use the OpenAPI schema version to replace Catalog's `apiVersion`. A single API document can simultaneously contain `apiVersion: v3`, `spec.type: openapi`, and `spec.interface.definition.openapi: 3.0.3`; each value belongs to a different format layer.

## 7. Declared dependencies and detected dependencies are two sources of evidence

Datadog can detect entities and relationships from APM, USM, and RUM; schema v3 lets you supplement them with manual relationships. In the dependency view, the **Include Detected** option helps distinguish the declared set from the detected set. [Manage and Map Dependencies](https://docs.datadoghq.com/internal_developer_portal/use_cases/dependency_management/)

An edge `checkout-api → payments-api` in YAML states that the model maintainer declared this dependency. It does not prove requests traversed that edge in the last five minutes. Conversely, not seeing an edge in telemetry over a short window does not prove the dependency was removed; that processing branch may simply not have been exercised or adequately observed.

| Situation | Reasonable interpretation |
|---|---|
| Both declared and observed | Both sources support the relationship, though time scope still needs to be understood |
| Declared, not yet observed | Check whether architecture is current, whether path is rarely run, and telemetry coverage |
| Observed, not yet declared | Model may be missing a relationship or unexpected interaction exists |
| Absent in both | Insufficient evidence to draw absolute conclusions about all paths |

Manual declaration is suitable for expressing architectural knowledge not yet clear in observational data. However, do not use it to mask discrepancies indefinitely. If a service has completely removed a dependency, keeping an old edge can lead on-call engineers to the wrong runbook or misjudge impact scope.

Also distinguish technical edges from organizational relationships. A database support team is not a service dependency. A system belonging to the sales domain does not mean it calls every system in that domain. Put each meaning in the right entity kind, metadata, or schema-supported relationship.

## 8. Common metadata, kind-specific fields, and extensions

Owner, description, contacts, links, and tags live in `metadata` in the v3 schema used here. `spec` holds kind-specific specifications. Datadog product associations or external integrations have their own structures; do not hoist those fields to the root for convenience.

For instance, a runbook link in metadata has `name`, `type`, and `url`; a contact has `type`, `contact`, and optionally a descriptive name. `additionalOwners` is a list of objects with `name` and optionally `type`, not a list of strings like `dependsOn`. [Metadata schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/metadata.schema.json)

If you need to add an operations group for the service:

```yaml
metadata:
  name: checkout-api
  owner: checkout-team
  additionalOwners:
    - name: commerce-operations
      type: operator
```

This is a snippet replacing or supplementing metadata of the same entity, not a standalone full entity document to submit independently.

### Do not treat every string field as a closed enum

In the service schema used in this lesson, `tier`, `lifecycle`, and `type` are strings; values in the JSON Schema `examples` property are examples. That differs from an `enum` constraint restricting the value set. [Service schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/service.schema.json)

An organization may enforce stricter internal conventions, such as allowing only agreed lifecycle values. In that case, document clearly that it is an organizational policy or custom schema rather than claiming the public schema rejects every value outside the examples.

For `tier`, use `"1"` if the schema requires a string; unquoted YAML can turn `1` into a number. Data type still matters even when rendered text looks like the same character.

### Place custom metadata in the supported section

The base schema has an `extensions` section for extended data. Do not place `businessOwner`, `dependencyOwner`, or `runbook` arbitrarily anywhere just because YAML allows extra keys. Nor does a custom extension automatically become a native relationship or product feature just because its name resembles a familiar field. [Entity schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/entity.schema.json)

An example of self-managed organizational data can be designed as:

```yaml
extensions:
  example.com/operations:
    recovery-class: critical
    review-group: commerce-architecture
```

This is an illustrative extension, with no promise that Datadog automatically interprets `recovery-class` or uses it to adjust alerts. For a key to have product behavior, there must be a specific integration contract for that key.

### Check effective metadata, not only the source copy

The v3 model supports metadata inheritance. When using inheritance, inspect both the inheritance source and the effective result on the entity; do not deduce the final owner from an isolated YAML snippet alone. Examples in this lesson write owners explicitly so reading does not depend on implicit inheritance rules. [Entity Model](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/)

Declaring an owner does not replace access control configuration or the organization's on-call process. A runbook link does not prove the on-call engineer can open that page. Similarly, metadata tags do not replace Agent or SDK configuration; you still need to check actual tags on metrics, logs, and traces.

## 9. Multi-layer validation, not stopping at a YAML parser

A proper validation process must separate text syntax from model semantics.

### Layer 1 — Parse each YAML document

Split documents with a YAML parser and check syntax errors. Choose a tool that detects duplicate keys, because two `metadata` or `spec` blocks in the same document can cause the earlier one to be silently shadowed depending on the parser. Do not rely solely on searching for `---` strings to simulate all YAML rules.

### Layer 2 — Select schema by version and kind

For each document, read `apiVersion` and `kind` to pick the corresponding schema:

| Document | v3 schema used in this lesson |
|---|---|
| `kind: service` | `v3/service.schema.json` |
| `kind: system` | `v3/system.schema.json` |
| `kind: api` | `v3/api.schema.json` |
| `kind: datastore` | `v3/datastore.schema.json` |

The validator must resolve `$ref` pointers, such as base and metadata schemas; having only the top-level schema file without reading referenced schemas is insufficient for complete validation.

Do not blindly apply a service schema to every document in a multi-kind file. Also check which kinds a general schema selector actually branches on. The public repository contains both multi-version schema selectors and individual schemas; a selector not branching to a kind does not by itself prove the product lacks that kind. [Schema selector](https://raw.githubusercontent.com/DataDog/schema/refs/heads/main/service-catalog/service.schema.json), [API schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/api.schema.json)

In a repeatable process, record the schema revision used and how updates are handled. The `main` branch can change; passing at one revision does not guarantee every ingestion channel across every site accepts the same field set. Avoid having the editor, CI, and target environment validate against three different contracts.

### Layer 3 — Validate model references

JSON Schema can verify that `dependsOn` is a list of strings, but type-valid strings do not prove the target entity exists or has the right name. Check:

- Each reference has the right kind and name per active conventions.
- The target is declared in the definition set or exists in Catalog by design.
- There are no near-duplicate names caused by casing, hyphens, or un-updated renames.
- Relationships have the right direction and kind.
- Bidirectional declarations, if maintained, are consistent.

A dependency cycle should be reviewed architecturally; do not automatically call every cycle a JSON Schema error. An entity referencing a component managed in another repository is not necessarily wrong either, though it needs clear resolution and ownership.

### Layer 4 — Validate operational meaning

A string-typed owner does not prove the team is recognized as intended. A well-formed URL does not prove the runbook exists. Valid OpenAPI does not prove the application actually honors the contract. A schema-matching service name does not prove it matches telemetry tags.

Take a concrete scenario: when `checkout-api` fails, can the on-call engineer find the owner, runbook, implemented API, and two expected dependencies? If the answer is unclear, the file may be structurally valid yet fail its operational purpose.

## 10. Choosing one authoritative source and reading back after import

Datadog supports creating definitions via UI, source code integration, and appropriate automated channels. For GitHub/GitLab integration, documentation cites filenames `service.datadog.yaml` and `entity.datadog.yaml`. Definitions in v2.x and v3 also use corresponding API groups. [Create Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/)

A maintainable approach is choosing the repository as the primary authoritative source for example entities, storing the document set in `entity.datadog.yaml`, and updating through the same agreed ingestion path. This is a workflow choice; adjust it if the organization uses an infrastructure-as-code tool or another catalog source as primary authority.

Datadog documentation warns that updating the same service via both source code integration and the Definition API can lead to unintended overwrites. Therefore, establish which source holds authority for each entity and how manual UI edits are handled. [Create Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/)

### With the API, distinguish file contents from endpoint payload

Catalog API provides a create-or-update operation at `POST /api/v2/catalog/entity` returning status 202 Accepted per documentation. [Create or update entities](https://docs.datadoghq.com/api/latest/software-catalog/create-or-update-entities/)

A file containing multiple YAML documents does not automatically become a JSON array accepted by every endpoint. When writing automation, parse each document and use the exact request body format of the chosen channel. Do not pass an entire multi-document string into an arbitrary field just because the file passed syntax checks.

After acceptance, verify the outcome instead of only checking for no HTTP error:

1. Locate the exact entity by kind and name, avoiding similar names or telemetry-only discovered entities.
2. Read the effective owner, description, and metadata; inspect source definition if distinguishing inherited vs directly declared values.
3. Verify system `ordering` has the exact four expected components.
4. Verify API `orders-v1` links properly to the implementing service and displays the intended contract source.
5. Verify dependency direction of `checkout-api`, then compare separately against the telemetry-detected set.
6. Confirm the service name links to actual metrics, logs, or traces within an appropriate time range.

The list-entities API supports filtering by kind, name, and reference, and including relationships in results. An illustrative conceptual read request looks like:

```http
GET /api/v2/catalog/entity?filter[kind]=service&filter[name]=checkout-api&include=relation
```

When building a real client, apply proper query parameter encoding, authentication, and Datadog site per API documentation. Do not treat this illustrative line as a complete command. [Get a list of entities](https://docs.datadoghq.com/api/latest/software-catalog/get-a-list-of-entities/)

For the GitHub integration path, definition validation errors can be found in Event Management by combining `source:software_catalog` with `status:error` and selecting the relevant timeframe. [Create Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/)

## 11. Easy-to-confuse mistakes when formats look similar

| Writing style or symptom | Issue to understand | Fix per this lesson's model |
|---|---|---|
| `apiVersion: v3.0` | Version value differs from literal `v3` in the chosen schema | Use exact `apiVersion: v3` |
| `kind: API` | Prose capitalization is not the literal kind of `api.schema.json` | Use `kind: api` |
| Service with `spec.components` | Copying a system field onto another kind | Use system to declare membership; services use service-specific fields |
| `spec.depends_on` | Similar name that differs from `dependsOn` | Use the exact field name, including casing |
| `spec.tier: 1` | YAML value is a number while schema requires a string | Use `spec.tier: "1"` |
| `dependsOn` contains an object | Confusing YAML mapping type with a reference string | Use elements like `"service:payments-api"` |
| API has both `fileRef` and `definition` | Violates single-branch selection of the interface schema | Choose one contract source |
| Reference has valid type but wrong name | JSON Schema does not verify the real target | Verify reference resolution and canonical identifiers |
| Service declared yet has no traces | Metadata does not replace collection and identity linking | Check instrumentation, service name, and time range |
| Edited in UI then reverted on next sync | Another authoritative source continues writing data | Edit at the authoritative source and recheck ingestion flow |

Do not fix schema errors by bypassing the validator or dumping everything into `extensions`. That may let the file save, while losing relationship semantics operators need. Identify whether the error belongs to syntax, schema, references, source data, or display expectations.

If importing formats from Backstage, use the exact import and mapping flow supported by Datadog. `apiVersion: backstage.io/v1alpha1`, `kind: Component`, and Backstage fields are not native v3 definitions simply because they are also YAML. [Import Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/import_entities/)

## 12. Maintaining the model as architecture changes

A small code change does not necessarily require a new entity. Adding a deployment version of the same service usually differs from splitting out a service with independent responsibilities and ownership. Conversely, if an API contract changes substantially or a service splits into two components, review related entities and edges.

For example, if `checkout-api` no longer calls `payments-api` directly and instead dispatches work via a queue, do not merely add a queue entity and leave all existing edges untouched. Identify publisher, consumer, dependency targets, and actual system boundaries, then use the supported queue schema to describe them. Compare with telemetry after the change to catch leftover old edges or unobserved paths.

When renaming a service, update all referencing places in sync: system components, API implementedBy, dependencies from other services, owners, and links needing adjustment. Verify the name emitted in telemetry before concluding Catalog is properly linked. Creating a new entity does not automatically migrate observational history or all dashboards to the new identifier.

A handoff-ready definition change should show readers:

- Which entities were added, changed, or retired, and the architectural reason.
- The schema/revision and ingestion channel used for the change.
- Which relationships changed direction or target, with owners confirming the meaning.
- Readback results for the entity and evidence of required telemetry linkage.
- Which runbooks or API documentation need to accompany the new model.

An operator starting from a failing service must be able to navigate to the right system, API, dependencies, and responsible team. That is the practical criterion for evaluating a Catalog definition set: schema-valid fields must form a model clear enough to find people, understand impact, and investigate with observability data.
