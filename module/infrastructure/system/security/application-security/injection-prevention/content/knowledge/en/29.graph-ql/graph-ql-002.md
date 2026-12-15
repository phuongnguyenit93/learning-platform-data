# GraphQL Query Injection: Keeping Data Out of Query Syntax and Protecting Every Resolver

## Learning Objectives

After this lesson, the learner will be able to:

1. Explain that **GraphQL query injection** occurs when untrusted data is inserted into **GraphQL query source**, potentially altering the document structure, fields, arguments, directives, or operations the application intended to send.
2. Distinguish **injection into a GraphQL document** from **abuse of a valid GraphQL query**, including overly deep queries, many aliases, batching, introspection, accessing unauthorized fields, and logic flaws in resolvers.
3. Use **GraphQL variables** instead of concatenating user-supplied values into a query string; understand clearly that variables only separate data from **GraphQL syntax**, and do not automatically parameterize SQL/NoSQL/XPath/OS commands on the backend.
4. Build policies for parts **where variables cannot substitute**, such as field names, operation/selection sets, fragments, and sort identifiers: select from a **server-side schema/allowlist** or use persisted operations.
5. Enforce authentication and authorization in **resolvers**, per object/field/tenant and across every access path, rather than trusting that a parsed query is valid.
6. Bound depth, field complexity, fan-out, aliases, pagination, query document bytes, variable size, request batching, timeouts, and total resources.
7. Identify secondary injection when GraphQL input is forwarded into SQL, NoSQL operators, search DSLs, templates, filesystems, or command execution.
8. Write unit tests and integration tests proving that input cannot create new fields/operations, bypass permissions, or trigger out-of-policy resource consumption.

This lesson belongs to the **GraphQL** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module explores injection vulnerabilities where untrusted data is interpreted as commands, queries, or execution syntax. Scope covers SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, alongside parameterization, output encoding, testing, and context-specific defenses. The focus here is **GraphQL query injection**, specifically the boundary between user data and **GraphQL query grammar**, while also examining downstream boundaries inside resolvers.

## 1. What is GraphQL, and What Does a Query Document Contain?

GraphQL is a typed query language and an API execution runtime. Clients send a **GraphQL document** describing operations and selection sets; the server parses and validates the document against a schema, then executes fields via resolvers.

Example:

~~~graphql
query GetInvoice($id: ID!) {
  invoice(id: $id) {
    id
    number
    total
    customer {
      displayName
    }
  }
}
~~~

Variables are sent separately:

~~~json
{
  "id": "invoice-2048"
}
~~~

Inside the query document:

| Component | Example | Who decides? |
|---|---|---|
| Operation type/name | `query GetInvoice` | Client can choose if the API permits that operation |
| Field name | `invoice`, `customer` | Query syntax; schema restricts queryable fields |
| Argument name | `id` | Query syntax; schema defines whether this field accepts it |
| Variable definition | `$id: ID!` | Query syntax, type validated against schema |
| Argument value | `id: $id` | **Data value** taken from `variableValues` |
| Selection set | `{ id number total }` | Query syntax; must satisfy schema and policy |
| Directive | `@include(if: $show)` | Query syntax + typed argument |
| Alias | `myInvoice: invoice(id: $id)` | Query syntax, renames the response key |

**Key takeaway:** variables substitute **values** at allowed positions; they do not arbitrarily replace field names, operation types, or query structure.

## 2. How Does GraphQL Query Injection Differ from GraphQL API Abuse?

The two categories are related but have different mechanisms:

| Category | Characteristic | Example |
|---|---|---|
| **Query injection** | Input meant to be data is concatenated into **GraphQL source**, affecting syntax outside value positions | Concatenating raw `searchText` into a query string |
| Query/field abuse | Client sends a **valid** document requesting unauthorized fields/objects | Querying `user(id: otherUserId)` when the resolver lacks permission checks |
| Resource abuse/ReDoS-style | Query generates excessive work via depth, aliases, fan-out, pages | Deeply nested query or calling a field repeatedly via aliases |
| Introspection exposure | API exposes schema metadata per introspection policy | Querying `__schema` allowed by the server |
| Resolver injection | Properly typed GraphQL value is passed into **SQL/NoSQL/OS/LDAP...** syntax | `filter` placed into a SQL string or Mongo query object |
| Business logic flaw | Schema-valid query violates business rules | User updates a record belonging to another tenant |

**You cannot simply look for quotes or `{` characters and conclude an API has GraphQL query injection.** You must trace where data flows from which source to which parser and whether it alters **syntax or permissions**.

### An important fact about GraphQL

A standard GraphQL client is normally **allowed to supply the entire query document**. Allowing a client to choose a selection set is not itself an injection vulnerability: it is the protocol's design. The vulnerability arises when the server or an intermediary client **believes it is only letting the user supply a data value**, yet inserts that value into the query source; or when the schema, resolver, or limits allow out-of-policy access or resource usage.

## 3. Data Boundary Diagram

~~~mermaid
flowchart TD
    A["User input: URL/form/JSON/database"] --> B{"How is it processed?"}
    B -->|GraphQL values| C["Variables + schema coercion"]
    B -->|GraphQL source string| D["Source/query injection risk"]
    C --> E["Parse + validate query document"]
    D --> E
    E --> F["Authn + per-field/object authz"]
    F --> G["Resolver"]
    G --> H{"Downstream data source"}
    H --> I["SQL / NoSQL / search DSL"]
    H --> J["HTTP / file / command / template"]
    I --> K["Response serialization"]
    J --> K
~~~

Three boundaries must be protected independently:

1. **Input → GraphQL syntax**: use variables, an operation allowlist, and never concatenate raw strings into query source.
2. **GraphQL resolver → business/data access**: check user/tenant/resource permissions and use parameterized APIs for the specific database/DSL.
3. **GraphQL execution → compute/network/output**: enforce query complexity/size quotas, timeouts, response restrictions, and client output encoding.

Safety at one layer does not substitute for another. For instance, variables prevent a `name` value from breaking out of an argument position in a GraphQL document, yet a resolver can still build unsafe raw SQL from that very `name`.

## 4. The Fundamental Bug: Concatenating User Values into GraphQL Source

A frontend or service gateway wants to look up user details:

~~~javascript
// WRONG: rawUserName becomes part of the GraphQL document.
function buildUnsafeQuery(rawUserName) {
  return (
    'query { userByName(name: "' +
    rawUserName +
    '") { id displayName } }'
  );
}
~~~

The intent is for the user to control only the `name` argument value. However, a value containing **quote** characters or syntax-closing delimiters can break the expected structure of the query document, potentially causing the parser to recognize other fields/selections or at least trigger a syntax error.

### Harmless marker illustration

~~~text
normal name: Mai
intended query: userByName(name: "Mai") { id displayName }

name with grammar chars: Mai" ...)
concatenated query: resulting string can be syntactically invalid or alter structure
~~~

You do not need an unauthorized-data payload to verify the root cause: **proving that input becomes GraphQL source** rather than staying inside a variable value is sufficient.

This bug pattern can occur in:

- A frontend constructing document strings.
- A Backend-for-Frontend (BFF) calling an upstream GraphQL service.
- A service converting REST input into a GraphQL query.
- A scheduled job reading strings from a database to use as a GraphQL document.
- An internal query builder using `String.format`, template literals, or concatenation with raw input.

**The GraphQL parser itself is not buggy.** The parser merely reads the text the application hands it; the mistake is **allowing untrusted data to participate in writing grammar**.

## 5. The Right Way: GraphQL Variables for Data

Define a fixed query:

~~~graphql
query UserByName($name: String!) {
  userByName(name: $name) {
    id
    displayName
  }
}
~~~

Send variables separately:

~~~json
{
  "name": "Mai"
}
~~~

Or with a value containing quotes, newlines, or syntax-like characters:

~~~json
{
  "name": "Mai\" { otherField }"
}
~~~

The `name` value remains strictly a **string argument** after variable coercion; the `{`, `}`, and `"` characters inside it are **not re-parsed by the parser as a GraphQL selection set**. The resolver receives a string matching the schema type.

### Separating document and variables on the client

~~~javascript
const GET_USER = [
  "query UserByName($name: String!) {",
  "  userByName(name: $name) {",
  "    id",
  "    displayName",
  "  }",
  "}"
].join("\n");

async function fetchUserByName(graphqlEndpoint, rawUserName) {
  if (typeof rawUserName !== "string" ||
      rawUserName.length < 1 ||
      rawUserName.length > 100) {
    throw new TypeError("Invalid user name");
  }

  const response = await fetch(graphqlEndpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query: GET_USER,
      operationName: "UserByName",
      variables: { name: rawUserName }
    })
  });

  return response.json();
}
~~~

`graphqlEndpoint` must be a **trusted/configured service URL**, not taken from user input, to avoid SSRF at the BFF. The example focuses on the GraphQL query boundary; a real application must handle HTTP errors, GraphQL errors, authentication, response validation, timeouts, and network policies.

## 6. Variables Are Not Escaping for SQL, HTML, or Shell

GraphQL variables do one specific thing: **separate values from the GraphQL source language**. A resolver can still misuse the value:

~~~javascript
// WRONG: the variable was validated by GraphQL as String,
// yet is still concatenated into SQL syntax.
async function userByNameResolver(_, args, context) {
  const sql =
    "SELECT id, display_name FROM users WHERE name = '" +
    args.name + "'";

  return context.db.query(sql);
}
~~~

Here the GraphQL layer is **no longer vulnerable to query injection**, yet the SQL layer has **SQL injection**. Replace it with SQL parameterization:

~~~javascript
async function userByNameResolver(_, args, context) {
  // Example API using $1 placeholders (PostgreSQL).
  const result = await context.db.query(
    "SELECT id, display_name FROM users " +
    "WHERE tenant_id = $1 AND name = $2",
    [context.auth.tenantId, args.name]
  );

  return result.rows[0] ?? null;
}
~~~

**Example is incomplete regarding authorization:** you must ensure `context.auth` is authenticated, tenant scope is enforced in the query, and returned fields are authorized. Parameterization protects SQL grammar, not whether the user is allowed to view the record.

## 7. What Roles Do `String`, `ID`, Input Objects, and Enums Play?

The GraphQL schema constrains the values a field accepts:

