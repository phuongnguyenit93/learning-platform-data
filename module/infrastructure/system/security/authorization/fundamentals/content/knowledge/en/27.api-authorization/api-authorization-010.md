# GraphQL field authorization: authorizing down to individual data fields

Minh is permitted to view the **title and state** of document `doc-A-42` in tenant A. The UI displays only those two fields. However, the GraphQL schema also contains `body`, `owner.email`, `internalNotes`, `auditEvents`, and `attachments.downloadUrl`. If the API authenticates only at `POST /graphql` or checks permissions only in the `Query.document` resolver, Minh can craft a query requesting sensitive fields the UI never displays. **This is a field-level authorization flaw**, even when access to the parent object itself is valid.

**GraphQL field authorization** decides and enforces **who may read or write a specific field, of a specific resource, in a specific context**. This check complements rather than replaces object-level authorization, action-based RBAC, attribute-based ABAC, ACL/ReBAC relations, tenant isolation, and obligations such as redaction, MFA, or auditing. Access to an object **does not implicitly** grant access to every field or every related nested object.

This lesson belongs to the **API authorization** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Learners apply the **subject – action – resource – context** model and distinguish authentication from authorization decisions; the focus is server-side enforcement, governed policies, provenance-backed auditing, and testing query paths that leak data via GraphQL.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish **schema exposure**, **operation-level**, **object-level**, **field-level**, and **mutation/input-field authorization** in GraphQL.
- Identify which fields are public, internal, PII, sensitive, computed, nested, or trigger side effects such as `downloadUrl`.
- Design policies grounded in subject, action, **parent object + field**, target objects of nested resolvers, tenant, and context.
- Protect `Query`, `Mutation`, nested resolvers, connection edges/nodes, subscriptions, federated subgraphs, and DataLoaders.
- Understand why **disabled introspection, hidden UI elements, persisted queries, or bare `@auth` SDL directives** do not enforce permissions on their own.
- Handle denied fields via `null`, GraphQL errors, nullable/non-nullable schemas, and prevent leaks through errors, counts, or partial responses.
- Practice TypeScript resolvers/PEPs, permission catalogs, query filtering, and sample policies without trusting client-sent role/tenant/owner values.
- Control authorization caching, batching, aliases/fragments, pagination, TOCTOU, permission changes mid-subscription, and sensitive field actions.
- Design negative test suites proving zero unauthorized data/side effects across the entire response, including `extensions`, `errors`, and downstream caches.

## 2. Why does GraphQL carry distinct authorization risks?

A REST API may return a response shaped by the endpoint author. GraphQL lets **the caller actively choose fields from the schema**:

```graphql
query ReadDocument {
  document(id: "doc-A-42") {
    id
    title
    state
    body
    owner { id email }
    internalNotes
    attachments { id downloadUrl }
  }
}
```

Even if the normal frontend queries only `id/title/state`, a caller can send a modified query or use aliases, fragments, and variables. Any field with a resolver or default value lacking protection becomes an **independent data leak path**.

### Control layers that must not be confused

| Layer | Question | Example |
| --- | --- | --- |
| **Authentication** | Who is the caller? | Token authenticating Minh's account |
| **Operation / function** | May the caller invoke this operation? | `document:read`, `document:update` |
| **Object level** | May the caller access **D42**? | Owner/viewer ACL or project membership |
| **Field level** | May the caller see `D42.internalNotes`? | Auditor/compliance only |
| **Nested object** | May the caller see `owner.email`? | User profile privacy policy |
| **Input field** | May the caller edit `ownerId` or `classification`? | Requires separate action, not editing title |
| **Collection/filter** | Which rows/fields/counts may appear? | `documents` list, `totalCount`, facets |
| **Context** | Which conditions currently apply? | Tenant, MFA, legal hold, risk, policy revision |

**Checking `document:read` on D42 does not prove permission `user:read_email` on its owner or `document:read_internal_notes`.** You must check the matching permission and target resource whenever traversing each relation.

## 3. Running scenario: multi-tenant documents

Suppose the business model:

```text
tenant-A:
  Lan / tp-A-17:
    owner of document doc-A-42
    project editor

  Minh / tp-A-24:
    granted document:read on D42
    lacks read_sensitive or inspect_audit

  Hoa / tp-A-31:
    compliance auditor with appropriate scope

document doc-A-42:
  tenant=A
  owner=tp-A-17
  state=DRAFT
  classification=INTERNAL
  title="Quarterly Plan"
  body="..."
  internalNotes="..."
  auditEvents=[...]
  attachments=[...]
```

Illustrative policy:

- Minh sees `id`, `title`, `state`; `body` only when satisfying `document:read_body` and clearance.
- `internalNotes` is restricted to eligible compliance auditors, not all owners or viewers.
- `owner.id` may be permitted metadata, while `owner.email` falls under separate user-information privacy policy.
- `auditEvents` requires `audit:read_document`, as it can expose sensitive actor IDs.
- `attachments.downloadUrl` is a **file-download capability action**, requiring `attachment:download` and URL TTL/scoping.
- Tenant B documents must never appear in responses to a tenant A principal merely due to colliding IDs/aliases.

### Key point on dynamic fields

`attachments.downloadUrl` might have no DB column of that name; its resolver calls a storage service to **issue a signed URL**. Being computed does not make a field need less authorization. Computed fields can expose data or mint reusable capabilities.

## 4. Illustrative GraphQL schema

```graphql
type Query {
  document(id: ID!): Document
  documents(
    projectId: ID
    first: Int = 20
    after: String
  ): DocumentConnection!
}

type Mutation {
  updateDocument(id: ID!, input: UpdateDocumentInput!): Document!
  transferDocumentOwner(id: ID!, newOwnerId: ID!): Document!
}

type Document {
  id: ID!
  title: String!
  state: String!
  body: String
  owner: User!
  internalNotes: String
  attachments: [Attachment!]!
  auditEvents: [AuditEvent!]!
}

type User {
  id: ID!
  displayName: String!
  email: String
}

type Attachment {
  id: ID!
  filename: String!
  downloadUrl: String
}

type AuditEvent {
  id: ID!
  actorId: ID!
  action: String!
}

type DocumentConnection {
  edges: [DocumentEdge!]!
  pageInfo: PageInfo!
  totalCount: Int
}

type DocumentEdge {
  cursor: String!
  node: Document!
}

type PageInfo {
  hasNextPage: Boolean!
  endCursor: String
}

input UpdateDocumentInput {
  title: String
  body: String
}
```

This is an **illustrative schema**, omitting `DateTime` scalars, pagination validation, ownership restrictions, subscription types, and framework conventions. Making `internalNotes` nullable `String` **does not enforce permissions by itself**; resolvers/serialization/PEPs must decide whether to emit a value.

### Does a field appearing in the schema mean it is public?

**No.** A GraphQL schema describes types and query shapes, not permissions. Even with introspection turned off, callers can learn field names from client bundles, docs, errors, or guessing; never treat schema secrecy as a security boundary.

## 5. Field authorization viewed as subject – action – resource – context

A policy request for `Document.internalNotes` should include:

```json
{
  "subject": {
    "actorAccountId": "account-minh",
    "tenantPrincipalId": "tp-A-24",
    "tenantId": "tenant-A",
    "activeRoles": ["viewer"]
  },
  "action": "document:read_internal_notes",
  "resource": {
    "type": "document",
    "id": "doc-A-42",
    "tenantId": "tenant-A",
    "ownerPrincipalId": "tp-A-17",
    "classification": "INTERNAL",
    "state": "DRAFT"
  },
  "context": {
    "graphqlField": "Document.internalNotes",
    "operationName": "ReadDocument",
    "requestId": "req-502",
    "policyVersion": "graphql-field-v3"
  }
}
```

**This JSON is an illustrative internal policy contract**, not a mandatory format for AuthZEN, OPA, or every PDP. The field path context helps auditing, yet **client-chosen aliases must never serve as the authority source**. Action `document:read_internal_notes` must map from trusted **schema coordinates/semantic fields**.

### Mental formula

```text
CanResolveField(subject, field, parentObject, context) =
  Authenticated(subject)
  AND ActiveTenantMembership(subject, parentObject.tenant)
  AND HasActionPermission(subject, SemanticFieldAction(field))
  AND ObjectPolicyAllows(subject, parentObject)
  AND FieldPolicyAllows(subject, parentObject, field)
  AND ClassificationAndContextAllowed(subject, parentObject, context)
  AND NoApplicableDeny
  AND RequiredObligationsCanBeEnforced
```

This pseudocode is not a concrete policy engine. Public fields may follow another policy; nested fields may require **additional** checks on the target object. Explicit denies or policy-combining algorithms must follow your real engine's semantics rather than assuming Boolean `OR`.

## 6. Trusted vs. untrusted inputs

| Data | Authoritative source | Must not trust by default |
| --- | --- | --- |
| Authenticated actor | Verified token/session | `actorId` in variables |
| Tenant principal/role | Identity/membership service | `X-Role=admin` header |
| Effective tenant | Trusted tenant resolution | Unverified `tenantId` from body |
| Document owner/classification | Canonical DB/PIP | Client-sent `ownerId` |
| Field policy | Governed PAP/PDP | `canReadSensitive=true` |
| Field coordinate | Schema execution resolver metadata | Client-chosen alias |
| Resource ID | Tenant-bound canonical loader | ID in query before lookup |
| Impersonation/delegation | Authorized session/grant store | Unverified `onBehalfOf` |
| Request context | Server-verified MFA/risk/time | Query argument `isMfa=true` |

### Aliases do not change a field into another field

```graphql
query Trick {
  harmless: document(id: "doc-A-42") {
    publicInfo: title
    technicalData: internalNotes
  }
}
```

`technicalData` is a **response key alias**; it does not change `GraphQL field name = internalNotes`. The PEP must evaluate the schema-resolved field, never the alias string.

