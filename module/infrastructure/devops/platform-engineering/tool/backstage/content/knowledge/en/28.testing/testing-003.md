# Testing Entity Descriptors, Relations, and Catalog Rules

## 1. Objectives of Testing the Software Catalog

The Software Catalog is the central data source describing software, APIs, resources, systems, domains, and organizations. Data enters the Catalog from `catalog-info.yaml`, static locations, SCM providers, or internal systems. Before the frontend and plugins consume it, the Catalog must read descriptors, apply rules, validate entities, run processors, generate relations, and stitch data into the final entity.

A descriptor can parse as valid YAML and still fail schema validation. An entity can pass schema validation yet be rejected by ingestion rules. An entity can be accepted while a relation points to a target that does not exist yet. A processor can inject an invalid annotation or relation that only surfaces when reading the stitched entity.

In the **DEVOPS_BACKSTAGE** module, Catalog testing needs to verify:

- Descriptors have valid structure, kind, `apiVersion`, metadata, and spec.
- Entity references are normalized properly for namespace and kind.
- Catalog Rules allow the right entity kinds from the right locations.
- Processor validation, enrichment, and relation generation behave as designed.
- Relations are returned with the right direction, `targetRef`, and inverse relations where applicable.
- Entities can be queried through the Catalog API after processing and stitching complete.
- Malformed data, duplicates, dangling relations, and external updates behave predictably.

## 2. Distinguishing the Layers to Test

Do not rely on a single test to conclude the entire Catalog works. Each layer has its own contract and failure modes:

| Layer | What to Verify | Tools / Checkpoints |
| --- | --- | --- |
| YAML parsing | YAML syntax, multi-document files, placeholders, and parse errors | Parser test or Catalog location dry-run |
| Entity schema | Envelope, metadata, kind, `apiVersion`, and spec | `POST /validate-entity` |
| Catalog Rules | Which kinds can be ingested from which locations | `catalog.rules`, location rules, `POST /locations?dryRun=true` |
| Entity Policy | Field format, default namespace, and schema policy | Policy unit tests or validate endpoint |
| Processor | Enrichment, custom kind validation, emitted entities/relations | Processor unit tests |
| Processing/stitching | Final entity, status, and relations | Catalog backend integration test |
| Catalog API | Queries, entity references, `relations.targetRef`, pagination | `supertest` or API contract tests |
| Regression | Descriptor, processor, or config changes do not break existing graph | Catalog fixtures and regression suite |

Successfully parsing YAML does not prove the Catalog will accept the entity. Likewise, `POST /validate-entity` validates the submitted entity schema; it does not replace testing location ingestion, providers, processors, and final relations.

## 3. Entity Lifecycle and Where to Place Assertions

The Catalog processes entities in three major stages:

1. **Ingestion:** An entity provider or location reader brings the raw entity into the system.
2. **Processing:** Policies and processors validate, enrich, and transform the entity, emitting child entities, errors, and relations.
3. **Stitching:** The Catalog aggregates data emitted by processors and constructs the final entity served by the API.

~~~mermaid
flowchart TD
    SRC[catalog-info.yaml / external source] --> ING[Ingestion]
    ING --> RAW[Raw entity]
    RAW --> POL[Entity policies]
    POL --> PROC[Processors]
    PROC -->|valid entity| REL[Relations / child entities]
    PROC -->|errors| ERR[Processing status and errors]
    REL --> ST[Stitching]
    ST --> FINAL[Final entity]
    FINAL --> API[Catalog API]
    ERR --> API
~~~

Entities do not appear in the Catalog API the instant a provider submits raw data. Therefore:

- Test parsing/schema directly after constructing descriptors.
- Test processors directly to verify pure logic.
- Test relations via the final entity after Catalog processing/stitching completes.
- Do not assume `POST /locations` returning means every entity is immediately ready to query.

The Catalog is eventually consistent. In integration tests, use polling with a deadline to wait for the entity or relation to reach the expected state—never use a fixed sleep assuming the backend has finished processing.

## 4. What Is the Structure of an Entity Descriptor?

YAML descriptors and entity JSON share the same semantics. A basic descriptor has an envelope:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: default
  description: Payment processing service
  labels:
    example.com/tier: critical
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  system: payments-platform
~~~

Fields to verify:

| Field | Purpose | Typical Assertions |
| --- | --- | --- |
| `apiVersion` | Model version for the kind | Matches supported version |
| `kind` | Entity kind | Within allowed set of kinds |
| `metadata.name` | Entity identifier | Present and follows naming rules |
| `metadata.namespace` | Identity partition | Normalized or defaulted properly |
| `metadata.labels` | Classification metadata | String keys/values and valid format |
| `metadata.annotations` | Integration metadata | Valid keys, string values |
| `spec` | Kind-specific data | Contains required fields with valid types |

