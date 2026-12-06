# Using Full or Shorthand Entity References in Backstage

## 1. What Are Entity References Used For?

Backstage's **Software Catalog** stores entities describing software and related parts such as Component, API, System, Resource, Group, and User. Entities link to each other via reference fields: a Component belongs to an owning Group, resides in a System, depends on a Resource, or provides an API.

So that these links do not depend on display names or YAML file paths, Backstage uses an **entity reference** — a structured identifier specifying the exact entity referred to. Example:

```text
component:default/payments-api
group:default/platform-team
system:default/payments
api:default/payments-http
```

In the **DEVOPS_BACKSTAGE** module, the Catalog is the foundation connecting ownership metadata with Software Templates, TechDocs, and DevOps integrations. When a template creates a new service, it must record the right owner; when a user views a Component, the portal needs to find the right related System, API, or Resource. Entity references allow plugins to exchange stable identifiers following a single convention.

An entity reference is not a display name, repository URL, YAML path, or auto-generated database ID. It identifies an entity by three parts: **kind**, **namespace**, and **name**.

## 2. Structure of an Entity Reference

The full form of an entity reference is:

```text
<kind>:<namespace>/<name>
```

| Part | Meaning | Example |
| --- | --- | --- |
| `kind` | Entity type in the Catalog | `component`, `group`, `user`, `system`, `api`, `resource` |
| `namespace` | Namespace distinguishing entities with the same kind and name | `default`, `payments`, `platform` |
| `name` | Identifying name of the entity within that namespace and kind | `payments-api`, `platform-team`, `payments` |

For example, `component:default/payments-api` reads as: an entity with kind `Component`, belonging to namespace `default`, named `payments-api`.

The three parts combine to form the identity. Thus, the references below can point to different entities:

```text
component:default/payments-api
component:payments/payments-api
resource:default/payments-api
```

The first two lines differ in namespace; the third differs in kind. `payments-api` alone cannot distinguish all three cases.

### The `default` Namespace

Backstage uses `default` as the default namespace when an entity does not declare a namespace. Therefore, an entity descriptor such as:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
```

has the full identifier:

```text
component:default/payments-api
```

If `metadata.namespace: payments` is declared, the full identifier becomes `component:payments/payments-api`. Namespace is part of the identity, not a decorative label. When multiple teams manage entities with the same name, namespaces prevent collisions and clarify governance scope.

## 3. Full References and Shorthand References

Backstage allows certain shorthand forms when the context already establishes a default kind or namespace. Shorthand does not change the target entity as long as the defaults are applied consistently.

| Form | Example | Interpretation |
| --- | --- | --- |
| Full | `component:default/payments-api` | Includes kind, namespace, and name |
| Namespace omitted | `component:payments-api` | Kind is `component`, namespace is assumed to be `default` |
| Kind omitted | `default/payments-api` | Namespace is `default`, kind comes from context or `defaultKind` |
| Name only | `payments-api` | Both kind and namespace must be determined from context or defaults |

A shorthand reference is only safe when the reader clearly knows the default values. For instance, `payments-api` in a field expecting a `Component` may be interpreted as `component:default/payments-api`; the same string in a field expecting an `API` may be interpreted as `api:default/payments-api`.

Therefore:

- Use full references in metadata linking entities, persisted data, backend integrations, and anywhere context might be lost.
- Use shorthand references when the UI or API already enforces explicit default kind/namespace and users understand the convention.
- Do not strip namespace or kind from a value simply because a repository currently has only one entity with that name. Later, the Catalog may contain entities with the same name in different namespaces.

## 4. Where Do Entity References Appear in the Software Catalog?

References commonly appear in the `spec` of an entity descriptor to form relationships between entities. Example of a Component in the payment system:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: default
  description: Payment processing API
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
  system: system:default/payments
  dependsOn:
    - component:default/customer-profile
    - resource:default/payments-db
  providesApis:
    - api:default/payments-http
```

In this example:

- `spec.owner` points to the Group responsible for owning the Component.
- `spec.system` points to the System the Component belongs to.
- `spec.dependsOn` lists the Components or Resources the service depends on.
- `spec.providesApis` points to the API provided by the Component.
- The TechDocs annotation specifies where documentation is built from according to the repository's TechDocs configuration.