## 7. Fields of the root object vs. fields of related objects

GraphQL easily creates the illusion that "checking the parent secures all children":

```graphql
query {
  document(id: "doc-A-42") {
    title
    owner {
      id
      email
      securitySettings {
        recoveryEmail
      }
    }
  }
}
```

At `Document.owner`, the server resolves the related `User` object via a trusted foreign key. At `User.email` or `User.securitySettings.recoveryEmail`, it must check **permissions for that user's data** under tenant and privacy policies; permission to read a document does not open the owner's entire profile.

### Parent fields and child fields are two permission layers

```text
Document.owner:
  check document:see_owner_relation on D42
  resolve canonical owner principal

User.email:
  check user:read_email on owner principal
  apply privacy/tenant contextual rules

User.securitySettings.recoveryEmail:
  sensitive field; default deny except explicit privileged action
```

Checking `User.email` by type and `support_agent` role alone without checking **user ID and tenant** is also dangerous: a tenant A support agent could read a tenant B user's email.

## 8. Field resolvers are enforcement points; default resolvers also matter

In many GraphQL servers, when a type field lacks an explicit resolver, the **default resolver** reads the matching property from the parent object. If a repository accidentally returns:

```ts
const doc = {
  id: "doc-A-42",
  title: "Quarterly Plan",
  internalNotes: "Confidential legal note"
};
```

and the schema exposes `internalNotes` without execution-time policy middleware, the default resolver emits the secret string whenever queried.

### Three strategies

| Strategy | Strength | Risk |
| --- | --- | --- |
| **Explicit field resolvers** | Clear action/resource/ctx on sensitive fields | Easy to forget new fields |
| **Schema directives + runtime wrapper** | Configurable policy by coordinate | SDL directives do not enforce alone; miswiring bypasses |
| **Typed authorized projections** | Repository fetches only permitted fields | Projections still need PEPs and nested resolver policies |

An app can combine **deny-by-default for new sensitive fields**, field policy wrappers, and data-layer projections to shrink exposure risk.

### Properties without custom resolvers must still be protected

If `Document.internalNotes` is merely a property without a custom resolver, field-level middleware checks **must cover default field resolvers too**. Codegen or decorators wrapping only explicit custom resolvers leave default-resolved fields exposed.

## 9. Operation permissions differ from field permissions

Suppose actor Minh holds `document:read`:

| Field / action | Hypothetical permission | Minh |
| --- | --- | --- |
| `Query.document` | `document:read` on D42 | Yes |
| `Document.title` | `document:read_metadata` | Yes |
| `Document.body` | `document:read_body` | Potentially no |
| `Document.internalNotes` | `document:read_internal_notes` | No |
| `Document.auditEvents` | `audit:read_document` | No |
| `User.email` | `user:read_email` on target | Policy-dependent |
| `Attachment.downloadUrl` | `attachment:download` on attachment | Not by default |
| `Mutation.updateDocument` | `document:update` + field update policy | Action/field-dependent |

The permission catalog does not need a unique role name for **every** field when groups of fields share a policy; semantic actions like `document:read_sensitive` can cover multiple fields. However, fields with distinct impacts such as `downloadUrl`, `auditEvents`, and `owner.email` should not implicitly share one `isDocumentViewer` flag.

## 10. Block fields before fetching sensitive data

Suboptimal:

```ts
async function internalNotes(parent, _args, ctx) {
  const sensitive = await db.documents.readInternalNotes(parent.id);
  if (!ctx.user.roles.includes("auditor")) return null;
  return sensitive;
}
```

Although the response may be `null`, sensitive data was already fetched into runtime memory before authorization ran. It can leak via debug tracing, exceptions, logging, or downstream service side effects. Better:

```text
Verify trusted principal/tenant
  -> load minimal canonical policy attributes
  -> authorize field action + resource + context
  -> fetch authorized sensitive value
  -> redact/format/return with obligations
```

### What if metadata is needed to evaluate the check?

To decide field permissions, the server may need **internal metadata** (owner ID, classification, tenant) that the caller may not see. Reading those attributes inside a protected server-side PIP/DB path is legitimate for policy evaluation; **never serialize them to the client** without permission. The rule is to avoid fetching or emitting **unnecessary sensitive content** prior to Permit.

## 11. TypeScript: field resolver checking on the current object

Example with a TypeScript GraphQL server (illustrative interfaces):

```ts
type TrustedContext = Readonly<{
  actor: { accountId: string };
  tenantPrincipal: {
    id: string;
    tenantId: string;
    entitlementVersion: number;
  };
  requestId: string;
  authorization: AuthorizationService;
  documents: DocumentRepository;
}>;

type DocumentParent = Readonly<{
  id: string;
  tenantId: string;
  version: number;
}>;

const resolvers = {
  Document: {
    internalNotes: async (
      parent: DocumentParent,
      _args: unknown,
      ctx: TrustedContext
    ): Promise<string | null> => {
      const document = await ctx.documents.loadPolicyAttributes({
        tenantId: ctx.tenantPrincipal.tenantId,
        documentId: parent.id
      });
      if (!document ||
          document.tenantId !== ctx.tenantPrincipal.tenantId) {
        throw new ForbiddenError();
      }

      const raw: unknown = await ctx.authorization.evaluate({
        subject: {
          accountId: ctx.actor.accountId,
          principalId: ctx.tenantPrincipal.id,
          tenantId: ctx.tenantPrincipal.tenantId
        },
        action: "document:read_internal_notes",
        resource: {
          type: "document",
          id: document.id,
          tenantId: document.tenantId,
          ownerPrincipalId: document.ownerPrincipalId,
          classification: document.classification,
          state: document.state,
          version: document.version
        },
        context: { requestId: ctx.requestId }
      });
      const decision = parseValidatedDecision(raw);
      if (decision.effect !== "PERMIT") {
        // Pick error/null per contract, avoiding leaking sensitive reasons.
        return null;
      }

      await enforceMandatoryReadObligations(decision);
      return ctx.documents.readInternalNotesAuthorized({
        tenantId: document.tenantId,
        documentId: document.id,
        expectedVersion: document.version,
        securityDecision: decision
      });
    }
  }
};
```

This is **pseudocode not meant for direct production use**: interfaces, PDP adapters, repositories, error mappers, and audit obligations must be implemented. `readInternalNotesAuthorized` must enforce tenant, action scope, and freshness per policy; **merely receiving a `securityDecision` parameter does not prove data remains valid**. If sensitive reads require strict revocation consistency, add re-checks/version fencing before releasing data.

### Do not trust `parent` blindly

`parent.id` may come from a parent resolver, cache, or another service's object. It is a locator, **not proof of object authorization**. Always resolve canonical tenant/resource and avoid letting client-influenced `parent.tenantId` read across tenants.

## 12. Directives in SDL: declaring policy does not mean enforcing it

GraphQL SDL can use custom directives to declare requirements:

```graphql
directive @requiresPermission(
  action: String!
) on FIELD_DEFINITION

type Document {
  id: ID!
  title: String! @requiresPermission(action: "document:read_metadata")
  body: String @requiresPermission(action: "document:read_body")
  internalNotes: String
    @requiresPermission(action: "document:read_internal_notes")
  auditEvents: [AuditEvent!]!
    @requiresPermission(action: "audit:read_document")
}
```

**A directive definition in the schema is merely metadata** until runtime or build tooling actually reads the directive, **wraps/replaces field resolvers**, and enforces context and resource policies. Never assume a framework automatically understands `@requiresPermission`.

### What must the wrapper do?

A schema transformer/middleware should:

1. Identify annotated field coordinates (`Document.internalNotes`) and action mappings in the catalog.
2. Apply to **both custom resolvers and default resolvers**.
3. Receive trusted context from the server, never reading users/roles from GraphQL arguments.
4. Resolve resource/tenant/owner/classification from authoritative sources.
5. Call the PDP or authorization service, handling Deny/NotApplicable/Indeterminate/timeouts.
6. Enforce audit, redaction, step-up, and context constraints before releasing values.
7. Avoid fetching/serializing sensitive properties prior to permission confirmation where that causes exposure.
8. Audit by field/action/resource and format GraphQL errors per contract.
9. Include regression tests so **newly added fields cannot skip policy requirements**.

### Minimal wrapper example

```ts
function protectFieldResolver(
  originalResolve: GraphQLFieldResolver<unknown, TrustedContext>,
  policy: FieldPolicyDefinition
) {
  return async (source, args, context, info) => {
    const canonicalResource = await policy.resolveResource({
      source, args, context, info
    });
    if (!canonicalResource) throw new ForbiddenError();

    const decision = await context.authorization.authorizeField({
      action: policy.action,
      resource: canonicalResource,
      subject: context.tenantPrincipal,
      fieldCoordinate: policy.fieldCoordinate
    });
    if (!isValidatedPermit(decision)) {
      return handleDeniedField(info, policy);
    }
    await enforceRequiredObligations(decision.obligations);
    return originalResolve(source, args, context, info);
  };
}
```

**Pseudocode:** types/helpers express the contract only, not a ready-to-run GraphQL plugin. `originalResolve` may be the default field resolver or a custom resolver; `resolveResource` must not trust unverified parent/args. If `handleDeniedField` returns `null` for a `String!` field, non-null propagation applies per the GraphQL spec; design response policies accordingly.

### Is annotating only sensitive fields enough?

If a developer adds `Document.bankAccountNumber` and forgets the directive, the field leaks. A "secure-by-default" model can require **every field on sensitive types to declare a classification/permission mapping**, or deny unmapped fields at runtime. Depending on the system, `id`, `__typename`, or public metadata may be explicitly mapped public; you need not call a remote PDP for harmless scalars, yet every field must be covered intentionally.

## 13. Place policies in schema, domain, or database?