Do not include `relations`, `status`, or `metadata.uid` in descriptors as author-managed data. Relations and status are read-only outputs generated by Catalog processors; UID is assigned by the Catalog and is not a stable identifier for fixtures or external references.

## 5. Testing Schemas by Kind

Each kind has its own schema and requirements. Do not validate all entities against a single generic set of fields:

| Kind | Fields Commonly Checked |
| --- | --- |
| `Component` | `spec.type`, `spec.lifecycle`, `spec.owner` |
| `API` | `spec.type`, `spec.lifecycle`, `spec.owner`, `spec.definition` |
| `Resource` | `spec.type`, `spec.owner` |
| `System` | `spec.owner`; `spec.domain` if declared |
| `Domain` | `spec.owner`; `spec.subdomainOf` if declared |
| `Group` | `spec.type`, `spec.children`; `spec.members` if declared |
| `User` | `spec.memberOf`; `profile` if present |
| `Template` | API version and corresponding Scaffolder fields |

Verify schemas against the Backstage version in use. For example, `Template` uses a different API version than `Component`; do not blindly copy `Component`'s `apiVersion` to every kind.

Some fields such as `spec.type` use organization-defined taxonomies. The Catalog may accept arbitrary strings, while plugins enable specific behaviors based on type. Add tests for the organization's allowed taxonomy at the policy/processor layer or via dedicated linting.

## 6. Testing Metadata and Identity Rules

`metadata.name` is part of the entity reference and must be unique across the `(kind, namespace, name)` tuple. Default rules are case-insensitive and restrict characters/length; organizations may customize certain field validators.

Test cases to include:

- Valid names at minimum/maximum length boundaries.
- Names with uppercase letters and verifying case-insensitive uniqueness.
- Names containing spaces, slashes, or colons.
- Omitted namespace and default namespace handling.
- Two entities with the same name but different kinds.
- Two entities with the same kind/name but different namespaces.
- Two descriptors with the same identity ingested from two different locations.

Do not use `metadata.uid` as a stable fixture key. Unregistering and re-registering the same descriptor can produce a different UID. Use the entity reference such as `component:default/payments-api` for queries and comparisons.

## 7. Testing Labels, Annotations, Links, and Tags

Labels and annotations are both string key/value maps, yet serve different purposes:

- Labels are suited for classifying and filtering entities.
- Annotations are suited for integration metadata, URLs, or external system identifiers.
- Links are user-facing URLs and should not be used as an authorization source or business logic trigger without an explicit contract.
- Tags are strings used for categorization and search.

Example descriptor:

~~~yaml
metadata:
  name: payments-api
  labels:
    example.com/tier: critical
    example.com/data-class: confidential
  annotations:
    github.com/project-slug: acme/payments-api
  tags:
    - payments
    - production
  links:
    - url: https://ops.example.test/services/payments
      title: Operations dashboard
      type: dashboard
~~~

Test:

- Label/annotation keys have valid prefixes and names.
- Values are strings.
- The reserved `backstage.io/` prefix is not misused.
- Links have valid URLs and titles/types matching the organization's contract.
- Processors add annotations without wiping existing metadata.
- Running a processor multiple times does not duplicate values or unintentionally overwrite user-provided data.

## 8. Testing Entity References

An entity reference is an entity's canonical identifier, typically formatted as:

~~~text
kind:namespace/name
~~~

Examples:

~~~text
component:default/payments-api
group:default/payments-team
resource:default/payments-db
api:default/payments-api
~~~

Fields like `spec.owner`, `spec.system`, `spec.dependsOn`, `spec.providesApis`, `spec.consumesApis`, `spec.parent`, or `spec.members` may hold references. Shorthand references imply default kind or namespace semantics; therefore, use full references in integration fixtures so assertions stay unambiguous.

When testing code that processes entity references, use helpers from `@backstage/catalog-model` such as `parseEntityRef`, `stringifyEntityRef`, or the equivalent helpers for the installed version. Do not split strings manually on slashes or colons, because entity references have specific normalization and default-namespace rules.

## 9. Testing Relations: Descriptors Do Not Contain `relations`

`relations` is a read-only root field in the final entity JSON. YAML descriptors do not declare `relations`; Catalog processors read fields such as `spec.owner`, `spec.system`, and `spec.dependsOn`, derive relations, and attach them to the final entity.

Example descriptor declaration:

~~~yaml
spec:
  owner: group:default/payments-team
  system: system:default/payments-platform
  dependsOn:
    - resource:default/payments-db
  providesApis:
    - api:default/payments-api
~~~

After processing, the API may return:

