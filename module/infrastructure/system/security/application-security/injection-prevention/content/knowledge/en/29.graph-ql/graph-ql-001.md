# GraphQL Input Validation: Controlling Data, Queries, and Permissions in GraphQL APIs

## 1. What is GraphQL input validation?

**GraphQL** is a query language and API runtime that allows clients to describe the data fields they want to read or the operations they want to perform. A GraphQL server typically has a **schema** with data types, fields, arguments, input objects, enums, scalars, and relationships. Before running a resolver, the engine can check whether the document is syntactically valid, whether the types exist, which arguments are valid, and whether variable values can be coerced into the corresponding input types.

However, **GraphQL input validation does not stop at schema-valid queries**. A request can be completely valid in type yet still:

- Look up or modify a record **not belonging to the caller's tenant**.
- Supply an overly long list of IDs or search string, overloading the database.
- Send a string with syntactic meaning in **SQL/NoSQL, LDAP, an OS command, or a template** used downstream by a resolver.
- Choose a sort/filter outside business rules, even though the value is a schema-valid `String`.
- Invoke many valid fields, aliases, and fragments to generate a workload larger than the API budget.
- Pass structurally valid variables that cause **mass assignment** if the application maps them directly onto an internal entity.

The lesson **"GraphQL input validation"**, part of the **GraphQL** chapter of the **Injection Prevention** module, treats GraphQL as **a boundary receiving data and execution requests**, connecting to defenses for SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection. The core rule is: **a value accepted by GraphQL is not permitted to become syntax in a downstream sink, and a field existing in the schema does not mean the caller is authorized to access it**.

### Learning Objectives

After this lesson, the reader will be able to:

1. Distinguish between **syntax validation**, **schema validation**, **input coercion**, **business validation**, and **authorization**.
2. Choose `InputObject`, `Enum`, `ID`, custom scalars, and default values according to the API contract.
3. Use **GraphQL variables** instead of concatenating input into the GraphQL document source.
4. Build resolvers with type/range/length checks, tenant scope, and parameterized database queries.
5. Limit nested input, lists, pagination, aliases, fragments, depth, and query complexity.
6. Understand error handling, file uploads, custom JSON scalars, persisted operations, and operational controls.
7. Write tests proving that malicious or malformed data does not cause injection, unauthorized access, or out-of-budget resource consumption.

## 2. Processing Steps of a GraphQL Request

A request typically carries a **query document** and **variables** as JSON. The GraphQL engine processes the document and data across several steps:

```mermaid
flowchart TD
    A["HTTP request: query, variables, operationName"] --> B["HTTP body/size/rate controls"]
    B --> C["Parse document into GraphQL AST"]
    C --> D["Validate document against schema"]
    D --> E["Variable/input coercion + custom scalar"]
    E --> F["Validate complexity, aliases, pagination"]
    F --> G["Resolver: business rules and authorization"]
    G --> H["DB/API with query binding and resource policies"]
    H --> I["GraphQL result + safe errors"]
    A -.-> J["Untrusted query and input data"]
    J -.-> C
```

The diagram illustrates the **logical separation of responsibilities**, and does not require every GraphQL framework to execute these steps in the exact order shown. For example, custom validation rules may run in the same pass as GraphQL document validation; principal authentication may happen in HTTP middleware before parsing; and execution cost must be controlled inside resolvers as well, not only estimated beforehand.

### Different Layers of Checks

| Layer | Question | Example | Does not replace |
| --- | --- | --- | --- |
| HTTP/transport | Are body, request rate, and content type valid? | Max body bytes | Schema/permission checks |
| GraphQL parser | Is the document syntactically valid GraphQL? | Properly closed `{ }` braces | SQL injection protection in resolvers |
| Schema validation | Do fields/arguments/types exist in valid positions? | `products(first: ...)` | Record-level authorization |
| Input coercion | Can variable/literal values be coerced to GraphQL types? | `Int!` rejects `null` | Business bounds if `0` is still valid |
| Custom scalar/input rule | Does the value match a specific format/range? | `PageSize` from 1 to 100 | Tenant and permission checks |
| Resolver/service | Is the caller authorized to perform this action on this object? | Product belongs to current tenant | Query binding at DB |
| Database/backend sink | Can data be parsed as a SQL/NoSQL command? | SQL placeholders | Business authorization |
| Workload policy | Are requested resources within quota? | Query cost/depth/timeout | Content validation |

**A query validated by GraphQL is not proof that every resolver is implemented securely.** The schema only describes the contract, while resolvers often have privileges to call databases, other services, or the filesystem.

## 3. Standard GraphQL Input Types and Their Limits

### 3.1. Scalar, enum, list, and non-null

GraphQL has built-in scalars such as `Int`, `Float`, `String`, `Boolean`, and `ID`.

| Type | What GraphQL guarantees at the base level | What the application must still decide |
| --- | --- | --- |
| `String` | Value is a string under supported coercion | Non-empty? Max length? Unicode? What content is valid? |
| `Int` | 32-bit signed integer per the GraphQL spec | Range 1–100? Are negative/0 values allowed? |
| `Float` | Double-precision number per GraphQL | Business precision, range, currency; avoid float for money |
| `Boolean` | `true`/`false` value | Is the caller allowed to enable that option? |
| `ID` | Identifier represented as an ID scalar | Does not auto-verify UUID/owner/tenant/existence |
| `Enum` | Only accepts declared members | Is the user allowed to choose every member? |
| `[ID!]` | List of non-null elements | How long can the list be, are duplicate IDs allowed? |
| `[ID!]!` | Required non-null list; non-null elements | Can still be an **empty list** |
| `String!` | Rejects null per the input contract | An **empty string** is still a valid String |

**Note on `ID`:** in GraphQL, integer input values can be coerced into an ID string representation under input coercion rules. `ID!` does not mean the ID always matches a UUID regex or was issued by the server.