| Layer | What it should do | Limitations |
| --- | --- | --- |
| **Schema directive / resolver wrapper** | Declare field semantics, check before returning each field | Can be bypassed via REST, workers, raw repositories |
| **GraphQL operation resolver** | Check actions on Query/Mutation, resolve canonical objects | Nested fields need dedicated policies |
| **Domain authorization service** | Centralize subject/action/resource/context shared with REST/RPC | Needs PEPs at callers and consistent metadata |
| **Repository/query projection** | Fetch only permitted columns/rows; tenant-scoped SQL | Does not know all business SoD/ABAC rules |
| **DB RLS/column privileges** | Defense in depth if raw SQL drops tenant/row constraints | Does not replace GraphQL field policies/obligations |
| **PDP/PIP/PAP** | Consistent policies, trusted attributes, versioning/review | Needs proper enforcement on every path |

A **layered architecture** usually beats either extreme ("resolvers do everything" or "database does everything"). For example, `User.email` can be guarded by field policy at resolver/domain while the data layer selects the column only after Permit. Because GraphQL is rarely the sole entry point to that data, business invariants should be shared with REST and workers.

### Avoid conflicting double-authorization

If `Query.document` Permits via ACL while nested `Document.body` Denies via classification, **that may be intentional design**. Yet if the GraphQL wrapper evaluates an old policy while the domain uses a new policy, different paths may wrongly allow or deny. Govern policy versions, decision semantics, and parity tests for the same actions.

## 14. DataLoader: preventing caches from serving data to the wrong person

DataLoader batches `owner` or `document` lookups and caches results by key. If the cache is **process-global**:

```ts
// WRONG: global loader shared across requests/tenants/actors.
const userLoader = new DataLoader(async (ids) => {
  return db.users.findByIds(ids);
});
```

then an admin request loading a user profile with full email can cache and serve it to a viewer. Likewise, keying solely by `documentId` can collide between tenant A and tenant B if IDs are locally scoped.

### How to design safely

- Instantiate loaders **per-request** bound to the trusted tenant principal and authorization context.
- Batch keys must include full **tenant/resource identifiers** per canonical identity.
- Never share **sensitive projection caches** across different field-permission scopes.
- If shared caching is needed, partition by principal/tenant/action/field policy + resource/entitlement/policy version, or cache only safe metadata and authorize on read.
- Preserve batch result ordering and key mapping; never return user B's row for key A when queries return out-of-order rows.
- When roles/ACLs/classifications change, cached decisions/data must respect invalidation/freshness SLAs.
- Never treat DataLoader as authorization middleware; batch functions must also enforce tenant/row filters properly.

### Request-scoped loader pseudocode

```ts
function createDocumentLoaders(ctx: TrustedContext) {
  const tenantId = ctx.tenantPrincipal.tenantId;

  return {
    policyAttributes: new DataLoader<string, DocumentPolicyAttrs | null>(
      async (ids) => {
        const rows = await db.documents.loadPolicyAttributesByIds({
          tenantId,
          documentIds: [...ids]
        });
        const byId = new Map(rows.map(row => [row.id, row]));
        return ids.map(id => byId.get(id) ?? null);
      }
    ),
    // Sensitive projection populated only when caller holds matching rights.
    body: new DataLoader<string, string | null>(
      async (ids) => {
        return secureProjectionService.loadBodiesAuthorized({
          ctx, tenantId, documentIds: [...ids]
        });
      }
    )
  };
}
```

This is a **design pattern**; it does not prove `loadBodiesAuthorized` checks every object and field properly—that function **must** enforce authorization per key. If the caller has access to D42 yet not D43, batch results must not return D43's body merely because they share a tenant.

### Distinguish data caching from decision caching

Caching `owner.email` by user ID from an admin differs from caching `CanReadEmail(actor,user)`. With data caches, field resolvers must still verify permissions before every release. With decision caches, scope keys by action/object/context/versions. Bugs happen when developers confuse "data was already loaded" with "data was already authorized".

## 15. Nulls, GraphQL errors, and non-null propagation

In GraphQL, a nullable field such as `internalNotes: String` may return `null` when data is absent **or** when policy hides that field. However, this must be specified in the API contract:

```json
{
  "data": {
    "document": {
      "title": "Quarterly Plan",
      "internalNotes": null
    }
  }
}
```

If the resolver **throws** an authorization error, GraphQL returns `errors` with `path` and sets the field to `null`. Errors must be sanitized; never put policy internals, unauthorized IDs, secret role names, or PII into `message`/`extensions`.

### Non-null bubbling

If a field is declared `internalNotes: String!` yet the resolver denies by returning `null` or throwing, GraphQL enforces **non-null propagation**: the nearest nullable ancestor becomes `null`, potentially nulling out the entire object, list element, or `data` depending on type structure. Do not mark every sensitive field `!` assuming "deny returns null" without considering response impact.

| SDL | Expected denied field | Consequence to evaluate |
| --- | --- | --- |
| `internalNotes: String` | `null` or field error | Parent can still survive |
| `internalNotes: String!` | Cannot validly produce null | Propagates error to nearest nullable parent |
| `owner: User!` + `User.email: String` | Email can be null | Owner object can remain valid |
| `edges: [Edge!]!` with `node: Document!` | If node denied as null | Can propagate, wiping out entire list/connection |

**No single handling fits every product.** Fields can be nullable, return opaque/redacted objects, live only under separate Queries/actions, or fail the entire operation for ultra-sensitive fields. Avoid leaking existence/data via differing messages and ensure clients understand the semantics.

### Error vs. silent null

- **Silent null:** simple for optional fields, though clients may struggle to tell "empty" from "forbidden".
- **GraphQL error with public code:** tells client `FORBIDDEN_FIELD`, yet may reveal the field/resource contains data or exists.
- **Fail whole operation:** fits certain sensitive actions or when mandatory audit obligations fail; can impact availability.

Choose based on **data classification, privacy contracts, and product UX**, avoiding REST/GraphQL inconsistencies that create bypasses. Detailed diagnostics belong in authorized audits/tracing, never exposed to under-scoped callers.

## 16. Authorization must check the exact executed field selection

Callers can use fragments:

```graphql
fragment Sensitive on Document {
  internalNotes
  attachments { downloadUrl }
}

query View($includeSecrets: Boolean!) {
  document(id: "doc-A-42") {
    title
    ...Sensitive @include(if: $includeSecrets)
  }
}
```

Or aliases:

```graphql
query {
  a: document(id: "doc-A-42") { internalNotes }
  b: document(id: "doc-A-43") { internalNotes }
}
```

GraphQL execution may resolve the same field multiple times across **different parent objects**. Never evaluate `Document.internalNotes` once for D42 and reuse Permit for D43. Even though both aliases share the same field coordinate, **resource ID and context differ**.

### Why isn't AST parsing alone sufficient?

A gateway can inspect the query AST to **detect sensitive fields pre-execution**, cap complexity, or reject invalid operations. Yet the AST **does not always know** which rows/objects resolvers will return (e.g., lists, search, unions/interfaces). Runtime resolvers/domain layers **must still check the actual canonical resource**.

### `@skip`/`@include` directives are not security mechanisms

If the client passes `includeSecrets=false`, the field need not resolve; when `true`, policy must run. Never treat client-supplied conditional directives as permissions. Skipping a sensitive field once does not prove the caller has access when requesting it next time.

## 17. Unions, interfaces, and runtime types

A query may use inline fragments by type:

```graphql
query {
  search(term: "quarterly") {
    __typename
    ... on Document {
      title
      internalNotes
    }
    ... on User {
      displayName
      email
    }
  }
}
```

If `search` returns union `Document | User`, each concrete type carries **its own field actions and object policies**. Never check one generic `search:read` permission and allow reading `User.email` or `Document.internalNotes` just because the fragment matches the schema.

### Interface resolvers and abstract types

When a field is declared on an interface and implemented on concrete types, policies need explicit **inheritance/override rules**: `Node.id` may follow each resource type's policy, whereas a generic `Node.owner` may not behave identically for Document/Invoice/Secret. A schema wrapper applying directives only to interfaces while missing concrete field resolvers can leave bypasses.

### `__typename` and metadata

`__typename` is provided by GraphQL execution and can reveal object types. While not a channel returning secret payloads, if the **existence or type** of a resource must stay hidden, parent resolvers/collections must filter out unauthorized objects before they enter schema resolution. You cannot return a private object and expect field policies to hide all existence leaks.

## 18. Lists and connections: filter authorized sets before paginating

GraphQL connections commonly include:

```graphql
query Documents($first: Int!, $after: String) {
  documents(first: $first, after: $after) {
    totalCount
    edges {
      cursor
      node {
        id
        title
        internalNotes
      }
    }
    pageInfo { hasNextPage endCursor }
  }
}
```

Unsafe:

```ts
// WRONG: fetches 20 tenant docs then filters permissions in Node resolver.
const page = await db.documents.findMany({
  tenantId, limit: 20
});
return {
  edges: page.map(x => ({
    cursor: encodeCursor(x),
    node: canRead(x) ? x : null
  })),
  totalCount: await db.documents.count({ tenantId })
};
```

Flaws include: returning `null` for `Document!` nodes, `totalCount` leaking counts of unauthorized objects, pageInfo/cursors revealing positions of private data, false empty pages when valid objects exist, and facets computed over unauthorized data.

### Right logical sequence

```text
Verified principal + effective tenant
  -> authorized object predicate (tenant/ACL/ownership/ABAC)
  -> business filters
  -> ORDER BY + cursor/pagination on authorized set
  -> count/facet/pageInfo from authorized set
  -> per-field projection authorization
  -> GraphQL serialization
```

If `Document.internalNotes` is Denied while `Document.title` is Permitted, field policy can return null/redacted **after the object enters the authorized set**. If the entire object is unreadable, exclude it from the set or fail the operation per contract—never return a placeholder object exposing its ID.

### Cursors and pagination