~~~json
{
  "relations": [
    {
      "type": "ownedBy",
      "targetRef": "group:default/payments-team"
    },
    {
      "type": "partOf",
      "targetRef": "system:default/payments-platform"
    },
    {
      "type": "dependsOn",
      "targetRef": "resource:default/payments-db"
    },
    {
      "type": "providesApi",
      "targetRef": "api:default/payments-api"
    }
  ]
}
~~~

Tests should read `relations` from the Catalog API and compare `type` and `targetRef`. The current relation response uses `targetRef`; do not rely on the legacy `target` field or removed compatibility settings.

## 10. Well-Known Relations to Test

The Catalog defines several common relation pairs:

| Relation from Source Entity | Inverse Relation | Descriptor Field Typically Producing It |
| --- | --- | --- |
| `ownedBy` | `ownerOf` | `spec.owner` |
| `partOf` | `hasPart` | `spec.system`, `spec.domain` |
| `dependsOn` | `dependencyOf` | `spec.dependsOn` |
| `providesApi` | `apiProvidedBy` | `spec.providesApis` |
| `consumesApi` | `apiConsumedBy` | `spec.consumesApis` |
| `parentOf` | `childOf` | `spec.parent`, `spec.children` |
| `memberOf` | `hasMember` | `spec.memberOf` |

Relations are directional: `A.ownedBy.B` and `B.ownerOf.A` are two separate relations on two different entities. When testing inverse relations, query both source and target entities after stitching; do not inspect only one side.

Not every relation pair can be inferred from a simple field or applies to all kinds. Consult descriptor format and well-known relations documentation to pick the right assertions per kind.

The `ownedBy` relation primarily represents ownership responsibility for display in Backstage. Do not use this relation alone as a runtime authorization mechanism; authorization must be tested against policies and target system permissions.

## 11. Graph Fixture for DEVOPS_BACKSTAGE

A small fixture with multiple edges tests the entity graph much better than a single isolated Component. You can use these entities:

| Entity Ref | Kind | Expected Relations |
| --- | --- | --- |
| `domain:default/commerce` | Domain | Owned by `payments-team` |
| `group:default/payments-team` | Group | Owns System, Component, API, and Resource |
| `system:default/payments-platform` | System | Part of domain `commerce` |
| `component:default/payments-api` | Component | Part of System, provides API, depends on Resource |
| `api:default/payments-api` | API | Provided by Component |
| `resource:default/payments-db` | Resource | Dependency of Component |

Example multi-document `catalog-info.yaml`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments-team
spec:
  type: team
  children: []
  members: []
---
apiVersion: backstage.io/v1alpha1
kind: Domain
metadata:
  name: commerce
spec:
  owner: group:default/payments-team
---
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: payments-platform
spec:
  owner: group:default/payments-team
  domain: domain:default/commerce
---
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: payments-db
spec:
  type: database
  owner: group:default/payments-team
  system: system:default/payments-platform
---
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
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
---
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  system: system:default/payments-platform
  providesApis:
    - api:default/payments-api
  dependsOn:
    - resource:default/payments-db
~~~

This fixture can be reused across schema, ingestion, relation, query, and regression tests. If tests run with custom Catalog Rules, make sure all kinds in the fixture are allowed.

## 12. Testing YAML Parsing and Multi-Document Files

A Catalog file may contain one or more YAML documents separated by `---`. Parsing tests should cover:

- Valid YAML with a single entity.
- Valid YAML with multiple entities.
- Missing `apiVersion`, `kind`, `metadata`, or `metadata.name`.
- Invalid indentation, mismatched scalar/list/object structures.
- Multiple YAML documents where one document is invalid.
- `$text`, `$json`, `$yaml` placeholders if supported by the location/processor.
- Relative file includes/references if the source uses a multi-file structure.

Do not parse YAML with a generic library alone and conclude the descriptor is valid. A YAML parser checks only syntax; Catalog schemas and processors validate entity semantics.

## 13. Testing Schemas via the Catalog API

The Catalog API exposes `POST /validate-entity` to test whether a submitted entity has schema errors. The request contains `location` and `entity`:

~~~ts
import request from 'supertest';

it('validates a valid Component descriptor', async () => {
  const { server } = await startCatalogTestBackend();

  const response = await request(server)
    .post('/api/catalog/validate-entity')
    .send({
      location: 'url:https://git.example.test/acme/payments/catalog-info.yaml',
      entity: {
        apiVersion: 'backstage.io/v1alpha1',
        kind: 'Component',
        metadata: { name: 'payments-api' },
        spec: {
          type: 'service',
          lifecycle: 'production',
          owner: 'group:default/payments-team',
        },
      },
    });

  expect(response.status).toBe(200);
});
~~~

`startCatalogTestBackend` is a test-suite helper created by the project team to boot the Catalog backend via `startTestBackend`; it is not a built-in Backstage API. In actual tests, register `catalogPlugin()` and the required modules/config in `features`.

