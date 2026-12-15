# Field Allowlist

## Learning Objectives

After completing this lesson, you will be able to:

- Explain **field allowlist** in GraphQL: allowing clients to request, filter, sort, or update only fields approved by the application **at the right position, object type, role, and operation**.
- Distinguish four scopes: **GraphQL schema fields**, **field-level authorization**, **input/filter/sort/update allowlists**, and **operation allowlists** (registered query sets).
- Understand why **GraphQL schema validation** prevents selecting nonexistent fields, yet **does not automatically prevent access to real fields the caller is unauthorized to read**.
- Recognize equivalent ways to express selections using **aliases, fragments, inline fragments, directives, and nested selections**, so string filtering or regexes are never mistaken for proper AST inspection.
- Build a mapping layer of **allowed fields → code-managed fields/columns** when fetching from SQL/NoSQL; use parameter binding for values, never concatenating GraphQL field names into query syntax.
- Design resolvers with **principal/tenant/resource/field/action authorization**, controlling data minimization, alias amplification, depth/cost limits, and error handling.
- Write Schema Definition Language (SDL), JavaScript/TypeScript, SQL, real GraphQL tests, and a code review checklist.

This lesson belongs to the **GraphQL** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module examines injection vulnerabilities where untrusted data is interpreted as syntax, queries, or commands (SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection), along with parameterization, output encoding, testing, and context-aware defenses. In GraphQL, the focal point is **client selection/arguments → GraphQL execution → resolvers → backend queries and operations**. GraphQL has its own schema and parser, yet data must still be controlled at every boundary.

## 1. A GraphQL Query Selects Fields

Example product schema:

~~~graphql
type Query {
  product(id: ID!): Product
}

type Product {
  id: ID!
  title: String!
  price: Int!
  inventory: Int!
}
~~~

Client request:

~~~graphql
query ProductView($id: ID!) {
  product(id: $id) {
    id
    title
    price
  }
}
~~~

Variables passed separately:

~~~json
{
  "id": "p_123"
}
~~~

GraphQL allows callers to **select fields present in the schema**, but **that does not mean callers are authorized to read every field in the schema**. An administrator may be allowed to view `inventory`; a guest may only be allowed to view `id`, `title`, and `price`.

Another issue: if a resolver turns the list of selected fields into a SQL string via concatenation, client-controlled field names can influence **SQL projections** or downstream expressions.

## 2. What Is a Field Allowlist?

A **field allowlist** is the set of allowed field names or **allowed field paths** at a specific boundary. The policy must define **which field, which object, which action, and which principal** may use it.

Example:

~~~text
PublicProduct selectable fields:
  id, title, price

InventoryManagerProduct:
  id, title, price, inventory

Client search filters:
  categoryId, priceMin, priceMax

Client sort keys:
  PRICE_ASC, PRICE_DESC, NEWEST

Owner update fields:
  title, description

Server-managed fields:
  ownerId, tenantId, costPrice, internalStatus
  → clients must not update these directly
~~~

There are distinct dimensions:

1. **Selection allowlist**: fields requested in the response.
2. **Input allowlist**: fields allowed in filter/sort/create/update inputs.
3. **Field-level authorization**: a field may exist in the schema yet still be denied to a specific caller.
4. **Operation allowlist**: only pre-approved query/mutation/subscription documents are accepted.

Do not collapse all four into a single boolean `allowGraphQL=true`.

## 3. Trust Boundaries of a GraphQL Request

~~~mermaid
flowchart TD
  U["Client query + variables"] --> P["GraphQL lexer/parser"]
  P --> V["Schema validation + operation policy"]
  V --> C["Complexity/depth/alias cost limits"]
  C --> E["GraphQL executor"]
  E --> F["Field resolver"]
  F --> A{"Principal authorized for field + resource?"}
  A -->|"No"| X["Deny/redact per contract"]
  A -->|"Yes"| M["Fixed field mapping + typed arguments"]
  M --> Q["Parameterized SQL/NoSQL query"]
  Q --> O["Minimal projection and response"]
  U -. "Must not bypass" .-> B["String-built SQL/JS/query/command"]
  B -. "Injection risk" .-> Q
~~~

**Each layer has a distinct responsibility:** the parser reads syntax; the schema validator checks whether fields/arguments match types; authorization verifies the caller; projection mapping protects backend syntax; and cost control caps total work.

A query that passes schema validation can still lack permissions, consume excessive resources, or cause injection in a resolver that uses unsafe strings.

## 4. Schema Fields Differ from Backend Model Fields

A database table might contain:

~~~text
products
  id
  tenant_id
  title
  price_cents
  supplier_cost_cents
  internal_memo
  deleted_at
~~~

Do not simply expose every column as a GraphQL field.

The public schema should contain deliberately chosen fields:

~~~graphql
type Product {
  id: ID!
  title: String!
  price: Int!
}
~~~

`tenant_id`, `supplier_cost_cents`, `internal_memo`, and `deleted_at` can still exist on the backend without being **public fields**. For internal fields needed by a privileged role, consider separate schemas/types or resolvers with explicit field authorization.

**A schema is a static allowlist of fields selectable through the API**, not proof that all those fields are appropriate for every user, tenant, or context.

## 5. Defense Layer Matrix

| Layer | Question answered | Cannot replace |
| --- | --- | --- |
| SDL/schema validation | Does the field exist on the type? | Is the user allowed to read the field? |
| Selection field policy | Is this field allowed for the operation/role? | Permission on the specific record? |
| Field-level authorization | Is the user allowed to view this resource's field? | SQL identifier safety? |
| Input/filter allowlist | Which filter conditions and sort fields may the user pick? | Value validation and query parameters? |
| Operation allowlist | Does this document belong to the approved operations set? | Authorization inside resolvers? |
| SQL/NoSQL safe query APIs | Is data prevented from being interpreted as backend syntax? | Response field policies? |
| Depth/cost/rate limits | Is the request within resource budgets? | Sensitive field checks and tenant isolation? |
| Output encoding | Is the value safe when placed into HTML/DOM? | GraphQL permissions or backend queries? |

These layers **complement** one another; no single layer prevents all injection and information disclosure.

## 6. Schema Validation Only Blocks Nonexistent Fields

If the schema only defines `Product.title` and `Product.price`, the request:

~~~graphql
query {
  product(id: "p_123") {
    secretAdminPassword
  }
}
~~~

must be rejected during **GraphQL validation** because `secretAdminPassword` does not exist on `Product`.

However, if the schema defines:

~~~graphql
type Product {
  id: ID!
  title: String!
  supplierCost: Int
}
~~~