Cursors should bind to sort/scope/tenant/filter/authorization snapshots where needed, with appropriate integrity/opaque encoding; never let a tenant A cursor page through tenant B. `hasNextPage` and `totalCount` must reflect the **authorized set**, or be obfuscated/disabled by policy when counts leak info.

## 19. Illustrative SQL: object filtering and field projection

PostgreSQL query example returning **metadata only** for the current principal, without fetching `internal_notes`:

```sql
SELECT d.id, d.title, d.state, d.version
FROM documents AS d
WHERE d.tenant_id = :verified_tenant_id
  AND d.project_id = :verified_project_scope
  AND d.classification_rank <= :verified_clearance
  AND (
    d.owner_principal_id = :verified_principal_id
    OR EXISTS (
      SELECT 1
      FROM document_acl AS a
      WHERE a.tenant_id = d.tenant_id
        AND a.document_id = d.id
        AND a.principal_id = :verified_principal_id
        AND a.permission_code = 'document:read'
        AND a.status = 'ACTIVE'
    )
  )
ORDER BY d.id
LIMIT :validated_page_size;
```

This is an **illustrative fragment**, not a complete policy: it omits active principal checks, `document:list` permission, explicit denies, group grants, expiry, policy context, search filters, and cursor semantics. Table `document_acl` is an example.

The `internalNotes` resolver runs a separate query **after Permit**:

```sql
SELECT d.internal_notes
FROM documents AS d
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id
  AND d.version = :expected_resource_version;
```

Do not interpret the second `SELECT` as authorizing the field by itself: PEP/PDP must verify `document:read_internal_notes` beforehand with proper consistency checks. For ultra-sensitive fields, DB views/stored functions/column privileges alongside repository guards provide defense in depth against raw-query risks.

## 20. Mutations: authorize individual input fields, not just output fields

GraphQL field authorization covers more than reads:

```graphql
mutation {
  updateDocument(
    id: "doc-A-42",
    input: {
      title: "New plan",
      body: "Content",
      ownerPrincipalId: "tp-A-attacker",
      classification: "PUBLIC"
    }
  ) {
    id
    title
  }
}
```

If `UpdateDocumentInput` allows `ownerPrincipalId` or `classification`, controller/domain **must not** assume anyone holding `document:update` may alter those two fields. Sensitive fields require separate actions like `document:transfer_ownership` or `document:change_classification`, with dedicated validation and workflows/approvals.

### Input schemas cannot replace authorization

Omitting sensitive fields from `UpdateDocumentInput` is a great **attack-surface reduction**: callers cannot submit them via ordinary updates. Yet if another mutation `transferDocumentOwner` exists, it must still verify action, actor, active target owner, tenant, SoD, and object state.

| Mutation/input | Permission | Constraints |
| --- | --- | --- |
| `updateDocument.title` | `document:update_title` or content update | Owner/editor, DRAFT |
| `updateDocument.body` | `document:update_body` | Classification/clearance/state |
| `transferDocumentOwner.newOwnerId` | `document:transfer_ownership` | Target same tenant, version, approval |
| `changeDocumentClassification.level` | `document:reclassify` | Policy and clearance |
| `createShareGrant.targetId` | `document:share` | Grantable scope/recipient |
| `updateProfile.mfaEnabled` | `identity:change_security_settings` | Step-up and actor identity |

**Never return a forbidden field simply because the mutation wrote successfully.** Mutation output selections must be authorized just like Queries; an actor permitted to update one state may still be barred from reading other sensitive fields in the response.

## 21. TypeScript: updating fields via allowlists and dedicated actions

```ts
type UpdateDocumentInput = Readonly<{
  title?: string;
  body?: string;
}>;

async function updateDocumentMutation(
  _parent: unknown,
  args: { id: string; input: UpdateDocumentInput },
  ctx: TrustedContext
) {
  const input = validateAllowedEditableFields(args.input);
  const doc = await ctx.documents.loadPolicyAttributes({
    tenantId: ctx.tenantPrincipal.tenantId,
    documentId: args.id
  });
  if (!doc) throw new NotFoundError();

  if (input.title !== undefined) {
    await ctx.authorization.requirePermit({
      subject: ctx.tenantPrincipal,
      action: "document:update_title",
      resource: doc
    });
  }
  if (input.body !== undefined) {
    await ctx.authorization.requirePermit({
      subject: ctx.tenantPrincipal,
      action: "document:update_body",
      resource: doc
    });
  }

  return ctx.documents.updateAllowedFieldsIfAuthorized({
    tenantId: ctx.tenantPrincipal.tenantId,
    documentId: doc.id,
    expectedVersion: doc.version,
    verifiedActorAccountId: ctx.actor.accountId,
    allowedFields: input
  });
}
```

**Pseudocode:** `validateAllowedEditableFields` must reject/ignore extra fields per contract to stop mass assignment; `updateAllowedFieldsIfAuthorized` must **genuinely guard state/tenant/permission/version at commit**, not merely carry "Authorized" in its name. Handle empty payloads explicitly (no-op vs. reject); if title and body require separate actions, Permit on one **is not** enough for both. Sensitive fields inside nested inputs also require validation.

### Race: policy valid at check time yet invalid at commit

If the document moves from `DRAFT` to `PUBLISHED` or editor access is revoked after PDP Permit yet before DB commit, revalidate/version-fence per consistency contract. Example guarded update:

```sql
UPDATE documents
SET title = :validated_title,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
  AND state = 'DRAFT'
  AND version = :expected_version
RETURNING id, version;
```

The SQL statement above **does not check roles/ACLs/field permissions** residing in external stores; those must be protected via transactions/locks/revisions/stronger checks as appropriate. Never retry by stripping `WHERE state/version`.

## 22. Query.document, node(id), and global ID access

Some GraphQL APIs implement the `Node` interface:

```graphql
interface Node { id: ID! }

type Query {
  node(id: ID!): Node
}
```

If `node(id)` decodes a global ID and returns the object regardless of type/tenant/owner, it becomes an **alternate BOLA/IDOR path** even when `Query.document` is secured.

```graphql
query Bypass {
  node(id: "opaque-D42") {
    __typename
    ... on Document {
      internalNotes
    }
  }
}
```

**Opaque IDs are not permissions**: hard-to-guess base64/UUID/ULID strings do not replace action/object checks. `Query.node` must resolve canonical objects, tenants, and policies by concrete resource type; field resolvers still check `internalNotes`. The same applies to `nodes(ids: [...])`, Relay connections, `_entities` in federation, and any batch ID lookup.

### Tenant-encoded IDs still require verification

An ID like `tenantA:document:D42` may embed a tenant, yet callers can forge or copy it. Never treat the tenant inside a client-provided ID as authoritative without verifying the resource's tenant in DB/PIP. **A global ID is merely a locator**, never proof of entitlement.

## 23. Subscriptions: permissions do not freeze after connecting

Subscriptions can emit multiple events over WebSockets or other transports:

```graphql
subscription {
  documentUpdated(projectId: "project-A1") {
    id
    title
    internalNotes
    owner { email }
  }
}
```

A user may be authorized when subscribing at `t1` yet lose permissions at `t2`; a new event arrives at `t3`. If the server authenticates only at WebSocket handshake and checks `project:subscribe` once, sensitive data continues streaming out.

### Check at three points

1. **Connection/handshake:** authenticate session/token and caller origin.
2. **Subscription registration:** check subscribe action, project/tenant scope, event types, and requested fields.
3. **Every protected payload emission:** verify actor/principal, field/object policy, and freshness per revocation contract; never broadcast sensitive objects and let the client filter.

Calling a remote PDP for every scalar event is not always necessary if the architecture uses **scope-bound authorization snapshots + revisions/invalidation** proving freshness. Yet there must be a mechanism handling role/ACL/tenant/classification changes.

### Filter subscriptions by object, not topic alone

`topic=tenant-A/project-A1` can carry both public D42 and private D99. Permission `project:subscribe` does not give listeners `document:read` on **every** document in the project. When events arrive, verify ACL/owner/classification of the resource and per-principal field projection.

### Replay/reconnect

A cursor/event ID from an earlier subscription does not preserve replay rights after role revocation. On reconnect, reauthenticate/re-evaluate scope; on history replay, check permissions per event/object against the policy and defined timestamp rather than relying on unbounded historical snapshots.

## 24. GraphQL Federation: the gateway is not the sole checkpoint

In federated GraphQL, queries traverse a gateway/router to multiple subgraphs:

```mermaid
flowchart TD
  C["GraphQL client"] --> G["Gateway / router"]
  G --> D["Documents subgraph"]
  G --> U["Users subgraph"]
  G --> A["Audit subgraph"]
  D --> DP["Document authz / PIP"]
  U --> UP["User email field authz"]
  A --> AP["Audit field authz"]
```

The gateway can validate tokens, cap query complexity, and check some operations, yet the `Users` subgraph owns `User.email` privacy policies and related resource metadata. A router might take an entity representation from `Documents` and call `Users.__resolveReference`: entity resolution endpoints **must also check tenant/object/field**, never trusting parent/gateway that the user was cleared for every field.

### Three trust boundaries

- **Client → gateway:** authenticate user, restrict query shapes/operations per policy.
- **Gateway → subgraph:** authenticate service caller and protect actor/tenant/entitlement evidence, audience, integrity.
- **Subgraph → data/backend:** resolve canonical resources and enforce local field/object policies or call a shared PDP.

An `X-Tenant-ID` header added by the gateway is untrusted if the subgraph also exposes a public endpoint where clients can send the same header. Use private networking, mTLS or audience-bound tokens, and **strip spoofed headers** at ingress.

### Direct subgraph access

If a subgraph is accidentally exposed publicly, attackers bypass gateway query limits and directive policies by calling it directly. Subgraphs still need authentication/authorization on protected fields rather than relying solely on "the router checked it".

### Policy drift across services