Add invalid entity cases: omit `metadata.name`, set `spec.owner` to an object, or omit required fields for the kind. Verify status codes and validation errors against the Backstage version in use. This endpoint does not prove the entity has been ingested, that rules permit it, or that relations have been stitched.

## 14. Testing Catalog Rules

Catalog Rules control which kinds are permitted for ingestion. By default, the Catalog allows `Component`, `API`, and `Location`. When `catalog.rules` is configured, it replaces the default rules; you must explicitly re-include the default kinds if you still want them.

Example:

~~~yaml
catalog:
  rules:
    - allow:
        - Component
        - API
        - Location
        - Template
  locations:
    - type: url
      target: https://git.example.test/acme/org-data.yaml
      rules:
        - allow:
            - Group
~~~

Test matrix:

| Input | Rule | Expected Result |
| --- | --- | --- |
| Component from regular location | Global allow `Component` | Ingested |
| Template from regular location | Global allow `Template` | Ingested |
| Group from `org-data.yaml` | Location-specific allow `Group` | Ingested |
| Group from another location | No rule allowing `Group` | Rejected |
| User from regular location | No rule allowing `User` | Rejected |
| Any kind | `catalog.rules: []` | No kinds allowed |

Explicitly test forgetting to include `Component`, `API`, and `Location` when configuring global rules; this is a common misconfiguration that causes previously valid descriptors to stop ingesting.

Rules declared directly under an entry in `catalog.locations` apply to that static location. Test this case by starting the test backend with the actual location config and confirming entities are or are not ingested from that location; do not infer results solely from a dynamic location registration request.

## 15. Dry-Run Locations Before Writing to the Catalog

The Catalog API supports `POST /locations?dryRun=true`. This endpoint validates the location without writing it to the database. If validation succeeds, the response may contain `entities` read from the location.

~~~ts
it('accepts a location containing the expected entity kinds', async () => {
  const response = await request(server)
    .post('/api/catalog/locations?dryRun=true')
    .send({
      type: 'url',
      target: 'https://git.example.test/acme/payments/catalog-info.yaml',
    });

  expect(response.status).toBe(201);
  expect(response.body.entities).toEqual(
    expect.arrayContaining([
      expect.objectContaining({
        kind: 'Component',
        metadata: expect.objectContaining({ name: 'payments-api' }),
      }),
    ]),
  );
});
~~~

This example requires a URL reader or integration test double serving fixture contents at the fake URL. `dryRun=true` lets you check locations and contents without leaving registrations in the database; you still need real ingestion tests in several integration cases to verify processing and stitching.

## 16. Testing Location Analysis and Access Permissions

`POST /analyze-location` allows the Catalog to analyze a location, run location analyzers, and optionally run part of the pipeline in dry-run mode to suggest entity files or fields to enter.

When the Permission Framework is enabled, the caller needs the `catalog.location.analyze` permission. Tests should verify:

- Callers granted the permission can analyze locations.
- Callers lacking the permission are denied.
- URLs outside the allowlist are not read.
- Analyzers receive the right SCM integration and file name.
- `existingEntityFiles` reflects already registered vs. unregistered entities.
- Analysis does not write unexpected entities or locations.

Location analysis may use `UrlReader` and integrations within the service context. Restrict `backend.reading.allow` and test host allowlists so location testing does not become an SSRF path.

## 17. Testing Custom EntityPolicy

`EntityPolicy` applies validation or mutation to an entity entering the Catalog. `enforce(entity)` returns the checked/transformed entity, `undefined` if the policy does not apply, or throws if the entity must be rejected.

Common built-in policies:

- `SchemaValidEntityPolicy`
- `FieldFormatEntityPolicy`
- `DefaultNamespaceEntityPolicy`
- `GroupDefaultParentEntityPolicy`
- `NoForeignRootFieldsEntityPolicy`

If the organization defines custom policies, test them as pure functions:

~~~ts
describe('CompanyEntityPolicy', () => {
  it('normalizes the default namespace', async () => {
    const result = await policy.enforce({
      apiVersion: 'backstage.io/v1alpha1',
      kind: 'Component',
      metadata: { name: 'payments-api' },
      spec: {
        type: 'service',
        lifecycle: 'production',
        owner: 'payments-team',
      },
    } as Entity);

    expect(result?.metadata.namespace).toBe('default');
  });

  it('rejects an invalid company label', async () => {
    await expect(
      policy.enforce(invalidEntity),
    ).rejects.toThrow();
  });
});
~~~

Keep policy ordering consistent with the contract: schema validation must run before policies that rely on a valid TypeScript structure. When changing field validators or default policies, add regression fixtures for older data already existing in the Catalog.

## 18. Testing Custom Catalog Processors

Processors run on every entity inside the processing loop. Three methods typically play key roles:

| Method | Position | What to Test |
| --- | --- | --- |
| `preProcessEntity` | Before schema/kind validation | Enrichment preserves existing fields |
| `validateEntityKind` | After pre-processing and basic validation | Kind recognized, custom schema accepts/rejects properly |
| `postProcessEntity` | After entity is valid | Relations, metadata, or child entities emitted properly |

Example validation processor:

~~~ts
async validateEntityKind(entity: Entity): Promise<boolean> {
  if (entity.kind !== 'Component') {
    return false;
  }

  if (
    entity.spec?.type === 'website' &&
    (!entity.metadata.links || entity.metadata.links.length === 0)
  ) {
    throw new Error(
      'Website Component must include at least one metadata link',
    );
  }

  return true;
}
~~~

Unit tests should include:

- Kinds outside the processor's scope return `false` without claiming other kinds.
- Supported and valid kinds return `true`.
- Supported kinds failing custom schema throw a clear error.
- `preProcessEntity` preserves existing annotations and labels.
- `postProcessEntity` emits relations/child entities only for matching `kind` and `apiVersion`.
- The processor is deterministic and idempotent across multiple processing cycles.

Do not test a processor by calling the Catalog API from inside the processor itself. Processors are called continuously for every entity; calling back into the Catalog during the processing loop causes heavy load, race conditions, and oscillating data.

## 19. Testing Processor Order and Priority

Processors have a default priority of `20`; lower numbers execute earlier. If processor A adds an annotation that processor B reads, you must define and test their order.

Test:

- Two processors with different priorities execute in the expected order.
- Processors without an explicit priority use the default.
- `catalog.processorOptions.<processorName>.priority` config changes ordering as expected.
- Disabled processors do not run.
- Processors return a new entity while retaining unrelated fields.

Do not rely on registration order across separate modules unless the framework guarantees it. When dependencies exist, assign explicit priorities and run integration tests across the full module set.

## 20. Testing Relations and Inverse Relations

In the graph fixture, check at least both sides:

~~~ts
expect(component.relations).toEqual(
  expect.arrayContaining([
    {
      type: 'ownedBy',
      targetRef: 'group:default/payments-team',
    },
    {
      type: 'partOf',
      targetRef: 'system:default/payments-platform',
    },
    {
      type: 'dependsOn',
      targetRef: 'resource:default/payments-db',
    },
    {
      type: 'providesApi',
      targetRef: 'api:default/payments-api',
    },
  ]),
);

expect(group.relations).toContainEqual({
  type: 'ownerOf',
  targetRef: 'component:default/payments-api',
});
~~~

Add corresponding assertions for `ownerOf`, `hasPart`, `dependencyOf`, `apiProvidedBy`, `apiConsumedBy`, `parentOf`/`childOf`, and `memberOf`/`hasMember` when present in fixtures.

Use order-independent array matchers for relations. The Catalog does not guarantee relations are ordered as declared in the descriptor.

## 21. Testing Dangling Relations and Eventual Consistency

A relation can point to an entity that does not yet exist in the Catalog. For instance, a Component declares `spec.owner: group:default/payments-team` before the Group is ingested. This is a dangling relation; the target's absence does not inherently make the source entity invalid.

Do not write hard validation in a processor by querying the Catalog to verify whether a target exists. The Catalog is eventually consistent; as entities change over time, hard failures can suddenly prevent previously valid descriptors from ingesting and cause race conditions.

Tests should separate two expectations:

- The source relation is created with the exact `targetRef`, even if the target is not in the index yet.
- Once the target is ingested and stitching finishes, the target entity receives the inverse relation if supported by the model/processor.

If the organization wants warnings for dangling relations, implement them in reporting/health checks or a separate lint pipeline instead of blocking ingestion on soft reference errors. Hard-fail only when the shape is malformed enough that consumers cannot process it safely, such as `spec.owner` being a number instead of a string.

## 22. Testing Custom Relations and Custom Kinds

If a custom kind such as `Technology` is needed, you can write a custom processor with a schema validator and relation emission. Use an organization-owned `apiVersion`, such as `example.com/v1alpha1`; do not invent new versions under the `backstage.io` namespace.

Test the custom processor:

- `validateEntityKind` accepts only the matching `apiVersion` + `kind`.
- JSON Schema rejects mistyped or missing required fields.
- `postProcessEntity` emits relations with accurate source/target references.
- Relation types do not conflict with well-known relations.
- Consumer plugins can read the custom kind and relation contract.

Another option is Catalog Model Layers, though this is an alpha feature whose API may change between releases. Model layers allow declaring JSON Schemas and relation pairs. If used, pin package versions, test compatibility during upgrades, and verify inverse relations for each kind pair. Model layers do not automatically expand `allowedKinds` on relation fields.

## 23. Testing Entity Providers and Processors in Their Proper Roles