then a request reading `supplierCost` is **schema-valid**. If the field is staff-only, field authorization is required in the resolver/policy layer. Never assume "GraphQL validates it" means sensitive data is protected.

In particular, if the backend returns database objects holding extra properties and lets the **default field resolver** read matching property names directly, accidentally exposed schema fields become data leak paths.

## 7. Schema Design for Data Minimization

One option is separating public views from internal views:

~~~graphql
type PublicProduct {
  id: ID!
  title: String!
  price: Int!
}

type InventoryProduct {
  id: ID!
  title: String!
  price: Int!
  quantityOnHand: Int!
}

type Query {
  product(id: ID!): PublicProduct
  inventoryProduct(id: ID!): InventoryProduct
}
~~~

Here:

- `product` is the public entrypoint; it returns `PublicProduct`.
- `inventoryProduct` is an entrypoint with its own auth policy.
- `InventoryProduct` must have a resolver verifying access rights, not rely solely on having `Inventory` in the type name.
- If nested objects are reachable via another path, **authorization must not check only a single entrypoint**.
- Public and internal types may share backend data, but **do not share default permissions**.

Separating types makes field exposure easier to review, yet does not replace field/resource authorization across the entire execution graph.

## 8. Introspection Is Not a Mechanism for Granting or Revoking Permissions

GraphQL provides introspection so clients can discover the schema published by the server, for example:

~~~graphql
query {
  __schema {
    types {
      name
    }
  }
}
~~~

Some servers disable or restrict introspection in production. This can reduce schema discovery via the standard path, but:

- It **does not remove** sensitive fields from the schema.
- It **does not block** a request that already knows the field name.
- It **does not replace** authorization inside resolvers.
- It can impact developer tooling and compatibility.
- Product requirements must be weighed before enabling/disabling introspection.

Treat schema exposure as a design decision and field access as an authorization decision. **Security solely by hiding field names is insufficient.**

## 9. Aliases: Display Names Are Not Underlying Field Names

GraphQL supports aliases:

~~~graphql
query {
  publicName: product(id: "p_123") {
    shownTitle: title
    shownPrice: price
  }
}
~~~

The result may carry keys `publicName`, `shownTitle`, and `shownPrice`, yet the actual fields are `product`, `title`, and `price`.

A string-based check:

~~~js
// INSUFFICIENT: substring search in raw query.
if (queryText.includes("supplierCost")) reject();
~~~

can produce **false positives** or **be bypassed** when users vary query structure, fragments, or comments, or when checks inspect only response keys.

Field policies must rely on the **validated GraphQL AST and schema field definitions**, distinguishing `alias` (response name) from `name` (underlying field). Aliases grant no new permissions and must never be used as SQL column names.

## 10. Fragments and Inline Fragments

A query can use fragments:

~~~graphql
fragment ProductSummary on PublicProduct {
  id
  title
  price
}

query ProductCard($id: ID!) {
  product(id: $id) {
    ...ProductSummary
  }
}
~~~

Or inline fragments based on runtime type:

~~~graphql
query {
  search(query: "shirt") {
    ... on PublicProduct {
      id
      title
    }
    ... on PublicCategory {
      id
      name
    }
  }
}
~~~

If a field policy layer inspects only direct operation selections while **skipping `FragmentSpread`/`InlineFragment`**, it can **miss fields**. You must resolve fragment definitions within the document, match type conditions against the schema, and account for repeated fragment usage.

A reliable solution is **field authorization at the resolver/schema level** and **query policies / AST traversal** tested against the GraphQL spec, rather than hand-rolled regex parsing.

## 11. Directives, Variables, and Execution Conditions

GraphQL has execution directives:

~~~graphql
query ProductView($id: ID!, $showPrice: Boolean!) {
  product(id: $id) {
    title
    price @include(if: $showPrice)
  }
}
~~~

And:

~~~graphql
query ProductView($id: ID!, $hideTitle: Boolean!) {
  product(id: $id) {
    title @skip(if: $hideTitle)
    price
  }
}
~~~

When evaluating policies or cost:

- Never assume `@skip` will always omit a field prior to security enforcement.
- An operation allowlist typically needs to inspect **document shape** and constraints on variables.
- Authorization must hold **whenever the field actually resolves**.
- A cost analyzer may need conservative worst-case evaluation or rules tied to trusted variable values.
- Never use a client-chosen boolean `showSensitive` as **permission to view a field**.

`@include` and `@skip` control **whether to select a field**, not whether the user is authorized to see its contents.

## 12. Nested Field Paths Require Policies by Type and Resource

Example:

~~~graphql
query {
  order(id: "o_123") {
    id
    status
    customer {
      id
      email
    }
    lines {
      product {
        id
        supplierCost
      }
    }
  }
}
~~~

If `supplierCost` is sensitive, checking only at the root `order` operation and assuming all nested selections are safe is insufficient. Check:

- Does `Order.customer.email` match the caller's role and tenant?
- Is `Order.lines.product.supplierCost` an internal field?
- Is there another path returning the same `Product` object under different permissions?
- Do nested resolvers check ownership/tenant, or blindly trust an already-filtered parent?
- Are objects fetched by DataLoader/caches across tenants scoped to the principal?

**A field allowlist is not just a flat array `["id","name"]`.** In GraphQL, fields belong to a **type** and can appear on many **paths**. Policy must remain consistent across type, action, principal, and resource.

## 13. Field-Level Authorization Must Run Where Data Is Accessed

A JavaScript resolver example:

~~~js
const resolvers = {
  Query: {
    product: async (_, { id }, ctx) => {
      return ctx.services.products.findVisibleById({
        principal: ctx.principal,
        tenantId: ctx.tenantId,
        productId: id
      });
    }
  },
  Product: {
    supplierCost: async (product, _, ctx) => {
      const allowed = await ctx.permissions.canReadSupplierCost({
        principal: ctx.principal,
        tenantId: ctx.tenantId,
        productId: product.id
      });

      if (!allowed) {
        throw new Error("FORBIDDEN");
      }

      return ctx.services.products.getSupplierCost(product.id);
    }
  }
};
~~~

**This is business pseudocode**: `ctx.services` and `ctx.permissions` must enforce owner/tenant isolation, safe DB queries, and server-authenticated identity.

Notes:

- The query resolver checks permissions on the **record**; the field resolver checks permission to read the **field**.
- If `supplierCost` should not appear on a public schema, it is better **not to expose it** on the public type.
- Resolvers must fail safely without a principal; never trust role/tenant from GraphQL variables.
- Never allow `supplierCost` to be returned merely because it is an existing property on the database object.
- Choose GraphQL nullability and error behavior carefully if a field can be denied (see Section 14).