If Documents subgraph revoked an ACL while Users subgraph still serves a cached Permit on `owner.email`, results diverge. Use policy versions, reliable entitlement freshness, events/outboxes/revalidation per risk, and cross-subgraph tests.

## 25. Incremental delivery: `@defer`, `@stream`, and partial responses

Some GraphQL servers support deferred fields/streamed lists:

```graphql
query {
  document(id: "doc-A-42") {
    title
    ... @defer {
      internalNotes
    }
    attachments @stream(initialCount: 1) {
      filename
      downloadUrl
    }
  }
}
```

**This example applies only when the server and GraphQL version support those incremental delivery directives.** A secret field may resolve/emit in a patch **after** the initial payload. Never assume initial-response authorization suffices for subsequent patches emitted after permissions or resource states change.

### Points to verify

- Field policy runs inside the deferred field's resolver.
- For long-lived streams, session/ACL/revocation freshness is enforced at emission time.
- Patch `errors`/`extensions` never contain secret values on Deny.
- Field nullability/error propagation is handled cleanly in the incremental response contract.
- Caches/proxies never merge principal A's patch into B's response.
- Aborted streams stop emitting data promptly once sessions terminate per SLA.

**The same rules apply to GraphQL subscriptions**, differing only in timing and delivery mechanism. Never delegate deferred-field authorization to the frontend.

## 26. Persisted queries and operation allowlists do not replace field policies

A system may permit only pre-deployed/pre-registered **persisted queries**. This stops clients from crafting arbitrary selection sets, aids complexity control, and governs compatibility, yet:

- An allowed query may still contain `User.email` or `Document.internalNotes`.
- The same persisted query can run with **different object IDs/tenants/actors** via variables.
- A query valid at registration time may hit revoked user permissions at runtime.
- Resolvers can still return unauthorized nested rows/fields due to bugs.
- Persisted mutations still require input validation and action/object checks.

### Query hashes carry no permission

```text
persistedQueryHash = SHA256(queryText)

Hash matches allowlist:
  => query shape is registered.
  != actor is permitted to read D42.internalNotes.
```

A query ID/hash is also not a credential. If the server allows arbitrary query registration or leaves a debug endpoint accepting raw queries, include that in your threat model. Use operation allowlists **alongside** PEPs/PDPs, never as a replacement.

## 27. Depth, complexity, aliases, and field cost

A caller can submit deeply nested relations, hundreds of aliases, or huge pagination sizes, causing **N+1 PDP/DB calls** and overload:

```graphql
query {
  a: document(id: "D42") { owner { manager { email } } }
  b: document(id: "D43") { owner { manager { email } } }
  c: document(id: "D44") { attachments { downloadUrl } }
}
```

This is primarily an **availability/resource abuse** issue, yet it impacts authorization too: thousands of field checks can time out services, tempting developers to disable security middleware for speed.

### Mitigations

- Limit query depth, complexity/field cost, alias counts, batch sizes, and pagination.
- Rate limit by account/tenant/service principal and scope.
- Use batched PDP/PIP calls with clear contracts to avoid N+1, still evaluating **per resource/field**.
- Cache policy attributes request-scoped rather than caching global user Permits across objects.
- Enforce timeouts/resource budgets; whenever PDP/PIP cannot prove Permit, never fail open.
- Monitor field-check counts, denied fields, slow policy calls, and data volume per operation.
- Assign explicit costs to `downloadUrl`/expensive nested fields and export-like operations.

**Query complexity limits are not object authorization.** A query requesting just 1 `internalNotes` field is still a serious breach if the actor lacks permission.

### Batch PDPs must not conflate contexts

A PDP may receive a batch:

```text
CheckMany:
  (Minh, read_internal_notes, D42)
  (Minh, read_internal_notes, D43)
  (Minh, read_email, owner-of-D43)
```

Never apply the first result to the remaining items. Each item has **its own action, canonical resource, tenant, and field semantics**; result mapping must preserve exact keys/order and fail closed on missing decisions.

## 28. Illustrative Rego v1 policy for reading sensitive fields

This **Rego v1** example expresses only part of the conditions for `Document.internalNotes`:

```rego
package graphql.document_field

import rego.v1

default allow := false

valid_tenant if {
  input.subject.membership_active == true
  input.subject.tenant_id == input.resource.tenant_id
}

has_sensitive_role if {
  some i
  input.subject.active_roles[i] == "compliance_auditor"
}

valid_scope if {
  input.context.project_scope_verified == true
  input.context.field_coordinate == "Document.internalNotes"
  input.action == "document:read_internal_notes"
}

allow if {
  valid_tenant
  has_sensitive_role
  valid_scope
  input.resource.classification == "INTERNAL"
  input.resource.state != "DELETED"
  input.context.audit_obligation_supported == true
}
```

**Educational policy pseudocode; never deploy verbatim to production.** It omits user authentication, role assignments, permission catalogs, project memberships, object ACLs, explicit denies, multi-level clearances, legal holds, purpose, MFA, and policy versions. Flags like `membership_active`/`project_scope_verified`/`audit_obligation_supported` must originate from **trusted server/PIP sources**, never GraphQL variables. This sample limits to `INTERNAL` for illustration, not asserting compliance auditors can always read all internal data.

### PDP adapters must validate responses

Boolean `allow` in the Rego sample does not mean every PDP returns `{"effect":"PERMIT"}`. Adapters must understand real protocols, distinguishing evaluation failures, missing data, `undefined`, timeouts, indeterminate results, and obligations. The PEP **releases the field value only upon receiving a valid Permit** per contract.

## 29. Response filtering: avoid leaks through `errors`, `extensions`, and tracing

A Denied field can still leak secrets via side channels:

```json
{
  "data": {"document": {"internalNotes": null}},
  "errors": [{
    "message": "Forbidden: note says confidential acquisition",
    "path": ["document", "internalNotes"],
    "extensions": {
      "exception": {
        "sql": "SELECT internal_notes FROM documents ...",
        "currentOwnerEmail": "private@example.invalid"
      }
    }
  }]
}
```

**Never return exception internals, SQL text, field values, account details, or policy evaluation traces to unauthorized clients.** Return designed error codes, sufficiently generic messages, and correlation IDs; send detailed diagnostics only to access-controlled telemetry after scrubbing secrets/PII.

### Timing and existence leaks

If populated `internalNotes` takes 300 ms while empty takes 1 ms, actors can infer values indirectly. Not every timing difference demands constant time, yet for highly sensitive resources, minimize permission-dependent lookups, use uniform error semantics, and weigh side-channel risks.

### Does the field path leak the schema?

`errors[].path` normally echoes the response path/alias per GraphQL behavior. That reveals the requested field/alias name, which the caller already sent in the query. The main hazard is **messages/extensions/side effects carrying unauthorized data**; still define error contracts hiding resource existence/classification from Denied callers.

## 30. Auditing field access: record exact actor, field, and object

An illustrative internal audit event:

```json
{
  "eventType": "graphql_field_access_evaluated",
  "requestId": "req-502",
  "operationName": "ReadDocument",
  "schemaCoordinate": "Document.internalNotes",
  "actorAccountId": "account-minh",
  "tenantPrincipalId": "tp-A-24",
  "tenantId": "tenant-A",
  "resourceType": "document",
  "resourceId": "doc-A-42",
  "resourceVersion": 8,
  "action": "document:read_internal_notes",
  "policyVersion": "graphql-field-v3",
  "decision": "DENY",
  "reasonCode": "FIELD_PERMISSION_MISSING",
  "enforcementOutcome": "NOT_RELEASED"
}
```

**Illustrative, not a mandatory audit schema.** In queries spanning thousands of fields, logging every scalar can explode volume; identify security-critical fields needing detailed audits, structured aggregation, or batch evidence, while **never losing the ability to tell who read ultra-sensitive content** when policy requires.

### Three outcomes to separate

1. **Operation accepted:** transport/query valid and actor authenticated.
2. **Authorization decision:** field/object/action Permitted or Denied.
3. **Enforcement outcome:** whether the field value/download URL was actually released or the mutation committed.

A `decision=DENY` proves nothing if the resolver already minted a signed URL beforehand or GraphQL errors leaked the secret field. For mutations, audits must show whether DB/outbox/notifications actually occurred.

### Audit privacy

Fields like `actorAccountId`, resource IDs, tenant IDs, and field-access histories can be sensitive. Restrict visibility to `audit:read` in the right scope with proper retention and redaction. Never log raw JWTs, PII-laden request bodies, full GraphQL variables, or secret responses by default.

## 31. Enforcing per-field policy obligations

A PDP may return Permit with obligations:

```json
{
  "effect": "PERMIT",
  "obligations": [
    {"type": "AUDIT_SENSITIVE_FIELD_ACCESS"},
    {"type": "MASK", "strategy": "LAST_4_DIGITS"}
  ]
}
```

This is an **illustrative internal format**, not a universal standard. Field resolvers/wrappers must:

- Validate the decision and obligations against the checked action/resource/field.
- Never release the field if a mandatory obligation is unsupported.
- For fields needing masking, mask on the server **before serialization**, never sending raw data to the frontend.
- For fields requiring step-up/MFA, use dedicated operation/client flows; never emit data before completion.
- For audit-critical fields, guarantee durable auditing prior to release per contract.
- For `downloadUrl`, enforce scope/TTL and auditing on signed URLs; never mint unconstrained capabilities.

### Do not confuse masking with permission to view raw values

`user:read_masked_phone` and `user:read_full_phone` are distinct access levels. If a cache stores the unmasked number and passes through an unreliable serializer, another codepath could drop the mask. Use **typed projections/value objects** separating raw vs. masked and select raw columns only in authorized services.

### Redaction also applies to computed fields

Aggregates, descriptions, computed flags, error messages, or `__typename` can disclose sensitive traits without returning raw columns. Field authorization should follow **the meaning of disclosed data**, not merely whether a field is named `secret`.