The references above only create meaningful Catalog relations when the target entities are recognized by the Catalog and the relation types are supported. Writing a syntactically valid reference string does not automatically create missing entities; the Catalog needs to ingest the corresponding descriptors via configured locations or providers.

### Relationships Between Entities

```mermaid
flowchart TD
    G[Group<br/>group:default/platform-team] -->|owns| C[Component<br/>component:default/payments-api]
    S[System<br/>system:default/payments] -->|groups| C
    C -->|dependsOn| D[Component<br/>component:default/customer-profile]
    C -->|dependsOn| R[Resource<br/>resource:default/payments-db]
    C -->|providesApis| A[API<br/>api:default/payments-http]
```

Using references, the Catalog builds relations so users can navigate from an owner to the services managed by that team, from a System to its Components, or from a Component to related dependencies and APIs. This enables ownership dashboards and the developer portal experience to reflect a unified software graph.

## 5. Parsing and Stringifying References in TypeScript

In plugins, use the functions from the `@backstage/catalog-model` package to parse and construct entity references. Avoid manually splitting strings with `split(':')` or `split('/')`, because references can be in shorthand form and require applying default kind/namespace.

### Parsing a Full Reference

```ts
import { parseEntityRef } from '@backstage/catalog-model';

const ref = parseEntityRef('component:default/payments-api');

console.log(ref.kind);
console.log(ref.namespace); // default
console.log(ref.name);      // payments-api
```

`parseEntityRef` converts a string into an object with `kind`, `namespace`, and `name` fields. For shorthand references, pass explicit defaults so the result does not depend on implicit assumptions:

```ts
import { parseEntityRef } from '@backstage/catalog-model';

const ref = parseEntityRef('payments-api', {
  defaultKind: 'Component',
  defaultNamespace: 'default',
});
```

Here, the string `payments-api` is interpreted in the context of a Component in namespace `default`. If the caller is unsure of the kind or namespace, require a full reference instead of guessing.

### Converting an Object to a Full Reference

When you have an entity object and need to produce an identifier string to store or pass to another API, use `stringifyEntityRef`:

```ts
import { stringifyEntityRef } from '@backstage/catalog-model';

const entityRef = stringifyEntityRef({
  kind: 'Component',
  namespace: 'default',
  name: 'payments-api',
});

// component:default/payments-api
```

For an entity fetched from the Catalog, you can build the reference from its identifying fields:

```ts
import { stringifyEntityRef } from '@backstage/catalog-model';
import type { Entity } from '@backstage/catalog-model';

export function toEntityRef(entity: Entity): string {
  return stringifyEntityRef({
    kind: entity.kind,
    namespace: entity.metadata.namespace ?? 'default',
    name: entity.metadata.name,
  });
}
```

`stringifyEntityRef` formats according to shared conventions and reduces the risk of malformed strings from missing parts. In real applications, prefer catalog model helpers over building references via string concatenation.

### Comparing Entity References

Do not compare an entity object against a reference string or compare only `metadata.name`. Normalize both to the same format before comparing:

```ts
import {
  parseEntityRef,
  stringifyEntityRef,
} from '@backstage/catalog-model';

const selected = parseEntityRef('component:default/payments-api');
const current = {
  kind: 'Component',
  namespace: 'default',
  name: 'payments-api',
};

const isSameEntity =
  stringifyEntityRef(selected) === stringifyEntityRef(current);
```

Comparison results are only meaningful when both values are interpreted under the same normalization rules. If data comes from user input, validate and handle parse errors before using it.

## 6. Using Full References in Entity YAML

For data persisted in the Catalog, explicitly specify the kind and namespace of related entities. Example of a Group owning a service:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: platform-team
  namespace: default
spec:
  type: team
  profile:
    displayName: Platform Team
  children: []
```

The Component entity references the Group using a full reference:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: default
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
```

The `metadata.name` value is `platform-team`, whereas `profile.displayName` is `Platform Team`. `spec.owner` must point to the `Group` entity identifier, not the display name string. The two values serve different purposes: display name is for humans, while entity reference is for machine-resolvable relations.

When the owner is a User rather than a Group, the reference must specify the User's exact kind and namespace. In many organizations, Groups are used as owners to avoid tying ownership to an individual; which model to choose depends on the organization's governance and identity workflows.