~~~graphql
enum InvoiceOrder {
  NEWEST
  OLDEST
}

input InvoiceFilterInput {
  customerId: ID
  status: String
  createdAfter: String
}

type Query {
  invoice(id: ID!): Invoice
  invoices(
    filter: InvoiceFilterInput
    order: InvoiceOrder = NEWEST
    first: Int = 20
  ): InvoiceConnection!
}
~~~

Benefits:

- `ID!` rejects missing/null in required positions.
- `InvoiceOrder` accepts only the enum set published by the schema.
- An input object has defined fields, rather than being an arbitrary object.
- `Int` has type constraints, but **does not automatically enforce business bounds like 1–100**.
- `String` accepts arbitrary content; **it does not automatically validate regex, length, path safety, or resolver SQL grammar**.

### Schema validation does not replace authorization

A value `customerId: "customer-of-tenant-B"` can still be valid as an **ID type**, yet must be rejected if the principal is not allowed to access customers belonging to tenant B. Data types and resource permissions are **two separate boundaries**.

## 8. Dynamic Data Cannot Be Used as Field Names via Variables

An example of an invalid idea:

~~~graphql
# SYNTAX ERROR: variables cannot replace field names.
query Dynamic($field: String!) {
  invoice(id: "inv-1") {
    $field
  }
}
~~~

When the UI lets users pick from fields `id`, `number`, or `total`, do not use raw text to build the selection set:

~~~javascript
// Unsafe if rawField is unchecked input.
const query = "query { invoice(id: $id) { " + rawField + " } }";
~~~

Better options:

1. **A fixed query** fetching the fields the application actually needs, with no dynamic fields.
2. **Server/client-code-owned query variants**, selected via an enum.
3. If dynamic query generation is unavoidable, use an **allowlist of field identifiers**, an AST builder, and schema validation; never insert raw tokens into the document.

### Mapping an enum to approved documents

~~~javascript
const INVOICE_QUERY_BY_VIEW = Object.freeze({
  compact:
    "query Compact($id: ID!) { invoice(id: $id) { id number } }",
  detailed:
    "query Detailed($id: ID!) { " +
    "invoice(id: $id) { id number total } }"
});

function approvedInvoiceDocument(rawView) {
  if (typeof rawView !== "string" ||
      !Object.prototype.hasOwnProperty.call(
        INVOICE_QUERY_BY_VIEW, rawView
      )) {
    throw new TypeError("Unsupported invoice view");
  }
  return INVOICE_QUERY_BY_VIEW[rawView];
}
~~~

Pass `id` through `variables` in both variants. This never builds source from user-submitted field names. Checking own-properties prevents mistaking inherited keys like `constructor` for a valid variant.

## 9. Do Not Hand-Escape GraphQL Strings by Replacing Quotes

A commonly seen patch:

~~~javascript
// Wrong direction: hand-escaping and still concatenating query source.
const quoted = raw.replaceAll('"', '\\"');
const query = 'query { userByName(name: "' + quoted +
              '") { id } }';
~~~

Problems:

- GraphQL string syntax also has backslashes, Unicode escapes, and other rules; replacing quotes alone does not cover the full grammar.
- Data containing a backslash before a quote can be interpreted differently depending on escaping order.
- Escaping rules differ between GraphQL source and JSON transport.
- Code is easily refactored to concatenate the same value into a **field name/directive/fragment** position where string escaping is invalid.
- Another layer may decode or re-parse the string after validation.

**The right approach:** pass values via GraphQL variables. If an application must construct a query AST programmatically for a special reason, use the official GraphQL library's AST API and printer, never building literal strings manually from untrusted data.

## 10. Multiple Operations in One Document and `operationName`

A GraphQL document can contain multiple operation definitions:

~~~graphql
query MySummary {
  currentUser { id }
}

query MyInvoices {
  invoices(first: 10) {
    edges { node { id number } }
  }
}
~~~

When a document contains multiple operations and does not specify which operation to run, the GraphQL executor normally returns an error requiring `operationName`; it does not automatically mean "execute all operations". In GraphQL over HTTP, `operationName` selects an operation within the document; **it is not a string parsed as GraphQL source**.

However, if a BFF lets the user pick an operation name and then concatenates or selects an unapproved document, an **operation allowlist/authorization** policy is required. For sensitive operations, do not allow a role restricted to `MySummary` to execute a mutation merely because the schema exposes it.

**Do not confuse:** HTTP batching of multiple GraphQL requests in a JSON array is a different mechanism from a single document containing multiple operation definitions. Batching must have its own quota if supported by the server/gateway.

## 11. Aliases: Calling the Same Field Multiple Times and Amplifying Work

GraphQL aliases let clients rename fields in the response and invoke the same field with different arguments:

~~~graphql
query CompareInvoices {
  first: invoice(id: "inv-1") {
    id
    total
  }
  second: invoice(id: "inv-2") {
    id
    total
  }
}
~~~

This is **valid GraphQL**, not query injection by itself. However, a request with hundreds of aliases can invoke resolvers many times, causing many database calls or network requests without proper batching/caching.

| Phenomenon | Risk | Defense |
|---|---|---|
| Many aliases on the same root field | Increases resolver executions | Query complexity, alias/root-field limits |
| Aliases targeting many object IDs | Bypasses simple per-HTTP-request limits | Measure quotas by operations/resolver work |
| Very long alias names | Large response keys | Document bytes, alias name/response budgets |
| Same alias in conflicting places | May trigger validation conflicts | Use standard GraphQL validation, not loose custom parsing |
| Aliases masking field names | Audits inspecting only response keys can be misled | Log schema/AST field identity, not just the alias |

Middleware counting only **one HTTP request** without measuring field resolutions can miss actual cost. Limits should be based on the **validated query AST** and predicted or measured downstream calls.

## 12. Fragments and Recursive-Looking Query Structures

GraphQL fragments allow reusing selection sets:

~~~graphql
fragment InvoiceFields on Invoice {
  id
  number
  total
}

query InvoiceDetail($id: ID!) {
  invoice(id: $id) {
    ...InvoiceFields
  }
}
~~~

Per GraphQL validation rules, **fragment cycles** are disallowed. For example, a fragment referencing itself directly or via other fragments must be rejected by the GraphQL validator.

Therefore, do not broadly claim that "GraphQL allows infinite fragment recursion". Real-world load problems typically come from **deeply nested selection sets**, fan-out across list fields, and repeated use of fragments/aliases while the request remains valid.

### Nested queries can drive up cost

~~~graphql
query NestedData {
  viewer {
    teams {
      members {
        projects {
          contributors {
            id
          }
        }
      }
    }
  }
}
~~~

If each level returns a list, node counts and resolver work can grow sharply. A **depth limit** helps but is insufficient: a shallow query can still fetch huge numbers of records if list fields lack pagination or cost restrictions.

## 13. Directives and Variables

Directives can alter field selection:

~~~graphql
query MyProfile($showEmail: Boolean!) {
  viewer {
    id
    displayName
    email @include(if: $showEmail)
  }
}
~~~

`$showEmail` is a Boolean variable allowing the client to choose whether to include the field in the response. It **does not determine access permissions**.

The `email` resolver must still check whether the principal is allowed to view that object's email. If a client changes `showEmail` from `false` to `true` and obtains unauthorized data, that is a **field-level authorization flaw**, not variable injection.

### Custom directives

An application may define `@auth`, `@cost`, `@cacheControl`, or other custom directives. The presence of a directive in the schema **does not prove middleware enforces it properly**. You must inspect the implementation, middleware order, and all resolver paths.

Do not let users pass a "directive name" string for the backend to interpolate raw into query source; if variants are needed, choose from a server-controlled catalog of documents.

## 14. Introspection Does Not Equal Query Injection

GraphQL provides meta-fields such as `__schema` and `__type` for schema discovery if allowed by the server:

~~~graphql
query SchemaOverview {
  __schema {
    queryType {
      name
    }
  }
}
~~~

Introspection exposes type, field, and argument names, aiding client development and debugging. In some threat models, publishing the full schema also helps unauthorized actors discover sensitive operations.

Distinctions:

- **Introspection is a GraphQL feature**, not inherently a vulnerability.
- **Disabling introspection** reduces metadata exposure on production APIs, but does not replace resolver authorization.
- **A persisted operation allowlist** restricts executable documents more effectively than merely hiding the schema.
- The schema can still be inferred from behavior, errors, or client bundles; do not treat "hiding introspection" as an authorization system.

If developer tools need introspection, restrict it by environment, principal, or operation policy. Ensure staging/debug endpoints never inadvertently have access to production data.

## 15. HTTP GraphQL Transport: `query`, `variables`, and `operationName`

A GraphQL-over-HTTP request typically looks like:

~~~http
POST /graphql HTTP/1.1
Content-Type: application/json

{"query":"query User($id: ID!) { user(id: $id) { id } }",
 "variables":{"id":"user-42"},
 "operationName":"User"}
~~~

In the JSON payload:

- `query` is a **GraphQL document string**, parsed per GraphQL grammar.
- `variables` is a **map of values**, never concatenated back into `query`.
- `operationName` is the name of the operation selected from the document.

Servers may support GET for queries, POST, multipart requests, Automatic Persisted Queries (APQ), streaming/subscriptions, or HTTP batching, depending on framework and configuration. **Do not assume every server supports the same transport extensions.**

### Limits starting at the HTTP layer

1. Bound request body and query string bytes before parsing.
2. Accept only content types and method combinations defined by the API contract.
3. Validate JSON shape, key counts, `variables` size, and batch items.
4. Parse the GraphQL document, then validate against the schema and custom rules.
5. Rate-limit per principal/API key/tenant and total cost.
6. For sensitive mutations over cookie-authenticated browser clients, enforce appropriate **CSRF/CORS/content-type** policies, and never allow GET to trigger state changes.

Transport checks do not replace field-level authorization or proper variable handling.

## 16. Resolvers Are a New Trust Boundary: SQL Injection

Suppose the schema defines:

~~~graphql
type Query {
  searchCustomers(name: String!): [Customer!]!
}
~~~

The client uses variables correctly:

~~~graphql
query Search($name: String!) {
  searchCustomers(name: $name) {
    id
    displayName
  }
}
~~~

Yet the resolver concatenates the value into SQL:

~~~javascript
// WRONG: GraphQL variable does not protect SQL grammar.
async function searchCustomers(_, { name }, ctx) {
  return ctx.db.query(
    "SELECT id, display_name FROM customers " +
    "WHERE name LIKE '%" + name + "%'"
  );
}
~~~

Fix with parameter binding and scope checks:

~~~javascript
function escapeLikeLiteral(value) {
  // PostgreSQL LIKE: escape character is set to !.
  return value
    .replaceAll("!", "!!")
    .replaceAll("%", "!%")
    .replaceAll("_", "!_");
}

async function searchCustomers(_, { name }, ctx) {
  if (typeof name !== "string" ||
      name.length < 1 ||
      name.length > 100) {
    throw new Error("Invalid name");
  }
  const pattern = "%" + escapeLikeLiteral(name) + "%";

  const result = await ctx.db.query(
    "SELECT id, display_name FROM customers " +
    "WHERE tenant_id = $1 AND name LIKE $2 ESCAPE '!'",
    [ctx.auth.tenantId, pattern]
  );

  return result.rows;
}
~~~

In this PostgreSQL-style example, **SQL parameterization** separates `name` from SQL source. Specifying `ESCAPE '!'` and escaping `!`, `%`, and `_` handles **LIKE wildcard semantics** when the product requires literal substring search. These are two distinct goals: parameterization prevents SQL injection; LIKE-escaping prevents user input from expanding pattern matching. Verify quoting, collation, and driver behavior against the real DB, and bound result count and authorization.

## 17. Resolver → NoSQL/Operator Injection

GraphQL input objects are schema-typed, yet a resolver can still construct an unsafe query object if it mixes untrusted input into operator structures.

Anti-pattern example:

~~~javascript
// WRONG: client-supplied filter object controls the entire Mongo query structure.
async function searchOrders(_, { rawFilter }, ctx) {
  return ctx.orders.find(rawFilter).toArray();
}
~~~

If the schema allows `rawFilter` as an arbitrary JSON scalar, the client can control operator names and nested query structures the developer did not intend. Even though a JSON scalar arrives via GraphQL variables, **Mongo/NoSQL grammar** remains a separate trust boundary.

Narrow design:

~~~graphql
enum OrderStatus {
  PENDING
  PAID
  CANCELLED
}

input OrderFilter {
  status: OrderStatus
  customerId: ID
}

type Query {
  orders(filter: OrderFilter, first: Int = 20): [Order!]!
}
~~~

~~~javascript
async function orders(_, { filter, first }, ctx) {
  if (!Number.isInteger(first) || first < 1 || first > 100) {
    throw new Error("Invalid page size");
  }

  const selector = {
    tenantId: ctx.auth.tenantId
  };

  if (filter?.status !== undefined &&
      filter?.status !== null) {
    selector.status = filter.status;
  }

  if (filter?.customerId !== undefined &&
      filter?.customerId !== null) {
    // Authorization for the referenced object is a separate responsibility.
    selector.customerId = filter.customerId;
  }

  return ctx.orders
    .find(selector)
    .limit(first)
    .toArray();
}
~~~

**Data access must be bounded**: tenant scope must be enforced at the data layer, never taking raw `tenantId` from the client; verify `customerId` belongs to the caller's authorized scope. Never pass raw user JSON objects into `find`, filters, or sorts where the schema does not grant operator selection.

## 18. Resolver → OS Command, Filesystem, or URL

A mutation might accept a document ID to export a PDF:

~~~graphql
type Mutation {
  exportDocument(documentId: ID!): ExportJob!
}
~~~

`documentId` is coerced by GraphQL into an ID-typed input; however, a vulnerability arises if the resolver runs:

~~~javascript
// WRONG: user-controlled argument concatenated into a shell command string.
exec("convert " + documentId + " output.pdf", callback);
~~~

Proper design:

~~~text
documentId
  -> verify principal and tenant
  -> look up server-managed storage object
  -> select operation enum and fixed executable
  -> pass authorized storage path via argv array
  -> enforce CPU/RAM/time/output limits
  -> return authorized exportJobId
~~~

If a GraphQL resolver uses an argument as a URL to fetch, enforce **SSRF protection** (scheme/host/DNS/redirect/egress). If the argument maps to a filesystem path, defend against traversal, symlinks, and TOCTOU. If the argument enters templates or HTML, apply context-appropriate encoding or engine sandboxing. **A GraphQL variable is not an "all-purpose sanitizer".**

## 19. Resolver → Search Engines, LDAP, XPath, and Expression DSLs

GraphQL is often just an interface layer in front of another search system:

~~~text
GraphQL String argument
  -> Elasticsearch/Lucene query syntax
  -> LDAP filter expression
  -> XPath/XQuery expression
  -> SQL/HQL
  -> regex engine
  -> template/expression language
~~~

Example:

~~~graphql
query Lookup($expr: String!) {
  search(text: $expr) {
    id
  }
}
~~~

At the GraphQL layer, `$expr` is handled as a string. However, if the resolver builds a **Lucene `query_string`** from it for a use case intended only for literal search, characters like `:`, `(`, `)`, and `*` take on search DSL meaning. Likewise, `String` cannot prevent LDAP filter or XPath expression injection if the app concatenates strings.

Design guidelines:

1. Define a **typed input structure** for the operations actually supported.
2. Use **parameters/bind variables** in DB/XPath when supported by the engine.
3. Use structured builders/APIs instead of raw expression strings.
4. For dynamic identifiers or field choices, map against an exact allowlist.
5. Choose literal/match query APIs when users only need keyword matching, not a DSL.
6. Set complexity, length, and time budgets at **both** GraphQL and downstream parsers.

Never equate "GraphQL parsed and validated successfully" with "all downstream syntax is safe".

## 20. Authentication and Context in GraphQL Resolvers

At the request boundary, the server authenticates the session or API token and builds a trusted `context`:

~~~javascript
async function createContext(request, services) {
  const principal = await services.auth.authenticate(request);
  if (!principal) {
    throw new Error("Unauthenticated");
  }

  return {
    auth: {
      userId: principal.userId,
      tenantId: principal.tenantId,
      roles: principal.roles
    },
    db: services.db,
    loaders: services.loadersFor(principal)
  };
}
~~~

This example represents an architectural interface; `authenticate` and `loadersFor` must be implemented properly in the application. **Never build context by trusting unverified `X-User-Id` or `tenantId` request headers.**

Every sensitive resolver must verify:

- Who is the principal and do they have permission for this operation?
- Which tenant or organization does the referenced object belong to?
- Is the caller allowed to read the **specific field** (not just the object)?
- Are they authorized to perform the **mutation** on the object in its current state?
- Do downstream services and data loaders preserve the user/tenant scope?

A schema may define fields like `salary` or `adminNotes` for certain roles. Just because a field exists in the schema does not mean everyone is authorized to view it.

## 21. Object-Level and Field-Level Authorization

A GraphQL query can read multiple nested objects:

~~~graphql
query CustomerDetails($id: ID!) {
  customer(id: $id) {
    id
    displayName
    invoices {
      id
      total
    }
  }
}
~~~

If the `customer` resolver properly checks customer permissions, yet the `Customer.invoices` resolver loads all invoice records without a tenant filter, data can still leak **through the child field**. Conversely, `invoices` might check tenant, while `invoice.paymentDetails` requires stricter permissions.

### Rules

- **Root resolvers** verify the caller may access the requested object/operation.
- **Nested resolvers** protect the fields/resources they return.
- **Service/data layers** enforce tenant scope on every query rather than relying on the frontend hiding fields.
- Apply a **consistent policy** for the same resource across all access paths (direct, nested, search, node lookup, mutation).
- Never treat a GraphQL non-null type `String!` as an access guarantee; it is only a data/schema nullability constraint.

### Server-side access check example

~~~javascript
const resolvers = {
  Query: {
    invoice: async (_, { id }, ctx) => {
      return ctx.services.invoices.findVisible({
        principal: ctx.auth,
        invoiceId: id
      });
    }
  },
  Invoice: {
    paymentDetails: async (invoice, _, ctx) => {
      await ctx.services.authz.requirePermission({
        principal: ctx.auth,
        resource: invoice,
        action: "invoice.paymentDetails.read"
      });
      return ctx.services.payments.getApprovedDetails(invoice.id);
    }
  }
};
~~~

This is an illustrative architecture; the referenced services must enforce **proper scope and never treat `invoice.id` as self-proving authorization**. The fact that a GraphQL client can request `paymentDetails` does not prove the caller is allowed to receive it.

## 22. IDOR/BOLA via GraphQL Node IDs and Nested Paths

GraphQL schemas commonly use `ID` to reference objects:

~~~graphql
query LoadInvoice($id: ID!) {
  invoice(id: $id) {
    id
    total
  }
}
~~~

A user may try an ID belonging to another tenant. This is **Broken Object Level Authorization (BOLA)/IDOR** if the resolver simply calls `findById(id)` and returns the object.

Common mistakes:

1. Validating UUID/ID format and assuming unguessable IDs grant authorization.
2. Adding a tenant filter to a top-level query, while forgetting it in `node(id: ...)` or nested resolvers.
3. Reusing cached object fields across principals with different permissions.
4. Allowing `customerId` or `invoiceId` in mutation variables without checking ownership.
5. Checking permissions on the first item of a batch query but not on every object.

### Solution

Query data using `tenantId`/policy derived from the **authenticated context**, never taking an arbitrary tenant ID from a variable. When an unauthorized record is requested, depending on policy you may return `null`, a `403`-style GraphQL error, or a masked not-found error; avoid creating an unauthorized existence oracle.

**Format validation**, **query parameterization**, and **GraphQL variables** do not replace **object authorization**.

## 23. Query Depth and Field Complexity

GraphQL lets a single request contain nested fields. If each field triggers a database call, a deeply nested or wide query can cause high latency.

Example:

~~~graphql
query {
  viewer {
    organizations {
      teams {
        members {
          projects {
            issues {
              id
            }
          }
        }
      }
    }
  }
}
~~~

A **depth limit** caps the depth of field paths. However:

- Depth 3 with 1,000 × 1,000 lists can be costlier than depth 8 with single fields.
- Aliases can multiply resolver invocations.
- Fragments must be **expanded/analyzed via the AST and validation rules**, not counted as raw text tokens.
- A custom resolver calling a remote API or generating reports has cost disproportionate to the number of GraphQL fields.