**Note on `Int`:** if the actual data is a 64-bit integer or currency requiring specific precision, the default `Int` is insufficient. You need a scalar with a clear contract or pass a decimal string parsed and validated against a narrow format; never silently round monetary values.

### 3.2. Non-null does not replace business validation

```graphql
input RegisterUserInput {
  displayName: String!
  email: String!
}
```

This schema rejects `null` for both fields, but does not automatically reject:

- `displayName = ""`.
- `displayName` millions of characters long if transport/parser limits are not enforced.
- `email = "not-an-email"`.
- Whether the email already exists in the tenant.
- Whether the caller is authorized to create a user in another organization.

**Format/range/length checks** and uniqueness/authorization must be placed at the appropriate layer; do not turn a simple email regex into a promise that the address actually exists.

### 3.3. Default values, omitted, and null

An argument or input field with a default value is populated according to GraphQL coercion rules when **omitted**. An explicit `null` is not always equivalent to omitted.

```graphql
input SearchInput {
  sort: ProductSort = NEWEST
  first: Int = 20
}
```

If `first` is nullable, the client can still send `null` and bypass faulty default-handling logic you wrote. If the contract requires a non-null value even when omitted, use `Int! = 20` or a narrow scalar with a default, and **verify in the resolver/service** according to the actual runtime environment.

In partial-update mutations, distinguishing **"field not sent"**, **"null sent to clear field"**, and **"value sent"** is part of the contract; do not infer it implicitly from an uncontrolled object mapper.

## 4. Using InputObject and Enum to Narrow the Syntactic Surface

Suppose the application provides a product search feature. Instead of accepting `filter` as an arbitrary JSON string or a client-chosen SQL sort column name, define explicit inputs:

```graphql
scalar PageSize

enum ProductSort {
  NAME_ASC
  NEWEST
}

input ProductFilterInput {
  keyword: String
  categoryIds: [ID!]
}

input ProductSearchInput {
  filter: ProductFilterInput
  sort: ProductSort! = NEWEST
  first: PageSize! = 20
}

type Product {
  id: ID!
  name: String!
  priceCents: Int!
}

type Query {
  products(input: ProductSearchInput!): [Product!]!
}
```

Security decisions:

1. `ProductSort` is an enum with **two explicit choices**, not a SQL column name string.
2. `PageSize` is designed to control **list size**, beyond the `Int` type.
3. `categoryIds` has a list type, but **does not yet bound element count, ID content, or category permissions**.
4. `keyword` still needs a max length, a Unicode/normalization policy, and literal search semantics.
5. The query returns the declared fields; however, **the existence of a field in the schema does not automatically allow every user to read every product**.
6. To add filtering capabilities, update the schema/mapping under review rather than expanding into `JSON` or `String` accepting arbitrary expressions.

### Why not use a generic JSON scalar?

```graphql
# Easy to extend, but also widens the trust boundary:
scalar JSON

type Query {
  products(filter: JSON): [Product!]!
}
```

`JSON` may fit certain unstructured payloads, but it **does not validate filter structure**. If the resolver passes the received object directly into a MongoDB query, ORM options, or predicate DSL, the sender may influence operators or keys outside policy. For well-structured filters, **InputObject + Enum + rules** are easier to verify and test.

## 5. Variables: Passing Data, Not Concatenating GraphQL Source

### 5.1. Anti-pattern: interpolating input into a GraphQL document

A client might construct a query like:

```js
// DO NOT DO THIS: rawSku becomes GraphQL source.
const query =
  `query { productBySku(sku: "${rawSku}") { id name } }`;
```

If `rawSku` contains quotes, closing braces, or GraphQL syntax, the resulting document can become syntactically invalid or change meaning. Placing data directly in the source also easily causes escaping bugs across JavaScript, JSON transport, and GraphQL grammar.

### 5.2. Correct approach: static document + separate variable values

```js
const query = `
  query FindProduct($sku: String!) {
    productBySku(sku: $sku) {
      id
      name
    }
  }
`;

const response = await fetch("/graphql", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    query,
    variables: { sku: rawSku },
    operationName: "FindProduct",
  }),
});
```

The GraphQL engine parses `query` as developer-defined source, while `variables.sku` is coerced and passed into the resolver as **data**. Quotes or `}` characters inside `rawSku` do not turn into fields or selections in the GraphQL document.

**This is only one control preventing GraphQL document injection.** GraphQL variables **do not automatically become SQL parameters** at the database. If the resolver subsequently concatenates `sku` into SQL text, SQL injection still exists. Each boundary must separate syntax from data using its respective API.

### 5.3. Do not let input choose arbitrary selection sets via string concatenation