## 7. Entity References in Software Templates

Software Templates typically ask the creator to choose an owner for a new service. Backstage Scaffolder can use the `OwnerPicker` field so users select an entity from the Catalog. Example template schema snippet:

```yaml
parameters:
  - title: Service Information
    required:
      - name
      - owner
    properties:
      name:
        title: Service name
        type: string
      owner:
        title: Owning team
        type: string
        ui:field: OwnerPicker
        ui:options:
          catalogFilter:
            kind: Group
```

The `owner` value returned by the picker is an entity reference, usually in full form. The template can pass that value into the generated descriptor:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ parameters.name }}
spec:
  type: service
  lifecycle: experimental
  owner: ${{ parameters.owner }}
```

This example illustrates template syntax and field pickers; ensure the repository's Scaffolder version and UI schema support the field/options used. With custom pickers or plain text inputs, never assume the user selected a valid entity. Verify that the returned reference has the expected kind and namespace and that the entity exists according to your organization's Catalog workflow.

When the template creates a repository, the owner metadata is written into `catalog-info.yaml`. The Catalog ingests that descriptor to link the Component with the Group; the entity page and ownership dashboard then use the same reference. If the template stores a display name like `Platform Team` in `spec.owner`, the relation may fail to resolve.

## 8. Full References in Plugin APIs and UI

APIs between plugins should pass entity references rather than just names. For example, a backend endpoint can accept a query parameter `entityRef` to identify the target entity:

```text
GET /api/portal/service-health?entityRef=component%3Adefault%2Fpayments-api
```

In the URL, `:` and `/` characters are URL-encoded. The backend must parse the value, validate its format, and check that the caller has permission to view that entity's data. An entity reference is an identifier, **not proof of authorization**; knowing a service's reference does not mean a user is allowed to access all related information.

On the frontend, when a user selects an entity from the Catalog, you can build the identifier string from the object before calling the API:

```tsx
import type { Entity } from '@backstage/catalog-model';
import { stringifyEntityRef } from '@backstage/catalog-model';

export function openServiceHealth(entity: Entity) {
  const entityRef = stringifyEntityRef({
    kind: entity.kind,
    namespace: entity.metadata.namespace ?? 'default',
    name: entity.metadata.name,
  });

  return fetch(
    `/api/portal/service-health?entityRef=${encodeURIComponent(entityRef)}`,
  );
}
```

This snippet focuses on passing identity. Real Backstage applications should use the platform's appropriate API discovery/fetch APIs to handle base URLs, authentication, and middleware; do not hardcode origins or bypass the system's API client.

## 9. Common Errors When Using References

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Entity relation does not appear | `spec.owner`, `spec.system`, or dependency points to the wrong reference | Verify the target entity's kind, namespace, and name |
| Name-only reference parses with the wrong kind | Caller did not pass the appropriate `defaultKind` | Use a full reference or set an explicit default kind |
| Entity created in an unexpected namespace | `metadata.namespace` differs from `default` or was omitted when building the reference | Check the namespaces of both source and target entities |
| Two entities with the same name cause mis-selection | Relying only on `metadata.name` or a shorthand reference | Compare and store full references |
| Owner is not resolved by the Catalog | Used display name or Group has not been ingested yet | Use `group:<namespace>/<name>` and verify the Group exists |
| `parseEntityRef` throws an error | Empty string, invalid syntax, or malformed input | Validate input, handle parse errors, and show a clear message to the user |
| Reference gets mangled when containing slashes/colons | Parsing manually with `split` | Use `parseEntityRef` and `stringifyEntityRef` |
| Template creates entity without an owner | Optional input or custom field did not return a reference | Mark owner required and validate before rendering the descriptor |
| API finds entity but caller is unauthorized | Confusing entity reference with access permissions | Enforce authentication/authorization on the backend |

### Distinguishing Format Errors from Resolution Errors

These two cases are not the same:

- **Malformed reference syntax:** the parser cannot interpret the string into kind, namespace, and name.
- **Valid reference but entity does not exist in the Catalog:** the parser succeeds, but the Catalog has no matching entity or has not ingested the location containing it.

In error handling, report the exact cause. Fixing syntax does not resolve a missing entity; conversely, ingesting another entity does not fix a malformed reference string.

## 10. Hands-On Practice with an Ownership Relation

Carry out in a Backstage development environment or sample repository:

1. Create or locate a Group with `kind: Group`, `metadata.name: platform-team`, and namespace `default`.
2. Create a Component with `metadata.name: payments-api` and `spec.owner: group:default/platform-team`.
3. Register the location containing the descriptors into the Catalog following your environment's workflow.
4. Open the Catalog, find the Component, and verify the owner relation displays the right Group.
5. In a TypeScript playground or plugin test, parse `component:default/payments-api` and stringify it back to verify the full reference.
6. Parse `payments-api` with `defaultKind: 'Component'` and `defaultNamespace: 'default'`; compare the result with the full reference.
7. Test one syntactically invalid reference and one syntactically valid reference whose entity is not yet in the Catalog; observe the two different error types.
8. If using a Software Template, configure `OwnerPicker` to allow selecting only Groups and confirm the generated descriptor stores the full reference.

Simple test example for parse/stringify:

```ts
import {
  parseEntityRef,
  stringifyEntityRef,
} from '@backstage/catalog-model';