Therefore, you need **query complexity** based on the schema and fan-out estimates, rather than depth alone.

### Conceptual formula (illustrative, not mandatory standard)

\[
\mathrm{EstimatedCost}(Q)=
\sum_{\mathrm{field}\ f \in Q}
\mathrm{BaseCost}(f)\times
\mathrm{EstimatedMultiplicity}(f)
\]

`BaseCost` and `EstimatedMultiplicity` must reflect real resolvers and pagination arguments. A system may use a depth/cost analyzer library integrated into the GraphQL validation phase, but **must test it against the actual schema and runtime**, especially fragments, aliases, and deferred/streamed operations if supported.

### Multi-layer limits

| Layer | Example budget | Goal |
|---|---|---|
| HTTP body/query source | 16 KiB | Block huge documents before parsing |
| Variable JSON bytes | 32 KiB | Block oversized attached payloads |
| Depth | 8–12 depending on schema | Reduce nested traversal |
| Aliases | 20–50 per policy | Prevent field fan-out via aliases |
| Complexity score | Measured schema threshold | Bound predicted execution cost |
| Page size | 1–100 | Cap list fan-out |
| Request timeout | Per SLA/job tier | Prevent unbounded execution |
| Batch size | 1–10 if supported | Prevent "one HTTP request" packing many operations |
| Response bytes | Endpoint-specific cap | Protect serialization/network/memory |

**Numbers are illustrative**, not universal standards for every GraphQL server. Choose limits based on measured workloads and your specific threat model.

## 24. Pagination and Resolver-Level Resource Limits

A GraphQL schema might allow:

~~~graphql
type Query {
  invoices(first: Int = 20, after: String): InvoiceConnection!
}
~~~

Mistake:

~~~javascript
// WRONG: first has type Int but no maximum range.
const invoices = await ctx.db.invoices.findMany({
  take: args.first
});
~~~

GraphQL `Int` represents an integer within the scalar's specification range, but **does not automatically restrict `first` to 1–100**. Huge or negative numbers can cause errors or unexpected query behavior depending on the ORM.

~~~javascript
function parsePageSize(rawFirst) {
  if (!Number.isInteger(rawFirst) ||
      rawFirst < 1 ||
      rawFirst > 100) {
    throw new TypeError("Invalid page size");
  }
  return rawFirst;
}

async function listInvoices(_, { first = 20, after }, ctx) {
  const pageSize = parsePageSize(first);

  return ctx.services.invoices.listVisible({
    tenantId: ctx.auth.tenantId,
    principal: ctx.auth,
    pageSize,
    cursor: after
  });
}
~~~

`after` is a cursor: validate its length, format, signature/opaque semantics, and resource permissions. A cursor is never a license to view records of another tenant. **Enforce limits inside the data query**, rather than loading all records and calling `slice(0, 100)` in memory.

### Do not confuse pagination with a cost limit

A query requesting only `first: 20` at each nested level can still produce a huge number of results. Query-cost calculation should account for **multiplicative fan-out** when list fields appear at multiple levels.

## 25. Batching, Aliases, and Rate-Limit Bypass

Suppose a gateway enforces **100 HTTP requests/minute**. If the API supports HTTP batching where each request holds 50 GraphQL operations, or a single query uses 100 aliases calling the same downstream action, limiting by HTTP request count **no longer reflects real work**.

Quota layers:

1. HTTP requests per user/API key/IP.
2. Operations per HTTP batch.
3. Total query complexity/aliases across the **entire batch**, not just per operation.
4. Resolver calls to expensive downstream services.
5. Database queries, scanned rows, or HTTP fan-out.
6. Mutation idempotency, rate limits, and per-action anti-abuse.
7. CPU, timeouts, concurrency, and response bytes.

A **GraphQL document with multiple operations** normally executes only the selected operation, whereas **HTTP batching** executes every item in the batch when supported by the server. Both cases must be checked and budgeted separately.

### A valid mutation is not automatically safe from abuse

A mutation `sendOtp(phone: String!)` may require rate limiting **per phone number, principal, and action**, even when the query is parameterized and consists of a single valid operation. GraphQL injection defenses do not replace anti-abuse controls for business operations.

## 26. Persisted Operations: Restricting Which Documents Can Run

For production apps with a known set of operations, **persisted operations** narrow the attack surface:

~~~text
Client sends approved operation ID/hash
  -> server looks up in managed registry
  -> verify caller is authorized to invoke operation
  -> validate variables against schema
  -> execute server-owned document
~~~

Benefits:

- Clients do not need to send raw documents for execution in production.
- Easier to govern the deployed list of operations and field shapes.
- Complexity can be evaluated per document at publish time.
- Reduces the risk of a BFF arbitrarily interpolating raw input into query source.
- Simplifies telemetry/monitoring by operation ID instead of logging full source.

### Persisted operation allowlist vs. Automatic Persisted Queries (APQ)

Some APQ implementations use a hash to look up a cache and include a **fallback sending full query text on a cache miss**. That improves performance and network efficiency, but **is not a security operation allowlist** if the server still accepts registering/executing arbitrary client queries.

To build a real allowlist policy:

1. The registry must be reviewed and deployed from a trusted source.
2. Production endpoints must reject documents not in the approved catalog.
3. Only authorized principals may update the registry.
4. Maintain versioning, rollback, and per-role/operation authz where needed.
5. Variables must still be validated; resolver authz and cost limits must remain active.

A hash **is not a security certificate**. It merely references a document; permissions and document contents must still be enforced by the system.

## 27. Query Source Hashing and Never Trusting Client-Supplied Hashes

Suppose the server stores:

~~~json
{
  "sha256": "server-approved-hash",
  "operationName": "GetInvoice",
  "documentVersion": 3
}
~~~

`server-approved-hash` here is an illustrative placeholder, not a real SHA-256 digest. In a real system using hashes:

- Use a canonical serialization and hash scheme agreed upon by client and server.
- Look up the hash against an **entry in the approved registry**, rather than just checking hash format.
- Never let a client send an arbitrary hash alongside an arbitrary query and trust that the query is approved.
- If accepting hash + raw document, verify the hash of the document and **still check that the document is permitted**.
- Enforce protections against collisions, registry poisoning, and unbounded cache entries.

Because semantic policy resides in the approved operations list, being able to guess or compute a SHA-256 string confers no authorization.

## 28. DataLoader, Caching, and Tenant Isolation

GraphQL commonly uses DataLoader or batching caches to avoid N+1 queries. For example, `Invoice.customer` resolves across many nodes; a loader batches customer IDs into one query.

Risks:

- A loader cache **shared across requests** can return another principal's or tenant's data.
- Cache keys consisting only of `customerId` fail when resource IDs are not globally unique or policy depends on the user.
- A resolver checks permissions on the first load, then a later caller hits the cache and skips field authorization.
- A batched query runs `WHERE id IN (...)` but omits `tenant_id = ...`.
- Cached data is mistakenly treated as trusted input for downstream SQL/search.

### Recommended design

~~~javascript
function createRequestLoaders({ auth, db, DataLoader }) {
  return {
    customerById: new DataLoader(async (ids) => {
      const rows = await db.customers.findMany({
        where: {
          tenantId: auth.tenantId,
          id: { in: [...ids] }
        }
      });

      const byId = new Map(rows.map((row) => [row.id, row]));
      return ids.map((id) => byId.get(id) ?? null);
    })
  };
}
~~~

`DataLoader` is an injected library/API, not a global singleton. **Each request/principal** should get appropriately scoped loaders; `auth` must be verified from a token/session. When fields have permissions stricter than `tenantId`, the loader/service must enforce them as well. The query code above is ORM-style pseudocode and must be adapted for your actual driver.

## 29. Federation and BFF: GraphQL Injection at Service-to-Service Boundaries

A system may run a GraphQL gateway in front of multiple subgraphs/microservices:

~~~text
Browser/REST client
  -> BFF/GraphQL gateway
  -> federated subgraph
  -> resolver
  -> database / search / REST service
~~~

Questions that must be answered:

1. Does the gateway trust client `query`/variables, or build documents via interpolation?
2. Are **auth and complexity policies enforced before execution/query planning**?
3. Do subgraphs enforce field-level authorization, or blindly trust "the gateway already checked"?
4. Is user/tenant context propagated via authenticated service-to-service mechanisms rather than spoofable raw headers?
5. Do external services receive values via typed parameters rather than raw SQL/query DSLs?
6. Are network fan-out, retries, deadlines, and aggregate error/response sizes bounded?

An operation allowed by the gateway can still invoke subgraph resolvers **without authorization** if each service fails to protect its own objects/fields. Conversely, a subgraph receiving a gateway-generated query is not safe from injection if the gateway concatenated REST input into the query string.

## 30. GraphQL Errors and Information Protection

GraphQL responses can include `data`, `errors`, and even partial data when a resolver fails:

~~~json
{
  "data": {
    "invoice": null
  },
  "errors": [
    {
      "message": "Not authorized",
      "path": ["invoice"]
    }
  ]
}
~~~

In a real application, the error formatter should:

- Never return SQL query text, database credentials, tokens, stack traces, local paths, or internal subgraph URLs.
- Never allow validation errors containing raw user input to become **XSS** when rendered by the UI.
- Never leak object existence through overly specific messages when the caller lacks permission.
- Record observable correlation IDs and operation IDs.
- Cap the number of errors and response size when a query triggers many failures.
- Distinguish GraphQL validation errors, authz errors, downstream failures, and timeout/cost limits according to policy.

Never use GraphQL errors as a substitute for **resource-level authorization**; resolvers must block unauthorized data access before constructing a response.

## 31. Node.js/graphql-js: Parse, Validate, and Execute with Variables

A `graphql-js` example showing separation of **document source** and **variable values**:

~~~javascript
import {
  buildSchema,
  graphql
} from "graphql";

const schema = buildSchema([
  "type Query {",
  "  greeting(name: String!): String!",
  "}"
].join("\n"));

const source = [
  "query Greet($name: String!) {",
  "  greeting(name: $name)",
  "}"
].join("\n");

const rootValue = {
  greeting: ({ name }) => "Hello, " + name
};