## 14. GraphQL Nullability, Errors, and Sensitive Information

Suppose:

~~~graphql
type Product {
  title: String!
  supplierCost: Int
}
~~~

If the caller is not permitted to see `supplierCost`, the server may return `null` with an error or define a field-redaction policy; handling must stay consistent with the API contract.

If a field is declared `Int!` (non-null) yet the resolver throws an error, GraphQL execution can **null-bubble** up to the nearest nullable parent, sometimes wiping out the entire object. This does not bypass authorization, but can impact UX or data availability.

Points to check:

1. Never return exceptions containing stack traces, SQL queries, or raw sensitive backend data.
2. Distinguish error codes appropriately: `FORBIDDEN`/`NOT_FOUND` according to enumeration-prevention policy.
3. Never expose internal field names in validation error messages.
4. Never swallow resolver errors and return dummy values that corrupt business logic.
5. If a field is admin-only, consider omitting it from the public schema.
6. Test behavior across permission changes, nullable/non-null fields, and nested objects.

**Rule:** `null` is not an authorization mechanism; **permission checks inside resolvers/backends** are the authorization mechanism.

## 15. GraphQL Field Names Are Not Safe SQL Identifiers by Default

A resolver might try to minimize fetched columns by taking client-sent field names directly:

~~~js
// INTENTIONALLY UNSAFE SQL projection design.
const columns = rawSelectedFields.join(", ");
const sql = "SELECT " + columns +
  " FROM products WHERE id = '" + productId + "'";
~~~

This mixes **GraphQL selection syntax** with **SQL source**. There are two independent flaws:

1. `rawSelectedFields` may contain unmapped names or non-columns.
2. `productId` is concatenated directly into SQL instead of using parameter binding.

**Parameter placeholders typically represent data values**, not column names, table names, or `ORDER BY` keywords. Therefore, you need a code-controlled **allowlist of SQL identifiers/order clauses**, alongside parameterized values.

A GraphQL field name validated against the schema is a useful signal, but **does not automatically qualify** it as a SQL column name. A schema field may be a computed field, an alias, a joined field, or a property coming from another service.

## 16. SQL Projection: Mapping Fields → Predefined Columns

PostgreSQL backend example:

~~~js
const PUBLIC_COLUMNS = Object.freeze({
  id: "p.id",
  title: "p.title",
  price: "p.price_cents"
});

function projectionForPublicProduct(fieldNames) {
  const names = [...new Set(fieldNames)];
  if (names.length === 0 || names.length > 3) {
    throw new Error("Invalid projection");
  }

  const expressions = names.map(name => {
    if (!Object.hasOwn(PUBLIC_COLUMNS, name)) {
      throw new Error("Field not allowed");
    }

    // SQL identifier comes from code-managed literals,
    // never from raw query text.
    return PUBLIC_COLUMNS[name] + ' AS "' + name + '"';
  });

  return expressions.join(", ");
}

async function loadPublicProduct(db, tenantId, productId, fields) {
  const selectClause = projectionForPublicProduct(fields);
  const sql = "SELECT " + selectClause +
    " FROM products p WHERE p.tenant_id = $1 AND p.id = $2";

  const result = await db.query(sql, [tenantId, productId]);
  return result.rows[0] ?? null;
}
~~~

In this example, `fields` **must be logical field names extracted through a validated/policy-controlled GraphQL path**, not raw strings from queries or aliases.

Additional conditions:

- `tenantId` comes from the **authenticated server context**, not caller choice.
- `productId` is a value passed via `$2` and checked for record-level authorization.
- SQL identifiers come exclusively from hardcoded `PUBLIC_COLUMNS`.
- If `supplierCost` is needed elsewhere, **do not add it to `PUBLIC_COLUMNS`** for the public endpoint.
- `__typename` is a GraphQL meta-field, not a `products` table column to map automatically.
- Never derive projections with regexes or by reading only `info.fieldNodes[0].selectionSet`: fragments, aliases, directives, and nested selections can yield wrong results.
- This snippet illustrates how to **serialize SQL identifiers**, not a complete GraphQL AST projection implementation.

With ORMs/query builders, apply the same rule: **field/property references must come from code-approved selections**, never assuming an ORM's `select()` makes raw strings safe.

## 17. Separating Public Mappings from Internal Mappings

An overly broad mapping:

~~~js
// Should not be shared with public callers.
const ALL_PRODUCT_COLUMNS = {
  id: "p.id",
  title: "p.title",
  price: "p.price_cents",
  supplierCost: "p.supplier_cost_cents",
  internalMemo: "p.internal_memo"
};
~~~

Even though the code uses hardcoded SQL literals, exposing `supplierCost` and `internalMemo` to a public endpoint remains an **authorization/information disclosure failure**.

Better approach:

~~~js
const PUBLIC_PRODUCT_FIELDS = new Set([
  "id", "title", "price"
]);

const INVENTORY_MANAGER_FIELDS = new Set([
  "id", "title", "price", "quantityOnHand"
]);
~~~

Allowed field lists must still be **paired with actual permissions**. For example, an inventory manager only has access to warehouses in their assigned tenant; a role name does not grant access to every product.

**Type/property allowlists are scoped policies**: `Product.price` may be allowed for guests while `Product.supplierCost` is disallowed, even though both map to fixed SQL columns.

## 18. Why Extracting Field Selections Manually from AST Is Error-Prone

Many codebases try reading:

~~~js
// INCOMPLETE: sees only direct selections,
// missing fragment spreads, inline fragments, and other field nodes.
const selections = info.fieldNodes[0].selectionSet.selections;
~~~

That covers only part of GraphQL's structure. Projection, cost, and field-policy logic must handle:

- Fragment spreads: `...ProductFields`.
- Inline fragments: `... on Product { ... }`.
- Aliases: `shown: supplierCost` has underlying field `supplierCost`.
- Directives `@include`/`@skip`.
- Merged field nodes during GraphQL execution.
- Union/interface type conditions and concrete runtime types.
- Nested selection sets and variables.
- Recursive/cyclic fragment definitions, which must be rejected by the GraphQL validator per spec.

Use a **GraphQL parser/validator and schema/type-aware AST traversal**, or let schema resolvers govern which fields execute. Never implement field security with regexes, and never trust an untested manual traversal to cover every syntax variant.

If SQL projection optimization is unnecessary, **fixing the column list in the repository** and letting GraphQL select response fields is an easier-to-audit trade-off. Still, load only **approved columns** and check permissions on sensitive data.