describe('entity reference', () => {
  it('round-trips a full reference', () => {
    const parsed = parseEntityRef('component:default/payments-api');
    expect(stringifyEntityRef(parsed)).toBe(
      'component:default/payments-api',
    );
  });

  it('resolves a short name using explicit defaults', () => {
    const parsed = parseEntityRef('payments-api', {
      defaultKind: 'Component',
      defaultNamespace: 'default',
    });
    expect(stringifyEntityRef(parsed)).toBe(
      'component:default/payments-api',
    );
  });
});
```

This is an illustrative test for the `@backstage/catalog-model` package; run it in a workspace with configured dependencies and test runner. Parse/stringify tests verify formatting and default rules, whereas whether an entity actually exists must be checked via the Catalog API or integration tests.

## 11. Rules for Choosing References

| Context | Recommended Usage | Reason |
| --- | --- | --- |
| `spec.owner`, `spec.system`, `spec.dependsOn` | Full reference | Data is persisted and needs stable resolution |
| Template `OwnerPicker` | Accept the reference returned by the picker; validate kind/namespace as required | UI already has selection context from the Catalog |
| Simple name input box | Allow shorthand only if kind/defaults are fixed and validated | Avoids entity name ambiguity |
| API between frontend and backend | Full reference | Does not rely on implicit defaults on either side |
| Comparing two entities | Parse/normalize then stringify with the same rules | Prevents confusing entities sharing the same name |
| Logs or audit trails | Record full reference when identifying an entity | Easy to trace owner and affected object |

A useful rule of thumb is to **use full references as the canonical storage and interchange format**, accepting shorthand references only at UI boundaries where context is well defined. This minimizes bugs as the portal grows, new namespaces are added, or multiple plugins exchange Catalog data.

## 12. Checklist and Completion Criteria

Before putting an entity reference into the Catalog or a plugin, confirm:

- [ ] The target entity's kind is clearly known (`Component`, `Group`, `System`, `API`, `Resource`, or the appropriate type).
- [ ] The entity's namespace is identified; do not assume `default` if metadata declares another namespace.
- [ ] Name is taken from `metadata.name`, not mistaken for display name or repository name.
- [ ] References stored in metadata/contracts include full kind, namespace, and name.
- [ ] If shorthand is used, the caller passes `defaultKind`/`defaultNamespace` or has an equally clear context.
- [ ] Code uses `parseEntityRef` and `stringifyEntityRef`, rather than splitting strings manually.
- [ ] The target entity has been ingested by the Catalog; valid syntax does not replace verifying entity existence.
- [ ] APIs check access permissions separately; an entity reference is not a token or permission.
- [ ] Software Templates store owner references in the proper format and validate selectable entity types.
- [ ] Tests cover full references, shorthand references, invalid values, and multiple namespaces where needed.

Learners complete the topic **Software Catalog — Using Full or Shorthand Entity References** when they can explain the `kind:namespace/name` structure, determine when kind/namespace may be omitted, use `@backstage/catalog-model` helpers to parse and stringify, and establish owner relations between a Component and a Group. This is a foundational skill so ownership metadata, Software Templates, and plugins in **DEVOPS_BACKSTAGE** all refer to the exact same entity.
