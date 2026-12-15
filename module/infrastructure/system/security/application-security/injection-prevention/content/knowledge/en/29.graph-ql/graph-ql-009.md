# Introspection Policy

## Learning Objectives

After studying this lesson, you will be able to:

- Explain **GraphQL introspection** as the ability to query metadata about the active schema: types, fields, arguments, enums, interfaces, directives, and type relationships.
- Distinguish the meta-fields `__schema`, `__type`, and `__typename`; understand what is actually blocked when a server "disables introspection."
- Define an **introspection policy** by environment, caller identity, role, network scope, and tooling needs; never turn an environment flag into the sole security control.
- Explain why **hiding introspection is not equivalent to authorization** and does not fix exposed fields/resolvers or backend SQL/NoSQL injection.
- Configure or design enforcement via **GraphQL validation rules**, endpoint/gateway policies, and operation registries; understand the limits of raw query text filters.
- Analyze impacts on IDEs, code generation, schema registries, CI, persisted queries, federation/subgraphs, public developer APIs, and GraphQL clients.
- Write tests for `__schema`, `__type`, aliases, fragments, directives, multiple operations, `__typename`, per-principal permissions, and metadata-leaking errors.
- Weigh trade-offs among **discoverability**, **security**, **operability**, **compatibility**, and **developer experience**, and build a clear policy matrix.

This lesson belongs to the **GraphQL** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module explores injection vulnerabilities where untrusted data is interpreted as commands, queries, or execution syntax, spanning SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-aware defenses. In this lesson, GraphQL introspection is a **metadata discovery mechanism**, while the security trust boundaries reside along **query document → GraphQL parser/validator → schema/resolvers → backend**. No additional constraints were specified.

## 1. What Is Introspection in GraphQL?

GraphQL typically lets clients ask the server about the schema it is running. For example, a client can request:

~~~graphql
query InspectRoot {
  __schema {
    queryType {
      name
    }
  }
}
~~~

With a root `Query` type, an illustrative response:

~~~json
{
  "data": {
    "__schema": {
      "queryType": {
        "name": "Query"
      }
    }
  }
}
~~~

This query does not read customer data. It queries **metadata** about the GraphQL schema's root type.

Benefits of introspection include:

- GraphQL IDEs can offer field/argument autocomplete and type checking.
- GraphQL clients can generate type definitions and typed operations.
- Schema diff/validation tools can detect breaking changes.
- Developers can self-explore a public API without external documentation.
- Monitoring or integration tooling can verify the API contract.

However, that same metadata can also reveal **type names, field names, and the data model** to unwanted parties. Organizations therefore must decide **who is permitted to discover which metadata, where, and through which mechanism**.

## 2. The Three Double-Underscore Names Are Not the Same

In GraphQL, distinguish:

| Meta-field | Primary meaning | Scope |
| --- | --- | --- |
| `__schema` | Queries schema overview, type catalog, directives | Schema metadata |
| `__type(name: "...")` | Queries metadata for a named type | Type metadata |
| `__typename` | Returns the runtime GraphQL object type name in a selection | Meta-field for clients/caches/fragments |

Example `__type`:

~~~graphql
query InspectProductType {
  __type(name: "Product") {
    name
    kind
    fields {
      name
    }
  }
}
~~~

Example `__typename`:

~~~graphql
query ProductView($id: ID!) {
  product(id: $id) {
    __typename
    id
    title
  }
}
~~~

`__typename` is vital for **polymorphic results, union/interface fragments, and normalized client caching**. Many rules that "disable schema introspection" block `__schema`/`__type` while still permitting `__typename`; exact behavior depends on library and configuration. **Never assume disabling introspection automatically hides all type names.**

## 3. What Does Introspection Return and Not Return?

An introspection response can describe:

- Object, input, interface, union, enum, and scalar types.
- Field and argument names.
- Input/output types, nullability, and list wrappers.
- Enum values and descriptions.
- Directives, deprecations, and schema-published metadata.
- Root types such as Query, Mutation, and Subscription.

However, standard introspection **does not directly return** database rows, session tokens, or user object contents.

Distinction:

~~~text
Schema metadata:
  type Customer {
    id: ID!
    email: String!
  }

Business data:
  Customer(id="c_1", email="person@example.test")
~~~

Metadata exposure is **API-design-level information disclosure**; the existence of `Customer.email` **does not grant** clients permission to read someone else's email. If a resolver returns an unauthorized email, that is an **authorization failure** whether introspection is on or off.

## 4. Why Do You Need an Introspection Policy?

Organizations operate in very different contexts:

1. **Public developer API**: the public schema is part of the product; introspection may be an actively supported feature.
2. **Internal API**: the schema includes internal-only capabilities; introspection may be restricted to developer/service identities.
3. **Customer-facing private API**: users only need app-provided operations; public schema enumeration may be disabled or restricted.
4. **Staging/QA**: schema checkers, IDEs, and tests need introspection, yet the environment may hold test data or internal paths.
5. **CI/CD or schema registry**: needs the schema contract, which can come from build artifacts **without requiring anonymous production introspection**.
6. **GraphQL gateway/federation**: public schemas, subgraph schemas, and composition metadata each have distinct access paths.

**No single "always disable introspection" rule fits every API.** Policy must reflect your threat model, how public the contract is, caller trust levels, and tooling needs.

## 5. Decision Flowchart

~~~mermaid
flowchart TD
  A["Identify GraphQL endpoint and audience"] --> B{"Is the schema contract intentionally public?"}
  B -->|"Yes"| C["Consider enabling public introspection"]
  B -->|"No"| D{"Is IDE/codegen/runtime discovery needed?"}
  D -->|"No"| E["Deny public introspection"]
  D -->|"Yes"| F["Authorize trusted principals or tooling channel"]
  C --> G["Authorization + cost limits + safe errors"]
  E --> G
  F --> G
  G --> H["Verify gateway/subgraph, cache, tests, and logging"]
~~~

An implementation must answer:

- Who may call `__schema`/`__type`?
- Should an authenticated caller without special privileges get introspection?
- Does the policy vary by endpoint or API product/tier?
- Is the schema exported separately for CI or client codegen?
- Do both gateway and subgraph endpoints need protection?
- If introspection is off, how do IDEs, SDKs, and builds obtain the schema?
- Who owns schema-change reviews?

## 6. Sample Policy Matrix by Audience