## 19. Input Fields: Which Fields Are Allowed in Filters?

Example product API:

~~~graphql
input ProductSearchFilter {
  categoryId: ID
  priceMin: Int
  priceMax: Int
}

type Query {
  products(filter: ProductSearchFilter, first: Int = 20): [Product!]!
}
~~~

This provides a **static allowlist of input fields**. Clients cannot send:

~~~graphql
query {
  products(filter: { internalStatus: "HIDDEN" }) {
    id
    title
  }
}
~~~

when `internalStatus` does not exist on `ProductSearchFilter`.

Yet the schema is only the starting point:

- `priceMin`/`priceMax` must be range-checked and enforce `min <= max`.
- `categoryId` must be checked for access rights if an ID can point to another tenant.
- `first` must enforce a clear maximum, not merely a default.
- If an input uses an arbitrary JSON scalar, the schema can no longer constrain nested filter fields; a dedicated schema parser/allowlist is required.
- Never translate raw GraphQL filter objects directly into MongoDB operators, SQL WHERE source, or search-engine DSLs.

## 20. Sort Key Allowlist: Never Concatenate Field Names into `ORDER BY`

A schema using an enum:

~~~graphql
enum ProductSort {
  PRICE_ASC
  PRICE_DESC
  NEWEST
}

type Query {
  products(
    filter: ProductSearchFilter
    sort: ProductSort = NEWEST
    first: Int = 20
  ): [Product!]!
}
~~~

In the resolver/repository:

~~~js
const SORT_SQL = Object.freeze({
  PRICE_ASC: "p.price_cents ASC",
  PRICE_DESC: "p.price_cents DESC",
  NEWEST: "p.created_at DESC"
});

function orderClause(sort) {
  if (!Object.hasOwn(SORT_SQL, sort)) {
    throw new Error("Unsupported sort");
  }
  return SORT_SQL[sort];
}

async function searchProducts(db, tenantId, {
  sort = "NEWEST",
  first = 20
}) {
  if (!Number.isInteger(first) || first < 1 || first > 100) {
    throw new Error("Invalid pagination size");
  }

  const sql =
    "SELECT p.id, p.title, p.price_cents" +
    " FROM products p WHERE p.tenant_id = $1" +
    " ORDER BY " + orderClause(sort) +
    " LIMIT $2";

  return (await db.query(sql, [tenantId, first])).rows;
}
~~~

Key point: `ORDER BY` uses a **reviewed SQL fragment literal**, while `tenantId` and `first` are **bound values**. Never write:

~~~js
// UNSAFE for query structure.
const sql = "SELECT ... ORDER BY " + args.sortBy;
~~~

Even if `sortBy` looks like `title`, sorting on internal fields should not be permitted automatically; the GraphQL selection allowlist and sort allowlist are **two distinct lists**.

## 21. NoSQL: Field Allowlists Are Still Required Without SQL Strings

A resolver using MongoDB or a search DSL might accept:

~~~json
{
  "sortBy": "price",
  "filters": {
    "categoryId": "c_123"
  }
}
~~~

An anti-pattern is turning the whole client object into a MongoDB query/projection/sort:

~~~js
// DO NOT DO THIS: raw input shape dictates backend operators/fields.
collection.find(args.filter).sort(args.sort);
~~~

If clients can send operator-like keys or arbitrary nested objects, **NoSQL query injection, query semantics abuse, or unauthorized field access** can occur depending on the API.

Narrow design:

~~~js
const SORT_MONGO = Object.freeze({
  PRICE_ASC: {priceCents: 1},
  PRICE_DESC: {priceCents: -1},
  NEWEST: {createdAt: -1}
});

function buildMongoProductQuery({categoryId, priceMin}, tenantId) {
  const query = {tenantId, deletedAt: null};

  if (categoryId !== undefined) {
    if (typeof categoryId !== "string" ||
        !/^c_[A-Za-z0-9_-]{1,48}$/u.test(categoryId)) {
      throw new Error("Invalid category");
    }
    query.categoryId = categoryId;
  }

  if (priceMin !== undefined) {
    if (!Number.isSafeInteger(priceMin) ||
        priceMin < 0 || priceMin > 1_000_000_000) {
      throw new Error("Invalid price");
    }
    query.priceCents = {$gte: priceMin};
  }

  return query;
}
~~~

`{$gte: priceMin}` is a **code-created fixed operator**, with the value validated as a number. Never spread raw input into query objects. Projection and sort fields must likewise come from server-defined mappings.

## 22. Mutation Input Allowlists Prevent Mass Assignment

A mutation:

~~~graphql
input UpdateProductInput {
  title: String
  description: String
}

type Mutation {
  updateProduct(id: ID!, input: UpdateProductInput!): Product!
}
~~~

A client may be allowed to rename a product, **not** modify `ownerId`, `tenantId`, `supplierCost`, or `isApproved`.

Wrong:

~~~js
// UNSAFE: updating raw object can overwrite server-managed fields.
await db.products.update({id}, args.input);
~~~

Even when the GraphQL input schema restricts keys, the resolver must still verify object/version and **never share a generic DTO containing internal fields** across roles.

Right direction:

~~~js
async function updateProduct(_, {id, input}, ctx) {
  await ctx.permissions.assertCanEditProduct(ctx.principal, id);

  const changes = {};

  if (input.title !== undefined) {
    if (typeof input.title !== "string" ||
        input.title.length < 1 ||
        input.title.length > 120) {
      throw new Error("Invalid title");
    }
    changes.title = input.title;
  }

  if (input.description !== undefined) {
    if (typeof input.description !== "string" ||
        input.description.length > 5000) {
      throw new Error("Invalid description");
    }
    changes.description = input.description;
  }

  // Repository must enforce tenant/owner constraints on UPDATE.
  return ctx.services.products.updateAllowedFields({
    id, tenantId: ctx.tenantId, changes
  });
}
~~~

Clients cannot control keys outside `title`/`description`; the handler forwards only permitted fields to the repository. **Both field checks and action checks** are necessary to prevent mass assignment.

## 23. Input Types Differ from Output Types

A misconception: if a user can **read** `Product.price`, they can naturally **edit** `price`.

In reality:

| Field | Readable? | Filterable/Sortable? | Editable? |
| --- | --- | --- | --- |
| `id` | Yes on authorized resource | Filter by ID if API permits | No |
| `title` | Yes | Filter/sort per policy | Owner may edit |
| `price` | Yes | Sortable | Only authorized roles may edit |
| `supplierCost` | Authorized staff | Often disallowed from filters | Perhaps finance only |
| `tenantId` | Often omitted | Taken from context only | No |
| `isApproved` | Status may be exposed | Often disallowed from sort | Server workflow only |