async function greetUser(rawName) {
  if (typeof rawName !== "string" ||
      rawName.length === 0 ||
      rawName.length > 100) {
    throw new TypeError("Invalid name");
  }

  return graphql({
    schema,
    source,
    rootValue,
    variableValues: { name: rawName },
    operationName: "Greet"
  });
}
~~~

In this example, `greeting` is a field returning a string without a DB, so no SQL query runs. The GraphQL library parses/validates `source`, coerces `name` per the variable definition, and invokes the resolver. User input **is never concatenated into `source`**.

### Do not mistake this example for a complete production GraphQL server

- The `graphql` convenience function does not automatically enforce application-specific depth, cost, alias, or operation allowlist policies.
- In a real server, `contextValue` must carry an authenticated principal and authorized services.
- When custom validation rules are needed, use a `parse` → `validate` (with GraphQL specified rules plus custom rules) → `execute` pipeline per your framework/API. **Never drop GraphQL specified validation rules** when adding custom policies.
- Parse/validate/execute must have appropriate request size limits and execution budgets.
- Callers inspecting `graphql` results must check `errors` and partial data, not only `data`.

## 32. Query Parsing and AST Are Where Structure Is Checked, Not Text Regexes

A GraphQL document can contain whitespace, comments, aliases, fragments, and named operations. If you want to restrict field names or depth, **do not scan query source with regexes**:

~~~javascript
// DO NOT USE to enforce "do not query secretField".
if (source.includes("secretField")) {
  throw new Error("Forbidden query");
}
~~~

Reasons:

- Comments or string literals may contain the searched word without referencing the field.
- Aliased fields make response keys differ from schema field names.
- Fragments place selection sets elsewhere rather than inline at the field being inspected.
- A field may appear under a different namespace or type condition.
- Syntax varies via directives and extensions.

Better approach:

1. Use an official GraphQL parser to build the **AST**.
2. Run **schema validation** (keeping all standard rules).
3. Run custom complexity/allowlist validation based on the AST and **schema field definitions**, not response aliases.
4. Account for aliases and fragments **including GraphQL field merging and fragment spreads**.
5. Cap query bytes/tokens and parse/validation time to prevent pre-execution abuse.

### Illustrative AST visit for observation only

~~~javascript
import { parse, visit, Kind } from "graphql";

function collectRawFieldNames(documentSource) {
  const doc = parse(documentSource);
  const fieldNames = [];
  visit(doc, {
    Field(node) {
      if (node.kind === Kind.FIELD) {
        fieldNames.push(node.name.value);
      }
    }
  });
  return fieldNames;
}
~~~

This helper only collects **field names** and may double-count fragments. **It is neither a complete depth/cost analyzer nor an authorization check.** A production analyzer needs schema context, fragment expansion/visited tracking, per-field constraints, and prior query validation.

## 33. Python: GraphQL-core/Ariadne/Graphene and the Same Principles

Python provides GraphQL server libraries such as GraphQL-core, Ariadne, and Graphene. Specific APIs vary by framework and version, but the invariants stay the same:

~~~python
# Illustration with GraphQL-core.
from graphql import build_schema, graphql_sync

schema = build_schema("""
type Query {
    greeting(name: String!): String!
}
""")


def greeting_resolver(obj, info, name):
    if not 1 <= len(name) <= 100:
        raise ValueError("Invalid name")
    return "Hello, " + name


schema.get_type("Query").fields["greeting"].resolve = greeting_resolver

QUERY = """
query Greet($name: String!) {
    greeting(name: $name)
}
"""


def run_greeting(raw_name: str):
    if not isinstance(raw_name, str):
        raise TypeError("Expected string")
    return graphql_sync(
        schema,
        QUERY,
        variable_values={"name": raw_name},
        operation_name="Greet",
    )
~~~

`name` never becomes query source. However, a real application's resolver might pass `name` into SQL, a filesystem path, or a search DSL; continue enforcing the **downstream system's parameterization and policies**.

### Python review checklist

- Never build `query = f'query {{ search(text: "{raw}") {{ ... }} }}'` from data.
- Enforce request size, query depth/cost, pagination, and rate limits in the GraphQL HTTP integration.
- Build context from a verified session/token.
- Use tenant-scoped data access.
- Enforce a persisted operation policy if clients do not need to send arbitrary documents.
- Test GraphQL field aliases, fragments, multiple operations, and variable coercion on the real library version.

## 34. Java graphql-java/Spring GraphQL: GraphQL Variables and Data Fetchers

In Java, applications may use `graphql-java` directly or frameworks such as Spring for GraphQL. Example constructing `ExecutionInput` with **code-owned query, data in variables**:

~~~java
import graphql.ExecutionInput;
import java.util.Map;

public final class SafeGraphqlInput {
    private static final String GET_USER =
        "query GetUser($id: ID!) {" +
        " user(id: $id) { id displayName }" +
        "}";

    private SafeGraphqlInput() {}

    public static ExecutionInput forUser(
            String rawId, Object requestContext) {
        if (rawId == null || rawId.length() > 100) {
            throw new IllegalArgumentException("Invalid user ID");
        }
        return ExecutionInput.newExecutionInput()
            .query(GET_USER)
            .operationName("GetUser")
            .variables(Map.of("id", rawId))
            .context(requestContext)
            .build();
    }
}
~~~

`ExecutionInput` is only the input object for GraphQL execution. The **GraphQL engine/schema and data fetchers** must be configured elsewhere; `requestContext` must carry an authenticated principal rather than client-sent context. `rawId` requires specific schema/format validation (such as an opaque ID) and object permissions in the data fetcher.

### JVM stack code review

1. Is `String.format`, `+ rawValue`, or template syntax ever used to construct a GraphQL document?
2. Are changing values passed via `ExecutionInput.variables`?
3. Do data fetchers enforce object/field authorization?
4. Are depth/complexity instrumentation limits and timeouts configured accurately for the framework/version?
5. Are downstream SQL/HQL/NoSQL queries parameterized and properly scoped?
6. Are introspection and batch/transport policies appropriate for the environment?
7. Are instrumentation/parser libraries on maintained versions and integration-tested?

Never treat Java static typing of a GraphQL schema as complete protection against business authorization flaws or database query injection.

## 35. Go gqlgen/GraphQL Servers: Generated Types Do Not Replace Authz

In Go GraphQL libraries like gqlgen, schemas and code generation produce typed arguments and resolver interfaces. This helps avoid manual source parsing, but does not automatically check resource permissions.

Go-like **pseudocode** resolver example:

~~~go
func (r *queryResolver) Invoice(
    ctx context.Context,
    id string,
) (*model.Invoice, error) {
    principal, ok := auth.FromContext(ctx)
    if !ok {
        return nil, errors.New("unauthenticated")
    }

    // The service must scope data to the principal/tenant.
    return r.InvoiceService.FindVisible(
        ctx,
        principal,
        id,
    )
}
~~~

This is a **conceptual** example, not a standalone compilable Go file: `auth`, `model`, `queryResolver`, and `InvoiceService` belong to the application and must be declared/imported. GraphQL's `ID` type does not make `id` an authorized resource; every object query must undergo authz.

For APIs accepting user-driven GraphQL documents, enforce query source/transport size/complexity limits, enable version-appropriate extensions, and avoid dynamic string construction in GraphQL clients/BFFs.

## 36. Preventing Second-Order Injection with Saved Queries

A system might save GraphQL queries as dashboard templates:

~~~json
{
  "dashboardId": "dash-42",
  "querySource": "query Dashboard { viewer { id } }",
  "ownerId": "user-7"
}
~~~

Flow on import:

~~~text
Upload/import querySource
  -> database
  -> worker reads querySource
  -> GraphQL parser/executor
  -> resolver
  -> data access
~~~

Input from a database **may still have been created earlier by a user or partner**, and schemas, permissions, and operation policies change over time. If a worker runs a raw stored query with service-account privileges without revalidating it, it can create **second-order GraphQL query injection/authorization bypass** or resource abuse.

### Policies for saved queries

- Store an **operation ID/approved document hash** instead of raw source whenever possible.
- If user-authored queries are allowed, define explicitly who may author, publish, and run them, and against which data.
- Revalidate GraphQL schema/complexity at execution time, not only at save time.
- Record version, owner/tenant, estimated query cost, and approval status.
- Workers should execute with the **appropriate requester's permissions**, not default worker admin privileges.
- Enforce timeouts, quotas, and output limits when scheduled jobs run.
- Never auto-migrate failing queries by dropping security filters or switching to an admin context.

Saving SQL rows using parameter binding does not mean the stored GraphQL source is authorized to execute later.

## 37. GraphQL Input Validation Across Layers

An API may receive:

~~~json
{
  "query": "query Search($q: String!, $first: Int!) { search(q: $q, first: $first) { id } }",
  "variables": {
    "q": "invoice",
    "first": 20
  },
  "operationName": "Search"
}
~~~

Validation layers:

| Layer | Goal | Common mistake |
|---|---|---|
| HTTP method/body | Valid request bytes and content type | Allowing oversized bodies before parsing |
| JSON schema | `query`, `variables`, `operationName` match expected types/shape | Accepting arbitrary unbounded nested objects |
| GraphQL parse | Document conforms to grammar | Hand-parsing with regexes and substrings |
| GraphQL schema validation | Fields/arguments/types are valid | Disabling validation when adding custom logic |
| Query policy | Operation allowlist, depth, cost, aliases, fragments | Only counting curly braces |
| Variable coercion | Values match GraphQL types | Treating `String` as a format validator |
| App validation | Business length/range/enum/format rules | `first: Int` allowing huge values |
| Authorization | Object/field/tenant permissions | Trusting IDs or schema visibility |
| Resolver sink | Safe SQL/NoSQL/OS/URL/DSL handling | Concatenating post-GraphQL values into another grammar |
| Execution/result | Time, CPU, DB fan-out, response bytes | Rate-limiting solely by HTTP requests |

**Validate before causing side effects** when operations can mutate state or call external services. Combine entrypoint validation with data-layer authorization checks because GraphQL field resolution is dynamic and supports many nested paths.

## 38. Unit Tests: Data in Variables Does Not Become GraphQL Fields

Using `node:test`, `node:assert/strict`, and `graphql-js` to test a safe boundary:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";
import { buildSchema, graphql } from "graphql";