Both entity providers and processors participate in Catalog ingestion, yet they carry distinct responsibilities:

| Component | When to Use | Testing Focus |
| --- | --- | --- |
| Entity provider | Syncing entities from an authoritative source on a schedule or via webhook | Full snapshot, delta, add/update/remove, duplicate ownership |
| Processor | Reading custom location types, enriching, validating, or emitting relations | Transformations, validation, emitted data, deterministic behavior |
| Static location | Fixed sources in app config | Location rules, file/URL reading, duplicate descriptors |

If an external source is already authoritative and needs periodic synchronization, prefer an Entity Provider over writing a processor that calls external APIs on every processing cycle. Providers must be tested for add/update/delete and to verify two providers do not claim ownership of the same entity reference.

## 24. Testing Duplicate Entities and Location Lifecycle

The Catalog tracks entity ownership by source. Scenarios to test:

- Two descriptors with the same `kind/namespace/name` from two locations.
- Registering the same location twice.
- Unregistering a location removes child entities.
- Changing a location's target.
- Provider emitting an entity removal.
- Processor stopping emission of a child entity so it becomes an orphan.
- Orphan cleanup per `catalog.orphanStrategy`.

`POST /locations` returns `409 Conflict` when a location already exists. For entities managed by a location or provider, do not merely delete the entity directly and expect it to stay gone permanently; the authoritative source can re-create it. Unregister the location or have the provider remove the entity from its dataset.

## 25. Testing Readonly Mode and Catalog Configuration

When `catalog.readonly: true`, the Catalog disallows registering or deleting locations via the Catalog API. This configuration is commonly used when Backstage strictly mirrors an authoritative source.

Test configuration:

- `readonly: false` or omitted: registration flow works per policy.
- `readonly: true`: location register/delete APIs are blocked per contract.
- Static locations are still read from config.
- Providers can still sync data via their mechanisms.
- No other plugin depends on the disabled location register/delete APIs.

Verify `catalog.processorOptions`, `catalog.providerOptions`, `catalog.rules`, `catalog.locations`, and `catalog.orphanStrategy` in the test backend using `mockServices.rootConfig` or dedicated config fixtures.

## 26. Testing the Catalog API and Entity Queries

The Catalog API returns final entities after processing and stitching. Endpoints commonly used in tests:

| Endpoint | Purpose |
| --- | --- |
| `GET /entities/by-name/{kind}/{namespace}/{name}` | Fetch a single entity by reference |
| `GET /entities/by-query` | Query entities with filters |
| `POST /entities/by-refs` | Fetch multiple entities by refs |
| `POST /validate-entity` | Validate an entity schema |
| `POST /locations?dryRun=true` | Validate a location without writing to the DB |
| `POST /refresh` | Request entity refresh |
| `GET /locations` | Inspect registered locations |

Example entity query:

~~~ts
const response = await request(server)
  .get('/api/catalog/entities/by-name/component/default/payments-api');

expect(response.status).toBe(200);
expect(response.body.metadata.name).toBe('payments-api');
expect(response.body.relations).toEqual(
  expect.arrayContaining([
    expect.objectContaining({
      type: 'dependsOn',
      targetRef: 'resource:default/payments-db',
    }),
  ]),
);
~~~

When querying multiple entities, use `fields` to retrieve only what is needed for assertions, and use `limit`/cursors for large datasets. Do not write tests that depend on default ordering unless `orderField` is specified.

## 27. Integration Testing with `startTestBackend` and `supertest`

`@backstage/backend-test-utils` provides `startTestBackend` to boot a backend harness with mocked core services. The returned server can be called using `supertest`.

~~~ts
import { startTestBackend, mockServices } from '@backstage/backend-test-utils';
import request from 'supertest';
import { catalogPlugin } from '@backstage/plugin-catalog-backend';

describe('Catalog API integration', () => {
  it('validates entity schema through the Catalog API', async () => {
    const { server } = await startTestBackend({
      features: [
        catalogPlugin(),
        mockServices.rootConfig.factory({
          data: {
            catalog: {
              rules: [
                {
                  allow: [
                    'Component',
                    'API',
                    'Location',
                    'Group',
                    'User',
                    'Resource',
                    'System',
                    'Domain',
                  ],
                },
              ],
            },
          },
        }),
      ],
    });

    const response = await request(server)
      .post('/api/catalog/validate-entity')
      .send({
        location: 'url:https://git.example.test/acme/payments/catalog-info.yaml',
        entity: {
          apiVersion: 'backstage.io/v1alpha1',
          kind: 'Component',
          metadata: { name: 'payments-api' },
          spec: {
            type: 'service',
            lifecycle: 'production',
            owner: 'group:default/payments-team',
          },
        },
      });

    expect(response.status).toBe(200);
  });
});
~~~