Create **dedicated schema/input types** for create/update/search instead of feeding raw output DTOs back into mutations. A GraphQL field allowlist must express **per-operation permissions**, not just field names.

## 24. GraphQL Variables: Data Binding in the Right Place

For a request:

~~~graphql
query ProductById($id: ID!) {
  product(id: $id) {
    id
    title
  }
}
~~~

Variables:

~~~json
{
  "id": "p_123"
}
~~~

GraphQL variables send **values** separately from document syntax. However:

- Variables **cannot** represent field names in selection sets.
- Variables do not automatically parameterize SQL inside resolvers.
- Type `ID!` checks GraphQL scalar coercion, **not whether the ID belongs to the tenant**.
- Custom scalars can carry validators, but do not replace authorization.
- Never concatenate raw user input to build dynamic GraphQL documents on client or server when a static query and variables can be used.

Wrong:

~~~js
// Do not concatenate user input into a new GraphQL document.
const doc = "{ product(id: \"" + rawId + "\") { title } }";
~~~

Right direction:

~~~js
const doc = `
  query ProductById($id: ID!) {
    product(id: $id) { id title }
  }
`;

const variables = {id: rawId};
~~~

**GraphQL variables** protect the data/document boundary; repositories must still use parameterized SQL or structured queries and enforce permissions.

## 25. Operation Allowlists and Persisted Queries

A system can permit only a reviewed set of operations, for example:

~~~text
hashA → query ProductCard($id: ID!) { ... }
hashB → query ProductSearch($filter: ProductSearchFilter) { ... }
hashC → mutation UpdateProduct(...) { ... }
~~~

That is an **operation allowlist**: clients may request only documents present in the registry. Benefits include:

- Shrinking the surface of arbitrary query shapes.
- Easily assigning maximum cost budgets to known operations.
- Easier schema change validation and per-operation testing.
- Restricting introspection and arbitrary ad-hoc operations in production.

**Do not confuse Automatic Persisted Queries (APQ) with allowlist enforcement.** An APQ setup can let clients send a new document to register/cache its hash on cache miss; if that behavior stays enabled, it **does not** prevent arbitrary queries. For operation allowlisting, **reject unapproved operations** at request ingress.

An approved operation can still receive varying variable values: every resolver still needs authorization, schema/value validation, and quotas.

## 26. Aliases and Query Batching Can Amplify Work

GraphQL permits multiple aliases:

~~~graphql
query {
  a: product(id: "p_101") { id title }
  b: product(id: "p_102") { id title }
  c: product(id: "p_103") { id title }
}
~~~

All field names are allowlisted, yet one request can trigger many database reads. With nested lists, total work can far exceed simple query depth.

Controls needed:

- Cap top-level fields, aliases, or **execution cost** against the schema.
- Cap `first`, `last`, pagination windows, and cursor validity.
- Compute cost using list multipliers/nesting, not depth alone.
- Bound request batching, HTTP query arrays, and client operation counts if supported by the server.
- Rate-limit per principal/API key/tenant and resource action.
- Enforce timeouts, DB query budgets, and concurrency/memory limits.
- DataLoader/batching can reduce N+1 queries, but does not replace data/permission policies.

**An allowed field does not mean the query may run at arbitrary scale.**

## 27. Fragments, Unions, and Interfaces in Field Policies

Example:

~~~graphql
interface Node {
  id: ID!
}

type Product implements Node {
  id: ID!
  title: String!
}

type Customer implements Node {
  id: ID!
  email: String!
}

type Query {
  node(id: ID!): Node
}
~~~

A client:

~~~graphql
query NodeView($id: ID!) {
  node(id: $id) {
    id
    ... on Customer {
      email
    }
  }
}
~~~

`node` is an entrypoint capable of returning multiple concrete types. If auth checks only `Node.id` and forgets `Customer.email`, private data can be exposed via an inline fragment even though every field is schema-valid.

Enforce permissions **inside the `Customer.email` resolver** and check tenant/record rights during `node` lookup. Never rely on the caller "not knowing the concrete type" to hide fields; type conditions are standard GraphQL syntax.

## 28. Federation, Subgraphs, and Other Access Paths

In systems with a GraphQL gateway/federation:

~~~text
Client
   ↓
GraphQL gateway/schema composition
   ├── Products subgraph
   ├── Orders subgraph
   └── Accounts subgraph
~~~

Items to verify:

1. Does the public composed schema expose only necessary fields?
2. Does the gateway enforce client-appropriate field/operation policies?
3. Can subgraph endpoints be called directly, bypassing the gateway?
4. Do subgraphs verify principal, service identity, tenant, and permissions themselves?
5. Are identity/role headers passed between services authenticated rather than forwarded directly from clients?
6. Can `Product.supplierCost` be fetched through another path without authorization?
7. Are caches and DataLoaders scoped properly by principal/tenant?
8. Does schema composition or federation metadata leak unintended internal fields?

**Do not place permissions only at the gateway and assume all subgraph paths are safe** if subgraphs can be called independently or have multiple producers. Authorization must be enforced at any boundary where a service remains reachable.

## 29. DataLoader and Caching: Allowed Field, Wrong Principal's Data

GraphQL often uses DataLoader or caches to cut query count. A key containing only `productId` can be insufficient when the same ID is handled under **different tenants/permissions** or across multiple sources.

Risk example:

~~~text
Request A: principal=manager, tenant=A
   → load Product p_1 with supplierCost
   → cache under shared key "p_1"

Request B: principal=guest, tenant=B
   → load same cache key "p_1"
   → receives cached object with different field permissions
~~~

Mitigations:

1. Use request-scoped DataLoaders where appropriate; never use an unauthenticated global cache for sensitive data.
2. Cache keys or namespaces must incorporate **tenant, principal, or capability scope** whenever results depend on them.
3. If cached objects contain internal fields, resolvers must still check permissions **before returning fields**.
4. Never allow default resolvers to expose full cached objects via exposed fields.
5. Invalidate caches on permission changes, resource updates, and freshness rules.
6. Test alternating two users/tenants, varying request order, and cache warming.

**Caching is an authorization boundary**, not solely a performance topic. Schema field allowlists cannot prevent leaks from mis-scoped caches.

## 30. Query Complexity and Depth: Allowlisted Fields Can Still Be Abused

A valid query can demand enormous work:

~~~graphql
query {
  categories(first: 50) {
    products(first: 50) {
      reviews(first: 50) {
        author {
          displayName
        }
      }
    }
  }
}
~~~