const schema = buildSchema([
  "type User { id: ID!, displayName: String! }",
  "type Query { findUser(name: String!): User }"
].join("\n"));

const DOCUMENT = [
  "query Lookup($name: String!) {",
  "  findUser(name: $name) { id displayName }",
  "}"
].join("\n");

const seen = [];
const rootValue = {
  findUser: ({ name }) => {
    seen.push(name);
    return {
      id: "user-42",
      displayName: "Demo"
    };
  }
};

async function executeLookup(name) {
  return graphql({
    schema,
    source: DOCUMENT,
    rootValue,
    variableValues: { name },
    operationName: "Lookup"
  });
}

test("quote/braces inside variable remain a string", async () => {
  const raw = 'Demo" } otherField { id } #';
  const result = await executeLookup(raw);

  assert.equal(result.errors, undefined);
  assert.deepEqual(result.data?.findUser?.id, "user-42");
  assert.equal(seen.at(-1), raw);
});

test("newline and GraphQL-looking syntax remain data", async () => {
  const raw = "A\nfragment X on User { id }";
  const result = await executeLookup(raw);

  assert.equal(result.errors, undefined);
  assert.equal(seen.at(-1), raw);
});

test("variable coercion rejects a non-string object", async () => {
  const before = seen.length;
  const result = await executeLookup({
    unwanted: "object"
  });

  assert.ok(result.errors?.length);
  assert.equal(seen.length, before);
});
~~~

The first two tests prove that **values are not parsed as document source** when passed via `variableValues`. The last test verifies that GraphQL `String!` rejects an input object. This does not prove SQL in a resolver is safe, because the resolver in this example does not call a database.

### Be careful with response assertions

The GraphQL executor can return **partial data** alongside `errors` when a field resolution fails. Depending on the library and GraphQL version, returned objects may have special prototypes; tests should assert on the relevant fields and values rather than relying strictly on object prototypes. For security checks, asserting **no calls to forbidden resolvers or downstream services** is more important than matching only an error string.

## 39. Unit Tests: Document Variants, Allowlists, and Validation

If a BFF only lets the UI select `compact` or `detailed`, you can test:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";
import { parse } from "graphql";

// import { approvedInvoiceDocument } from "./invoice-operations.js";

test("only approved variants produce query documents", () => {
  const compact = approvedInvoiceDocument("compact");
  const detailed = approvedInvoiceDocument("detailed");

  assert.match(compact, /query Compact/);
  assert.match(detailed, /query Detailed/);

  // GraphQL parser confirms syntax of fixed documents.
  assert.doesNotThrow(() => parse(compact));
  assert.doesNotThrow(() => parse(detailed));
});

test("unknown field choice cannot become GraphQL source", () => {
  for (const invalid of [
    "constructor",
    "secretField",
    "__schema",
    "id } mutation Example { __typename }",
    "",
    null,
    [],
    {}
  ]) {
    assert.throws(() => approvedInvoiceDocument(invalid));
  }
});
~~~

**Strength of this test:** user strings cannot affect generated GraphQL tokens. **Limitation of this test:** `detailed` may be permitted for the UI yet still require object/field authorization on the GraphQL server. If a document variant includes a role-restricted field, allowing `detailed` in the BFF does not grant that role.

### Testing SQL parameter binding in a resolver

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("resolver binds search value instead of concatenating SQL", async () => {
  let captured;
  const ctx = {
    auth: { tenantId: "tenant-42" },
    db: {
      query: async (sql, params) => {
        captured = { sql, params };
        return { rows: [] };
      }
    }
  };

  const name = "O'Neil_%";
  await searchCustomers(null, { name }, ctx);

  assert.ok(captured.sql.includes("tenant_id = $1"));
  assert.ok(captured.sql.includes("name LIKE $2"));
  assert.equal(captured.sql.includes(name), false);
  assert.equal(captured.params[0], "tenant-42");
  assert.equal(captured.params[1], "%O'Neil!_!%%");
});
~~~

This example builds on `escapeLikeLiteral` and `searchCustomers` from Section 16 (import them from the real module). It checks **how SQL is sent to the driver**, without needing to run malicious payloads on a production database. With integration tests, verify query results and tenant permissions against a test database.

## 40. Integration Tests: From REST/BFF to GraphQL Server

A system receiving a REST query and calling an upstream GraphQL service:

~~~text
GET /api/users?name=...
  -> BFF extracts name
  -> builds GraphQL request
  -> GraphQL server parses/validates
  -> resolves userByName
  -> database
  -> returns JSON to BFF/browser
~~~

### Test A — values do not become selection sets

1. Send `name` containing quotes, braces, and GraphQL keywords such as `query`, `mutation`, and `fragment`.
2. Spy on the BFF outbound request: `query` must be **identical to the approved document**, unchanged by `name`.
3. `variables.name` must equal the parsed and validated value, not sliced or spliced into query source.
4. The GraphQL server invokes only the intended resolver; no new fields or mutations are selected.
5. If business format/name validation rejects the input, return a validation error and **do not send an upstream GraphQL call**.

### Test B — valid GraphQL but unauthorized

1. User A is allowed to read `invoice-A` belonging to tenant A.
2. User A sends variable `id = invoice-B` belonging to tenant B.
3. The resolver must deny or return masked null, **without loading private details**.
4. Repeat across top-level `invoice`, nested `customer.invoices`, `node(id: ...)`, and mutations if those paths exist.
5. Monitor DB/service calls: tenant B records must never be returned simply because the schema accepts `ID!`.

### Test C — GraphQL document abuse

1. Query using many aliases; assert exceeding alias/complexity limits is rejected **before execution**.
2. Query with nested lists/fan-out; assert depth/cost policy applies properly.
3. Query using fragments; verify custom analyzers do not skip fields inside fragment spreads.
4. Query not in the persisted allowlist; reject if production runs in allowlist-only mode.
5. HTTP batch with many operations; ensure batch count and aggregate cost policies apply if the transport supports batching.
6. If the API bounds pagination, send negative or oversized `first`; verify the resolver does not run a full table scan.

### Test D — resolver errors and downstream injection

1. Name contains quotes, wildcards, or operator-like text, yet the GraphQL variable remains only a value.
2. Spy on DB queries: verify bind parameters are used and raw values never enter SQL source.
3. JSON/NoSQL filter input cannot become a raw operator object.
4. If the resolver invokes an exporter or URL fetch, assert no shell injection or SSRF occurs via variables.
5. Errors never return stack traces, SQL text, backend URLs, or secrets.

**Testing principle:** verify **no unauthorized side effects** using spies, mocks, and fixtures rather than relying solely on HTTP `200`, `400`, or the `errors` array. In GraphQL, an HTTP response can be `200` while containing GraphQL errors depending on the protocol/case, so evaluate both the HTTP layer and the GraphQL result.

## 41. GraphQL Query Injection Test Matrix

| ID | Case | Expected |
|---|---|---|
| GQ-01 | Normal ASCII user name via variable | Resolver receives exact string |
| GQ-02 | Name with `"`, `{`, `}`, `#` via variable | Does not create new fields/operations |
| GQ-03 | Name containing `query`/`mutation`/`fragment` text | Treated strictly as data |
| GQ-04 | Name with newlines and backslashes | Handled per schema/variable, not re-parsed as source |
| GQ-05 | Object-typed name passed to `String!` | GraphQL input coercion rejects |
| GQ-06 | `null` passed to non-null variable | Rejected |
| GQ-07 | Variable missing required field | Rejected before resolver |
| GQ-08 | Input object containing key not in schema | GraphQL validation/coercion rejects per spec/version |
| GQ-09 | String exceeding business length limit | Rejected by application validation |
| GQ-10 | Query source exceeding byte limit | Rejected before parsing |
| GQ-11 | Variable JSON exceeding size/depth contract | Rejected before coercion/resource exhaustion |
| GQ-12 | BFF selects approved document variant | Query source stays fixed |
| GQ-13 | BFF selects `__schema` from raw string | Rejected when outside field allowlist |
| GQ-14 | BFF receives `constructor` as variant key | Does not resolve inherited property |
| GQ-15 | Query contains unknown field | Schema validation rejects |
| GQ-16 | Query contains unknown argument | Schema validation rejects |
| GQ-17 | GraphQL document has syntax error | Parse fails, no resolver execution |
| GQ-18 | Document has multiple operations, missing operationName | Rejected as ambiguous per GraphQL execution rules |
| GQ-19 | OperationName does not exist in document | Rejected |
| GQ-20 | Mutation outside allowed role | Authorization rejects |
| GQ-21 | Introspection query in restricted environment | Enforced per introspection/operation policy |
| GQ-22 | Multiple aliases calling same expensive field | Alias/cost budget blocks |
| GQ-23 | Many root fields in one query | Aggregate complexity capped |
| GQ-24 | Fragment spread reaching sensitive fields | Analyzer/field authz still enforced |
| GQ-25 | Fragment cycle | GraphQL validation rejects |
| GQ-26 | Nested query exceeding depth | Query policy rejects before execution |
| GQ-27 | Low depth with large fan-out | Cost/pagination limits block |
| GQ-28 | `first: -1` or `first: 1000000` | Rejected per business range |
| GQ-29 | Client sends many batch operations | Batch count/aggregate cost capped |
| GQ-30 | APQ hash cache miss with raw query fallback | Not treated as allowlist if policy requires strict allowlist |
| GQ-31 | Persisted operation ID not in registry | Fail closed |
| GQ-32 | Syntactically valid hash but unknown | Not executed |
| GQ-33 | User A requests Tenant B's object | Object not returned; no bypass via nested path |
| GQ-34 | Unauthorized `paymentDetails` field | Field-level authz blocks |
| GQ-35 | DataLoader cache shared across principals | No cross-tenant leakage |
| GQ-36 | GraphQL variable containing SQL quote | SQL driver receives value via bind parameter |
| GQ-37 | GraphQL variable containing `%`, `_` in literal LIKE | Wildcards escaped per contract |
| GQ-38 | GraphQL JSON filter carrying NoSQL operators | Never passed directly into database query |
| GQ-39 | Variable containing filename/URL | Downstream enforces path/SSRF and permissions |
| GQ-40 | Resolver uses input in OS command | No shell interpolation; fixed executable/argv |
| GQ-41 | Database-stored query saved under old policy | Revalidated against current schema/rights/cost policy |
| GQ-42 | Worker with service admin rights runs user's saved query | Does not use service rights to read out-of-scope data |
| GQ-43 | Resolver timeout or DB errors | Bounded execution, no SQL/stack leaked |
| GQ-44 | HTTP `200` response with `errors` | Client handles partial data and GraphQL errors properly |
| GQ-45 | Many errors in one query | Payload/log size bounded, no secret leaks |
| GQ-46 | Query cost underpredicts remote API fan-out | Instrumentation + downstream limits |
| GQ-47 | Oversized response | Bounded pagination/response size |
| GQ-48 | Unauthorized mutation with cookie auth in browser | CSRF/CORS/method policies enforced |
| GQ-49 | Query uses `@include(if: true)` on sensitive field | Field authz still blocks |
| GQ-50 | Disabled introspection while resolver leaks data | Tests still detect BOLA/field leak |