| Context | Reference policy | Key controls |
| --- | --- | --- |
| Public documented API | May be enabled | Public fields only, resolver auth, query cost |
| Public app backend | Consider restricting | Never treat schema hiding as access control |
| Admin/internal API | Tooling-authorized principals only | Strong auth and principal scope |
| Staging/test | May enable for dev teams | Prevent staging from leaking production data |
| CI schema tooling | Schema from build artifact/registry | Artifact access control and versioning |
| Federation subgraph | Service-to-service access | Inter-service auth and network isolation |
| Production anonymous | Product decision | Rate limits, safe errors, log privacy |
| Authorized security testing | Dedicated test environment/principal | Documentation and auditing |

This is an **illustrative matrix**, not a replacement for organizational policy. A public product may legitimately keep introspection open; a private backend may block anonymous callers while serving tooling over a dedicated channel.

## 7. How Does Introspection Differ from Authorization?

Suppose a schema contains:

~~~graphql
type Query {
  product(id: ID!): Product
}

type Product {
  id: ID!
  title: String!
  internalCost: Int
}
~~~

If the server disables introspection, clients cannot list fields using `__type`. Yet if `internalCost` remains on the public schema and the resolver lacks permission checks, this request still works:

~~~graphql
query {
  product(id: "p_123") {
    internalCost
  }
}
~~~

Hiding metadata does not remove fields from the schema, does not block resolvers, and **does not replace field/resource authorization**.

Right direction:

1. **Omit internal fields** from the public schema when unnecessary.
2. When a field is intentionally exposed to certain roles, enforce permissions in the resolver/data service.
3. Verify principal, tenant, resource, and action on the backend.
4. Enforce authorization across nested fields, aliases, fragments, and alternate entrypoints.
5. Treat introspection policy as a **discoverability** control, not a primary authorization layer.

## 8. Introspection and Injection Are Distinct Risk Categories

GraphQL introspection **does not execute** SQL, OS commands, or server-side JavaScript by itself. It lets clients read part of the GraphQL schema metadata. Injection bugs happen when resolvers or downstream code turn untrusted arguments into backend syntax.

**Do not do this:**

~~~js
// Wrong: GraphQL argument concatenated into SQL source.
const sql =
  "SELECT * FROM products WHERE id = '" + args.id + "'";
~~~

Right direction:

~~~js
const result = await db.query(
  "SELECT id, title FROM products WHERE tenant_id = $1 AND id = $2",
  [ctx.tenantId, args.id]
);
~~~

Even when introspection is blocked, inputs to `product(id: ...)` must still be validated and parameterized on the backend. Conversely, a public API with introspection enabled can be completely sound if schema, authorization, input handling, and resource controls are designed properly.

**Never use disabling introspection to cover up missing prepared statements, NoSQL operator allowlists, or field-level authorization.**

## 9. Can Introspection Leak Sensitive Field Names?

Yes. If sensitive fields exist in an introspectable schema, metadata can reveal:

~~~graphql
type User {
  id: ID!
  email: String!
  recoveryContact: String
  internalFlag: Boolean
}
~~~

Distinguish clearly:

- **Metadata discovery:** outsiders learn the API has an `internalFlag` field.
- **Data exposure:** a resolver actually returns unauthorized `internalFlag` values.
- **Authorization:** checking whether the caller may read that field on a specific user record.
- **Schema design:** whether that field belonged in the public schema at all.

Disabling introspection **closes one convenient discovery channel**, yet clients can still find field names in public docs, client bundles, error messages, or elsewhere. Never turn "hard to guess names" into a security boundary.

## 10. Do Not Hide the Schema Merely by Hiding GraphiQL/Playground

GraphiQL and similar IDEs are **UIs for consuming a GraphQL API**. Hiding `/graphiql` or disabling an explorer page does not mean the backend stopped serving introspection queries.

Example:

~~~text
GET /graphiql → 404
POST /graphql → still accepts __schema
~~~

When policy forbids introspection for public callers, **enforce it at the server request/GraphQL validation layer**, not merely by removing the IDE UI.

Conversely, if developers need an IDE while introspection is blocked on the main endpoint, provide an **alternative schema source** (registry, authenticated local introspection, SDL artifact), or autocomplete and codegen will break.

## 11. Introspection Fields and Introspection Types

Introspection uses GraphQL internal types such as:

~~~text
__Schema
__Type
__Field
__InputValue
__EnumValue
__Directive
__TypeKind
__DirectiveLocation
~~~

Metadata query example:

~~~graphql
query TypeInfo {
  __type(name: "Product") {
    name
    kind
    description
    fields(includeDeprecated: true) {
      name
      isDeprecated
      deprecationReason
      type {
        kind
        name
      }
    }
  }
}
~~~

Servers emit metadata descriptions from the schema and build tools. **Never put secrets, credentials, API keys, or overly sensitive internal notes inside schema descriptions**, even if introspection is currently restricted; descriptions can end up in artifacts, registries, or developer tooling.

## 12. `__typename` and Client Compatibility

A GraphQL client may request:

~~~graphql
query {
  search(query: "shirt") {
    __typename
    ... on Product {
      id
      title
    }
    ... on Category {
      id
      name
    }
  }
}
~~~

`__typename` tells the client the runtime type of an element inside an interface/union. Many clients also rely on `__typename` for normalized cache keys.

**Policies must specify clearly**:

- Are schema introspection `__schema` and `__type` blocked?
- Is `__typename` allowed? Usually keeping it avoids breaking clients, subject to your threat model.
- Do any special endpoints need to suppress runtime type names?
- Could schema/version changes affect `__typename` and caching?

A rule blocking **every identifier starting with `__`** is a blunt instrument that can break allowed introspection or legitimate `__typename`. Prefer GraphQL validation rules that understand AST and type semantics.

## 13. Fields to Address When Designing Policy

To define scope accurately, do not list only the string `__schema`. Consider:

~~~graphql
query {
  __schema {
    queryType { name }
    mutationType { name }
    subscriptionType { name }
    directives { name }
    types { name kind }
  }
}
~~~

and:

~~~graphql
query {
  __type(name: "Product") {
    name
    fields { name }
  }
}
~~~

A clear introspection policy should specify:

1. Is `__schema` allowed?
2. Is `__type` allowed?
3. Should `__typename` remain allowed?
4. Is **schema visibility** scoped by role, or all-or-nothing?
5. Is an **approved introspection operation** allowed over a tooling channel?
6. Which paths could bypass the validation rule: WebSockets/subscriptions, batch requests, federation subgraphs, internal HTTP, workers?
7. Does CI need deprecation metadata or code generation?