If each connection allows 50 elements, intermediate elements multiply rapidly. **No field is outside the allowlist**, yet cost can become prohibitive.

Control layers:

- Depth limit and maximum number of selected fields/aliases.
- Weighted cost analysis accounting for cheap fields, DB-heavy resolvers, nested lists, and external services.
- List-size caps and mandatory pagination; bound `first` and `last`.
- Rate and concurrency limits per principal/API key/tenant.
- Timeouts, DB statement timeouts, and memory/CPU budgets.
- DataLoader to reduce N+1 queries without leaking data.
- Operation allowlists where appropriate for the product.

Never set **one hard cost threshold** and stop monitoring real traffic: inspect metrics, traffic patterns, and the impact of schema additions.

## 31. Access-Control Directives Do Not Protect Without Execution Logic

A codebase may define a custom directive:

~~~graphql
directive @requiresRole(name: String!) on FIELD_DEFINITION

type Product {
  id: ID!
  supplierCost: Int @requiresRole(name: "inventory-manager")
}
~~~

This directive is purely **metadata in the schema** unless the server wires up permission-checking logic. To take effect, resolver/middleware/schema-transformer code must enforce the policy when resolving the field.

Points to test:

- The directive remains attached to the actual schema element after build/composition.
- Authorization logic runs on every invocation, including nested fields and aliases.
- No other resolver or subgraph endpoint bypasses the wrapper.
- Principal/tenant come from trusted context, not self-declared arguments.
- Error and nullability behavior matches the contract.
- Negative tests cover unauthenticated guests and users who hold the role in a different tenant.

**Never use annotations as proof that permissions are enforced.** The same goes for policy DSLs, middleware, or auth plugins: verify the actual execution path.

## 32. Error Handling, Observability, and Information Disclosure

A GraphQL server may place errors in the `errors` field:

~~~json
{
  "data": {
    "product": {
      "title": "Dress shirt",
      "supplierCost": null
    }
  },
  "errors": [
    {
      "message": "FORBIDDEN",
      "path": ["product", "supplierCost"]
    }
  ]
}
~~~

This illustrates just one possible behavior; schema nullability and the executor shape the actual payload. Needed policies:

- Never return raw SQL errors, stack traces, auth tokens, or credentials.
- Distinguish validation errors and permission errors from backend failures for operations.
- Do not include raw queries or variables containing PII/secrets in default logs.
- Emit safe telemetry with operation name/registered operation ID, principal scope, field cost, and error category.
- Be cautious logging **field paths** if path names or error details could reveal sensitive structure.
- Avoid error differences that accidentally allow cross-tenant record enumeration.
- Test unauthorized users, nonexistent resources, and cross-tenant resources.

**Never fix authorization merely by hiding errors.** Resolvers must refrain from returning unauthorized data.

## 33. Output Encoding Remains a Separate Boundary

A `Product.description` field may be valid text the user is permitted to read. Yet if the frontend inserts it into the HTML parser via `innerHTML`, **XSS/HTML injection** risk remains.

Example:

~~~js
// GraphQL data is text, not trusted markup.
descriptionNode.textContent = data.product.description;
~~~

Avoid:

~~~js
// UNSAFE for untrusted HTML.
descriptionNode.innerHTML = data.product.description;
~~~

Similarly:

- URL fields need **scheme/origin policies** before assigning `href` or redirecting.
- CSS values need CSS-grammar-aware policies.
- Filenames returned from GraphQL need contextual encoding in download headers, HTML, or CSV.
- Text passed into downstream commands/queries must use safe APIs for that new context.
- GraphQL schemas and variables **do not sanitize HTML, SQL, shell, or CSV**.

Passing through GraphQL is **one hop in the data flow**, not a badge meaning "safe for every sink".

## 34. Review Workflow for a GraphQL Resolver

For each new field or mutation, answer:

1. **Schema exposure:** Which types, interfaces, and unions explicitly include the field?
2. **Principal:** Is there an authenticated identity in context?
3. **Resource:** Does the field belong to a record/tenant the principal is authorized to access?
4. **Field policy:** Which users, roles, and scopes may read or modify the field?
5. **Input schema:** Do arguments, filters, sorts, and updates have narrow key/type allowlists?
6. **Backend query:** Which hardcoded literals/mappings supply SQL columns and NoSQL operators?
7. **Variables:** Do data values use bound parameters and validation?
8. **Nested access:** Can fragments, aliases, or related objects reach it via another path?
9. **Cost:** Does the field add DB/network calls, list expansions, or subscriptions?
10. **Caching:** Are results and DataLoaders scoped properly by tenant and permissions?
11. **Errors:** Does denying the field leak sensitive details?
12. **Tests:** Are there positive, negative, cross-tenant, alias/fragment, and depth/cost tests?
13. **Federation:** Do gateway and subgraphs enforce consistent required auth?
14. **Versioning:** Have schema, resolver, role-matrix, or persisted-operation changes been regression-tested?

A review that only greps for `allowlist` in code is insufficient. Trace from **GraphQL document → executor → resolver → backend data/action**.

## 35. Real GraphQL Execution Test Example with `graphql-js`

Rather than testing only string-checking helpers, test `graphql` against a real schema where sensitive fields have dedicated resolvers.

~~~js
const { buildSchema, graphql } = require("graphql");
const test = require("node:test");
const assert = require("node:assert/strict");

const schema = buildSchema(`
  type Query {
    product(id: ID!): Product
  }

  type Product {
    id: ID!
    title: String!
    supplierCost: Int
  }
`);

const productFields = schema.getType("Product").getFields();
productFields.supplierCost.resolve = (product, args, ctx) => {
  if (ctx.role !== "inventory-manager") {
    throw new Error("FORBIDDEN");
  }
  return product.supplierCost;
};

const rootValue = {
  product: ({id}) =>
    id === "p_1"
      ? {id: "p_1", title: "Dress shirt", supplierCost: 42}
      : null
};

async function runQuery(source, role = "guest") {
  return graphql({
    schema,
    source,
    rootValue,
    contextValue: {role}
  });
}

test("guest can only read public fields", async () => {
  const result = await runQuery(`
    query {
      product(id: "p_1") {
        id
        title
      }
    }
  `);

  assert.equal(result.errors, undefined);
  assert.equal(result.data.product.id, "p_1");
  assert.equal(result.data.product.title, "Dress shirt");
});

test("schema rejects undefined field", async () => {
  const result = await runQuery(`
    query {
      product(id: "p_1") {
        internalMemo
      }
    }
  `);

  assert.ok(result.errors?.length);
});