### Key assertions

For **injection into GraphQL source**, verify that the BFF/upstream GraphQL document **does not change** based on input values; document source and variables are two independent parameters. For **authorization**, verify that another tenant's data cannot be read or returned and that data-layer queries are properly scoped. For **complexity**, verify that requests never reach resolvers or the DB when over budget.

## 42. Observability and Audit for GraphQL

A GraphQL system should observe more than request count:

| Metric/Event | Purpose |
|---|---|
| `graphql_operation_id` | Identify approved operation |
| `graphql_operation_type` | Distinguish query/mutation/subscription |
| `graphql_parse_errors_total` | Detect malformed syntax inputs |
| `graphql_validation_errors_total` | Schema validation failures |
| `graphql_complexity_rejected_total` | Requests exceeding budget |
| `graphql_depth` / `graphql_cost_estimate` | Depth/cost distribution |
| `graphql_alias_count` | Detect alias fan-out |
| `graphql_resolver_duration_ms` | Track resolver latency/p95/p99 |
| `graphql_db_queries_per_request` | N+1/fan-out and DB load |
| `graphql_batch_operations` | Operations in HTTP batch |
| `graphql_response_bytes` | Protect memory/network |
| `graphql_authz_denied_total` | Denials by field/object/tenant |
| `graphql_downstream_timeouts_total` | Remote/service timeouts |

**Avoid using raw GraphQL documents or variable values as metric labels**: they can contain PII/secrets and have unbounded cardinality. Prefer operation IDs, schema field identities, error categories, policy versions, and bounded labels.

### Logging

For injection attempt/validation rejections:

~~~json
{
  "event": "graphql_query_policy_rejected",
  "reason": "complexity_limit",
  "operationId": "invoice-search-v3",
  "estimatedCost": 1250,
  "maxAllowedCost": 500,
  "policyVersion": 3
}
~~~

Numbers are illustrative only and do not represent a standard GraphQL cost score. Do not log raw variables containing names, tokens, account numbers, or private documents merely for debugging. If query sources must be logged in development, enforce redaction and access controls and never ship those logs to shared production logging.

### Signals worth investigating

- Queries with many repeated aliases or fields.
- Spikes in parse/validation failures for an account or endpoint.
- Rising DB fan-out or latency for the same operation ID after a deployment.
- Stored queries executed by background workers running with broader privileges than the query author.
- Unusual access-denied rates on nested fields or global IDs.
- Continuous APQ cache misses attempting to register arbitrary documents if that mode is enabled.
- Very large request/response sizes or repeated partial GraphQL errors.

## 43. Defense Model by Control Layer

"Do not concatenate user input into GraphQL documents" addresses **one injection layer**, while a product may require additional layers depending on its threat model:

~~~mermaid
flowchart TD
    A["Client/BFF"] --> B["HTTP size + rate limit"]
    B --> C{"Operation allowed?"}
    C -->|No| X["Reject"]
    C -->|Yes| D["Parse + schema validation"]
    D --> E["AST depth/complexity/alias budget"]
    E --> F["Variables coercion + business schema"]
    F --> G["Authenticated request context"]
    G --> H["Per-object/per-field authorization"]
    H --> I["Parameterized downstream query/API"]
    I --> J["Bounded execution/results"]
    J --> K["Safe GraphQL JSON response"]
~~~

Design principles:

1. **Do not require public clients to write raw GraphQL** if the product only needs a few operations.
2. For public GraphQL APIs where clients choose fields freely, enforce **schema/resolver authorization and complexity policies**.
3. For a BFF translating REST inputs to GraphQL, use **operation constants + variables**.
4. For dynamic field/schema selections, use an allowlist or AST builder, never string interpolation.
5. For resolvers, use the **proper parameterization API of the downstream parser**.
6. For batches and aliases, measure **total actual work** instead of HTTP request counts.
7. For saved queries, revalidate and enforce **caller/tenant scope at runtime**.
8. For errors, never expose internal details or PII in GraphQL errors.

## 44. Misconceptions and Anti-Patterns

| Misconception | Why it is wrong | How to fix |
|---|---|---|
| "GraphQL automatically prevents all injection" | Resolvers can still use raw SQL/NoSQL/OS | Variables + downstream parameterization |
| "Typed schemas mean no validation is needed" | `String`/`Int` do not enforce business limits | Length/range/format/business rules |
| "Using variables stops all SQL injection" | Variables only protect GraphQL grammar | Bind parameters in SQL/NoSQL/DSLs |
| "A user supplying a query document means injection" | GraphQL clients normally choose documents | Distinguish features from trust boundaries |
| "Every user quote must be manually escaped" | Manual escaping is grammar-error-prone | Use variables for data |
| "Variables can substitute field names" | GraphQL variables live in value positions | Approved document variants/AST allowlists |
| "Disabling introspection completes security" | Fields/resolvers can still be called | Authz/cost/operation policies |
| "Searching for `__schema` with a string check is enough" | ASTs, comments, aliases, schema rules bypass it | Use parser/validation and policy |
| "Only deep queries cause DoS" | Aliases, large lists, nested fan-out | Query cost/alias/page limits |
| "Depth limit alone is enough" | A shallow field can scan the entire DB | Resolver-specific cost/input quotas |
| "APQ hash is a security allowlist" | APQ may allow raw query fallback | Strict approved persisted operations |
| "OperationName runs all operations" | It selects one operation in the document | Follow GraphQL rules, quota batches separately |
| "Aliases rename fields to evade authz" | Authz must bind to schema fields, not response keys | Per-field resolver policies |
| "A long ID removes the need for permissions" | IDs are not capabilities | Object-level authorization |
| "Global DataLoader caches always speed things up safely" | Risk of cross-tenant data leakage | Request/tenant-scoped caches |
| "Auth at the gateway makes subgraphs safe" | Subgraphs still own permissions and data | Defense in depth at resolver/data layers |
| "GraphQL queries stored in the DB are trusted" | Users may have authored them | Runtime revalidation and permissions |
| "HTTP request rate limiting is enough" | Batching/aliases multiply work per request | Aggregate cost/operation quotas |
| "HTTP 200 in GraphQL means no errors" | GraphQL results can contain `errors` | Inspect both response `data` and `errors` |
| "GraphQL JSON input objects can go straight to Mongo" | NoSQL operators have their own grammar | Typed inputs + server-side query construction |
| "Returning SQL errors from resolvers helps debugging" | Leaks schema/paths/secrets | Error masking + structured logging |
| "Hiding a field on the frontend stops users querying it" | Clients can craft their own GraphQL documents | Server-side authorization |

## 45. Code Review Checklist: GraphQL Query Injection

1. Who constructs the GraphQL document: client-authored, code constant, BFF, or database?
2. Is `rawUserInput` concatenated into a `query` or mutation string anywhere?
3. Do dynamic values go through **variables** instead of string interpolation?
4. Is there custom GraphQL string escaping or AST serialization built via string concatenation?
5. Can users specify field names, selection sets, or directives via raw strings?
6. Are dynamic views/fields mapped from approved documents or an exact allowlist?
7. Are AST parsers and schema validators used instead of regex searches on query source?
8. Does custom validation preserve GraphQL specified validation rules?
9. Do `query`, `variables`, and `operationName` conform to HTTP/JSON type and size policies?
10. Are source bytes, parse effort, variable object size/depth, and complexity bounded?
11. Are operation names and multi-operation documents handled per standard rules?
12. For HTTP batching, are per-batch counts and aggregate cost limits enforced?
13. Are aliases, field counts, depth, and fan-out bounded based on the AST?
14. Are fragments and fragment cycles handled by the official validator?
15. Do page sizes and cursors enforce range, format, and authorization checks?
16. Do dangerous mutations have dedicated rate limits, idempotency, and anti-abuse controls?
17. Do persisted operations enforce a strict allowlist rather than only APQ cache fallback?
18. Are query hashes looked up in an approved registry rather than only checked for format?
19. Is introspection policy aligned with the environment?
20. Is introspection policy ever confused with authorization?
21. Is auth context built from verified sessions/tokens rather than user-controlled headers?
22. Do root resolvers enforce object/tenant authorization?
23. Do nested field resolvers protect sensitive fields?
24. Do global `node(id)`, relationship fields, searches, and mutations enforce consistent permissions?
25. Are DataLoaders and caches scoped to the request/user/tenant?
26. Do SQL resolvers bind parameters and enforce tenant scope?
27. For literal `LIKE` searches, are wildcards escaped separately from SQL parameterization?
28. Do NoSQL resolvers construct filters from typed fields instead of passing raw JSON operators?
29. Do search, LDAP, XPath, OS, and template sinks defend against their respective downstream grammars?
30. Do URL and path arguments have SSRF, traversal, and resource auth checks?
31. Is error masking applied to avoid leaking SQL, stack traces, internal paths, or secrets?
32. Are timeout, CPU, DB query, remote API, and result size budgets enforced?
33. Do federation/subgraphs propagate trusted principals and enforce authorization locally?
34. Are saved queries from databases or queues revalidated at runtime?
35. Do workers execute with the appropriate requester/tenant permissions?
36. Do tests verify that query source never changes with variable values?
37. Do tests check `operationName`, invalid values, unknown fields, aliases, and fragments?
38. Do tests cover object/field authz and cross-tenant paths?
39. Do tests verify downstream SQL/NoSQL/OS commands cannot be injected?
40. Do tests assert complexity rejections happen **before** resolver side effects?
41. Do metrics use bounded labels/operation IDs instead of raw documents or variables?
42. Is HTTP `200` + GraphQL `errors` handled correctly?