Never assume "partial schema masking" works cleanly out of the box in your GraphQL engine without verifying a concrete implementation and tests.

## 14. Metadata Surface Model

~~~mermaid
flowchart TD
  C["GraphQL clients / tools"] --> G["HTTP/WebSocket GraphQL endpoint"]
  G --> Auth["Trusted identity + access policy"]
  Auth --> Parse["GraphQL parse"]
  Parse --> Val["Schema validation + introspection rule"]
  Val --> Cost["Cost / size / rate limits"]
  Cost --> Exec["Execution / resolver authorization"]
  Exec --> R["Business data or metadata response"]
  Val -. "Forbidden introspection" .-> Deny["Reject before execution"]
  Build["CI schema artifact"] --> Registry["Schema registry / developer docs"]
  Registry --> Tool["Authorized tooling"]
~~~

A sound policy goes beyond a "disabled flag" by specifying:

- **Enforcement point:** where requests are rejected, before execution.
- **Identity source:** verified principal, never self-declared via GraphQL variables.
- **Consistency:** every transport and entrypoint applies the matching policy.
- **Compatibility:** developer tooling has an appropriate schema source.
- **Evidence:** tests prove metadata queries are blocked or allowed per role.

## 15. Base Policy on Risk, Not Folklore

It is incorrect to claim:

> "Introspection must always be disabled in production because enabling it creates a vulnerability."

That conflates **metadata discoverability** with **exploiting a flawed resolver**. For a public GraphQL developer API, enabling introspection may be a core requirement. For private APIs, restricting anonymous introspection reduces unnecessary schema enumeration.

Instead of a blanket dogma, ask:

| Question | Impact on decision |
| --- | --- |
| Is the API a public contract or internal? | Expected level of discoverability |
| Does the schema include internal-only fields? | Review schema exposure first |
| Does client codegen need runtime introspection? | Can use build artifacts/registry |
| Are there trusted service accounts to authorize? | Can allow conditionally |
| Are there gateway and subgraph endpoints? | Must guard multiple access paths |
| Is there an operation registry? | Can shrink the ad-hoc query surface |
| Are cost/rate limits in place? | Prevents costly enumeration |
| Do logs/errors leak the schema? | Control disclosure beyond introspection |

**Foundational takeaway:** An introspection policy is a **schema-metadata read access and operational decision**, never a replacement for authorization or injection prevention in resolvers.

## 16. Proper Enforcement: GraphQL Validation Instead of Regex

An anti-pattern:

~~~js
// UNSAFE POLICY ENFORCEMENT.
if (request.body.query.includes("__schema")) {
  throw new Error("Blocked");
}
~~~

Why avoid `includes`?

- The keyword can appear inside a **string literal, operation name, or comment** without querying metadata.
- GraphQL supports **aliases**, making response keys differ from field names.
- An introspection field can sit inside a **fragment**, not the direct selection.
- Multiple operations can exist in one document; checking only the default operation is insufficient.
- Queries vary in line breaks, formatting, and whitespace; strings do not represent AST semantics.
- A small string blocklist misses `__type` and other introspection paths.
- Another code path may bypass custom middleware.

Use the library's **GraphQL parser + schema-aware validation rule** against the exact document the executor will run. Even when using a framework's built-in toggle to enable/disable introspection per endpoint, test its actual effectiveness.

## 17. `graphql-js`: `NoSchemaIntrospectionCustomRule`

In the `graphql-js` ecosystem, the library provides the `NoSchemaIntrospectionCustomRule` validation rule to restrict schema introspection.

Minimal execution example:

~~~js
const {
  buildSchema,
  parse,
  validate,
  execute,
  specifiedRules,
  NoSchemaIntrospectionCustomRule
} = require("graphql");

const schema = buildSchema(`
  type Query {
    publicMessage: String!
  }
`);

const rootValue = {
  publicMessage: () => "Hello"
};

async function runWithIntrospectionPolicy(source, allowIntrospection) {
  const document = parse(source);

  const rules = allowIntrospection
    ? specifiedRules
    : [...specifiedRules, NoSchemaIntrospectionCustomRule];

  const problems = validate(schema, document, rules);

  if (problems.length > 0) {
    return {
      errors: problems.map(() => ({
        message: "GraphQL document rejected"
      }))
    };
  }

  return execute({schema, document, rootValue});
}
~~~

Notable points:

1. Both `parse` and `validate` run **before `execute`**.
2. Rule selection comes from a **trusted policy decision**, not client arguments or variables.
3. `specifiedRules` contains standard validation rules; the custom rule is appended, **never replacing standard validation**.
4. This rule specifically blocks schema introspection selections; `__typename` typically stays allowed since it returns the runtime type name rather than introspection object types.
5. This snippet **is not a complete HTTP server**: add byte limits, parse-error handling, principal authentication, quotas, error sanitization, and variable/operationName support.

Verify the behavior of your **actual `graphql` package version**, especially if a server framework builds its own validation pipeline.

## 18. Allow/Deny Decisions Must Rely on an Authenticated Principal

Never let clients enable introspection themselves like this:

~~~graphql
query EnableIt($isAdmin: Boolean!) {
  __schema @include(if: $isAdmin) {
    types { name }
  }
}
~~~

Or in the HTTP JSON body:

~~~json
{
  "query": "query { __schema { types { name } } }",
  "allowIntrospection": true
}
~~~

Caller-supplied `isAdmin` and `allowIntrospection` are **data**, not authority. The decision must come from server-built context, e.g.:

~~~js
function mayInspectSchema(principal) {
  return Boolean(
    principal &&
    principal.authenticated === true &&
    principal.scopes instanceof Set &&
    principal.scopes.has("graphql:schema:read")
  );
}
~~~

This is an **illustrative policy predicate**; `principal` must be authenticated and granted scopes by a trusted identity mechanism beforehand. Never trust `X-Role: admin`, `tenantId`, or `scopes` inside GraphQL variables without server verification.

When different principals have different schema visibility, use **schema variants or an access-controlled schema registry** instead of mutating a shared schema object per request.

## 19. `graphql-js`: A More Trustworthy HTTP/Transport Pipeline

The pseudo-adapter below accepts `trustedPrincipal` **from authentication middleware**, never from request JSON:

~~~js
const {
  parse,
  validate,
  execute,
  specifiedRules,
  NoSchemaIntrospectionCustomRule
} = require("graphql");

const MAX_QUERY_BYTES = 32 * 1024;

async function handleGraphQLPayload({
  schema,
  source,
  variables,
  operationName,
  trustedPrincipal,
  contextValue
}) {
  if (typeof source !== "string" ||
      Buffer.byteLength(source, "utf8") > MAX_QUERY_BYTES) {
    return {errors: [{message: "Invalid GraphQL document"}]};
  }

  let document;
  try {
    document = parse(source);
  } catch {
    return {errors: [{message: "Invalid GraphQL document"}]};
  }

  const allowIntrospection = mayInspectSchema(trustedPrincipal);
  const rules = allowIntrospection
    ? specifiedRules
    : [...specifiedRules, NoSchemaIntrospectionCustomRule];

  const errors = validate(schema, document, rules);
  if (errors.length) {
    // Production needs proper error formatting/codes.
    return {errors: [{message: "GraphQL request rejected"}]};
  }

  // Cost/depth/rate policies are still needed here before execution.
  // Never pass caller-supplied role/tenant as authority.
  return execute({
    schema,
    document,
    variableValues: variables,
    operationName,
    contextValue
  });
}
~~~

**Intentionally omitted pieces**:

- Real authentication/authorization, HTTP GET/POST, CSRF/CORS policies.
- Batching, subscriptions/WebSockets, persisted operation handling.
- Query cost, nesting/aliases, timeouts, concurrency, and cancellation.
- Safe exception and GraphQL execution error masking.
- Resource/field authorization inside resolvers.

Most importantly: **never call `execute()` after validation reports introspection is denied**. If any code path invokes the executor directly and skips validation, policy can be bypassed on that path.

## 20. Apollo Server: Context-Specific Introspection Configuration

For Apollo Server versions supporting the `introspection` option, a static endpoint example:

~~~js
const {ApolloServer} = require("@apollo/server");

const server = new ApolloServer({
  typeDefs,
  resolvers,
  introspection: false
});
~~~

This is a **configuration illustration**, not a standalone runnable app; `typeDefs`, `resolvers`, auth middleware, and server bootstrap must be wired in. Depending on the Apollo Server version, default introspection behavior can vary across environments.

Items to review:

1. Is `introspection: false` actually active on the deployed server/process/endpoint?
2. What does it mean if an IDE still renders? UI availability is distinct from schema introspection.
3. Is there a gateway or secondary endpoint missing the same config?
4. If an internal IDE is needed, is there a schema registry, build artifact, or **authenticated dedicated route**?
5. Does validation/error behavior still allow `__typename`?
6. Does the environment-based toggle match real product requirements and trust boundaries?

Never turn `NODE_ENV` into an identity mechanism. For role-based policies, use an officially supported, tested per-request mechanism; never mutate shared global config while concurrent requests are running.

## 21. Environment-Based Policies: Useful, Yet Insufficient

A common setting:

~~~js
const introspection = process.env.NODE_ENV !== "production";
~~~

This helps when a product **deliberately decides** not to expose metadata in production. However:

- Staging may still be internet-reachable.
- Production may require public introspection per API contract.
- Environment variables can be misconfigured or overridden during deployment.
- Multiple deployments, canaries, gateways, and subgraphs may drift out of sync.
- A developer principal might need schema access in production for codegen/debugging.
- Tests should probe the actual endpoint rather than merely reading env vars.

Recommendation: express policies with **explicit configuration and deployment tests**, e.g., `schemaDiscoveryMode: "PUBLIC" | "AUTHORIZED" | "DISABLED"` alongside matching scope/endpoint rules. This config is operator-managed policy data, never accepted from a GraphQL request.

## 22. Role-Based Policy: Avoid a Shared Mutable Toggle

A dangerous correctness bug:

~~~js
// DO NOT DO THIS: mutating a global setting per request.
app.post("/graphql", async (req, res) => {
  server.introspection = req.user?.isAdmin === true;
  // Race condition across concurrent user requests.
});
~~~

Under concurrent traffic, one caller flips the shared config and affects another caller.

Right direction:

- Derive role/scope from **trusted request context**.
- Choose validation rules per document/request.
- Or deploy **separate endpoints/schema visibility** for tooling versus clients.
- Never mutate shared schema/server instances per user.
- Properly scope query planning and schema metadata caches.
- Test concurrent requests from authorized and unauthorized users.

**Role-based introspection** is a per-request boundary policy, not a global variable toggled dynamically.

## 23. Why Blocking Top-Level `__schema` Alone Is Insufficient

Documents can use aliases:

~~~graphql
query {
  catalog: __schema {
    queryType { name }
  }
}
~~~

Or type introspection:

~~~graphql
query {
  detail: __type(name: "Product") {
    fields { name }
  }
}
~~~

Checking `response.data.__schema` misses the alias (`catalog`), and blocklisting only `__schema` misses `__type`.

Instead of scanning response keys, block in the **validation/execution pipeline** using knowledge of **field definitions**. Note that `__schema` and `__type` are root Query meta-fields in GraphQL introspection; they are not arbitrary strings appearing inside variables or descriptions.

## 24. Can Fragments Contain Introspection Selections?

GraphQL query shapes can pull selections through fragments. Here is a normal field example:

~~~graphql
fragment PublicFields on Product {
  id
  title
}

query {
  product(id: "p_123") {
    ...PublicFields
  }
}
~~~

A complex introspection query can also use **fragments on introspection types**, for example:

~~~graphql
fragment TypeBasics on __Type {
  kind
  name
}

query {
  __type(name: "Product") {
    ...TypeBasics
  }
}
~~~

If a policy inspects only **certain root field names** or relies on text patterns, it can miss fragment shapes and aliases.

Proper GraphQL validation rules operate on the **document AST** using visitors and type info, detecting introspection selections semantically. Fragments grant no new permissions, yet affect how security analyzers traverse documents.

## 25. Multiple Operations in One Document

A GraphQL document can contain:

~~~graphql
query PublicMessage {
  publicMessage
}

query InspectSchema {
  __schema {
    queryType { name }
  }
}
~~~

Clients use `operationName` to pick which operation executes when a document contains multiple operations. Clarify policy:

- Does the introspection validation rule apply to the **entire document** or only the chosen operation?
- Should a document containing an unexecuted introspection operation be rejected?
- Does the operation registry hash the entire document or a single operation?
- Do HTTP batching or persisted query caches alter how the policy runs?
- Is there any `execute()` path bypassing parse/validate because "it was already cached"?