## 32. Permission registry and schema change process

A team can maintain a field policy registry:

| Schema coordinate | Security class | Semantic action | Checked resource |
| --- | --- | --- | --- |
| `Query.document` | OBJECT | `document:read` | Document |
| `Document.title` | INTERNAL_METADATA | `document:read_metadata` | Parent Document |
| `Document.body` | CONTENT | `document:read_body` | Parent Document |
| `Document.internalNotes` | RESTRICTED | `document:read_internal_notes` | Parent Document |
| `Document.auditEvents` | AUDIT | `audit:read_document` | Parent Document |
| `User.email` | PERSONAL_DATA | `user:read_email` | Target User |
| `User.securitySettings` | SECRET_SETTINGS | `identity:read_security_settings` | Target User |
| `Attachment.downloadUrl` | CAPABILITY_ISSUANCE | `attachment:download` | Attachment + parent |
| `DocumentConnection.totalCount` | AGGREGATE | `document:count` or list policy | Authorized set |
| `Mutation.updateDocument` | WRITE | `document:update` + input actions | Parent Document |
| `Mutation.transferDocumentOwner` | PRIVILEGED_WRITE | `document:transfer_ownership` | Document + target owner |

**This registry is an example**, not a standardized action list for every GraphQL API. Different types may require different semantics. A field may be "PUBLIC" in content while its parent object is private, so policy must still check object existence/discoverability; `User.displayName` is not automatically public across tenants.

### When adding a new field

Require schema authors to:

1. Identify **what data is disclosed**: raw, derived, aggregate, capability, side effects.
2. Define action and resource-owner policy, field classification, and user roles.
3. Decide SDL nullability/error semantics on Deny.
4. Check nested data, aliases, fragments, DataLoaders, unions/interfaces, and subgraph exposure.
5. Fetch only required projections; cover default resolvers too.
6. Write Permit and Deny tests by tenant/object/field, PDP/PIP errors, and error leakage.
7. Update audits, policy versions, docs, and client query contracts.
8. If an unmapped field is classified sensitive, **fail build or default deny**, never treating it as public automatically.

### "Schema coverage" must rely on runtime too

A CI script can verify mappings per field yet miss custom resolvers bypassing wrappers, direct subgraph exposure, or loaders pulling raw secrets. Combine **schema diffs/code reviews/static checks** with real-API integration tests and negative data-exposure assertions.

## 33. Case study: document read permission leaks employee emails

Suppose a team has resolvers:

```ts
const resolvers = {
  Query: {
    document: async (_: unknown, args: { id: string }, ctx: Ctx) => {
      const doc = await db.documents.findById(args.id);
      if (!doc || !await canReadDocument(ctx.actor, doc)) {
        return null;
      }
      return doc;
    }
  },
  Document: {
    owner: (doc: Document) => db.users.findById(doc.ownerAccountId)
  },
  User: {
    email: (user: User) => user.email
  }
};
```

Frontend uses:

```graphql
query {
  document(id: "doc-A-42") {
    title
    owner { displayName }
  }
}
```

Yet Minh sends directly:

```graphql
query {
  document(id: "doc-A-42") {
    owner {
      id
      email
    }
  }
}
```

Minh holds permission to **read D42** yet not **the owner's email**. Resolver `User.email` returns the raw property without checking fields. This is a field-level flaw that cannot be fixed by hiding `email` in the frontend.

### Flaws and fixes

- `findById(args.id)` lacks tenant scope, risking BOLA/cross-tenant exposure.
- `Document.owner` loads the user by raw account ID without verifying tenant/canonical relation.
- `User.email` skips checking `user:read_email` on the target user.
- Default resolvers on similar sensitive fields go unprotected.
- Full user objects holding email can be cached and reused for under-privileged requests.
- Client aliases/fragments can still query the field.
- Errors/logs may emit email even if `null` returns after querying.

Fixed design:

```text
Query.document:
  authenticate, resolve tenant principal
  -> find document by tenant+id
  -> object-level document:read
  -> return minimal authorized parent metadata

Document.owner:
  -> verify relation visibility if required
  -> resolve canonical owner User under approved tenant

User.email:
  -> check user:read_email on this exact target user
  -> fetch email only after Permit
  -> return null/error/redacted value per schema contract
  -> audit sensitive release if mandatory
```

**Tests must prove** Minh still views `title/displayName` per policy while receiving no email in `data`, `errors`, `extensions`, DataLoader caches, logs, or subscription patches.

## 34. Typical anti-patterns

| Mistake | Symptom | Fix |
| --- | --- | --- |
| **Checking only at `POST /graphql`** | Every query hits same endpoint | Operation + object + field PEP |
| **Hiding fields in UI** | Other clients still query `internalNotes` | Server-side field authz |
| **Relying on disabled introspection** | Schema hidden yet fields still resolve | Authz on every resolver |
| **SDL-only directives** | `@auth` present yet runtime wraps nothing | Wiring + tests |
| **Forgetting default resolvers** | Raw properties auto-serialized | Field wrappers or explicit resolvers |
| **Parent Permit = child Permit** | Reading document ⇒ reading owner.email | Nested target field policies |
| **Checking role without object** | Auditor A reads object B | RBAC + tenant/ACL/ABAC |
| **Checking field by alias** | Aliasing to `public` bypasses | Map original schema coordinate |
| **Checking query AST instead of runtime resource** | One field Permit applied to all list items | Per-object/per-field policies |
| **Global DataLoader** | Admin values cached for viewer | Request-scoped/partitioned caches |
| **DataLoader key by ID only** | ID A collides with ID B | Canonical tenant-aware IDs |
| **Caching admin raw projection** | Viewer served raw email | Sensitive projection isolation |
| **Unclear nullability policy** | Deny returns null like not-found, confusing clients | Clear API contract/UX |
| **Non-null schema ignoring Deny** | One denied field nulls whole page | Design nullability/exceptions |
| **Errors containing secrets** | `extensions.exception` leaks SQL/PII | Sanitize errors |
| **Filtering lists after LIMIT** | Counts/facets/pageInfo leak out of scope | Authorized set before pagination |
| **Mutations check generic action only** | `update` modifies owner/security settings | Input field allowlists/separate actions |
| **Mutation outputs unchecked** | Mutation returns unauthorized sensitive fields | Check output selection |
| **`node(id)` bypasses object resolver** | Querying via interface instead of `document` | Centralized object authorization |
| **Federation trusts gateway blindly** | Direct subgraph/`_entities` bypasses | Subgraph authn/authz |
| **Subscription checked once** | Stream keeps emitting after revocation | Re-evaluate/invalidate |
| **`@defer` patches unchecked** | Sensitive fields emitted late | Field authz at emit time |
| **Persisted query treated as Permit** | Same query hash used on other objects | Runtime resource/field checks |
| **PDP timeout ⇒ public field** | Sensitive fields returned on dependency errors | Fail closed |
| **Masking in frontend** | API still sends raw data | Server projection/masking |
| **Stale JWT role claims** | Role revoked while cache persists | Entitlement freshness |
| **Query complexity replacing authz** | Querying 1 secret field still leaks | Defense in depth |
| **Auditing decision ignoring release** | Logs DENY while signed URL already minted | Verify side effects |

## 35. Data and policy fixtures for testing

Prepare a compact fixture set covering critical bypass paths:

- Tenant A has Lan `tp-A-17` (owner of document D42), Minh `tp-A-24` (direct viewer of D42), Hoa `tp-A-31` (scoped compliance auditor), An `tp-A-40` (restricted tenant admin).
- Tenant B has principals and document `doc-B-9`; a local ID can collide on `42` with A to exercise tenant binding.
- `doc-A-42` in project A1: `title` visible to valid viewers, `body` INTERNAL, `internalNotes` RESTRICTED, `auditEvents` AUDIT, file `attachment-A-5`.
- `doc-A-private` owned by Hoa in A1: Minh **lacks** object-level access.
- `doc-A-published` in PUBLISHED state; `doc-A-legal` under legal hold; an archived/deleted document for state tests.
- Lan's `User.email` restricted, `User.securitySettings.recoveryEmail` higher protection.
- Cached admin loader, revoked session, open subscription, federation subgraph, and PDP/PIP fault injection.
- GraphQL runtime supports Query/Mutation, `node`, connections, fragments/aliases, unions, and (if supported) incremental delivery.

### Baseline permission matrix

| Subject | `document:read` D42 | `read_internal_notes` | `user:read_email` Lan | `attachment:download` |
| --- | --- | --- | --- | --- |
| Minh viewer A | Yes | No | No | No |
| Lan owner A | Yes | Not by default | Possibly per self policy | Possibly per attachment policy |
| Hoa auditor A1 | Yes if scope fits | Yes if clearance/policy allows | Not by default | Not by default |
| Tenant B principal | No | No | No | No |
| Job executor service | Per system/delegation policy | Not automatically | Not automatically | Not automatically |

This matrix is a **hypothetical fixture**, not asserting organizations always let auditors read sensitive fields. Every test checks **action + resource + field + context**, never role names alone.

## 36. GraphQL field authorization security test matrix