This checklist is only complete when the reviewer can trace **source-to-sink** from input, GraphQL parser, and resolver to downstream systems and output, rather than stopping once a document parses successfully.

## 46. Case Study: Multi-Tenant GraphQL Reporting Platform

A SaaS lets customers create dashboards, search invoices, download documents, and view partner details. The frontend calls a BFF via REST; the BFF uses an upstream GraphQL service. The GraphQL API also serves some external clients.

### Flawed legacy design

~~~javascript
// WRONG: user provides a keyword, and the BFF lets it enter query grammar.
async function searchInvoicesUnsafe(rawText) {
  const query =
    'query { invoices(search: "' +
    rawText +
    '") { id number total } }';

  return upstreamGraphql({ query });
}
~~~

A legacy resolver also contained:

~~~javascript
// WRONG: tenantId comes from input and search is concatenated into SQL.
async function invoices(_, args, ctx) {
  const sql =
    "SELECT id, number, total FROM invoices " +
    "WHERE tenant_id = '" + args.tenantId + "' " +
    "AND number LIKE '%" + args.search + "%'";

  return ctx.db.query(sql);
}
~~~

Independent flaws:

1. **GraphQL query injection** at the BFF when `rawText` enters query source.
2. **SQL injection** in the resolver when values enter SQL source.
3. **Tenant authorization flaw** when `tenantId` is taken from the client.
4. **Resource abuse** when `invoices` lacks pagination/cost limits.
5. **Data exposure** if a query or nested field returns unauthorized payment details.

### Suggested schema

~~~graphql
enum InvoiceView {
  SUMMARY
  DETAIL
}

type Invoice {
  id: ID!
  number: String!
  total: Float!
  customer: Customer!
  paymentDetails: PaymentDetails
}

type Customer {
  id: ID!
  displayName: String!
}

type PaymentDetails {
  methodLast4: String
}

type PageInfo {
  hasNextPage: Boolean!
  endCursor: String
}

type InvoiceEdge {
  cursor: String!
  node: Invoice!
}

type InvoiceConnection {
  edges: [InvoiceEdge!]!
  pageInfo: PageInfo!
}

type Query {
  invoices(
    search: String
    first: Int = 20
    after: String
  ): InvoiceConnection!
  invoice(id: ID!): Invoice
}
~~~

This is an **illustrative schema complete with all type references used in the example**, not a full production invoicing system schema. Production monetary fields usually require exact decimal representations instead of floating-point; meanwhile, every sensitive field such as `paymentDetails` requires separate permissions. The `InvoiceView` enum illustrates client/BFF variant selection, though it is not used on the two root query fields; it can be omitted if `view` is mapped purely inside the BFF. The key point is never allowing the client to use `view` to interpolate raw field names.

### Fixed query and variables

~~~graphql
query SearchInvoices(
  $search: String
  $first: Int!
  $after: String
) {
  invoices(search: $search, first: $first, after: $after) {
    edges {
      cursor
      node {
        id
        number
        total
      }
    }
    pageInfo {
      hasNextPage
      endCursor
    }
  }
}
~~~

Corresponding request:

~~~json
{
  "query": "query SearchInvoices($search: String, $first: Int!, $after: String) { invoices(search: $search, first: $first, after: $after) { edges { cursor node { id number total } } pageInfo { hasNextPage endCursor } } }",
  "operationName": "SearchInvoices",
  "variables": {
    "search": "Report \"Q4\" {demo}",
    "first": 20,
    "after": null
  }
}
~~~

In this request, all `"`, `{`, and `}` characters inside `search` remain inside the **JSON value**, never concatenated into the GraphQL query document. If the SQL layer requires literal substring matching, use parameter binding and DB-appropriate LIKE/contains escaping; `tenantId` must come from `ctx.auth`.

### BFF handling pattern

~~~javascript
async function searchInvoiceReport(
  principal,
  rawSearch,
  rawPageSize,
  upstream
) {
  if (!principal?.canReadInvoices) {
    throw new Error("Not authorized");
  }
  if (typeof rawSearch !== "string" ||
      rawSearch.length > 100) {
    throw new TypeError("Invalid search");
  }
  const first = parsePageSize(rawPageSize);

  return upstream.execute({
    // Operation ID controlled by the BFF, not a raw query from the client.
    operationId: "invoice-search-summary-v3",
    variables: {
      search: rawSearch,
      first,
      after: null
    },
    principal
  });
}
~~~

`upstream.execute` is a hypothetical interface configured to execute only **approved persisted operations**, with authentication/authorization between the BFF and the GraphQL server. `principal` must be authenticated at ingress; never trust a `principal` JSON object sent by the caller. `parsePageSize` was shown in Section 24.

### Resolver rules

- Read `tenantId` from the authenticated context and enforce it in DB queries.
- Use SQL/ORM parameter binding for `search`.
- Bound `first` from 1 to 100 and scope the query before loading data.
- Never return `paymentDetails` to unauthorized roles, even when queried via `customer.invoices`.
- Never let export jobs use tenant admin credentials to run a user's saved GraphQL query.
- Log operation ID and query cost, and do not log raw searches containing customer data.

### Required test suite

1. Searching `"Report \\"Q4\\" {demo}"` does not alter the GraphQL document.
2. BFF receives raw strings containing `mutation`, `fragment`, and alias syntax — they remain variable values.
3. User A cannot read `invoice-B` belonging to Tenant B via `invoice(id: ...)`.
4. User A cannot read the same invoice through a nested resolver.
5. An unauthorized user cannot read `paymentDetails` even though `Invoice` exposes the field.
6. SQL queries never contain raw search strings; `tenant_id` is bound from context.
7. `first: -1` and `first: 1000000` are rejected.
8. Queries with aliases/fragments/nesting exceeding the budget are blocked before DB queries run.
9. Clients attempting to send an operation ID absent from the persisted registry are rejected.
10. HTTP batches exceeding the operation limit do not execute.
11. Legacy stored dashboard queries no longer matching the schema are quarantined/flagged for review.
12. On resolver timeout, GraphQL errors never leak SQL queries or credentials.

### Evaluation criteria

A solution is acceptable when it identifies **all 3 boundaries**: raw text → GraphQL source, resolver values → SQL grammar, and GraphQL operations → object/field/tenant authorization. It must also enforce **depth/complexity/operation limits**, rather than merely replacing string concatenation with variables and declaring the system completely safe.

## 47. Self-Check Questions

1. What is GraphQL query injection? What condition must occur to say data has turned into GraphQL syntax?
2. Why is a GraphQL client supplying its own query document **not inherently a vulnerability**?
3. Distinguish GraphQL query injection, resolver SQL injection, and BOLA.
4. What are the key syntactic components of a GraphQL document?
5. How do GraphQL variable definitions differ from variable values?
6. Can GraphQL variables replace field names or selection sets?
7. Why is concatenating `rawUserName` into `userByName(name: "...")` risky?
8. When a variable value contains quotes and braces, do they become fields?
9. Why can manual `replaceAll('"', '\\"')` not replace variables?
10. What do `String!` and `ID!` validate, and what do they not validate?
11. Why does `Int` not replace page-size range validation?
12. How should a dynamic view be selected via an enum/document mapping?
13. When a document contains multiple operations, what does `operationName` mean?
14. Is an HTTP batch the same as a multi-operation GraphQL document?
15. Aliases change the response key, but do they change schema field authorization?
16. Why can aliases render HTTP-request-based rate limits insufficient?
17. Can fragments form valid cycles in GraphQL?
18. Why does a depth limit not prevent all query-resource abuse?
19. At which layer must pagination be applied to avoid scanning the entire DB?
20. Is introspection itself GraphQL injection?
21. Does disabling introspection replace per-field authorization?
22. How does a persisted operation allowlist differ from APQ fallback?
23. Is a SHA-256 hash authorization to execute a GraphQL query?
24. Inside a resolver, why do GraphQL variables not automatically prevent SQL injection?
25. How does `LIKE` wildcard escaping differ from SQL parameterization?
26. How can NoSQL operators reach a resolver through a JSON scalar?
27. Why does a type-valid GraphQL `ID` not prove the caller is authorized to read the resource?
28. Do nested resolvers need separate tenant/field-level authz checks?
29. What data leaks can a DataLoader cache shared across requests cause?
30. When GraphQL federation uses multiple subgraphs, do gateway permissions replace subgraph permissions?
31. If a GraphQL resolver takes a URL or file path from a variable, are SSRF/path traversal protections still needed?
32. Is a user-saved query document still automatically safe when a worker runs it a year later?
33. Does a GraphQL mutation using cookie authentication need a CSRF policy?
34. Why should forbidden fields not be checked solely via `source.includes("secretField")`?
35. When adding custom GraphQL validation, why must specified validation rules not be dropped?
36. Which test proves a variable value was not concatenated into document source?
37. Which test proves a resolver still binds SQL parameters?
38. Why is asserting HTTP `200` insufficient in GraphQL?
39. Which metrics reveal depth, aliases, fan-out, or resource abuse?
40. If a fix only removes query interpolation without checking tenant permissions, what risks remain?

## Conclusion

**GraphQL query injection** occurs when untrusted data is placed into **GraphQL document syntax** instead of being passed as **variable values**. The direct defense principle is to use **fixed or approved query documents, GraphQL variables for data, and enum/AST allowlists for structural elements**, never concatenating strings or hand-escaping GraphQL syntax. However, **GraphQL variables only protect the GraphQL boundary**: resolvers must still use SQL parameterization, NoSQL query builders, path/URL validation, and context-appropriate downstream defenses. A valid GraphQL query can still bypass **object/field/tenant permissions** or consume excessive resources through aliases, nested lists, fragments, and batching. Systems therefore require **authentication, resolver-level authorization, operation allowlists, depth/complexity/pagination limits, quotas, and timeouts**, backed by end-to-end testing from the BFF/query source to databases and output. The strongest evidence is verifying that **user input never alters document source**, **never causes unauthorized side effects**, and **is never permitted to exceed the execution budget**. Keeping data, syntax, permissions, and resources cleanly separated is the foundation of durable GraphQL security.