test("field exists in schema but guest lacks permission", async () => {
  const result = await runQuery(`
    query {
      product(id: "p_1") {
        title
        supplierCost
      }
    }
  `);

  assert.ok(result.errors?.length);
  assert.equal(result.data.product.supplierCost, null);
});

test("changing alias does not change permission", async () => {
  const result = await runQuery(`
    query {
      product(id: "p_1") {
        secret: supplierCost
      }
    }
  `);

  assert.ok(result.errors?.length);
  assert.equal(result.data.product.secret, null);
});

test("fragment does not bypass field authorization", async () => {
  const result = await runQuery(`
    fragment Sensitive on Product {
      supplierCost
    }

    query {
      product(id: "p_1") {
        title
        ...Sensitive
      }
    }
  `);

  assert.ok(result.errors?.length);
});

test("authorized role resolves the field", async () => {
  const result = await runQuery(`
    query {
      product(id: "p_1") {
        supplierCost
      }
    }
  `, "inventory-manager");

  assert.equal(result.errors, undefined);
  assert.equal(result.data.product.supplierCost, 42);
});
~~~

This is a **minimal principle test**: permissions here rely only on role. Production requires principal identity, tenant/resource authorization, schema/value validation, data scoping, cache isolation, and cost controls. Also test through your real server wrapper (GraphQL Yoga, Apollo, Mercurius, or your chosen stack), not only raw `graphql()`.

## 36. Testing SQL Mappings and Input Allowlists

For the functions in earlier sections:

~~~js
test("public projection allows only public fields", () => {
  assert.equal(
    projectionForPublicProduct(["id", "title"]),
    'p.id AS "id", p.title AS "title"'
  );

  assert.throws(() =>
    projectionForPublicProduct(["supplierCost"])
  );

  assert.throws(() =>
    projectionForPublicProduct(["title", "internalMemo"])
  );
});

test("sort accepts only valid enum values", () => {
  assert.equal(orderClause("PRICE_ASC"), "p.price_cents ASC");

  for (const sort of [
    "supplierCost",
    "ASC; DROP",
    "PRICE_ASC DESC",
    "__proto__",
    ""
  ]) {
    assert.throws(() => orderClause(sort));
  }
});

test("NoSQL query contains only code-constructed fields", () => {
  const query = buildMongoProductQuery(
    {categoryId: "c_123", priceMin: 100},
    "tenant-1"
  );

  assert.deepEqual(query, {
    tenantId: "tenant-1",
    deletedAt: null,
    categoryId: "c_123",
    priceCents: {$gte: 100}
  });
});
~~~

Strings like `"ASC; DROP"` in unit tests verify the **unknown-sort rejection policy** without hitting a production database. Real repository tests must verify:

- SQL parameterized values, never concatenating user values.
- Fields and columns drawn from constant mappings.
- Enforced `tenant_id` and resource permissions.
- No cache or error path returning internal fields.
- Queries staying within latency and row-count budgets.

## 37. Negative Testing: GraphQL Structure and Permissions

A regression test suite should cover:

1. Nonexistent field: rejected by schema validation.
2. Existing sensitive field: denied for guest.
3. Alias renaming response key: still denied.
4. Fragment spread / inline fragment: still denied.
5. Client-supplied `@include(if:true)`: does not grant access.
6. Nested field via another type: permissions still enforced.
7. Interface/union with type conditions: permissions enforced on concrete types.
8. Query with many aliases: cost/alias limit triggers.
9. Wrongly typed variables: does not execute.
10. Oversized `first`: capped/rejected.
11. Unknown sort/filter fields: rejected by schema/allowlist.
12. Mutation sending server-managed fields: cannot overwrite them.
13. User A requests Tenant B's record: not returned.
14. Valid role on out-of-scope resource: denied.
15. Unapproved operation hash: rejected when operation allowlisting is enabled.
16. APQ fallback sending ad-hoc document: disallowed when policy requires an allowlist.
17. Direct subgraph endpoint: cannot bypass auth.
18. Shared cache/DataLoader after admin request: no leak to guest.
19. Error messages contain no SQL queries, stack traces, or secrets.
20. Schema upgrade modifying fields/type conditions: full test suite re-run.

**Tests must reach resolvers and backends**, not just run a regex against GraphQL source.

## 38. Field Allowlist Test Matrix

| Boundary | Scenario | Expectation |
| --- | --- | --- |
| Schema | Field not on type | Validation rejects |
| Schema | Sensitive field accidentally exposed | Caught by schema review/contract test |
| Selection | Public field | Allowed if resource is authorized |
| Authorization | Internal field requested by guest | Denied at resolver |
| Authorization | Internal field requested by another tenant's manager | Denied |
| Alias | `secret: supplierCost` | Cannot bypass permissions |
| Fragment | `...Sensitive` | Cannot bypass permissions |
| Inline fragment | Field accessed via concrete type | Cannot bypass permissions |
| Directive | `@include(if:true)` | Does not grant access |
| Nested | `order.customer.email` | Permissions checked by type and resource |
| Introspection | `__schema` disabled | Never treated as replacing auth |
| Query variables | Client `ID!` | Validate value/tenant on backend |
| SQL projection | Field string outside mapping | Rejected |
| SQL values | ID, tenant, pagination | Parameter binding / validated values |
| SQL sort | Raw `ORDER BY` string | Literal mapping only |
| NoSQL | Raw filter object with operator keys | Never forwarded straight to DB |
| Search | Unknown filter/sort | Rejected |
| Mutation | `ownerId`, `tenantId`, `approved` | No mass assignment |
| Operation allowlist | Unapproved hash | Rejected |
| APQ | Client registers new query | Disallowed if allowlist is required |
| Cost | Many aliases | Budget/rate controls |
| Depth | Large nested lists | Depth/cost/pagination limits |
| Federation | Direct subgraph access | Cannot bypass policy |
| Cache | Admin and guest sharing resource key | No cached data leak |
| Errors | Unauthorized field | No secrets/backend details leaked |
| Output sink | HTML/DOM from GraphQL string | Contextual output handling |
| Cross-tenant | ID from another tenant | Denied |
| Schema update | New field or union type | Contract/regression checks |

## 39. Common Anti-Patterns