`startCatalogTestBackend` is an illustrative test-suite helper; export names and feature registration must match the Backstage app's package versions. Testing the schema endpoint is not a relation integration test. To test relations, add fixture locations/providers and required custom modules, wait for the final entity to appear, and query `relations` through the API.

## 28. Waiting for Processing to Complete in Integration Tests

Avoid using:

~~~ts
await new Promise(resolve => setTimeout(resolve, 5000));
~~~

Fixed waits slow tests down when the backend is fast and make them flaky when the backend is slow. Use `waitFor` with an explicit timeout and polling interval:

~~~ts
import { waitFor } from '@testing-library/react';

await waitFor(
  async () => {
    const response = await request(server)
      .get('/api/catalog/entities/by-name/component/default/payments-api');

    expect(response.status).toBe(200);
    expect(response.body.relations).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          type: 'ownedBy',
          targetRef: 'group:default/payments-team',
        }),
      ]),
    );
  },
  {
    timeout: 15_000,
    interval: 250,
  },
);
~~~

If the test fails, inspect `/entities/by-name/...` or query processing status to see whether the entity never appeared, was rejected, or hit a processing error. Do not raise timeouts indefinitely to mask processor failures.

## 29. Checking Processing Status and Error Reporting

Entities may carry `status.items` reflecting information from the processing pipeline. Catalog errors commonly appear under type `backstage.io/catalog-processing` with levels such as `error` or `warning`.

Test:

- Valid descriptors have no processing errors.
- Descriptors failing schema validation carry processing errors/status per contract.
- Processors throwing errors produce diagnosable messages.
- Previously valid entities are not overwritten with broken partial versions per Catalog semantics.
- After fixing the descriptor and refreshing, the error clears.
- Warnings are not mistaken for entity schema failures.

Do not add root `status` fields to descriptor fixtures. `status` is read-only data attached to the final entity by the processing pipeline.

## 30. Regression Matrix for Catalog Changes

When modifying schemas, processors, Catalog Rules, or model layers, re-run these test groups:

| Change | Required Regression |
| --- | --- |
| Component schema change | Existing fixtures, required fields, type, lifecycle, and owner |
| Entity name/namespace validator change | Name boundaries, URL-safe refs, case-insensitive uniqueness |
| `catalog.rules` change | Default kinds, custom kinds, location-specific allowlists |
| Processor change | Pre-process idempotency, validation, priority, errors |
| Relation generation change | Forward/inverse relations, `targetRef`, dangling refs |
| Entity provider change | Add/update/remove, duplicate ownership, orphan cleanup |
| Model layer change | JSON Schema, relation pairs, `allowedKinds`, and version compatibility |
| Catalog API consumer change | `targetRef`, fields/filter/pagination, and error contracts |

If production Catalog data exists, maintain anonymized fixtures taken from representative descriptors. The goal is to catch schema changes that cause previously valid entities to fail upon reprocessing.

## 31. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| YAML parses yet entity never appears in Catalog | Kind disallowed, unreadable location, or processing failed | Inspect dry-run, location rules, and processing status |
| `POST /validate-entity` passes yet entity is not ingested | Endpoint only checks schema; rules/location/provider still failing | Test `POST /locations?dryRun=true` and real ingestion |
| Group rejected despite valid schema | Global `catalog.rules` does not allow `Group` | Add `Group` to global or location-specific rules |
| Default Component/API stops ingesting after configuring rules | `catalog.rules` overrides defaults | Restore `Component`, `API`, and `Location` in the allowlist |
| Relations missing in YAML | Relations are processor outputs | Query final entity after processing |
| Relation has `target` instead of `targetRef` | Consumer using legacy API contract | Update assertions to `targetRef` |
| Inverse relation missing | Kind pair unsupported or model layer omits pair | Check well-known relations/model layer |
| Relation target does not exist yet | Entity not yet ingested or wrong reference | Distinguish dangling references from processing errors |
| Processor slows down Catalog | Calling Catalog/upstream per entity on each cycle | Reduce work, cache, or move sync to an Entity Provider |
| Relation test is flaky | Asserting before stitching finishes | Poll API with a deadline |
| Entity reappears after deletion | Location/provider still owns the entity | Unregister location or have provider emit removal |
| Fixture UID changes | Entity was unregistered/re-registered | Use `entityRef` instead of UID |
| Duplicate entity skipped | Multiple descriptors share the same identity | Inspect kind/namespace/name and source locations |
| Custom kind not recognized | Processor fails to match `apiVersion`/`kind` or invalid schema | Check `validateEntityKind` and JSON Schema |

The investigation order should be **YAML parse → location/source → Catalog Rules → entity schema/policy → processor → processing status → stitching/relations → Catalog API**.

## 32. Hands-On Exercise