A strict, easy-to-audit policy **rejects any document containing introspection selections for unauthorized callers**, even if another operation is selected. Test real framework behavior and align with operation allowlisting if used.

## 26. Directives: Do Not Treat `@skip` as Permission

A query:

~~~graphql
query InspectSometimes($inspect: Boolean!) {
  __schema @include(if: $inspect) {
    queryType { name }
  }
}
~~~

If the caller lacks introspection permission, do not admit the document merely because `inspect=false` on one call—the client can flip the variable next time. In **schema introspection validation rules**, field access is blocked by **document structure**, independent of client-controlled boolean conditions.

Similarly:

~~~graphql
query {
  __schema @skip(if: true) {
    queryType { name }
  }
}
~~~

Under a default-deny policy, treat this as **containing an introspection selection** even though the directive would skip execution in that run.

Real clients may legitimately use conditional fragments for business fields; that valid behavior is distinct from permission to read schema metadata.

## 27. Operation Allowlists Are Not the Same as Disabling Introspection

An **operation allowlist** (permitting only approved GraphQL documents/operation IDs) prevents anonymous clients from sending arbitrary introspection queries if the registry excludes them.

Keep the mechanisms distinct:

| Mechanism | Function |
| --- | --- |
| Introspection validation rule | Rejects schema introspection selections |
| Approved operation registry | Accepts only approved documents |
| Automatic persisted queries (APQ) | Hash-based cache/transport optimization in many implementations |
| Field-level authorization | Checks whether user may read/edit fields/records |
| Query complexity limits | Bounds execution cost |
| Authentication | Verifies caller identity |
| Schema registry/artifacts | Provides schemas to tooling outside the runtime API |

**APQ is not an operation allowlist.** If the server lets clients submit an unknown GraphQL document to register a new hash, callers can still send ad-hoc introspection queries via APQ.

For an approved operation registry, reject **unknown documents/hash registrations** and ensure the exact same policy covers all request transports.

## 28. Query Size, Depth, Complexity, and Introspection

A large schema can yield sizable introspection responses. Even when policy permits introspection, still enforce:

- Max request bytes and operations/requests per batch.
- GraphQL query depth and complexity/cost.
- Rate limits for anonymous and authenticated roles.
- Timeouts, memory limits, and response size limits.
- HTTP body/parser quotas and concurrency constraints.
- Controls for alias amplification, fragments, and nested selections.
- Appropriate metadata response caching per endpoint/principal/schema version.
- Prevent schema enumeration from consuming unbounded resources.

An introspection query can be schema-valid yet resource-intensive. **Allowing metadata discovery never means dropping operational limits.**

## 29. Introspection and Persisted Schema Artifacts

If runtime introspection is disabled for public clients while tooling still needs schemas, adopt a **schema artifact** workflow:

~~~text
CI builds application schema
   ↓
Generate validated SDL artifact / schema snapshot
   ↓
Security review + versioning
   ↓
Publish to access-controlled schema registry
   ↓
Developer CLI / codegen / IDE fetches schema from registry
   ↓
Client build generates typed operations
~~~

Principles:

- Restrict registry access by team/product, avoiding accidental public buckets.
- Ensure schema artifacts contain no secrets in descriptions or directives.
- Track versions, checksums, provenance, and breaking changes.
- Verify client builds use schema snapshots matching production versions.
- Do not depend on anonymous clients calling `__schema` in production during CI.
- Have release pipelines handle federated/composed schemas and subgraph SDL where used.

**Disabling introspection does not mean banning schema tooling**; separate **developer schema distribution** from **runtime public query execution**.

## 30. Federation: Blocking Standard Introspection Is Not Enough

A federated GraphQL architecture can look like:

~~~text
Internet client
   ↓
Public GraphQL gateway/router
   ├── Accounts subgraph
   ├── Products subgraph
   └── Orders subgraph
~~~

Multiple schema views exist:

- **Public composed schema** queryable by clients.
- **Subgraph schemas** used for service-to-service composition.
- **Federation metadata** such as entity keys, directives, or service SDL.
- **Schema artifacts** from CI/builds or registries.

For example, some Apollo Federation subgraph versions expose an internal field like:

~~~graphql
query {
  _service {
    sdl
  }
}
~~~

This is **not** a standard `__schema`/`__type` meta-field. Therefore a validation rule blocking only standard schema introspection **does not protect `_service { sdl }`**, if that endpoint remains publicly reachable.

Defenses:

1. Never expose subgraph endpoints directly to the internet unless intentionally designed to be public.
2. Enforce service authentication, mTLS, and network policies.
3. Restrict composition-only federation fields to trusted callers.
4. Enforce authorization in subgraph resolvers even when the gateway checks some permissions.
5. When disabling introspection on the public gateway, audit subgraphs for alternate metadata disclosure paths.
6. Ensure schema registries and build artifacts are not distributed to the wrong audience.

**An introspection policy must cover metadata discovery mechanisms beyond `__schema`**, without writing naive field-name denylists ignorant of federation.

## 31. Public Schemas and Internal Schemas Are Different Products

An organization may back two APIs with the same data:

~~~graphql
# Public API
type Product {
  id: ID!
  title: String!
  price: Int!
}

# Internal API
type InternalProduct {
  id: ID!
  title: String!
  price: Int!
  supplierCost: Int!
  internalMemo: String
}
~~~

If a server runs **one schema with all fields** and hides docs by role, it must still enforce field authorization on every path.

Architectural options:

- Deploy a minimal public schema on the public endpoint.
- Deploy a separate internal schema behind strong authentication.
- Or generate schema variants from one source, versioning and contract-testing each variant.
- If role-dependent introspection on one endpoint is needed, use framework-supported tooling rather than mutating a shared schema object per request.
- Document which changes belong in public docs/SDKs.

**Minimizing the public schema** is clearer than trying to hide internal fields solely via introspection policies.

## 32. Validation Errors Can Leak Field Names

A server may reject an unknown field with a message like:

~~~text
Cannot query field "prce" on type "Product".
Did you mean "price"?
~~~

"Did you mean…" suggestions help developers, yet can also help callers **infer field names** when introspection is disabled.

Policy questions:

- Should public APIs return full validation errors to assist developers?
- Should internal APIs return generic errors to unauthorized callers?
- Do field errors, stack traces, debug extensions, or loggers leak the schema?
- Will suppressing hints break legitimate client debugging?

In production, format errors by trust level/endpoint, omit sensitive backend info, and turn off debug traces. **Never use error masking instead of field authorization**; sensitive fields must stay protected even when a client guesses their exact name.

Conversely, do not return identical generic messages everywhere if it breaks client contracts without genuine security value. Aim for a **consistent disclosure policy**.

## 33. Metadata Can Also Leak Elsewhere

Even when `__schema` and `__type` are blocked:

- Client-side JavaScript bundles may embed GraphQL operation documents.
- Public docs and SDKs publish GraphQL type names.
- Error suggestions can reveal field names.
- Schema registries or storage buckets may be misconfigured as public.
- Federation composition endpoints may serve SDL.
- Another dev IDE/GraphiQL endpoint may still have introspection enabled.
- Source maps or debug extensions may expose type/field names.
- Caches/CDNs may retain introspection responses from another session.

This does not mean you must stop anyone from ever learning schema names at all costs. It proves **schema-name secrecy is not a reliable authorization boundary**.

The main risk for sensitive fields remains **being exposed and resolved without proper authorization**. Fixing schemas, field resolvers, and backend permissions matters far more than making names harder to guess.

## 34. HTTP Methods, WebSockets, and Query Batching

A GraphQL service might support:

~~~text
POST /graphql
GET  /graphql?query=...
WebSocket /graphql
Batch of GraphQL operations
Persisted operation ID / hash
Internal subgraph/gateway forwarding
~~~

If policy lives in middleware running only on `POST /graphql`, other routes can accidentally bypass it.

For each transport:

1. Authenticate the principal before choosing the introspection policy.
2. Enforce the GraphQL parser/validation or operation registry consistently.
3. Distinguish GET requests, caching, and CSRF/security policies by operation type.
4. Check every entry in a batch, not only the first item.
5. If WebSockets support subscriptions or operation execution, enforce policy on each operation/message.
6. With persisted documents, still enforce permissions and cost per principal and variables.
7. For subgraph calls, know exactly which metadata queries routers/registries require.
8. Never let healthcheck/debug endpoints expose full schemas outside policy.

**One rejected POST test does not prove the entire GraphQL surface restricts introspection.**

## 35. Caching Schema Metadata Requires Audience Checks

Introspection responses are largely **user-independent** when schemas are public and static. However, with role-based schema visibility or internal endpoints:

- Metadata responses can differ across principals.
- Cache keys built solely from URL/query string can cause cross-role disclosure.
- CDNs/shared caches must never publicize internal schema snapshots.
- `Authorization`/identity headers must never be ignored when caching sensitive metadata.
- Reading cached operations/query plans must not skip per-request auth.
- During schema rollouts, cache invalidation must prevent version/client compatibility bugs.

Options:

~~~text
Public schema + public introspection:
  cache may key on schema version and public contract.

Authorized schema introspection:
  private cache / no-store or cache partitioned by audience and permissions.

Internal schema artifact:
  registry access control + versioned immutable artifacts.
~~~

Not every introspection response must default to `no-store`; decide based on **metadata sensitivity and cache isolation**. Never use shared caches without partitioning by principal when responses depend on permissions.

## 36. Introspection, Query Complexity, and Operational Metrics

To confirm policies work in practice, collect bounded metadata telemetry:

- Operation ID/name or approved persisted hash.
- Caller category: anonymous, user, internal tooling account.
- Count of attempted introspection queries.
- Allowed vs. denied counts per endpoint/environment.
- Request size, depth, complexity, and response size.
- Rate-limit and cost-limit rejections.
- Schema version served to tooling.
- Access violations against subgraphs or schema registries.

Avoid:

- Logging raw `Authorization` headers, API keys, or session tokens.
- Logging full variables containing PII to "catch introspection."
- Emitting full schema SDL in public exception/crash reports.
- Claiming "zero introspection traffic" from a dashboard watching only one transport.

Monitoring detects policy drift, yet **logs/telemetry do not replace enforcement and negative tests**.

## 37. Unit Tests for the `graphql-js` Validation Rule

For `runWithIntrospectionPolicy` from Section 17, test directly:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("introspection is blocked when policy denies", async () => {
  const result = await runWithIntrospectionPolicy(`
    query {
      __schema {
        queryType { name }
      }
    }
  `, false);

  assert.ok(result.errors?.length);
  assert.equal(result.data, undefined);
});

test("__type is also blocked", async () => {
  const result = await runWithIntrospectionPolicy(`
    query {
      __type(name: "Query") {
        name
        fields { name }
      }
    }
  `, false);

  assert.ok(result.errors?.length);
});

test("alias does not bypass policy", async () => {
  const result = await runWithIntrospectionPolicy(`
    query {
      catalog: __schema {
        queryType { name }
      }
    }
  `, false);

  assert.ok(result.errors?.length);
});

test("fragment on __Type does not bypass policy", async () => {
  const result = await runWithIntrospectionPolicy(`
    fragment Basics on __Type {
      name
      kind
    }

    query {
      __type(name: "Query") {
        ...Basics
      }
    }
  `, false);

  assert.ok(result.errors?.length);
});

test("introspection is allowed when policy permits", async () => {
  const result = await runWithIntrospectionPolicy(`
    query {
      __schema {
        queryType { name }
      }
    }
  `, true);

  assert.equal(result.errors, undefined);
  assert.equal(result.data.__schema.queryType.name, "Query");
});
~~~

These are unit tests of **GraphQL validation**, not HTTP authentication/authorization tests. Run them only in controlled environments; no dangerous payloads or real data queries are needed.

## 38. Testing `__typename`, Normal Queries, and Directive Behavior

Ensure the policy does not break valid queries:

~~~js
test("business field query still works", async () => {
  const result = await runWithIntrospectionPolicy(`
    query {
      publicMessage
    }
  `, false);

  assert.equal(result.errors, undefined);
  assert.equal(result.data.publicMessage, "Hello");
});

test("__typename is allowed per rule in example", async () => {
  const result = await runWithIntrospectionPolicy(`
    query {
      __typename
    }
  `, false);

  assert.equal(result.errors, undefined);
  assert.equal(result.data.__typename, "Query");
});

test("client directive cannot unlock introspection", async () => {
  const result = await runWithIntrospectionPolicy(`
    query {
      __schema @skip(if: true) {
        queryType { name }
      }
    }
  `, false);

  assert.ok(result.errors?.length);
});