| Anti-pattern | Problem |
| --- | --- |
| "GraphQL schema validated it, so every field is safe" | Does not verify principal/resource |
| Putting all DB columns into output types | Exposes internal fields |
| Letting default resolvers read private properties | Easy accidental field exposure |
| Only disabling introspection | Does not prevent direct field queries |
| Regex searching for field names in raw queries | Misses aliases, fragments, type conditions |
| Using `info.fieldNodes[0]` for full projection | Misses multiple selection paths |
| Concatenating `selectedFields.join(",")` into SQL | Field names become SQL syntax |
| Concatenating `args.sortBy` into `ORDER BY` | Dynamic SQL structure |
| Using GraphQL variables and assuming SQL is safe | Backend still needs parameters |
| Spreading raw filters into MongoDB queries | Lets clients pick operators/fields |
| Spreading raw mutation input onto domain entities | Mass assignment |
| Treating `role` or `tenantId` query args as authority | Client self-declares authority |
| Checking permissions only at root, not nested resolvers | Leaks related fields |
| Assuming allowed field names need no quotas | Alias/depth/list amplification |
| Auto-registering APQ = operation allowlist | No enforcement |
| Caching by ID without tenant/scope | Cross-principal disclosure |
| `@requiresRole` annotation without an executor | Metadata does not enforce itself |
| Enforcing permissions only at the gateway | Bypassable via subgraphs |
| Returning raw errors or dumping variables in logs | Sensitive data disclosure |

## 40. Self-Analysis Scenarios

**A — Schema publicly exposes `supplierCost`.** Regular users query the field and the server returns data.

*Analysis:* The field exists, so GraphQL validation lets it through. Remove it from the public type or enforce field authorization.

**B — Developer checks `query.includes("supplierCost")`.** Client switches to fragments, aliases, or another representation.

*Analysis:* Regexes do not understand GraphQL semantics. Use schema/resolver authorization and tested AST-aware policies.

**C — Resolver builds `ORDER BY` from variable `sortBy`.**

*Analysis:* SQL structure injection/abuse risk. Map sort enums to code-defined SQL literals; parameterize values.

**D — Search input is an arbitrary JSON object.** Backend passes it straight into a MongoDB query.

*Analysis:* Clients can control operators and fields outside the contract. Use typed input fields + an allowlisted backend query builder.

**E — Mutation applies the input object directly as an entity update.**

*Analysis:* Can lead to mass assignment. Separate the update input DTO, map only permitted fields, and verify record permissions.

**F — Query uses `public: price` and `secret: supplierCost`.**

*Analysis:* Aliases rename response keys, not field authorization. The `supplierCost` resolver must still deny access.

**G — `Product` reached through `order.lines.product`.**

*Analysis:* Auth on root `Query.product` does not apply to this nested path. Check permissions at the field/data service.

**H — Server disables introspection.**

*Analysis:* Queries using known field names are still possible. Proper schema exposure and real auth are required.

**I — APQ is enabled, and the server accepts and caches new queries.**

*Analysis:* This may be purely performance caching. Only an **approved operation registry that rejects ad-hoc operations** acts as an allowlist.

**J — Query contains hundreds of valid aliases.**

*Analysis:* No field injection, yet cost/DoS risk exists. Enforce cost, depth, alias, rate, and pagination limits.

**K — Gateway checks permissions, while subgraphs accept requests directly.**

*Analysis:* Subgraphs must enforce service auth/field policies or be appropriately network-isolated; never blindly assume the gateway is the only path.

**L — DataLoader uses a global cache.** Admin views an internal field, and a guest later receives the cached result.

*Analysis:* Caches must be scoped by tenant/principal/permissions; resolvers must still verify permissions before returning fields.

## 41. End-of-Lesson Checklist

- [ ] GraphQL types expose only genuinely necessary fields.
- [ ] Schema field existence is distinguished from field-level authorization.
- [ ] Explicit policies exist for **selection, filter, sort, create/update, and operations**.
- [ ] Sensitive fields have permission checks by principal/tenant/resource/action.
- [ ] `role`, `tenantId`, and `ownerId` from variables are never trusted as authority.
- [ ] GraphQL SDL output types are separate from input/update types.
- [ ] Clients cannot directly specify DB columns or SQL keywords.
- [ ] SQL identifiers and sort expressions come from code mappings; values use parameters.
- [ ] MongoDB/search filters are constructed from allowed keys/operators, never spreading raw input.
- [ ] Input fields check type, range, enum, pagination, and access control.
- [ ] Mutations write only allowlisted fields; server-managed fields cannot be client-controlled.
- [ ] Regexes are never used to parse GraphQL queries.
- [ ] The AST/policy layer understands aliases, fragments, inline fragments, directives, and type conditions.
- [ ] Nested field, union, and interface resolvers enforce auth independently of the root path.
- [ ] Disabling introspection is never treated as an authorization control.
- [ ] Auth directives, if used, are enforced by code and covered by negative tests.
- [ ] Persisted operations, if used, enforce an **approved operation registry** and reject ad-hoc operations.
- [ ] Team understands APQ may not equate to operation allowlisting.
- [ ] Query depth, complexity, aliases, pagination, batching, and rates are bounded.
- [ ] DataLoader and shared caches are scoped by principal/tenant/permission.
- [ ] Gateway/federation/subgraphs have no field-authorization bypass paths.
- [ ] Unit tests cover field/SQL mappings and mutation allowlists.
- [ ] Integration tests run the actual GraphQL executor with aliases, fragments, nested fields, and roles.
- [ ] Negative tests cover cross-tenant access, unknown fields, unknown filters, and cost abuse.
- [ ] Error handling never leaks SQL, stack traces, tokens, or PII.
- [ ] GraphQL text fields still receive proper HTML/URL/CSS/CSV handling in frontends/exports.
- [ ] Every schema, role, or operation-registry change runs regression tests.

## 42. Key Takeaways

- **A field allowlist in GraphQL** must be understood **in context**: whether a field exists in the schema, can be selected in a response, can be filtered/sorted on, can be edited, or can run in an operation are separate permissions.
- **GraphQL validation checks syntax and types, not data read permissions.** Field-level authorization is still required by principal, tenant, resource, and action.
- **Aliases, fragments, inline fragments, and directives** make raw string/regex checks unreliable. Defend at the schema/resolver level and use AST-aware tooling when query-shape policies are genuinely needed.
- **Never turn GraphQL field names into SQL/NoSQL syntax.** Use code-managed identifier/operator mappings, bound parameters for values, and allowlisted input fields.
- **Operation allowlists differ from APQ caches.** Approved queries still require variable validation, permissions, and resource limits.
- **Allowlisted fields can still build very expensive requests.** Enforce depth, complexity, pagination, alias, batching, caching, and rate quotas.
- A resilient design combines **minimal schemas + field/action authorization + input field allowlists + safe backend query construction + complexity budgets + end-to-end regression tests**.