Build a Catalog test suite for DEVOPS_BACKSTAGE:

1. Create a fixture graph containing Group, Domain, System, Component, API, and Resource.
2. Write descriptor tests for envelope, metadata, labels, annotations, and spec.
3. Add invalid cases: missing owner, invalid kind, invalid `apiVersion`, invalid `metadata.name`, and malformed reference.
4. Call `POST /validate-entity` to verify schema validation.
5. Configure `catalog.rules` for required kinds and test location-specific rules.
6. Call `POST /locations?dryRun=true` to check a location without writing to the DB.
7. Write unit tests for a custom processor's `preProcessEntity` and `validateEntityKind`.
8. Ingest the fixture into the Catalog test backend.
9. Poll the final entity via the Catalog API.
10. Verify `ownedBy`, `ownerOf`, `partOf`, `hasPart`, `dependsOn`, `dependencyOf`, `providesApi`, and `apiProvidedBy`.
11. Test a relation pointing to a non-existent target and confirm it is treated as a dangling relation rather than a hard schema error.
12. Add the target entity, wait for stitching, and check the inverse relation.
13. Test duplicate locations, duplicate entity references, unregistering, and orphan cleanup.
14. Write a regression suite for changes to Catalog Rules or processors.

Recording table:

| Item | Result to Verify | Recorded Result |
| --- | --- | --- |
| Descriptor schema | Required fields and data types checked | ... |
| Entity reference | Kind/namespace/name normalized properly | ... |
| Catalog Rules | Kinds/locations allowed or rejected properly | ... |
| Policy | Entity policy returns expected results | ... |
| Processor | Enrichment and validation are deterministic | ... |
| Relations | Forward/inverse relations have accurate `targetRef` | ... |
| Dangling refs | Do not hard-fail merely because target does not exist yet | ... |
| Stitching | Final entity includes complete metadata/relations | ... |
| Catalog API | Query/filter/fields follow contract | ... |
| Lifecycle | Duplicates, unregistration, and orphan cleanup work properly | ... |
| Regression | Legacy fixtures remain valid after changes | ... |

## 33. Checklist Before Merging Catalog Changes

- [ ] Fixtures use accurate `apiVersion` and `kind` for each entity.
- [ ] `metadata.name` and namespace have boundary/uniqueness tests.
- [ ] Required fields for each kind are verified.
- [ ] Labels, annotations, links, and tags have format tests.
- [ ] Entity references use full refs in integration fixtures.
- [ ] Descriptors do not contain `relations`, `status`, or `metadata.uid`.
- [ ] `POST /validate-entity` is used within its schema-validation scope.
- [ ] `POST /locations?dryRun=true` validates locations without writing to the database.
- [ ] Catalog Rules retain default kinds when declaring a global allowlist.
- [ ] Location-specific rules grant only necessary kinds.
- [ ] Custom policies/processors have unit tests.
- [ ] Processors do not query the Catalog inside the processing loop.
- [ ] Processors are deterministic and idempotent.
- [ ] Relation tests read the final entity after stitching.
- [ ] Assertions use `targetRef`, not legacy relation `target`.
- [ ] Forward/inverse relations are verified on both entities.
- [ ] Dangling relations are not confused with invalid schemas.
- [ ] Provider tests cover add/update/remove and ownership.
- [ ] Integration tests use polling with a deadline instead of fixed sleeps.
- [ ] Processing errors/status are inspected and diagnosable.
- [ ] Regression fixtures cover existing data before changing schemas/rules.
- [ ] Alpha Catalog Model Layer APIs are version-pinned and have compatibility tests if used.

Learners complete the **Testing — Testing Entity Descriptors, Relations, and Catalog Rules** topic when they can verify descriptors from syntax through schema, distinguish policies from Catalog Rules and processors, verify relations generated after processing/stitching, handle dangling references properly, and build stable integration tests for the Catalog API. This provides the foundation for **DEVOPS_BACKSTAGE** to keep the Software Catalog consistent as the number of Components, APIs, Resources, Groups, and DevOps integrations grows.

## References

- [Backstage — Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage — The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)
- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
- [Backstage — Custom Processors](https://backstage.io/docs/features/software-catalog/external-integrations/processors/)
- [Backstage — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/)
- [Backstage — Catalog FAQ](https://backstage.io/docs/features/software-catalog/faq/)
- [Backstage — Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/)
- [Backstage — Extending the Catalog Model](https://backstage.io/docs/features/software-catalog/extending-the-model/)
- [Backstage — Catalog Model Layers (Alpha)](https://backstage.io/docs/features/software-catalog/catalog-model-layers/)
- [Backstage — Testing Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/testing/)
- [Backstage — EntityPolicy API](https://backstage.io/api/stable/types/_backstage_catalog-model.index.EntityPolicy.html)