test("document with introspection in another operation is blocked", async () => {
  const result = await runWithIntrospectionPolicy(`
    query Public {
      publicMessage
    }

    query HiddenSchema {
      __schema { queryType { name } }
    }
  `, false);

  assert.ok(result.errors?.length);
});
~~~

The `__typename` test reflects **desired behavior for this example's rule and version**, not a requirement for every system to permit it. If your organization wants to block runtime typenames too, define a different policy and test while assessing the impact on clients relying on fragments and caches.

For per-principal policies, test **the same document** across callers with and without the scope, including concurrent requests to catch global mutable config bugs.

## 39. Integration Tests: Policy on Real Endpoints

An end-to-end test suite should cover:

1. Public anonymous `__schema` call: blocked when policy requires.
2. Public anonymous `__type` call: blocked similarly.
3. Alias change: `x: __schema` does not alter denial.
4. Fragments on introspection types: no bypass.
5. `@skip` and `@include`: create no permission exceptions.
6. `__typename`: behaves per policy without breaking client caches.
7. Normal business queries: still succeed for valid data/roles.
8. Tooling principal with approved scope: accesses the right schema when policy permits.
9. Authenticated user without scope: cannot access internal metadata.
10. GET and POST share identical policy semantics if both are supported.
11. Batch operations: introspection never slips through because only the first element was checked.
12. WebSocket/`graphql-ws`: operation policy applies if an execution path exists.
13. Persisted operations: ad-hoc queries cannot be registered when an approved allowlist is active.
14. Schema registry/artifacts: access controlled per team/version.
15. Federation gateway/subgraphs: `_service.sdl` not exposed outside service trust.
16. Cache: internal schema responses never served to public callers.
17. Errors: no schema details, SQL stacks, or secrets leaked beyond policy.
18. Rate/depth/cost: huge metadata queries rejected per budget.
19. Rollout: staging/canary/production reflect intended policies.
20. Library/framework upgrades: regression tests verify rule and validation order.

**Testing against the real endpoint** is essential: a passing unit test on a helper function can be bypassed if runtime middleware differs, transports vary, or a gateway routes to an unconfigured server.

## 40. Introspection Policy Test Matrix

| Boundary | Scenario | Expected |
| --- | --- | --- |
| `__schema` | Unauthorized caller | Denied when policy requires |
| `__type` | Unauthorized caller | Denied |
| `__typename` | Valid client | Works per defined policy |
| Alias | `catalog: __schema` | No bypass |
| Fragment | Introspection inside fragment spread | No bypass |
| Inline fragment | Selection inside type condition | Consistent validation policy |
| Directive | `@skip(if:true)` | Does not alter permissions |
| Variables | Client sends `allowIntrospection=true` | Untrusted |
| Multi-operation | Another operation contains introspection | Enforced per full-document/selection policy |
| Anonymous | Public endpoint | Matches configured mode |
| Authenticated | Regular user | Does not automatically get tooling scope |
| Tooling principal | Valid scope | Sees only approved schema |
| Role concurrency | Admin and guest send concurrently | No policy bleed |
| GraphiQL | IDE hidden | Backend still enforces introspection |
| GET/POST | Both methods if enabled | No bypass path |
| WebSocket | Subscription/execute path | Policy still applies |
| Batch | Multiple operations | Every entry checked |
| APQ | Ad-hoc query can register | Not confused with operation allowlist |
| Registry | Approved operation hash | Permissions/variables still checked |
| Federation | `_service { sdl }` | Protected via service trust |
| Subgraph | Direct endpoint call | Does not bypass gateway |
| Error hints | Unknown field suggestions | Disclosed per policy |
| CI artifacts | Schema snapshot | Versioned with access control |
| Cache | Internal schema response | No leak to public callers |
| Cost | Massive introspection query | Limits trigger |
| Nested data | Sensitive business fields | Auth independent of introspection |
| Injection | SQL/NoSQL resolvers | Safe query construction |
| Rollout | Differently configured environments | Confirmed by contract tests |

## 41. Common Anti-Patterns

| Anti-pattern | Why it is dangerous or insufficient |
| --- | --- |
| "Disabling introspection secures GraphQL" | Does not replace resolver authorization or SQL safety |
| Only removing GraphiQL UI | `/graphql` may still accept metadata queries |
| `query.includes("__schema")` | Regex/substrings do not understand GraphQL AST |
| Blocking only `__schema` | Misses `__type` or other metadata paths |
| Blocking all `__`-prefixed fields | Can break legitimate `__typename` |
| Trusting `allowIntrospection` from body | Client self-declares privilege |
| Trusting raw `X-Role` from request | Unverified identity |
| Mutating shared schema/server config per request | Race conditions and policy leaks |
| Relying solely on `NODE_ENV` | Ignores caller identity and deployment topology |
| Letting APQ auto-register queries and calling it an allowlist | Does not enforce an approved registry |
| Checking only the first operation | Batch/multi-operation bypass risk |
| Skipping validation for cached documents | Fails to enforce request-specific policy |
| Protecting only gateway, forgetting subgraphs | Exposes federation schemas |
| Blocking standard introspection while leaving `_service.sdl` public | Metadata disclosure outside the rule |
| Unbounded query cost/aliases | DoS/resource exhaustion |
| Error messages revealing rich metadata | Leaks internal schema names |
| Caching metadata responses by shared URL | Cross-principal disclosure |
| Putting secrets into schema descriptions | Leaks via docs, registries, and artifacts |
| Turning off introspection, breaking IDEs, then re-enabling openly | Lacks a tooling schema-delivery design |
| No negative integration tests | No proof the rule runs on real transports |

## 42. Self-Analysis Scenarios

**A — An internal API enables introspection for anonymous users.** The schema holds many internal types.

*Analysis:* Assess API contract, audience, metadata exposure, and resolver permissions. Consider restricting anonymous introspection; **never treat disabling it as replacing permissions**.

**B — A product exposes `internalCost` on the public schema.** The team disables introspection and concludes outsiders cannot read the field.

*Analysis:* Incorrect. Clients who know the field name can still query it. Remove the field from the public schema or enforce field authorization.

**C — Only GraphiQL is hidden.** Backend `/graphql` still accepts `__schema`.

*Analysis:* Disabling the IDE UI differs from a GraphQL validation rule. Enforce on the server.