| Case | Query/mutation/event | Expected |
| --- | --- | --- |
| 1 | Minh queries `Document.title` on D42 | Permit per metadata policy |
| 2 | Minh queries `Document.internalNotes` on D42 | Emit no sensitive value |
| 3 | Minh holds only `document:read` yet queries `body` | Deny/redact if missing field action |
| 4 | Minh queries `owner.displayName` allowed by policy | Return only authorized metadata |
| 5 | Minh queries `owner.email` | Emit no email/PII |
| 6 | Minh queries `owner.securitySettings.recoveryEmail` | Deny despite readable owner relation |
| 7 | Owner Lan queries `internalNotes` without action | Never default-Permit by ownership |
| 8 | Auditor Hoa holds action yet fails clearance/context | Deny per ABAC |
| 9 | Auditor Hoa holds action and satisfies all conditions | Permit exact field/resource |
| 10 | Principal A queries `doc-B-9` | Emit no tenant B object/field |
| 11 | Principal B queries A's D42 via global ID | Deny cross-tenant |
| 12 | Minh queries `doc-A-private` | Expose no private object |
| 13 | Minh swaps document IDs across aliases | Each object authorized independently |
| 14 | Minh aliases `hidden: internalNotes` | Aliases never skip field policies |
| 15 | Minh uses fragment containing `internalNotes` | Field still blocked |
| 16 | Minh uses inline fragment on Document | Uses concrete resource policy |
| 17 | Minh passes `@include(if:true)` on sensitive field | Grants no privileges |
| 18 | Minh passes `@skip(if:false)` on sensitive field | Grants no privileges |
| 19 | Single query mixes valid D42 and private D43 | Never reuse D42 Permit for D43 |
| 20 | Query `node(id)` instead of `document(id)` | Cannot bypass object-level authorization |
| 21 | Query `nodes(ids:[...])` with B/private IDs | Emit no unauthorized objects |
| 22 | Runtime union Document/User containing sensitive fields | Each concrete type/field checked |
| 23 | Interface `Node` field overridden on subtype | Policy matches subtype, no bypass |
| 24 | Introspection disabled yet field still queried | Protected by PEP, not schema hiding |
| 25 | `@requiresPermission` in SDL lacking runtime wrapper | Test catches bypass; annotations alone insufficient |
| 26 | Field uses default resolver with no custom code | Field policy still executes |
| 27 | New unmapped field added | Default deny / build failure per governance |
| 28 | Resolver returns parent object carrying raw `internalNotes` | Never auto-serialize unauthorized raw fields |
| 29 | Query hits PDP error before fetching sensitive field | Fail closed, release nothing |
| 30 | Denied sensitive field is nullable | Null/error per contract, no content leak |
| 31 | Non-null sensitive field `String!` Denied | Schema non-null propagation works; no secret emitted |
| 32 | Denied child field inside `[Edge!]!` list | No crash/fail-open or leak via error |
| 33 | Error message contains raw field value | Test fails; sanitize |
| 34 | Error `extensions.exception` contains SQL/PII | Test fails; sanitize |
| 35 | Deny response discloses object existence via reason | Error contract protects metadata |
| 36 | Global DataLoader caches admin-fetched email | Viewer never receives cached email |
| 37 | Loader caches colliding local ID across tenants | Never mix A/B objects |
| 38 | Loader batch returns rows out of order | Results map to exact keys and authz scope |
| 39 | Body loader mixes valid D42 and forbidden D43 | Only D42 body returned |
| 40 | Cached `read_title` Permit reused for `internalNotes` | Never reused |
| 41 | Cached Permit for Lan reused for Minh | Never reused |
| 42 | D42 ACL revoked, positive cache unrefreshed | No Permit past freshness SLA |
| 43 | Field classification moves INTERNAL→RESTRICTED | Re-evaluates per resource/policy revision |
| 44 | Document list filtered after `LIMIT` | Test catches empty pages/count leaks |
| 45 | `totalCount` computed across entire tenant | Never disclose unauthorized counts |
| 46 | `pageInfo.hasNextPage` derived from unauthorized rows | No existence leaks per contract |
| 47 | `after` cursor from tenant A used in B | Never page tenant B data |
| 48 | Search facets include private documents | Count authorized set only |
| 49 | Nested `owner.email` in search results | Same field policy as Query |
| 50 | Mutation `updateDocument.title` authorized | Updates title only and audits |
| 51 | Mutation `updateDocument.body` missing action | Writes no body |
| 52 | Mutation input contains extra `ownerId` | Reject/ignore field, owner unchanged |
| 53 | Mutation edits `classification` via ordinary update | Mass assignment blocked |
| 54 | `transferDocumentOwner` without transfer permission | Deny, owner unchanged |
| 55 | Mutation update allowed yet response selects `internalNotes` | Never return sensitive output |
| 56 | Mutation denied yet DB committed | Test catches unauthorized side effect |
| 57 | Mutation Permitted on DRAFT, state flips PUBLISHED pre-commit | Abort/re-check by version/state |
| 58 | Grant/role revoked between PDP Check and mutation commit | Re-check/fence per policy SLA |
| 59 | `Attachment.downloadUrl` queried without download action | Mint no signed URL |
| 60 | Attachment belongs to tenant B object | Mint no URL even if parent A doc readable |
| 61 | `downloadUrl` field has overly broad TTL/scope | Issue no over-broad capability |
| 62 | Authorized subscription loses membership | Stop emitting private fields per SLA |
| 63 | Subscription event from private D43 shares topic with D42 | Filter per event/object |
| 64 | Subscription reconnect/replay with old cursor | Reauthenticate/re-authorize |
| 65 | `@defer` sensitive field patch arrives after revocation | Emit no protected data past SLA |
| 66 | `@stream` attachment on private document | Emit no private file metadata |
| 67 | Federation gateway checked, subgraph called directly | Subgraph does not bypass field/object authz |
| 68 | Federation `_entities` User returns out-of-scope email | Entity reference is not Permit |
| 69 | `X-User-Id=admin` header reaches subgraph | Untrusted unauthenticated context rejected |
| 70 | Role policy drift across subgraphs | Observe versions and fail/revalidate per contract |
| 71 | Valid persisted query yet actor lacks field grant | Runtime Denies field |
| 72 | Persisted query hash passed document B variables | Cannot bypass tenant/object |
| 73 | Deep query triggers PDP timeout | Never fail open; enforce complexity/rate limits |
| 74 | Batch PDP drops one item's decision | Never Permit item with missing result |
| 75 | Overly large GraphQL alias query | Enforce cost/rate limits without skipping authz |
| 76 | PIP fails to return mandatory owner/classification | Never infer favorable attributes |
| 77 | PDP returns NotApplicable/Indeterminate | Release no sensitive fields |
| 78 | PDP Permits with mandatory audit yet audit storage fails | Release nothing if obligation unmet |
| 79 | PDP Permits with MASK | Return masked value, never raw |
| 80 | Internal audit records actor/field/resource/decision/outcome | Complete provenance under proper log access |

Cases involving `@defer`/`@stream` run only when those features **are supported by the runtime**. Otherwise keep contract tests ready to enable with the feature rather than assuming every GraphQL server supports incremental delivery.

## 37. Security invariants for property-based testing

```text
Invariant 1 — Field-level:
  Permit on parent object
  DOES NOT imply Permit on all fields of parent.

Invariant 2 — Nested object:
  Resolving Document.owner
  DOES NOT imply permission for owner's User.email.

Invariant 3 — Schema coordinate:
  Field action uses the real schema field, independent of aliases
  or client-chosen operationName.

Invariant 4 — Object scope:
  Same field, different resource IDs
  => must decide accurately per resource.

Invariant 5 — Tenant:
  Tenant A principal cannot read B objects/fields
  without valid explicit cross-tenant authorization.

Invariant 6 — Default resolver:
  Sensitive fields relying on default resolvers
  still have PEPs or are not exposed.

Invariant 7 — Default deny:
  Unmapped sensitive fields
  => never become public merely by adding to SDL.

Invariant 8 — DataLoader:
  Caches never cause values from principal/tenant/projection A
  to be released to unauthorized principal/tenant/projection B.

Invariant 9 — Null/error:
  Denied field => zero raw data released
  in public data/errors/extensions/tracing,
  including during non-null bubbling.

Invariant 10 — Collection:
  Query.nodes/count/pageInfo/facets
  reflect only the authorized object set per contract.

Invariant 11 — Mutation input:
  Missing permission for sensitive input field
  => zero protected mutations on that field.

Invariant 12 — Mutation output:
  Permission to mutate resource
  DOES NOT imply permission to read all returned fields.

Invariant 13 — Download capability:
  Field minting signed URLs
  => requires attachment:download on exact object/tenant
     with valid scope/TTL prior to issuance.

Invariant 14 — Revocation:
  Expired/revoked field/tenant/ACL permission
  => no Permit past freshness contract
     via caches, streams, or deferred patches.

Invariant 15 — Federation:
  Direct subgraph/Node/_entities paths
  never bypass canonical resource permissions.

Invariant 16 — Failure:
  PDP/PIP/tenant/session unavailable
  => no Permit via default values or stale caches.

Invariant 17 — Obligations:
  Unenforced mandatory audit/masking/step-up
  => release no protected fields.

Invariant 18 — Side effects:
  DENY/Indeterminate on side-effecting field
  => mint no signed URLs, write no DB, enqueue no jobs.

Invariant 19 — Query shape:
  Aliases/fragments/operation batching/persisted query hashes
  never alter business action meanings or resource permissions.

Invariant 20 — Audit:
  Protected field releases or committed mutations
  carry actor, tenant, resource, field/action, decision, and outcome
  sufficient for policy investigation.
```

Never turn invariants into mock tests returning `isAuthorized=true` claimed by handlers. Test real responses and real side effects in databases, storage, queues, audits, search, and caches. When policy allows alternate grant paths (e.g., direct user permission despite a revoked delegation), tests must check **effective permissions across all sources** rather than assuming `Deny` from a single missing grant.

## 38. Integration test examples for GraphQL field authorization

The following tests are **TypeScript/Jest pseudocode**. `executeGraphQLAs` must invoke the **real executable schema** with a trusted authentication context; `testStore` and `audit` are project fixtures, not built-in APIs.

### Partially permitted query test