Parts such as `fieldName`, `sortField`, `fragment`, or `directive` concatenated directly from client input into query source remain **syntax injection**, even when argument values use variables. A GraphQL client may intentionally select many fields in a query (by GraphQL's design), so the backend must enforce **schema, permissions, and complexity budgets** rather than relying on an assumption that "the client will only request a few fields".

If the UI only uses a few valid queries, you can use developer-registered **query documents/persisted operations** instead of accepting raw documents stitched from parameters.

## 6. Custom Scalars: Validating Both Variables and Inline Literals

A `custom scalar` lets you validate input against a custom contract. For example, `PageSize` only accepts integers from 1 to 100.

### 6.1. Range-safe GraphQL.js scalar

```js
import {
  GraphQLScalarType,
  GraphQLError,
  Kind,
} from "graphql";

function parsePageSize(value) {
  if (typeof value !== "number" ||
      !Number.isInteger(value) ||
      value < 1 ||
      value > 100) {
    throw new GraphQLError(
      "PageSize must be an integer from 1 to 100"
    );
  }
  return value;
}

export const PageSize = new GraphQLScalarType({
  name: "PageSize",
  description: "Number of items per page, from 1 to 100",
  serialize: parsePageSize,
  parseValue: parsePageSize,
  parseLiteral(ast) {
    if (ast.kind !== Kind.INT) {
      throw new GraphQLError("PageSize must be an integer");
    }
    return parsePageSize(Number(ast.value));
  },
});
```

- `parseValue` handles input passed via **variables**.
- `parseLiteral` handles literal values inside the GraphQL document and other applicable positions.
- `serialize` controls the returned scalar value, since server output must also conform to the contract.
- `Number.isInteger` combined with min/max rejects `NaN`, `Infinity`, and out-of-range values; the 1–100 range also avoids integer precision issues.
- Keep scalar parsers side-effect-free: in some engines/phases, literal parsing may run multiple times; do not write to the DB or make network calls inside scalar validation.

**You must register the `PageSize` implementation in the GraphQL server's executable schema/resolver map**, not merely declare `scalar PageSize` in SDL. Registration depends on the framework; integration tests must confirm that real requests invoke this exact `parseValue`/`parseLiteral` implementation.

**Do not validate only `parseValue` and forget `parseLiteral`.** When an API allows both variables and inline arguments, both paths must enforce the **same policy**. Tests should cover both.

### 6.2. Limitations of custom scalars

`PageSize` constrains a single value, but does not control:

- How many times the `products` field is invoked using aliases.
- How many queries are sent via HTTP batching.
- Nested relation depth and total resolvers executed.
- Whether a user can read data outside their tenant.
- Validity of `keyword` or `categoryIds`.
- Downstream SQL/NoSQL queries.

Therefore, a custom scalar is **one validation layer**, not a universal solution against all GraphQL injection or DoS.

## 7. Resolver Validation: From Data Types to Business Rules

Consider the search input defined earlier. The GraphQL schema helps enforce basic fields and types; the resolver must still validate **business data**.

### 7.1. Writing a bounded validation function

```js
import { GraphQLError } from "graphql";

function invalid(message) {
  return new GraphQLError(message, {
    extensions: { code: "BAD_USER_INPUT" },
  });
}

export function validateProductSearch(input) {
  const keywordRaw = input.filter?.keyword;

  let keyword = null;
  if (keywordRaw != null) {
    if (typeof keywordRaw !== "string" ||
        keywordRaw.length > 120) {
      throw invalid("Invalid keyword");
    }
    keyword = keywordRaw.trim();
    if (keyword.length === 0) {
      throw invalid("Keyword must not be blank");
    }
  }

  const rawIds = input.filter?.categoryIds;
  let categoryIds = null;

  if (rawIds != null) {
    if (!Array.isArray(rawIds) ||
        rawIds.length === 0 ||
        rawIds.length > 20) {
      throw invalid("Invalid category list");
    }
    categoryIds = rawIds.map((id) => {
      if (typeof id !== "string" ||
          !/^cat_[A-Za-z0-9_-]{1,48}$/.test(id)) {
        throw invalid("Invalid category ID");
      }
      return id;
    });
    if (new Set(categoryIds).size !== categoryIds.length) {
      throw invalid("Duplicate category IDs");
    }
  }

  const sort = input.sort ?? "NEWEST";
  if (sort !== "NEWEST" && sort !== "NAME_ASC") {
    throw invalid("Invalid sort");
  }

  const first = input.first ?? 20;
  if (!Number.isInteger(first) || first < 1 || first > 100) {
    throw invalid("Invalid page size");
  }

  return { keyword, categoryIds, sort, first };
}
```

**Notes:**

- GraphQL `ID` can be coerced into a string; the ID regex controls **business format**, and does not verify that the category exists or that the caller is authorized to view it.
- GraphQL often has specific coercion rules for **list inputs** (for example, accepting a single value where the schema expects a list and coercing it into a single-element list). Do not infer "the client definitely sent a JSON array" solely from what arrives at the resolver. If the contract requires an actual JSON array at transport, validate at that layer or enforce a stricter convention.
- `String.length` in JS measures UTF-16 code units. If policy requires **byte length** or code point count, apply the appropriate measurement and check at transport.
- `trim` is a business decision: if leading/trailing whitespace is meaningful (for example, product codes), do not normalize automatically in a way that causes discrepancies across systems.
- `new Set` rejects duplicate IDs; if the business logic allows duplicates, the policy may differ.
- Repeating the `PageSize` check in the resolver is intentional to **fail closed** if the code is called outside the GraphQL engine in tests or workers.

### 7.2. Cross-field validation

An input may have multiple individually valid fields whose **combination is invalid**. For example, an API allows searching by **either email or phone**, not both:

```graphql
input FindCustomerInput {
  email: String
  phone: String
}
```

The resolver/service checks the number of supplied fields:

```js
function validateOneContact(input) {
  const hasEmail = input.email != null;
  const hasPhone = input.phone != null;

  if (Number(hasEmail) + Number(hasPhone) !== 1) {
    throw invalid("Provide exactly one contact field");
  }
}
```

Some GraphQL versions support the `@oneOf` input mechanism, but support across server, framework, and tooling must be verified. If not using that feature, cross-field checks in the service are still required. Be careful to distinguish **omitted fields** from **fields sent as `null`** per the update/search contract.

## 8. SQL Injection Defense in Resolvers: GraphQL Variables Are Not Enough

GraphQL often sits in front of a database. An API with a strict schema can still suffer SQL injection if a resolver concatenates data into SQL source.

### 8.1. Anti-pattern

```js
// UNSAFE: keyword and sort from input enter SQL syntax.
const sql =
  "SELECT * FROM products WHERE name LIKE '%" +
  input.filter.keyword + "%' ORDER BY " + input.sort;
```

Separating data in the GraphQL request **does not fix** this SQL concatenation.

### 8.2. Design with parameter binding and a sort allowlist

Illustrative PostgreSQL example using `pg` (assuming `db.query(sql, values)` is a parameterized query API). The `products` table has columns `id`, `name`, `price_cents`, `tenant_id`, `category_id`, `is_visible`, and `created_at`.

```js
const SORT_SQL = Object.freeze({
  NAME_ASC: "p.name ASC, p.id ASC",
  NEWEST: "p.created_at DESC, p.id DESC",
});

export async function findProducts(db, context, rawInput) {
  if (!context?.principalId || !context?.tenantId) {
    throw new Error("UNAUTHENTICATED");
  }

  const input = validateProductSearch(rawInput);
  const values = [context.tenantId];
  const conditions = [
    "p.tenant_id = $1",
    "p.is_visible = TRUE",
  ];

  if (input.keyword !== null) {
    values.push(input.keyword);
    // strpos performs literal substring search, avoiding %, _ wildcard semantics.
    conditions.push(
      `strpos(lower(p.name), lower($${values.length})) > 0`
    );
  }

  if (input.categoryIds !== null) {
    values.push(input.categoryIds);
    conditions.push(
      `p.category_id = ANY($${values.length}::text[])`
    );
  }

  if (!Object.hasOwn(SORT_SQL, input.sort)) {
    throw new Error("UNSUPPORTED_SORT");
  }
  const orderBy = SORT_SQL[input.sort];

  values.push(input.first);

  const sql = `
    SELECT p.id, p.name, p.price_cents AS "priceCents"
    FROM products p
    WHERE ${conditions.join(" AND ")}
    ORDER BY ${orderBy}
    LIMIT $${values.length}
  `;

  const result = await db.query(sql, values);
  return result.rows;
}
```

### Boundary analysis

1. `tenantId` is taken from the **verified authentication context**, not arbitrarily from GraphQL variables.
2. `keyword` and `categoryIds` pass through `values`; they are **query parameters**, not concatenated as SQL syntax.
3. `sort` maps to a **fixed, developer-authored SQL fragment**. SQL placeholders cannot substitute arbitrary column names or `ORDER BY` expressions in all drivers; a structural allowlist is required.
4. `strpos(lower(p.name), lower($n)) > 0` searches for a literal substring; it avoids wildcard `LIKE`, where `%` and `_` carry special semantics. If `LIKE` is needed, wildcard escaping and `ESCAPE` rules must be defined per SQL dialect.
5. `ANY($n::text[])` assumes `category_id` is a text column; for real UUID columns, use the matching parameter type and policy. Do not build SQL `IN (...)` strings via concatenation.
6. `LIMIT` uses a validated integer parameter backed by a bounded scalar.
7. Because the example uses `priceCents: Int!`, returned values must fit within GraphQL `Int`. If prices can exceed a 32-bit integer, update the schema/serializer rather than silently truncating or coercing wrong values.
8. This is not the entire API: **per-record permissions**, maximum scanned rows on the backend, transaction consistency, and query complexity still need enforcement.

A syntactically safe SQL example can still violate authorization if `WHERE p.tenant_id = $1` is missing in another code path, or if `context.tenantId` actually came from an unverified client header.

## 9. NoSQL, JSON Filters, and Client-Controlled Operators

For MongoDB or NoSQL systems using object-based queries, another risk source is accepting an **entire predicate object** sent by the client and passing it directly to the driver.

```js
// UNSAFE if rawFilter is arbitrary JSON from the client.
const docs = await db.collection("orders").find(rawFilter).toArray();
```

If `rawFilter` contains operators like `$ne`, `$or`, `$where`, or a disallowed field, the client can manipulate query semantics far beyond "find order by ID". That is **NoSQL operator injection/query manipulation**, not a valid feature of a JSON scalar merely because the JSON parsed cleanly.

**Structured design:**

```graphql
input OrderLookupInput {
  orderId: ID!
}

type Query {
  order(input: OrderLookupInput!): Order
}
```

```js
async function findOrder(db, context, input) {
  if (!context?.tenantId || !context?.principalId) {
    throw new Error("UNAUTHENTICATED");
  }
  if (typeof input.orderId !== "string" ||
      !/^ord_[A-Za-z0-9_-]{1,48}$/.test(input.orderId)) {
    throw invalid("Invalid order ID");
  }

  const doc = await db.collection("orders").findOne({
    tenantId: context.tenantId,
    orderId: { $eq: input.orderId },
  });

  if (!doc) return null;

  // If finer-grained ACLs than tenant apply, check before returning.
  return doc;
}
```

This is a **code-constructed** query object; the user only controls the ID value inside a fixed `$eq` operator. If a schema uses `JSON` for dynamic filters, it must pass through a dedicated parser/allowlist grammar that constructs a trusted predicate, rather than forwarding the raw object.

**GraphQL injection does not disappear when switching from SQL to NoSQL.** Each backend has its own syntax: operators, field paths, aggregation pipelines, regex expressions, update modifiers, and shell/template/filter DSLs. Data must be prevented from becoming syntax in the **specific target engine**.

## 10. Authorization Is a Separate Boundary, Even When Input Is Valid

A key strength of GraphQL is that clients choose which fields to fetch. This requires **authorization at the right resolver and resource**, rather than checking only the `POST /graphql` endpoint.

### 10.1. IDOR/BOLA on `ID!`

```graphql
type Query {
  invoice(id: ID!): Invoice
}
```

`id: ID!` only guarantees the input can be represented as an ID; it **does not guarantee** the invoice belongs to the caller.

```js
async function invoice(_, { id }, context) {
  if (!context?.tenantId || !context?.principalId) {
    throw new Error("UNAUTHENTICATED");
  }

  // The query must be scoped to the authenticated tenant/owner.
  return context.db.invoice.findFirst({
    where: {
      id,
      tenantId: context.tenantId,
    },
  });
}
```

In practice, ACLs may also need to check **owner, project membership, record state, and action**; tenant scoping is one example, not a universal substitute for authorization.

### 10.2. Nested fields and field-level authorization

A query can be valid:

```graphql
query {
  customer(id: "cus_42") {
    id
    displayName
    paymentMethods {
      last4
    }
  }
}
```

It is not enough if only the `customer` resolver checks that the caller may view the customer's name, and then `paymentMethods` fetches all payment methods unrestricted. Sensitive fields may require additional scopes or permissions.

**Rule:** check permissions on every sensitive data access path, including **nested resolvers, mutations, subscriptions, loaders, and data sources**. Use a shared service/authorization policy to avoid divergent implementations between REST and GraphQL.

### 10.3. DataLoader and caching

DataLoader/request caches help avoid N+1 queries, but cache keys must respect **principal/tenant/scope**:

- For request-scoped caches, verify a loader cannot be accidentally shared between two users.
- For cross-request caches, keys must include the security scope or only store shareable public data.
- Batch lookups must still enforce tenant/authorization checks for **every key**.
- Never return a cached object solely because the key ID matches if the object belongs to another tenant.

GraphQL schema validation has no knowledge of which user's permissions a cached object was loaded under.

## 11. Mutation Input: Do Not Bind Directly to Internal Entities

A mutation often touches fields tied to privileged state. For example, a user may update `displayName` and `bio`, but must not be able to modify `isAdmin` or `tenantId`.

**Good design:**

```graphql
input UpdateProfileInput {
  displayName: String
  bio: String
}

type Mutation {
  updateMyProfile(input: UpdateProfileInput!): Profile!
}
```

In the service:

```js
async function updateMyProfile(_, { input }, context) {
  if (!context?.principalId) {
    throw new Error("UNAUTHENTICATED");
  }

  const changes = {};

  if (Object.hasOwn(input, "displayName")) {
    if (typeof input.displayName !== "string" ||
        input.displayName.trim().length < 1 ||
        input.displayName.length > 80) {
      throw invalid("Invalid display name");
    }
    changes.displayName = input.displayName.trim();
  }

  if (Object.hasOwn(input, "bio")) {
    if (input.bio !== null &&
        (typeof input.bio !== "string" ||
         input.bio.length > 500)) {
      throw invalid("Invalid bio");
    }
    changes.bio = input.bio; // null: clear bio if contract allows
  }

  if (Object.keys(changes).length === 0) {
    throw invalid("No changes provided");
  }

  return context.profileService.updateAuthorized(
    context.principalId,
    changes
  );
}
```

Benefits:

1. The InputObject exposes only the fields the client is allowed to send.
2. The resolver maps each field **explicitly**; it does not spread the whole `input` onto an ORM/database entity.
3. Neither `tenantId` nor `role` is accepted from the request as authoritative data.
4. Validation distinguishes omitted, string, and `null` according to the contract.
5. `updateAuthorized` must still verify who may be modified and valid state transitions; **the schema does not replace authorization**.

For custom scalars/inputs, inspect **constructors, default values, and resolver mappings**. A custom directive `@validate` only works if the framework actually executes its logic; a directive name in SDL alone guarantees no behavior.

## 12. Query Depth, Field Count, and Execution Cost

GraphQL lets clients select a deep data graph. A valid query can force the server to do massive work if the schema contains recursive relations.

```graphql
query {
  viewer {
    projects {
      members {
        projects {
          members {
            id
          }
        }
      }
    }
  }
}
```

Additional control layers:

| Limit | What does it protect? | Limitation of the control |
| --- | --- | --- |
| Max query document bytes | Blocks huge input documents before parsing | Does not measure resolver cost |
| Max AST tokens/nodes | Caps parse/validation workload | Does not prevent backend N+1 |
| Max selection depth | Caps deep graph nesting | Shallow queries can still call many fields |
| Max aliases/field selections | Caps same-level fan-out | Must account for fragments and paths |
| Operation cost budget | Estimates effort via field/list multipliers | Cost estimate does not always equal real DB cost |
| Max list/page size | Prevents returning huge lists per field | Multiple lists via aliases are still expensive |
| Backend timeout | Prevents a query from holding DB/worker too long | Must cancel actual operations, not just HTTP |
| Per-user/tenant rate & concurrency | Caps aggregate concurrent load | Does not replace semantic validation |
| Output bytes/stream cap | Blocks oversized responses | Does not reclaim CPU already spent |

An important operational rule is to use **multiple combined budgets**, rather than treating "depth capped at 8" as safe. A depth-2 query can request hundreds of aliases, each requesting 100 records, each triggering a DB query.

### Cost models must account for list multipliers

If `products(first: PageSize)` allows up to 100 items and items have nested relations, cost can be estimated using `first` or expected counts. However, an unbatched N+1 strategy or high-fan-out data can cost much more than the model predicts. Measure real telemetry, use DataLoader/batching properly, and bound the number of processed records.

### Complexity calculation should fail closed

If the server cannot analyze an operation or encounters a field with undefined cost, do not default to `0` cost and execute arbitrarily. Some frameworks support validation rules or query-cost plugins, but APIs and configuration vary by version; choices must be tested on the actual stack.

## 13. Aliases, Fragments, Batching, and Persisted Operations

### 13.1. Aliases can multiply resolver invocations

```graphql
query MultipleProducts {
  a: products(input: { first: 100 }) { id }
  b: products(input: { first: 100 }) { id }
  c: products(input: { first: 100 }) { id }
}
```

Each `first` is valid in range, yet the **total workload** can be many times a single call. Bound aliases or budget cost by **executed field instances**, not only unique field names.

### 13.2. Fragments and directives

A GraphQL document can use fragments to reuse selection sets, including complex fragments. Standard GraphQL validation rejects fragment cycles, yet a valid query can still expand selections into a large amount of work. A cost analyzer must handle **fragment spreads, inline fragments, aliases, and directives** properly.

`@include`/`@skip` directives and variable conditions can alter execution branches. If the validator estimates worst-case, document the trade-off; if estimating using variables, compute accurately after coercion and prevent users from bypassing quotas.

### 13.3. HTTP batching and multiple operations

An HTTP request may carry multiple GraphQL operations or some servers support **batched requests**; not every server enables this feature. If enabled, limit:

- Number of operations in a batch.
- Total cost/bytes/duration of the entire batch.
- Number of aliases and nested fields in each operation.
- Rate/concurrency per principal/tenant.
- **Mutation side-effect** policies and retry idempotency.

Do not count "one HTTP request" and grant the same budget as a single small operation.

### 13.4. Persisted queries differ from an operation allowlist

**Persisted queries** store query documents on the server and let clients reference them by hash/ID, reducing bandwidth. However, **automatic persisted query caching** (APQ) by itself does not prove that only approved operations run: depending on the server, clients can send new queries to register them in the cache.

If an API requires running only pre-known operations, use a **strict persisted-operation allowlist** (enforcing only approved documents) and check authorization/cost/variables separately. A document hash **does not** verify permissions for IDs passed in variables.

## 14. Introspection, Errors, and API Discovery

GraphQL provides introspection to help tooling discover the schema. Some organizations restrict introspection in production; this can reduce discovery convenience, but it **is not a data protection layer**.

- A sensitive field can still be queried if the caller knows its name, even with introspection disabled.
- Authorization must be enforced at the resolver/service and object level.
- Never let error messages reveal SQL source, backend configuration, stack traces, or secrets.
- GraphQL errors can appear in `errors` even with HTTP status 200 in some execution modes; clients and monitoring must inspect **GraphQL errors**, not only HTTP status codes.
- Use stable error codes (such as `BAD_USER_INPUT`, `UNAUTHENTICATED`, `FORBIDDEN`) without leaking sensitive details about unauthorized records.
- Do not dump entire variables into logs: tokens, emails, queries, and customer info may be inside.

A validation error should not automatically be logged as "server under attack"; base metrics on severity, source, and frequency, and prevent invalid input from causing log flooding.

## 15. Uploads, Custom Scalars, and Contexts Outside GraphQL Core

### 15.1. File uploads are not part of the GraphQL core spec

Some stacks support **GraphQL multipart requests** and an `Upload` scalar via add-on libraries. This introduces a **stream/file** trust boundary alongside GraphQL input types.

Checks needed:

1. Content type and request/file size at the HTTP layer.
2. Upload permissions per principal/tenant and maximum file count.
3. Bounded stream consumption with cleanup on cancel/error.
4. Never use client-supplied filenames to determine filesystem paths.
5. Server-generated file ID/storage key, safe creation, and ACLs.
6. MIME/format inspection, and AV/sandboxing if required by file type.
7. CSRF protection appropriate for the framework's auth and multipart transport; do not assume "GraphQL uses POST so it is inherently immune to CSRF".

If uploading through GraphQL is unnecessary, consider a dedicated upload endpoint with clear limits and lifecycle; GraphQL then holds only the **generated file ID**.

### 15.2. DateTime, URL, JSON, and other custom scalars

A scalar named `URL` or `DateTime` is not inherently safe. Every custom scalar must define:

- Accepted syntactic formats and normalized output.
- Length/range/precision; timezone/date edge cases.
- Scheme/origin/credential rules for URLs according to the **specific sink**.
- Behavior for variables/literals and null.
- Rejected values and how errors are reported.

For example, a syntactically valid URL can still cause SSRF if a resolver passes it to an arbitrary backend fetch. URL scalar parsing **does not replace server-side network/redirect/IP policies**. Likewise, a `JSON` scalar can accept an object without verifying query operator/field authorization.

### 15.3. Input-derived templates, regex, and shells

If a GraphQL resolver passes input into other languages:

| Downstream sink | Risk example | Defense |
| --- | --- | --- |
| SQL | Raw concatenated `where`/`orderBy` | Bind values, allowlist identifiers/operators |
| NoSQL | Passing raw JSON filter object | Typed predicate builder, operator allowlist |
| Regex | `new RegExp(rawKeyword)` | Literal search or escaping for the exact regex engine |
| OS command | `exec("tool " + rawValue)` | Argument array and command/args allowlist |
| LDAP/XPath | Concatenating raw input into expressions | Contextual binding/escaping, fixed expressions |
| HTML/template | Raw string into markup/template source | Text binding, sink-appropriate output encoding/sanitizer |
| URL/server fetch | Caller-chosen URL fetched by backend | Scheme/host/IP/redirect/SSRF policy |
| File path | Filename/path from variable opened directly | File ID mapping, root/open-time protections |

**GraphQL type coercion does not make these sinks safe.** Each step interpreting input under a new grammar needs an explicit boundary.

## 16. Logging, Audit, and Schema Evolution

### 16.1. Structured event logging

Log useful fields such as:

```json
{
  "event": "graphql_operation",
  "operationName": "SearchProducts",
  "principalId": "usr_42",
  "tenantId": "tenant_A",
  "documentHash": "sha256:...",
  "estimatedCost": 125,
  "result": "DENIED_LIMIT",
  "durationMs": 12
}
```

This is an illustrative schema. `principalId` and `tenantId` must come from the authentication context; `operationName` is a **client-selectable label**, so use it only for telemetry, not as proof of operation permissions.

Do not log raw variables containing passwords, tokens, or PII; log only approved fields with proper redaction. Log viewers must also encode messages for HTML/terminal contexts to prevent log injection and second-order XSS.

### 16.2. Schema evolution can unintentionally widen permissions

When adding a field or enum value:

- Does any new resolver return sensitive information?
- Could a new mutation field allow mass assignment?
- Could a new `ProductSort` value turn into a raw column/identifier?
- Did a custom scalar change length/range?
- Does increasing list/page size make the cost model outdated?
- Do new nested relations create cycles or new N+1 paths?
- Do persisted query documents need permission/cost re-review?

Schema review should accompany permission and complexity testing, not just SDL snapshot checks.

## 17. Testing GraphQL Input Validation Across Layers

### 17.1. Test matrix

| Test case | Input/condition | Expected result |
| --- | --- | --- |
| Valid document | Valid operation, valid variables | Executes according to permissions |
| Wrong field name | Queries field not in schema | GraphQL validation rejects |
| Missing required argument | Omits `input: ProductSearchInput!` | GraphQL validation rejects |
| `String!` receives null | `sku = null` | Variable coercion rejects |
| Empty string | `keyword = ""` | Business validation rejects if policy forbids |
| Valid `PageSize` | 1, 20, 100 | Coercion succeeds |
| Out-of-range `PageSize` | 0, 101, negative | Rejected in both variable and literal |
| Wrong-type `PageSize` | `"20"`, `1.5`, `null` | Rejected by schema/scalar |
| Valid enum | `NAME_ASC` | Selects trusted SQL sort fragment |
| Invalid enum | `NAME;...` or undeclared name | Coercion rejects |
| Empty category list | `[]` | Business validation per policy |
| Oversized category list | More than 20 IDs | Business validation rejects |
| Malformed category ID | `../secret` | ID validation rejects |
| Duplicate category IDs | Two identical IDs | Rejected if contract requires uniqueness |
| Extra filter field | `isAdmin` not in `InputObject` | GraphQL validation/coercion rejects |
| Special chars in query string | Quotes, braces, newlines in `sku` variable | Remains a value; does not alter query AST |
| SQL-looking keyword | SQL-fragment-like text | Does not alter SQL syntax; parameters bound |
| SQL wildcard input | `%` or `_` | Literal search per contract |
| NoSQL operator object | `{ "$ne": null }` for `ID` | Type coercion rejects; raw object not passed |
| JSON scalar filter | Unknown query operator | Rejected by dedicated grammar allowlist |
| Sort identifier injection | Column name outside enum | Never reaches SQL builder |
| Cross-tenant ID | Syntactically valid ID from another tenant | Resolver/service denies or returns null per policy |
| Nested sensitive field | Customer's `paymentMethods` | Field-level authorization enforced |
| Mutation privileged field | `role`, `tenantId` added to input | Not mapped onto entity |
| Omitted vs null | Update field omitted or null | Correct semantics per contract |
| Alias fan-out | Many aliases of a list field | Total cost/alias quota blocks |
| Deep nesting | Query depth exceeds threshold | Rejected before running resolvers |
| Fragments | Many spreads multiplying field work | Cost model accounts fully |
| Batching | Many operations in one HTTP call | Total count/cost capped |
| High `first` across branches | 100 per field across many fields | Total cost stays within quota |
| Large query document | Body/AST exceeds quota | Blocked before execution |
| Invalid/oversized upload | Out-of-policy multipart | Rejected, stream cleaned up |
| Unknown persisted query | Document hash not allowlisted | Rejected if strict allowlist is required |
| Introspection disabled | Query `__schema` | Never treated as a replacement for authorization |
| Error masking | DB query fails due to input | No SQL/stack/connection info leaked |
| Concurrent traffic | Many heavy queries at once | Rate/cost/concurrency limits take effect |
| Dependency update | GraphQL/ORM/scalar plugin updated | Regression tests for input/permission/cost |

### 17.2. Testing custom scalars with Vitest

```js
import { describe, expect, it } from "vitest";
import { Kind } from "graphql";
import { PageSize } from "./page-size.js";

describe("PageSize scalar", () => {
  it("accepts valid range", () => {
    expect(PageSize.parseValue(1)).toBe(1);
    expect(PageSize.parseValue(100)).toBe(100);
  });

  it("rejects out-of-range variable values", () => {
    expect(() => PageSize.parseValue(0)).toThrow();
    expect(() => PageSize.parseValue(101)).toThrow();
    expect(() => PageSize.parseValue("20")).toThrow();
  });

  it("rejects invalid inline literals", () => {
    expect(() => PageSize.parseLiteral({
      kind: Kind.INT,
      value: "101",
    })).toThrow();

    expect(() => PageSize.parseLiteral({
      kind: Kind.STRING,
      value: "20",
    })).toThrow();
  });
});
```

This test verifies that the scalar enforces the same range on both parsing paths, but **does not verify** whether the service uses this scalar implementation at runtime. Real GraphQL server integration tests are still needed.

### 17.3. Testing resolvers for SQL parameterization

For `findProducts` in Section 8, a mock DB adapter can be used **to observe the generated query and values** (not to claim real DB driver behavior was tested):

```js
import { describe, expect, it } from "vitest";
import { findProducts } from "./product-query.js";

describe("product query boundary", () => {
  it("does not concatenate keyword into SQL text", async () => {
    const calls = [];
    const db = {
      async query(sql, values) {
        calls.push({ sql, values });
        return { rows: [] };
      },
    };

    const keyword = "a' OR '1'='1";
    await findProducts(
      db,
      { principalId: "usr_1", tenantId: "tenant_A" },
      { filter: { keyword }, sort: "NEWEST", first: 20 }
    );

    expect(calls).toHaveLength(1);
    expect(calls[0].sql).not.toContain(keyword);
    expect(calls[0].values).toContain(keyword);
    expect(calls[0].values).toContain("tenant_A");
  });
});
```

**Limitation:** this is a unit test of query construction, not proof that all database injection paths are safe. Integration tests should use a test database with fixture data to confirm tenant/owner scoping, parameterized queries, and non-leaking errors.

### 17.4. Testing authorization and complexity

- Use at least **two tenants** with valid product/customer IDs; queries from tenant A must never retrieve tenant B's data.
- Test nested fields with a principal allowed to view the base object but **not allowed** to view sensitive subfields.
- Use aliases/fragments to trigger many field calls with valid inputs and verify the **cost gate rejects** before execution.
- Test the batching behavior actually supported by your real server environment, without assuming all frameworks behave alike.
- For DataLoader/caching, run two requests from two different principals and verify there is no cross-user cache leak.
- For persisted operations, send an unregistered hash and verify the fallback path does not allow arbitrary document registration when strict allowlist policy is active.
- Test through the HTTP endpoint, not just calling scalars/resolvers directly, to cover request size, JSON decoding, auth context, GraphQL validation, and error masking.

## 18. Fuzzing, Monitoring, and Execution Limits

### 18.1. Fuzzing input without creating dangerous workloads

A test suite can generate **small, bounded values** to verify:

- Null, omitted, empty, and long strings.
- Quotes, newlines, Unicode, and backslashes in variables.
- Invalid enums and out-of-range numbers.
- Lists with 0, 1, 20, and 21 elements.
- Nested inputs with missing fields, extra fields, and duplicate fields.
- Product IDs belonging to other users/tenants.
- Query aliases/fragments within small lengths to verify budget enforcement.

Do not run extreme-depth or high-alias-count queries against production. Use an isolated environment with CPU/DB quotas, synthetic data, and deadlines.

### 18.2. Operational observability

Track per operation or document hash (after protecting sensitive info):

- Rates of validation/coercion errors and authorization denials.
- Query document bytes, aliases, depth, and estimated cost.
- Resolver duration, DB query count, scanned rows, and N+1 patterns.
- Actual page size, response size, and timeouts.
- Rate/concurrency per principal/tenant/IP where appropriate.
- Upload bytes, file count, and stream cleanup.
- Cache hit/miss and cross-scope access alerts.
- Masked error counts; never log raw SQL or secrets.

**Monitoring does not replace enforcement.** A dashboard reporting high query cost after the server is already congested does not protect running requests; quotas must be enforced before and during execution.

## 19. Common Misconceptions

- **"The GraphQL schema validated it, so input cannot cause injection."** Resolvers can concatenate values into SQL/NoSQL/command/template sources.
- **"GraphQL variables are SQL parameters."** They separate data from **GraphQL document syntax**, not backend queries.
- **"`String!` means a non-empty string."** Non-null does not forbid `""` or overly long input.
- **"`ID!` means the record belongs to the user."** ID coercion does not perform authorization.
- **"`[ID!]!` means the list must have elements."** The list can be empty.
- **"Enums automatically protect all sort/filter operations."** Enums restrict choices, but backend mappings and permissions must still be sound.
- **"Checking `parseValue` on a custom scalar is enough."** Inline literals take the `parseLiteral` path.
- **"`PageSize <= 100` guarantees a cheap query."** Aliases, fragments, nested lists, and batching can multiply cost.
- **"Disabling introspection secures the schema."** Callers who know field names can still query them; resolver auth is required.
- **"Limiting query depth alone prevents DoS."** Breadth/fan-out/aliases/N+1 can still be massive.
- **"A persisted query hash means the operation is approved."** APQ caching differs from a strict operation allowlist.
- **"A `JSON` scalar gives flexible yet safe filters."** Passing a raw object to NoSQL/ORM DSLs lets users choose unintended operators.
- **"A valid query prevents mass assignment in mutations."** Improper input mapping can still overwrite privileged fields.
- **"One authorization middleware on `/graphql` covers all fields."** Nested/object-level permissions require separate checks.
- **"DataLoader cache only improves performance."** Mis-scoped caches can leak data across tenants.
- **"HTTP status 200 means the GraphQL request succeeded."** The response may contain GraphQL `errors`.
- **"A custom `URL` scalar prevents SSRF."** URL parsing does not control redirects, network access, or IP policies.
- **"GraphQL uploads are bounded like `String` or `ID`."** Multipart uploads are a separate file/stream surface.
- **"One passing scalar unit test means production is safe."** Real servers, resolvers, DBs, caches, and quotas must all be tested.

## 20. Code Review Checklist: GraphQL Input Validation

1. Does every GraphQL operation go through the standard schema, parser, and validation rules before resolvers run?
2. Does the transport layer enforce limits on request body bytes, content type, operation count, and rate/concurrency?
3. Are `InputObject`, `Enum`, and narrow scalars preferred over `JSON` or `String` carrying raw filter/query DSLs?
4. Do `String`, `ID`, `Int`, `Float`, and `List` values have **business length/range/format/collection-size checks**?
5. Do custom scalars enforce `parseValue`, `parseLiteral`, and `serialize` consistently on the actual runtime version?
6. Are default values, omitted fields, `null`, and update semantics clear and tested?
7. Are cross-field rules (at least one / mutually exclusive / exactly one) enforced in the service or schema?
8. Do clients send values via **GraphQL variables**, avoiding concatenating raw input into document source?
9. When clients select fields, sorts, or filters, are all structural choices mapped from a server-approved enum or registry?
10. Do SQL resolvers use parameterized queries, with identifiers and `ORDER BY` fragments drawn from constant allowlists?
11. Do NoSQL resolvers construct predicates from typed values rather than passing user JSON operator objects directly?
12. Are field IDs, category IDs, and resource IDs checked for **owner/tenant/object-level authorization** before returning or modifying?
13. Do nested field resolvers, mutations, subscriptions, and DataLoader/caches enforce the same permissions and isolation?
14. Do mutation DTOs contain only client-editable fields without mass-assigning internal entities?
15. Are query depth, aliases, field count, fragment expansion, per-operation complexity, and list multipliers bounded?
16. For HTTP batching, are total operation count, cost, and timeout bounded?
17. Do resolvers and backends enforce real timeouts, cancellation, DB query quotas, max rows, and response size limits?
18. Does persisted query policy distinguish APQ caching from a **strict operation allowlist**?
19. Are introspection and GraphQL errors configured appropriately without replacing authorization or leaking stacks/SQL/secrets?
20. Do uploads, URL scalars, file IDs, regexes, and secondary sinks enforce **context-specific** security policies?
21. Do logging and telemetry redact variables, use trusted principal/tenant info, and monitor cost and N+1 queries?
22. Do regression tests cover malformed values, inline literals/variables, extra fields, aliases, batching, IDOR, nested permissions, and dependency upgrades?

**Core principle:** **A GraphQL schema defines shape, not full authorization**. Use narrow input types, enums, and variables so data can never become GraphQL source; enforce length/range/cross-field rules and authorization in resolvers/services; parameterize backend queries; and bound total document and execution cost. A resilient GraphQL API must simultaneously prove that **input matches the contract, data is accessed only with proper authorization, and workloads remain within budget**.