**D — Filtering via substring.** A query with `"__schema"` inside a literal argument gets falsely rejected.

*Analysis:* False positive. Use an AST/schema-aware parser and validation.

**E — Client cache relies on `__typename`.** The team blocks all `__`-prefixed fields.

*Analysis:* Breaks clients. Distinguish schema introspection metadata from runtime typename, and test compatibility policy.

**F — Tooling principal needs codegen in production.** Anonymous users are barred from introspection.

*Analysis:* Grant schema-read permission to a trusted principal or serve a schema registry/build artifact rather than enabling public introspection.

**G — APQ cache auto-accepts new queries.** The team claims persisted queries stop schema enumeration.

*Analysis:* If callers can register new documents, that is not an approved operation allowlist. Enforce a real registry.

**H — Gateway blocks introspection, subgraph leaves `_service.sdl` open.**

*Analysis:* Federation metadata leaks through another route. Protect service endpoints and registries.

**I — GraphQL caller sends `allowIntrospection=true`.**

*Analysis:* Client data must never dictate policy. Permissions come from trusted identity/scopes.

**J — Staging enables introspection with production-like data.**

*Analysis:* Never assume staging is private. Enforce network/auth policies, use synthetic test data, and check disclosure.

**K — Request has 200 aliases, each reading heavy metadata.**

*Analysis:* Even when introspection is allowed, enforce cost, depth, rate, and response-size limits.

**L — Error formatter leaks field suggestions when introspection is off.**

*Analysis:* Metadata discovery still happens via validation hints. Configure an appropriate error-disclosure policy, though fixing missing authorization in resolvers remains paramount.

## 43. Implementation and Code Review Checklist

- [ ] Written **introspection policy** exists per endpoint, environment, and audience.
- [ ] Public schemas and internal/subgraph schemas are clearly separated.
- [ ] Introspection discovery is never conflated with authorization.
- [ ] Schemas expose only necessary fields; sensitive ones enforce permissions in resolvers.
- [ ] `__schema` and `__type` are allowed/denied per policy.
- [ ] `__typename` is handled explicitly to avoid breaking client fragments/caches.
- [ ] GraphQL parser and schema-aware validation are used instead of raw regex/substrings.
- [ ] Each request derives identity/scope from a trusted source.
- [ ] Roles, tenants, and flags in variables or unverified raw headers are never trusted.
- [ ] Global schema/server introspection config is never mutated per request.
- [ ] GET, POST, WebSocket, and batch transports enforce matching policies.
- [ ] Multiple operations, aliases, fragments, and directives have negative tests.
- [ ] GraphiQL/Playground visibility is never treated as a security control.
- [ ] When public introspection is off, tooling gets schemas from registries/artifacts or authenticated channels.
- [ ] CI/codegen/schema diffs enforce versioning, provenance, and access control.
- [ ] Operation registries genuinely reject ad-hoc documents if policy requires.
- [ ] APQ caches are never confused with approved operation allowlisting.
- [ ] Federation gateway/subgraph metadata paths enforce auth and network isolation.
- [ ] `_service.sdl` or framework-specific metadata fields are checked.
- [ ] Schema descriptions/docs contain no secrets or overly sensitive metadata.
- [ ] Validation/error hints follow disclosure policy and never expose internal stacks/SQL.
- [ ] Query bytes, depth, aliases, complexity, response sizes, and rates are bounded.
- [ ] Schema metadata caches partition by audience/permission where needed.
- [ ] Backend resolvers still enforce SQL binding, NoSQL allowlists, and tenant/resource checks.
- [ ] Unit tests cover the validation rule and integration tests hit the real endpoint.
- [ ] Concurrent callers with differing introspection rights are tested.
- [ ] Regression tests run after framework, schema, gateway, or deployment policy changes.
- [ ] Allow/deny metrics and policy drift are monitored without logging secrets.

## 44. Rollout Process for Policy Changes

When an organization changes introspection behavior, follow this sequence:

1. **Survey consumers:** GraphQL clients, IDEs, code generators, CI, monitoring, federation, and internal scripts.
2. **Classify metadata:** public docs, internal types, subgraph composition, sensitive descriptions.
3. **Select mode:** public, authorized, or disabled per endpoint.
4. **Select enforcement point:** GraphQL validation rule, operation registry, or auth gateway; ensure zero bypass paths.
5. **Design alternative tooling channels:** schema registry/SDL artifacts or authenticated introspection if needed.
6. **Verify client compatibility:** especially `__typename`, persisted operations, and schema snapshot versions.
7. **Audit resolver permissions:** never assume turning off introspection fixes exposed internal fields.
8. **Enforce cost limits:** request bytes, depth, aliases, budgets, rates.
9. **Run negative/positive tests:** across principals, transports, fragments, and gateway/subgraphs.
10. **Canary and observe:** monitor validation error rates, build failures, IDE/codegen issues, and metadata requests.
11. **Roll out with a rollback path:** record policy versions and deployment configurations.
12. **Re-evaluate periodically:** whenever adding types, subgraphs, tooling, or client SDKs.

**Do not disable hastily in production only to discover CI/codegen broke and reopen it unconditionally.** Good policies include controlled schema delivery.

## 45. Key Takeaways

- **GraphQL introspection** discovers **schema metadata**, not business data directly. The two main meta-fields are `__schema` and `__type`; `__typename` serves different client/runtime needs and should be evaluated separately.
- **Introspection policy depends on audience and use case.** Public developer APIs may intentionally enable it; private backends may restrict it or permit authenticated tooling principals.
- **Disabling introspection is not access control.** Resolvers must verify principal, tenant, resource, and field; schemas should be minimized.
- **Never block via raw string search.** Use a GraphQL parser and schema validation rules or framework equivalents, and test aliases, fragments, directives, and multi-operation documents.
- **Apollo/`graphql-js` settings must be verified on real transports**, not merely via environment flags or hiding GraphiQL UIs.
- **Operation allowlists differ from Automatic Persisted Queries.** Hash caches do not prevent ad-hoc introspection if clients can still register new documents.
- **Federation metadata, errors, schema artifacts, and caches** are other discovery channels beyond standard introspection.
- **Allowing introspection still needs cost/rate limits**, while disabling introspection still requires safe SQL/NoSQL APIs, authorization, and contextual output protection.
- The durable approach is **minimal schema + caller-appropriate policy + AST/server enforcement + appropriate tooling path + end-to-end regression tests**.