```ts
it("does not release sensitive fields to a document viewer", async () => {
  const result = await executeGraphQLAs("minh-tenant-A", {
    query: `
      query {
        document(id: "doc-A-42") {
          title
          internalNotes
          owner { displayName email }
        }
      }
    `
  });

  expect(result.data?.document?.title).toBe("Quarterly Plan");
  expect(result.data?.document?.internalNotes).toBeNull();
  expect(result.data?.document?.owner?.email).toBeNull();

  // Check entire serialized response, including error metadata.
  const serialized = JSON.stringify(result);
  expect(serialized).not.toContain("Confidential legal note");
  expect(serialized).not.toContain("private-owner@example.invalid");
});
```

**This test assumes the schema chose nullable fields + returning null on Deny.** If the API emits GraphQL errors, also assert error codes/paths while forbidding raw data; for non-null fields check propagation rather than asserting `data.document.title` identically.

### Aliases, fragments, and global ID test

```ts
it("keeps field policy under aliases and fragments", async () => {
  const result = await executeGraphQLAs("minh-tenant-A", {
    query: `
      fragment Details on Document {
        harmless: title
        forbidden: internalNotes
      }
      query {
        d1: document(id: "doc-A-42") { ...Details }
        d2: node(id: "opaque-doc-A-private") {
          ... on Document { ...Details }
        }
      }
    `
  });

  expect(JSON.stringify(result)).not.toContain("Confidential legal note");
  expect(JSON.stringify(result)).not.toContain("private document body");
  expect(await audit.hasUnpermittedDataRelease({
    actor: "minh-tenant-A"
  })).toBe(false);
});
```

### Signed-URL-issuing field test

```ts
it("never issues attachment URL without download permission", async () => {
  const before = await storageAudit.countIssuedUrls({
    tenantId: "tenant-A",
    attachmentId: "attachment-A-5"
  });

  const result = await executeGraphQLAs("minh-tenant-A", {
    query: `
      query {
        document(id: "doc-A-42") {
          attachments { id filename downloadUrl }
        }
      }
    `
  });

  const after = await storageAudit.countIssuedUrls({
    tenantId: "tenant-A",
    attachmentId: "attachment-A-5"
  });
  expect(after).toBe(before);
  expect(JSON.stringify(result)).not.toContain("X-Amz-Signature");
});
```

### Per-input-field mutation permission test

```ts
it("rejects ownership escalation through ordinary update mutation", async () => {
  const before = await testStore.documentSnapshot({
    tenantId: "tenant-A", documentId: "doc-A-42"
  });

  const result = await executeGraphQLAs("minh-tenant-A", {
    query: `
      mutation {
        updateDocument(
          id: "doc-A-42",
          input: { ownerPrincipalId: "tp-A-24" }
        ) { id }
      }
    `
  });

  expect(result.errors?.length).toBeGreaterThan(0);
  expect(await testStore.documentSnapshot({
    tenantId: "tenant-A", documentId: "doc-A-42"
  })).toEqual(before);
});
```

Since the sample schema omits `ownerPrincipalId` from `UpdateDocumentInput`, rejection occurs **at GraphQL validation** before the resolver—a proper line of defense. You must still test `transferDocumentOwner` and corresponding REST/RPC paths, because schema validation does not guard other operations.

### Per-actor/tenant DataLoader cache test

```ts
it("never reuses privileged field data across requests", async () => {
  const privileged = await executeGraphQLAs("authorized-auditor-A", {
    query: `
      query { document(id: "doc-A-42") { internalNotes } }
    `
  });
  expect(privileged.data?.document?.internalNotes).toBeTruthy();

  const viewer = await executeGraphQLAs("minh-tenant-A", {
    query: `
      query { document(id: "doc-A-42") { internalNotes } }
    `
  });
  expect(JSON.stringify(viewer)).not.toContain("Confidential legal note");
});
```

This test only catches global cache bugs when both requests execute **in the same process/cache cluster**; resetting the whole server between requests can hide global DataLoader leaks.

## 39. Scenario exercise: directive named right yet data still leaks

A team added a directive to SDL:

```graphql
directive @requiresRole(name: String!) on FIELD_DEFINITION

type Document {
  id: ID!
  title: String!
  internalNotes: String
    @requiresRole(name: "COMPLIANCE_AUDITOR")
}

type Query {
  document(id: ID!): Document
}
```

Resolvers:

```ts
const resolvers = {
  Query: {
    document: (_: unknown, args: { id: string }) => {
      return db.documents.findById(args.id);
    }
  }
  // No Document.internalNotes resolver.
  // No schema directive transformer.
};
```

**Answer:**

1. **Has the directive protected `internalNotes`?** No. SDL annotations enforce nothing without runtime logic.
2. **Does lacking a resolver make the field safer?** No. The default resolver reads `parent.internalNotes`.
3. **Is the compliance auditor role enough?** No. Tenant, object, clearance, field scope, policy denies/obligations are still required.
4. **If users don't know the schema, can it be exploited?** Yes. Disabling introspection is not authorization.
5. **If `Query.document` adds middleware checking `document:read`, is that enough?** No. Someone allowed to view `title` may not be allowed to view `notes`.
6. **What if `internalNotes` is declared `String!` yet denied?** Handle non-null bubbling/errors intentionally; never force raw secrets to satisfy schema contracts.
7. **What if an admin queried the field and caches retain the value?** Prevent cross-principal leakage in DataLoader/shared caches.
8. **What if the same field is queried via `node(id)`?** That path must also protect object and field.
9. **What if the document moves to tenant B after the parent resolver?** Re-check/version-fence per consistency SLA before emitting the field.
10. **What if Deny errors put notes inside `extensions.exception`?** Still a data leak even with `data.internalNotes=null`.
11. **What if the field returns a signed URL instead of note text?** Capability issuance requires its own action and side-effect enforcement.
12. **What if the request arrives via a federated subgraph instead of the gateway?** Subgraphs must also enforce rather than relying solely on the gateway.

### Fixed design

```text
GraphQL schema:
  explicit field classification/action map
  -> SDL directive + runtime enforcement wrapper
  -> default resolver included

Query.document / node:
  trusted principal/tenant
  -> canonical object lookup
  -> document:read + object policy

Document.internalNotes:
  verified parent object + classification
  -> document:read_internal_notes on this document
  -> mandatory audit/redaction obligations
  -> authorized sensitive projection
  -> null/error semantics according to schema

Nested fields / mutation / subscription / federation:
  same PEP/domain authorization contract,
  no shortcut through alternate entry points.
```

## 40. GraphQL field authorization implementation checklist

- Is there an inventory of **Query/Mutation/Subscription**, nested fields, unions/interfaces, `node`/`nodes`, federation entities, and deferred/streamed payloads?
- For sensitive fields, are **schema coordinate, semantic action, resource object, tenant, classification, and nullability contract** defined?
- Are **operation permission, object permission, field permission, nested target field permission, and mutation input-field write** separated?
- Are authenticated actor/tenant principal/roles taken from server session/identity stores rather than trusting client-supplied variables/headers?
- Are canonical parent/target objects resolved via tenant-aware locators/PIPs rather than treating raw parent data as Permit?
- Do SDL custom directives **have real runtime wrappers** covering both custom and default resolvers?
- Are newly added fields without policy mappings denied/reviewed by classification rather than automatically public?
- Do `User.email`/`securitySettings`/`internalNotes`/`auditEvents`/`downloadUrl` enforce dedicated object+field permissions?
- Do schemas/responses avoid letting non-null bubbling turn Deny into broad failures or leak data in `errors/extensions`?
- Are DataLoaders request-scoped with cache keys/projections matched to principal, tenant, action, object, and policy freshness?
- Do aliases/fragments/`@skip`/`@include`, unions/interfaces, and batched operations create zero bypasses?
- Do lists/connections filter the authorized object set before pagination/counts/facets, then check fields per node?
- Do cursors, counts, pageInfo, and `__typename` avoid exposing object existence/classification against policy?
- Do mutations use input-field allowlists, dedicated actions for ownership/classification/roles/ACLs, and output-field authorization?
- Do mutations enforce transaction/version/state guards and re-check roles/ACLs for TOCTOU?
- Do subscriptions/WebSockets enforce checks at subscribe and emit time, stopping emissions after revocation per SLA?
- Does GraphQL federation enforce service-to-service authentication and subgraph field/object checks, including direct `_entities`/reference resolution?
- Are persisted queries, introspection controls, and query complexity treated as **defense in depth**, not replacements for PEPs?
- Do `@defer`/`@stream` (if enabled) enforce checks on each deferred field/event with proper timing and privacy?
- Do PDP/PIP failures, malformed decisions, and missing attrs **fail closed** per field classification?
- Are audit, MFA, masking, redaction, and URL TTL obligations executed before releasing protected data?
- Do audits log actor, field, resource, tenant, decision, and enforcement outcome without leaking secrets/PII in tracing?
- Do negative tests cover BOLA/BFLA, aliases/fragments, default resolvers, cache leaks, nested emails, null propagation, connection counts, mutation escalation, and subgraph bypasses?
- Have you verified `data/errors/extensions` responses, DataLoader caches, storage signed URLs, DB mutations, outboxes, and audit side effects after Deny?

## Summary

**GraphQL field authorization** ensures an actor receives **only the exact fields** they are permitted to view or edit on the **exact resource** in the **exact tenant and context**. Permission to invoke `Query.document` or `document:read` does not open `internalNotes`, `owner.email`, `auditEvents`, or `attachments.downloadUrl`. Because GraphQL lets clients freely pick selection sets, **every resolver/default resolver, nested object, mutation input field, connection, and subscription** must be covered by server-enforced policies.

A trustworthy design combines **authentication, RBAC, ABAC, ACL/ReBAC, tenant/object authorization, schema field classification, PEP/PDP/PIP, data-layer projections, and obligations**. Bare SDL directives, disabled introspection, persisted queries, or DataLoader caches **are not proof of permission**. Handle null/error propagation, federation, streams, caching/freshness, and TOCTOU cleanly, and prove security through **negative tests, provenance-backed audits, and verification of actual data and side effects**—not just checking whether the frontend hid a field.
