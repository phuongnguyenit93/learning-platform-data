# GraphQL Query Complexity: Measuring and Bounding Query Execution Cost

## Learning Objectives

After this lesson, the learner will be able to:

1. Explain what **GraphQL query complexity** is and why a schema-valid operation can still cause **denial of service (DoS)**.
2. Distinguish **query depth**, **breadth**, **field count**, **aliases**, **fragments**, **pagination**, **list cardinality**, **resolver fan-out**, and **actual resource cost**.
3. Design a cost model using **field weights + list multipliers**, instead of merely counting characters or fields in the document.
4. Understand how to use the **AST, schema, coerced variables, fragments, directives, and operation selection** to estimate cost before execution.
5. Enforce limits across multiple layers: HTTP body, parse/validate, complexity score, pagination, database, resolvers, time, memory, concurrency, and returned results.
6. Apply DataLoader, batching, projection, authorization, and tenant-scoped queries to reduce N+1 without leaking data.
7. Evaluate persisted operations, federated GraphQL, subscriptions, and incremental delivery under real threat models.
8. Build a test matrix, telemetry, and handling procedures for overly complex queries without turning errors or timeouts into **fail-open** paths.
9. Distinguish **resource exhaustion**, **GraphQL input abuse**, and **injection at downstream sinks**: query complexity guards do not replace SQL parameterization, object authorization, or output encoding.

## 1. What Is GraphQL Query Complexity?

GraphQL lets clients select the fields and relationships they need in a single **operation**. This is the strength of the API: clients do not need a separate endpoint for every response shape.

Example:

```graphql
query MyProfile {
  me {
    id
    displayName
    orders(first: 5) {
      nodes {
        id
        status
      }
    }
  }
}
```

This query may be valid and cheap. Yet if the schema allows nesting multiple list relationships, a query that is **syntactically valid, type-correct, and authenticated** can trigger huge numbers of records, database queries, or upstream calls.

**Query complexity** is a way to model and estimate the work a GraphQL operation may cause before or during execution. Typically, the server assigns weights to fields, multiplies by list element counts, and sums the cost of child selections.

A **complexity score** is only an *estimate under the application's model*. It does not equate directly to CPU milliseconds, database query counts, or real infrastructure spend. Therefore, query complexity limits must pair with **runtime quotas and telemetry**.

**Within the injection prevention module:** this is a surface where client data—specifically the **GraphQL operation document and variables**—is interpreted by the parser/engine into an execution plan. Client control over the shape and size of that execution plan must be bounded. However, **query complexity attacks are not necessarily injection in the sense of inserting syntax into SQL/shell**; they typically fall under **algorithmic complexity/resource exhaustion**.

## 2. Where the Complexity Guard Sits in the Request Lifecycle

A GraphQL HTTP request may contain:

```json
{
  "query": "query($first:Int!){ products(first:$first){ nodes { id name } } }",
  "variables": {
    "first": 20
  },
  "operationName": null
}
```

A sound control pipeline:

```mermaid
flowchart TD
    A["HTTP request / persisted operation ID"] --> B["Body/query-size & authn/rate limits"]
    B --> C["Parse GraphQL document into AST"]
    C --> D["GraphQL schema validation"]
    D --> E["Select operation and coerce variables"]
    E --> F["Depth / aliases / list / complexity analysis"]
    F --> G{"Within policy budget?"}
    G -- "No" --> X["Reject with stable error code"]
    G -- "Yes" --> H["Authorize operation/object/field"]
    H --> I["Execute resolvers with DB/CPU/time quotas"]
    I --> J["Limit result + serialize output"]
    J --> K["Telemetry + audit"]
```

Real implementations may execute some validation or authorization steps in parallel or at different stages. Still, ensure:

- **No side-effecting resolver runs** before deciding whether the operation is allowed to execute.
- Complexity calculation uses **schema + AST + argument/variable values normalized per GraphQL semantics**.
- HTTP body limits and parser/validation safeguards run **before resource-intensive analysis**.
- Query complexity guards **never replace** resolver-level authorization and database/upstream cost controls.

Never let the client supply `estimatedCost` and trust it. Scores are computed by the **server** under authoritative policy.

## 3. Threat Model: Who Controls Cost?

A normal client can choose:

- **Fields:** names of fields exposed by the schema.
- **Selection nesting:** nested relationships.
- **Aliases:** invoking a field under multiple response keys.
- **Fragments:** reusing selection sets, potentially spread many times.
- **Arguments/variables:** pagination limits, sorts, filters, search terms.
- **Operation choice:** `operationName` when the document defines multiple operations.
- **Transport behavior:** concurrent requests, retries, HTTP batching if supported.
- **Subscriptions:** active subscription count, event frequency, fan-out.

Attackers do not need to access "forbidden" fields to spike load; they can simply pick public yet **expensive** fields. A query with just a few fields whose resolver triggers an org-wide analytics service can cost far more than one with many simple scalar fields.

Untrusted sources can also include **query templates saved in a database**, dashboards configured by a tenant admin, API gateways, automations, test runners, or downstream services. The fact that an operation was saved as a persisted query does not prove its cost still fits the current schema and deployment.

### Common impacts

| Impact | Manifestation |
| --- | --- |
| CPU exhaustion | Parsing, validating, query planning, or heavy resolver processing |
| Database overload | N+1 queries, full scans, heavy joins, counts/sorts |
| Memory exhaustion | Materializing large lists/object graphs, response buffering |
| Network amplification | Resolvers fanning out to many upstream services |
| Cache stampede | One query forcing mass cache misses |
| Increased latency | Legitimate requests stalled |
| Cross-tenant resource abuse | One tenant exhausting shared service quotas |
| Cost explosion | DB, search, third-party API, and egress bills |
| Partial-result risk | Timeouts/errors causing clients or retries to amplify load |

**Never assume the deepest query is the riskiest.** What matters is the actual work generated by the schema and resolvers.

## 4. Depth: Relationship Selection Nesting

A GraphQL schema can allow bidirectional relationship traversal:

```graphql
type User {
  id: ID!
  friends(first: Int, after: String): UserConnection!
}

type UserConnection {
  nodes: [User!]!
  pageInfo: PageInfo!
}
```

Nested query:

```graphql
query NestedFriends {
  me {
    friends(first: 10) {
      nodes {
        friends(first: 10) {
          nodes {
            friends(first: 10) {
              nodes {
                id
              }
            }
          }
        }
      }
    }
  }
}
```

Even across just a few levels, potential records in a fan-out model reach 10 × 10 × 10 = **1,000 user node visits**, before counting duplicates, DB caching, and field weights. Adding one more level raises the potential to 10,000.

A **depth limit** is a useful defense: preventing operations from exceeding an allowed selection depth. Keep two caveats in mind:

1. Low depth does not guarantee small **breadth**. A one-level query with thousands of aliases can still exhaust resources.
2. Never apply a rigid depth number while ignoring schema semantics: wrappers like `edges`, `node`, and `pageInfo` increase structural depth while actual cost differs.

One approach is defining **selection depth** and **entity relationship depth** separately. Avoid reusing one number across all schemas if wrappers add multiple structural layers.

## 5. Breadth and Aliases: Width Amplifies Cost

Aliases let clients choose arbitrary **response keys**:

```graphql
query ManyVariants {
  a: product(id: "p-1") { id price }
  b: product(id: "p-2") { id price }
  c: product(id: "p-3") { id price }
}
```

This is valid syntax. If a client generates hundreds or thousands of aliases on an expensive resolver, a two-level query can trigger vast numbers of field resolutions.

A complexity counter must:

- Account for **executed field occurrences** after resolving fragments and directives.
- Distinguish aliases with **different response keys/arguments**; never assume counting unique field names suffices.
- Avoid infinitely multiplying the same field merely because it appears via multiple fragment paths if GraphQL execution will **merge fields** by response key; match actual execution semantics.
- Enforce **max aliases**, max selected fields, max AST nodes, and max complexity to block abuse at both validation and execution.

**Note:** The GraphQL spec defines field collection/merging rules. A naive estimator computing `sum(raw AST field nodes)` can overcount, while one computing `count(uniqueFieldNames)` can severely undercount.

## 6. Fragments: Reusing Selections Is Not Free

GraphQL allows fragment definitions:

```graphql
fragment ProductCore on Product {
  id
  name
  price
}

query ListProducts {
  products(first: 20) {
    nodes {
      ...ProductCore
    }
  }
}
```

Fragments keep queries concise, yet a complexity estimator must **expand/evaluate spreads** according to schema and context.

Cases to handle:

- Fragments spread across multiple branches or under different parent fields.
- Inline fragments for interfaces and unions.
- Aliases inside fragments.
- Fragment spreads potentially skipped by directives.
- Unused fragment definitions **do not** add execution cost.
- Recursive fragment cycles must be rejected by **schema validation** per GraphQL rules; complexity analyzers still need traversal bounds to avoid infinite loops if invoked without validation.
- A fragment reused across **different execution contexts** increases cost; globally deduplicating by fragment name alone is wrong.

Do not judge cost by line count: a short fragment under a 1,000× list multiplier costs far more than many root scalar fields.

## 7. GraphQL Validation, Operation Selection, and Limits

A GraphQL document can contain multiple operation definitions:

```graphql
query Small {
  me { id }
}

query Large {
  users(first: 100) {
    nodes { id }
  }
}
```

When a document contains multiple operations, the client usually picks one via `operationName`. **GraphQL execution does not automatically run every operation in the document.**

Complexity policy needs two layers:

1. **Parse/validation workload budget** for the **entire document**: max document bytes, AST nodes, definition/fragment counts, aliases, and parse/validate time. A document packed with unselected definitions still consumes CPU/memory during parsing and validation.
2. **Execution complexity budget** for the **selected operation**, accounting for relevant fragments and variables.

Do not conflate **a GraphQL document containing multiple operations** with **HTTP batching**. Some frameworks support an extension where the HTTP body is an array of GraphQL requests; that is a separate transport feature that multiplies total cost by the number of operations packed into one HTTP request.

When batching is enabled, enforce both **max operations per batch** and **sum of complexity scores**, rather than letting every individual operation sit below the threshold while a single batch submits hundreds of operations.

## 8. Pagination: The Most Critical Boundary of List Cardinality

Schemas with unbounded lists are very hard to control:

```graphql
type Query {
  users: [User!]!
}
```

If `users` returns every user in the database, a single field creates an enormous response.

Improve the contract with pagination:

```graphql
type Query {
  users(first: Int = 20, after: String): UserConnection!
}

type UserConnection {
  nodes: [User!]!
  pageInfo: PageInfo!
}

type PageInfo {
  hasNextPage: Boolean!
  endCursor: String
}
```

Example server-side policy:

- `first` allowed only from 1 to 100; default 20.
- Never trust clients sending `first: 1000000`.
- Do not let clients pass `first: null` to bypass limits when the field is nullable.
- Constrain cursors, sorts, filters, indexes, and authorized scope.
- When using offset pagination, cap **offset** or migrate to cursor/keyset pagination when needed.
- Assign a dedicated cost to `totalCount` if counting requires expensive scans.

Even a list without `first` needs an explicit **server-defined cardinality bound**. Never assume a GraphQL argument default alone guarantees the resolver actually enforces that limit.

## 9. Scalar Fields and Expensive Resolvers Do Not Cost the Same

Two `String` fields can have vastly different costs:

```graphql
type Report {
  id: ID!
  title: String!
  calculatedForecast: String!
  auditSummary: String!
}
```

- `id` may simply read a property from an already-loaded object.
- `title` may read a single database column.
- `calculatedForecast` may invoke a heavy compute pipeline.
- `auditSummary` may run aggregation queries, search services, or multiple HTTP calls.

A complexity estimator **counting every field = 1** is only a starting point. Large schemas need **field weights** reflecting expected work:

| Example field | Illustrative weight | Why? |
| --- | ---: | --- |
| `User.id` | 1 | Already in loaded object |
| `User.name` | 1 | Simple attribute |
| `Query.users` | 2 + list multiplier | DB query/pagination |
| `User.orders` | 4 + list multiplier | Scoped list query |
| `Report.calculatedForecast` | 50 | Heavy computation |
| `Report.auditSummary` | 100 | Aggregations/upstream calls |

These numbers are **illustrative only**, not universal standards. Calibrate via instrumentation, DB query plans, latency, and payload sizes.

Never let clients tamper with `@cost` metadata, plugin configs, or weight maps to lower their score. **Complexity policy is server-owned.**

## 10. List Multipliers: Why a Short Query Can Have Huge Cost

Consider an operation with three nested lists:

```graphql
query ActivityFeed(
  $u: Int!
  $p: Int!
  $c: Int!
) {
  users(first: $u) {
    nodes {
      id
      posts(first: $p) {
        nodes {
          id
          comments(first: $c) {
            nodes {
              id
            }
          }
        }
      }
    }
  }
}
```

With `u = 20`, `p = 10`, and `c = 5`, theoretical bounds include:

- Up to **20 users**.
- Up to **20 × 10 = 200 posts**.
- Up to **20 × 10 × 5 = 1,000 comments**.

Even counting only the three returned node types, the maximum total is **20 + 200 + 1,000 = 1,220 node instances**—before connection wrappers, scalar resolutions, DB queries, or other fields.

Counting **"three list fields"** or **"a 15-line query"** cannot capture this fan-out.

**However, the theoretical maximum is not guaranteed real workload.** Actual data may be sparse; a good DB join can fetch rows in few round trips; a poorly written resolver can hit the DB 1,000 times. For admission control, **conservative upper bounds** are generally safer than average estimates, while still tuned to avoid blocking too many legitimate queries.

## 11. Complexity Model with Weights and Multipliers

A simple model:

\[
C(\mathrm{selection}, M) = \sum_{\mathrm{field}\ f}
M \cdot w(f) + C(\mathrm{children}(f), M \cdot m(f))
\]

Where:

- \(M\) is the **estimated number of parent instances** at the current selection.
- \(w(f)\) is the **cost weight** for resolving field \(f\).
- \(m(f)\) is the **list multiplier**, equal to 1 for non-lists and the **policy max item count** for lists.
- `children` are child selections with propagated multipliers.

This is a **conceptual framework**, not a GraphQL spec algorithm. A real implementation must handle field merging, fragments, conditional type selections, variables, directives, aliases, nullability, and runtime resolver contracts.

### Concrete numeric example

Using illustrative weights:

```text
Query.users             = 2
User.id                 = 1
User.posts              = 3
Post.id                 = 1
Post.comments           = 4
Comment.id              = 1

max users = 20
max posts/user = 10
max comments/post = 5
```

A **simplified estimate** (excluding wrapper nodes) for the query in Section 10:

```text
users field:       2                    =     2
User.id:          20 × 1                =    20
User.posts:       20 × 3                =    60
Post.id:          20 × 10 × 1           =   200
Post.comments:    20 × 10 × 4           =   800
Comment.id:       20 × 10 × 5 × 1       = 1,000
                                             -----
Total estimated cost                        2,082
```

If the policy budget is 1,000, the operation is rejected **before resolver execution**, or the client must reduce `first` at one or more levels.

The key takeaway is not the number 2,082, but the mechanism of **multiplying each list's fan-out by its current parent count**. One new field under `comments` can add **1,000 × weight** to the cost.

### Calculation pitfalls

Never sum flat field costs while ignoring list multiplication. Conversely, do not blindly multiply every child field by a global maximum if the schema uses a **batched resolver** with fixed overhead or conditional unions. The model should support **list size estimates and resolver-specific weights**, validated against actual work.

## 12. Variables: You Cannot Compute Cost Correctly from Query Text Alone

Two HTTP requests can submit the exact same query document:

```graphql
query ListUsers($first: Int = 20) {
  users(first: $first) {
    nodes { id }
  }
}
```

Yet carry different `variables`:

```json
{ "first": 5 }
```

and:

```json
{ "first": 100 }
```

Cost must be computed from the **effective argument value**, accounting for:

- Variable definitions and default values.
- Explicit `null` versus missing variables.
- Field argument defaults when present.
- GraphQL type coercion (e.g., `Int` rejects arbitrary strings).
- Server-enforced max page sizes, not just client `first`.
- Variables referenced in fragments and directives.

**Never trust `first` directly from raw JSON prior to GraphQL coercion and policy checks.** If a value is out of range, reject the request rather than "skipping that branch's cost" on parse failure.

If an estimator cannot know exact list length due to runtime filtering, use a **conservative upper bound** defined by the resolver contract. Never let empty, undefined, or default arguments set a list multiplier to 0 unless the resolver guarantees zero returned items.

## 13. Fragments, Interfaces, Unions, and Type Conditions

GraphQL supports querying abstract types:

```graphql
query Search {
  search(first: 10) {
    nodes {
      id
      ... on User {
        displayName
      }
      ... on Order {
        total
      }
    }
  }
}
```

A runtime object belongs to only one concrete type. If an estimator **sums all inline fragments** as if every object ran all of them, it may overcount. If it **ignores fragments**, it undercounts.

Common strategies:

1. **Conservative max** over concrete types: pick the costliest possible branch.
2. **Type-aware complexity**: compute across possible types and per-type maximum counts when business constraints exist.
3. **Weighted estimate**: average by measured distributions, always backed by hard runtime budgets for admission.
4. **Custom resolver cost models** for union-returning fields with diverging execution paths.

Arbitrary type conditions must never bypass cost checks. Fragment spreads and inline fragments must follow **GraphQL validation semantics**, checking fragment cycles and field merging.

## 14. Directives: `@skip`, `@include`, and Extended Cases

GraphQL has standard directives `@skip(if: Boolean!)` and `@include(if: Boolean!)`:

```graphql
query UserDetails($includeOrders: Boolean!) {
  me {
    id
    orders(first: 50) @include(if: $includeOrders) {
      nodes { id }
    }
  }
}
```

An estimator may omit the cost of `orders` **only when it knows with certainty the directive evaluates to false from coerced variables**. Otherwise, use the **worst-case** estimate.

Additional cases:

- Custom directives may introduce extra I/O, caching, or transformations.
- `@defer` or `@stream`, if supported by the server/runtime for incremental delivery, **split work across chunks**, without automatically reducing total resolved entities.
- Subscription directives and plugin behaviors can affect cumulative cost over time.
- Server-specific directive definitions can alter field semantics; the cost analyzer must understand them.

**Never assume every GraphQL server supports `@defer`/`@stream` or shares identical semantics**; this depends on implementation, version, and policy.

## 15. Aliases, Field Merging, and Anti-Undercounting

Consider:

```graphql
query DuplicateLookups {
  first: product(id: "p1") { id price }
  second: product(id: "p2") { id price }
  third: product(id: "p3") { id price }
}
```

Each alias is a distinct **response key**; the resolver can execute separately for each lookup.

Wrong estimator:

```text
Unique root field names = { product }
=> cost = 1
```

More accurate estimator: must count **three field executions** (or matching batching behavior) along with their child selections.

Conversely:

```graphql
query MergeSameField {
  product(id: "p1") { id }
  product(id: "p1") { price }
}
```

GraphQL defines field collection/merging rules based on response keys, arguments, and type compatibility. An estimator inspecting merged field nodes can avoid double-counting the `product` resolver in equivalent cases even though two AST selections appear. **Never write a custom AST walker that ignores merging and treat it as an exact cost model.**

For production systems, prefer cost-analysis tooling that understands schema, fragments, response keys, variables, and executable selections; add **regression tests comparing against actual resolver calls**.

## 16. Is Introspection the Only Source of Complexity?

GraphQL introspection lets clients explore the schema when enabled by the server. Large schemas can cause introspection queries to return sizable responses.

Even so:

- **Disabling introspection does not prevent** nested lists, aliases, expensive resolvers, or N+1 queries.
- Clients who obtained the schema from docs, source maps, or authorized tools can still craft complex queries.
- Introspection may be needed for developer tooling and API ecosystems.
- Query complexity policies should cover introspection operations per use case, optionally with dedicated limits or allowances for authenticated tooling.

Distinguish **schema discoverability** from **query cost admission**. Never treat "hiding the schema" as a replacement for resource limits and authorization.

## 17. GraphQL Document Size, Validation Cost, and Parsing DoS

A short query with high execution cost is one risk; an **enormous document or one duplicating many definitions** that exhausts the parser/validator is another risk.

Enforce hard limits **before execution**:

- HTTP body size and Content-Type contract.
- Max source document bytes.
- Max AST nodes, definitions, fragment spreads, and alias counts.
- Max operation count per policy.
- Parse/validation CPU and time budgets.
- Max variable payload bytes, input object nesting depth, and array lengths.
- Parse/validate rate and concurrency budgets.
- Bounded compiled-query-plan caches.

**Never pass a massive document into the parser before checking raw length** if the framework lacks HTTP-layer body limits. Different gateways/proxies may buffer bodies before the app reads them, so enforce quotas at trusted ingress.

Passing syntax validation does not prove an operation is cheap or authorized. It only confirms the operation obeys the schema/spec at that layer.

## 18. Blocking Before Running: Application-Level GraphQL.js Pipeline Example

The TypeScript pseudocode below shows **placement and order** of checks. `coerceOperationVariables`, `estimateGraphQLCost`, `authorizeOperation`, and `enforceRequestBudget` are **functions to implement or integrate with a real policy library**, not built-in GraphQL.js APIs.

```typescript
import {
  parse, validate, getOperationAST, execute, GraphQLError,
} from "graphql";

async function handleGraphQL(body: {
  query: string;
  variables?: Record<string, unknown>;
  operationName?: string;
}, context: RequestContext) {
  // HTTP ingress must already bound request bytes and concurrency.
  if (typeof body.query !== "string" ||
      body.query.length > MAX_QUERY_CHARS) {
    throw new GraphQLError("Query exceeds size limit");
  }

  const document = parse(body.query, { maxTokens: MAX_TOKENS });
  const validationErrors = validate(schema, document);
  if (validationErrors.length) return { errors: validationErrors };

  const operation = getOperationAST(
    document,
    body.operationName ?? undefined
  );
  if (!operation) throw new GraphQLError("Unknown operation");

  const variables = coerceOperationVariables(
    schema, operation, body.variables ?? {}
  );
  // Reject invalid/missing variables before cost estimation.

  const cost = estimateGraphQLCost({
    schema, document, operation, variables, fieldWeights, listPolicy,
  });
  if (cost > requestBudgetFor(context.principal)) {
    throw new GraphQLError("Query exceeds complexity limit");
  }

  authorizeOperation(context.principal, operation);
  enforceRequestBudget(context);
  return await execute({
    schema,
    document,
    operationName: body.operationName,
    variableValues: variables,
    contextValue: context,
  });
}
```

**Things not to copy mechanically:**

1. `parse(..., { maxTokens })` only applies if your GraphQL.js version supports that option; HTTP body, AST, and CPU controls are still needed.
2. `validate` and `getOperationAST` illustrate logical stages; real integrations may format errors per protocol rules.
3. Pre-execution `authorizeOperation` **does not replace** per-resolver field/object authorization, especially for dynamic data.
4. `execute` does not automatically guarantee DB query timeouts, upstream HTTP cancellation, or result-size caps.
5. A hand-rolled cost estimator that misses fragment spreads, field merging, aliases, conditional types, and variables can undercount.
6. If a framework runs validation and execution itself, install guards in the **appropriate pre-resolver hook**, rather than running two execution pipelines and duplicating side effects.

## 19. Compute Complexity from Resolver Contracts, Not Client Claims

A list-returning field may declare:

```graphql
type Query {
  searchOrders(
    first: Int = 20
    after: String
    filter: OrderFilter
  ): OrderConnection!
}
```

Suppose the client passes `first: 50`. An estimator should rely on:

- **Coerced argument value:** `50`.
- **Resolver hard maximum:** e.g., `100`, never letting clients raise bounds endlessly.
- **Policy for omitted/null/invalid:** default 20, rejecting null if disallowed.
- **Filter/sort cost:** counts, full-text search, aggregations, and joins may carry dedicated weights.
- **Per-parent multipliers:** `orders` under `users` must multiply by the selected user count.

You can define a server-managed data policy:

```yaml
fields:
  Query.searchOrders:
    baseCost: 8
    listMultiplierArgument: first
    defaultMultiplier: 20
    maxMultiplier: 100
  Order.items:
    baseCost: 2
    listMultiplierArgument: first
    defaultMultiplier: 10
    maxMultiplier: 50
  Order.totalWithTax:
    baseCost: 5
  Query.expensiveSummary:
    baseCost: 100
limits:
  maxDepth: 12
  maxAliases: 50
  maxComplexity: 1500
```

This is purely an **illustrative policy format**, not standard GraphQL or library-specific config syntax.

**Never accept this YAML policy from clients.** If tenant admins can configure certain limits, bound those limits strictly below platform capacity policies.

### Distinguishing schema annotations from security boundaries

Some frameworks support custom directives/metadata to define complexity weights. Directives named `@cost`, `@complexity`, or `@listSize` are **framework-specific extensions**, not standard GraphQL spec directives.

Verify that **the framework actually enforces that metadata to block operations**, rather than treating it as passive schema comments. An ignored annotation in a gateway or subgraph provides no budget protection.

## 20. Resolver Fan-Out and N+1: Actual Work Can Exceed the Score

A query complexity score of 500 does not equal 500 DB queries. A resolver like:

```typescript
const resolvers = {
  User: {
    orders: async (user, args, ctx) => {
      return ctx.db.orders.findMany({
        where: { userId: user.id },
        take: args.first,
      });
    },
  },
};
```

invoked for 100 users runs **100 separate database queries**, even though `orders` is valid and paginated.

This is the **N+1 query problem**: a root query loads N objects, and child resolvers query the data source separately for each object.

Mitigations:

1. Use **DataLoader/batching** to coalesce keys per request.
2. Select only needed columns/fields; avoid materializing full entities.
3. Paginate at both root and nested lists.
4. Enforce tenant-scoped predicates and authorization in the data-access layer.
5. Maintain proper indexes and query timeouts.
6. Monitor DB query count and latency per GraphQL operation.
7. Never share loader caches across requests when data or permissions can differ.

**DataLoader alone does not solve query complexity.** A query over 10,000 nested entities can still return tens of megabytes of data even when DB queries are batched.

## 21. DataLoader: Reducing Round Trips While Preserving Tenant Boundaries

Example of a **per-request DataLoader**:

```typescript
import DataLoader from "dataloader";

function createUserLoader(principal: Principal, repo: UserRepository) {
  return new DataLoader<string, User | null>(async (ids) => {
    // This repo must enforce tenant/ACL scope for the principal.
    const rows = await repo.findUsersAuthorized(principal, [...ids]);
    const byId = new Map(rows.map((row) => [row.id, row]));

    // Results must match the exact key order required by DataLoader.
    return ids.map((id) => byId.get(id) ?? null);
  }, { maxBatchSize: 100 });
}

function createGraphQLContext(principal: Principal, repo: UserRepository) {
  return {
    principal,
    userLoader: createUserLoader(principal, repo),
  };
}
```

Key points:

- `findUsersAuthorized` is a **business method you must implement**, not a built-in API; it must query strictly within verified permissions.
- Loaders are created **per request/principal** so tenant A's cache never serves tenant B.
- `maxBatchSize` caps keys per batch, **not total keys per request**; you still need total resolver call quotas.
- Batching reduces round trips, not the number of rows read when queries request excessive data.
- Loaders keyed by `id` without repository scoping can introduce IDOR/BOLA.
- Never let a batch failure **fall back to unbounded per-key queries**.

A system can estimate **logical data operations** before execution and measure **actual database calls/rows** afterward to calibrate weights.

## 22. Database Execution Cost: Few Fields Can Still Be Expensive

Example:

```graphql
query ExpensiveSearch {
  searchOrders(
    first: 20
    filter: {
      fullText: "invoice"
      sort: RELEVANCE
    }
  ) {
    totalCount
    nodes { id status }
  }
}
```

This query looks brief, yet can trigger:

- Full-text search across a large index.
- Sorting or relevance ranking.
- `totalCount` scanning many rows.
- Joins across permissions, organizations, and statuses.
- Multi-table aggregations.
- Remote search/upstream API calls.

A cost model can assign **weights by field + filter complexity** or isolate heavy searches into fields/endpoints with dedicated budgets. Never let input specify raw SQL fragments or `ORDER BY` expressions; resolvers must still use parameterized query builders and allowlisted fields.

If the backend translates a GraphQL filter into SQL, two controls remain independent:

- **GraphQL complexity controls** bound size and fan-out.
- **SQL injection controls** stop user values from becoming SQL syntax.

A low-score query can still have SQL injection if a resolver builds unsafe concatenated SQL. Conversely, properly parameterized SQL can still be overly expensive without indexes or range policies.

## 23. Authorization, Field-Level Access, and Multi-Tenancy

A client can send:

```graphql
query OtherOrder {
  order(id: "ord_tenant_b_100") {
    id
    total
    customer {
      email
    }
  }
}
```

This query has low complexity and matches the schema. If a principal from tenant A reads tenant B's order, that is **Broken Object Level Authorization**, not a query complexity issue.

Enforce authorization across:

1. **Principal:** authenticated user/service with appropriate roles/scopes.
2. **Tenant:** scope derived from authentication/authorization context, never trusting self-declared client `X-Tenant-Id` headers.
3. **Object:** verifying the order/customer/report actually falls within authorized scope.
4. **Field:** a user may view `id` but not `customer.email`.
5. **Action:** mutations need permissions independent of queries.
6. **Search results:** every returned record/snippet must satisfy permissions.
7. **Caches/DataLoaders:** never reuse out-of-scope data.

**A higher complexity budget for a paid tier does not grant access to someone else's data.** Quotas and authorization are separate decisions.

## 24. Federation and Gateways: Complexity Across Services

In GraphQL federation, a router/gateway splits an operation into multiple subgraph requests:

```text
Client GraphQL operation
  -> GraphQL router/gateway
      -> user service
      -> order service
      -> payment service
      -> analytics service
  -> composition of results
```

An operation selecting seemingly few fields can trigger:

- Many sequential remote calls.
- Entity reference fan-out across lists.
- Cross-subgraph nested joins.
- Divergent retry and circuit-breaker behaviors.
- Re-fetching the same entity across multiple subgraphs.
- Intermediate payloads far larger than the final response.
- Cost multiplied through the federation query plan.

Therefore enforce **two-layer budgets**:

- **Gateway/router:** operation depth, alias/breadth, static/estimated complexity, and overall request deadline.
- **Each subgraph:** input/response limits, authorization, local resolver/DB budgets, outbound call limits, and cancellation.

Do not assume that because the gateway blocks high-cost operations, subgraphs need no limits: subgraphs may receive calls from internal services, jobs, or other paths. Likewise, do not assume total cost equals the sum of client-selected fields; federation planning needs models for remote edges and fan-out.

**Cross-subgraph cost metadata must be centrally managed**, versioned, and never client-supplied. Re-run calibration and regression tests whenever deployments modify schemas or resolvers.

## 25. Persisted Operations and Safelisting: Shrinking the Arbitrary Query Surface

Some systems only accept registered **operation IDs/hashes** instead of arbitrary documents:

```json
{
  "operationId": "dashboard-summary-v3",
  "variables": {
    "first": 20
  }
}
```

The server retrieves the reviewed operation text and executes it with validated variables. This prevents clients from inventing new GraphQL query shapes.

Distinguish clearly:

| Mechanism | Nature | Limitation |
| --- | --- | --- |
| **Persisted query cache** | Stores query text by hash to save bandwidth | If clients can register arbitrary queries, the cache is **not a security allowlist** |
| **Automatic persisted queries (APQ)** | Framework hash-lookup/registration flow | May allow clients to send arbitrary queries on cache miss |
| **Operation safelist/registry** | Permits only pre-reviewed/registered operations per permissions | Still must validate variables, list args, and resolver work |

A safelisted operation with `first: $first` can still be hugely expensive if the client sends `first=1000000`. Thus **query safelisting complements**, rather than replaces, pagination caps and runtime budgets.

For high-privilege operations like exports/reports, enforce **role-specific registries**, rather than letting every authenticated user invoke every registered operation ID.

## 26. Subscriptions and Incremental Delivery: Complexity Over Time

A GraphQL subscription can remain open for long periods and process many events:

```graphql
subscription WatchOrder($id: ID!) {
  orderStatusChanged(orderId: $id) {
    orderId
    status
    lastUpdatedAt
  }
}
```

A single subscription may have low per-event complexity, yet with **10,000 connections**, high event rates, or one user subscribing thousands of times, aggregate load becomes massive.

Enforce controls on:

- Max active subscriptions per principal/tenant.
- Authorization on subscription open and per-event permission checks when needed.
- Event rate, fan-out, payload bytes, and buffering.
- Connection lifetime, heartbeats, idle timeouts, and cancellation.
- Reconnect/backoff logic to avoid thundering herds.
- Per-event resolver cost, total cost per minute, and shared infrastructure capacity.
- Never stream another tenant's data through unscoped topics/keys.

With `@defer` or `@stream`, if supported by your implementation, load splits into **incremental result patches**. Yet streaming 100,000 list items still incurs **large total cost**; bound patch counts, total bytes, duration, and per-chunk permissions.

**A static complexity score for one event is insufficient** to evaluate subscription lifetime cost. Factor in **work per unit time** and connection budgets.

## 27. Operation Budgets, Rate Limiting, and Resource Fairness

Policies can separate **single-operation complexity** from **cumulative volume over time**.

Illustrative deployment config:

```yaml
request_limits:
  max_query_bytes: 16384
  max_depth: 10
  max_aliases: 50
  max_complexity: 1500
  max_page_size: 100
tenant_limits:
  complexity_units_per_minute: 30000
  concurrent_requests: 20
  concurrent_expensive_reports: 2
runtime_limits:
  execution_deadline_ms: 5000
  max_response_bytes: 2097152
  max_upstream_calls: 200
```

These numbers **are not universal recommendations for every API**; base yours on capacity tests, workloads, SLOs, data volumes, and user tiers.

A request with complexity 1,200—below a 1,500 limit—may still be rejected if the tenant exhausted its per-minute quota or the service is overloaded. Conversely, a batch of 100 complexity-100 requests cannot be treated as equivalent to a single 100-cost request.

Fair resource management:

1. Per-principal/per-tenant token buckets or cost-based rate limiters.
2. Pre-execution admission control.
3. Concurrency quotas for heavy operations.
4. Bounded queues and backpressure instead of spawning unlimited workers.
5. Server-defined caps for pagination, filtering, searching, and exports.
6. Circuit breakers and timeouts for DB and upstreams.
7. Actual-work metrics to refine weights.
8. Dedicated policies for trusted internal jobs—still keeping hard process budgets.

Never let clients self-declare `tenantTier`, `budget`, or `userRole` to raise quotas.

## 28. Timeouts, Cancellation, and Bounded Execution

Complexity admission only estimates cost before running. A low-score query can still stall unexpectedly due to data skew, lock contention, upstream outages, or resolver bugs.

Therefore enforce:

- Request deadlines propagated from gateway through resolvers.
- Appropriate database statement/query timeouts.
- Upstream HTTP timeouts, retry budgets, and circuit breakers.
- Cancellation propagation when clients disconnect or exceed deadlines.
- Bounded worker queues and concurrency.
- Result byte limits and safe streaming/backpressure.
- Memory quotas for materialization, sorting, and caching.
- Dedicated limits for **mutation side effects**, avoiding unbounded retries.

**An HTTP timeout does not automatically stop an in-flight DB query or background task.** If the GraphQL handler stops waiting while the DB keeps scanning, load persists after the response errored out.

**Never fail open** when the complexity analyzer throws an exception. Falling back to "could not calculate cost → allow execution" is dangerous for untrusted clients; return a stable error or route through a pre-designed strictly bounded fallback.

## 29. Error Handling and Telemetry When Rejecting Complex Queries

An error response may contain GraphQL `errors` in the framework's format:

```json
{
  "errors": [
    {
      "message": "Query exceeds complexity budget",
      "extensions": {
        "code": "QUERY_COMPLEXITY_LIMIT"
      }
    }
  ]
}
```

HTTP status codes and envelopes vary by GraphQL-over-HTTP implementation; what matters is returning a **stable error that leaks neither schema internals nor sensitive data**.

Audit logs should record:

```json
{
  "event": "graphql.query.rejected",
  "operationId": "dashboard-summary-v3",
  "complexityScore": 2200,
  "allowedScore": 1500,
  "depth": 8,
  "aliasCount": 12,
  "tenantId": "tenant-a",
  "reason": "complexity_limit",
  "correlationId": "req-204"
}
```

`tenantId`, policy budget, and outcome must be determined by the server. When no safe operation ID exists, use a **hash of the normalized operation** or an approved identifier for grouping; avoid logging raw variables, tokens, PII, headers, or full query text to general logging systems.

Useful metrics:

- Requests rejected by body size, parser, validation, and complexity.
- Complexity score distributions by operation, schema version, and tenant tier.
- Estimated cost vs. actual DB rows/queries, CPU time, and upstream calls.
- Response bytes and serialization duration.
- N+1 hotspots by resolver.
- Rates of timeouts, cancellations, retries, and partial results.
- Cache hit/miss/eviction rates and query plan behavior.
- Federation subgraph call counts and critical-path latency.

**A rejected query is not proof of malicious intent**: it can be a client bug or schema change. Telemetry should aid investigation without blindly inferring intent.

## 30. Query Complexity Test Matrix

Use fixture schemas/data and authorized test services. Tests should verify **rejection occurs before side-effecting resolvers run**.

| Test case | Input/condition | Expected result |
| --- | --- | --- |
| Small valid query | `me { id }` | Runs, low score |
| Depth at boundary | N levels equal to limit | Accepted per policy |
| Depth over limit | N+1 levels | Rejected before execute |
| Wide breadth | Many scalar fields | Scored accurately |
| Many aliases | 1000 aliases to DB-heavy field | Rejected by alias/complexity limit |
| Aliases with different args | Same field, different IDs | Not improperly deduplicated |
| Merged fields | Same response key/args, split selections | Modeled per GraphQL field merging |
| Fragment spread | Selection via fragment | Cost not skipped |
| Fragment reused widely | Spread under different parent lists | Multiplied per context |
| Unused fragment | Unused fragment definition | No execution cost added; parser budget still applies |
| Fragment cycle | Cyclic fragment references | Rejected by GraphQL validation |
| Inline fragment union | Type conditions | Accurate upper-bound cost |
| `@include` false | Coerced variable | Branch skipped only when guaranteed not to run |
| `@include` true | Branch active | Fully counted |
| Variable default | Missing `first`, schema/query default | Uses effective value |
| Null argument | `first: null` outside contract | Rejected, not treated as multiplier 0 |
| Huge `first` | Value over max | Rejected before resolver |
| Nested list product | 20 users × 10 posts × 5 comments | Score scales with fan-out |
| Missing list cap | Unbounded list field | Rejected or conservatively bounded by policy |
| Expensive scalar | Aggregation-calling field | Weight reflects workload |
| `totalCount` | Expensive scan/count | Dedicated score and DB quota |
| Multi-definition query | Selects one operation | Execution cost for selected op; parse budget for whole doc |
| HTTP batching | Array of requests if supported | Max batch size and aggregate cost enforced |
| Large document | Many bytes/tokens/AST nodes | Blocked before execution |
| Large variable input | Deeply nested input/lists | Variable depth/size policy enforced |
| Unknown operation | Missing/invalid `operationName` | Validation/selection error |
| Introspection | Schema discovery | Dedicated policy and size cap |
| N+1 resolver | Many parent items | DB call count measured and bounded |
| DataLoader scope | A/B same ID, different tenants | No cross-tenant caching |
| Federation | Query spanning subgraphs | Gateway + subgraph budgets |
| Subscription load | N connections/events | Per-tenant/event/time limits |
| Incremental stream | Many patches | Total patches/bytes/time bounded |
| Client disconnect | Deadline/cancel | Resolver/upstream/DB work cancelled properly |
| Analysis exception | Cost estimator errors | Fail closed, do not execute |
| DB outage | Slow resolver | Statement/upstream timeout triggers |
| Result amplification | Huge response payload | Result size cap/streaming policy |
| Unauthorized object | Tenant A requests object B | Denied by object authorization |
| Unauthorized field | Sensitive scalar field | Denied by field authorization |
| Downstream SQL injection | Filter with SQL-like text | Separate SQL parameterization |
| GraphQL upgrade | Schema/framework changed | Complexity regressions pass |
| Persisted operation | Allowed operation + huge variables | List budgets still enforced |
| Query cost quota | Many queries below per-request cap | Cumulative per-minute/concurrency quota enforces |

### Tests stronger than "the API returned an error"

A test asserting only HTTP 400 or a GraphQL error can miss that resolvers already ran before the error returned. Observe:

1. Zero unintended DB queries, remote calls, or side effects when admission rejects.
2. Zero background jobs continuing to burn CPU after request cancellation.
3. Zero cross-tenant cache or result leakage.
4. Complexity scores match variables, fragments, and aliases.
5. Responses contain no secrets or stack traces on error.
6. Runtime quotas still catch cases where the cost estimator underestimates.

## 31. Unit Tests for the Estimator: Example Case Table

With an `estimateCost(document, variables, schema)` function provided by your app or library, tests should pin **model weights** and **expected scores**.

Framework-agnostic pseudocode example:

```text
Policy:
  Query.users weight = 2, max first=20
  User.id weight = 1
  User.posts weight = 3, max first=10
  Post.id weight = 1
  Post.comments weight = 4, max first=5
  Comment.id weight = 1

Test 1:
  query users(first: 1) { nodes { id } }
  expected illustrative score:
    2 + 1 = 3

Test 2:
  query users(first: 20) { nodes { id } }
  expected illustrative score:
    2 + 20 = 22

Test 3:
  query nested users(20) -> posts(10) -> comments(5)
  expected illustrative score:
    2 + 20 + 20*3 + 200 + 200*4 + 1000
  = 2082

Test 4:
  query uses alias twice for users(first: 20)
  expected score:
    models cost for two independent response keys;
    does NOT deduplicate solely by field name

Test 5:
  query has fragment with comments under posts
  expected:
    same cost as equivalent inline selection
```

These illustrative numbers apply only to the stated cost model; production libraries may score wrappers, objects, and edges differently. Ensure **invariants hold**: raising list bounds never decreases score, adding expensive branches is never ignored, using fragments never evades cost, and distinct aliases are never undercounted.

### Property-based / fuzz testing

Generate small valid GraphQL documents from a test schema and mutate them by:

- Adding an alias of an expensive field.
- Moving selections into fragments.
- Increasing `first` within bounds.
- Flipping `@include` from false to true.
- Nesting another list relationship.
- Increasing fragment spreads.
- Switching concrete type branches in unions.

Verify scores and side effects change per the defined model. Run fuzzers in an **isolated test environment** with AST size/time caps, never against production APIs.

## 32. Integration Tests: Comparing Estimated Cost with Actual Work

To calibrate complexity scores, instrument test resolvers and mock data sources with counters:

```text
Query.users called:       1 time
User.posts called:       20 times
Post.comments called:   200 times
DB batch fetches:         3 round trips
Materialized users:      20
Materialized posts:     200
Materialized comments: 1000
Response bytes:        measured
```

This is a **controlled fixture**, not universal behavior across all GraphQL servers. With DataLoader, DB calls can be far fewer than resolver calls while materialized entities and bytes remain high.

Good integration tests observe:

- Does admission occur **before** resolver execution?
- Do costs of aliases, fragments, and variables match the model?
- When estimated cost is low yet the result is huge, does the runtime output limit cap it safely?
- Do deadlines propagate to DB and HTTP upstreams?
- Does resolver field/object auth block cross-tenant access?
- Do cancelled jobs stop backend work?
- Are persisted operations with out-of-policy variables rejected?
- Do schema upgrades leave any field weights too low or miss new nested relations?

**Do not benchmark only the happy path.** Test skewed data distributions, near-max lists, cold caches, slow upstreams, and concurrent users in bounded test environments.

## 33. Calibrating Weights and Safe Rollout

Static cost weights quickly go **stale** as business logic and data volumes evolve. A field initially reading a small table can become an expensive aggregation over millions of rows.

Improvement workflow:

1. **Inventory GraphQL fields/resolvers** with notable database, HTTP, search, CPU, or I/O cost.
2. Assign **owners**, base weights, and list multipliers.
3. Use profilers/telemetry to measure real CPU, DB queries, rows, memory, and response bytes per operation.
4. Compare estimated cost against actual work to spot underweighted fields.
5. Add regression tests for high-cost operations.
6. Run in **shadow scoring** mode first where feasible, while keeping hard runtime quotas active.
7. Switch to enforcement with clear error codes and documentation.
8. Guide legitimate clients to lower `first`, drop unused fields, or use async report jobs.
9. Assign dedicated permissions and quotas to trusted internal operations rather than unlimited bypasses.
10. Monitor false positives, availability, and abuse signals post-rollout.

**Never allow schema registries or tenant configs to lower weights** without review and approval. Schema and resolver updates must include a corresponding complexity policy review.

## 34. Case Study: Multi-Tenant SaaS Dashboard with Reporting Queries

A GraphQL API serves a sales dashboard:

```graphql
type Query {
  organizations(first: Int): OrganizationConnection!
  salesReport(orgId: ID!, range: DateRangeInput!): SalesReport!
}

type Organization {
  id: ID!
  teams(first: Int): TeamConnection!
}

type Team {
  members(first: Int): UserConnection!
}

type User {
  id: ID!
  orders(first: Int): OrderConnection!
}

type SalesReport {
  totalRevenue: Float!
  topCustomers(first: Int): CustomerConnection!
}
```

Initially the backend enforced no pagination caps on nested fields. The `salesReport` resolver ran heavy aggregations; nested `orders` queried the DB per user. The API checked only whether the request was logged in.

### 34.1. Valid query causing overload

```graphql
query HeavyDashboard {
  organizations(first: 50) {
    nodes {
      teams(first: 40) {
        nodes {
          members(first: 100) {
            nodes {
              orders(first: 100) {
                nodes {
                  id
                }
              }
            }
          }
        }
      }
    }
  }
}
```

Pure arithmetic fan-out model:

```text
organizations:           50
teams:              50 × 40 = 2,000
members:       50 × 40 × 100 = 200,000
orders:  50 × 40 × 100 × 100 = 20,000,000
```

**This upper bound assumes sufficient records exist at each level**, not a claim that the query necessarily returns 20 million orders. It demonstrates how clients can request colossal workloads via nested list multipliers.

Even if the database holds only a few thousand orders, N+1 resolvers cause huge numbers of round trips. And if `organizations` returns orgs outside the tenant, an authorization flaw exists independently.

### 34.2. Vulnerabilities to distinguish

1. **Depth/fan-out:** nested lists multiply cardinality.
2. **Uncapped page sizes:** clients can raise limits arbitrarily.
3. **N+1:** per-user resolver loads orders individually.
4. **Missing cost weights:** `salesReport` aggregations are under-accounted.
5. **Object authorization:** organizations/teams/orders require tenant scope.
6. **Response amplification:** output can exhaust memory and bandwidth.
7. **No per-tenant fairness:** one principal saturates the shared DB pool.
8. **Insufficient cancellation:** HTTP times out while the DB keeps running.
9. **Persisted query loophole:** hash-cached dashboard queries still accept variables that spike cost.
10. **Schema evolution:** adding a new nested field can open a new fan-out path.
11. **Logging/privacy:** raw query variables may hold IDs and private info.
12. **Mutations/report jobs:** queries must not trigger hidden side effects or unquotaed heavy jobs.

### 34.3. Fixed design

- Server defines max page sizes for **every nested list**, e.g., organizations ≤20, teams ≤10, members ≤30, orders ≤20 based on measured capacity.
- Enforce max depth and alias count.
- Estimate cost with weights/multipliers across AST, variables, and schema.
- Enforce per-operation and per-tenant budgets before execution.
- Use DataLoader/batched database queries, column projections, and indexes.
- Enforce hard DB, time, output, and concurrency limits.
- Enforce tenant/object/field authorization in the data-access layer.
- For heavy `salesReport` workloads, consider quotaed background report jobs instead of synchronous blocking resolvers.
- Emit estimated vs. actual cost metrics by operation ID and schema version.
- Never fail open if cost calculation errors out.
- Test federation/subgraph budgets if the dashboard aggregates multiple services.

### 34.4. Recommended flow

```text
Client dashboard request
  -> authn principal/tenant
  -> request body & document size policy
  -> parse/validate & variable coercion
  -> operation cost/depth/alias/list caps
  -> per-tenant cost quota
  -> execution with scoped DataLoaders + DB timeouts
  -> bounded result serialization
  -> audit operation ID / estimated and actual work
```

### 34.5. Decisive test cases

- Over-budget `HeavyDashboard` operation is **blocked before any resolver runs**.
- Out-of-bounds `first` is rejected, even when passed in a variable.
- Repeated aliases cannot bypass cost limits.
- Fragments cannot hide cost from the estimator.
- Tenant B's organizations/teams/orders cannot be retrieved by User A.
- DataLoader does not cache cross-tenant.
- `salesReport` weight reflects actual aggregation cost.
- DB query count and latency stay within quota under load.
- Client disconnect/deadline cancels cancellable backend work.
- Response size and mutation/report operations have dedicated limits.
- Persisted operations reject out-of-policy arguments.

## 35. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "GraphQL schema validation blocks heavy queries" | Validation checks syntax/type rules, not actual workload |
| "Limiting depth alone is enough" | Shallow queries can pack many aliases and expensive fields |
| "Limiting query character length is enough" | A short query can trigger massive list fan-out |
| "One field equals one CPU unit" | Resolvers may run heavy DB/HTTP/aggregation work |
| "Fragments make queries shorter so they are lighter" | Fragments still expand selections at execution time |
| "Multiple operations in one document all execute" | Only the selected operation runs; parsing/validation still processes the whole document |
| "HTTP batching is a standard GraphQL spec operation" | Batching is typically a separate transport/framework extension |
| "Root pagination makes nested lists safe" | Every nested list needs its own bounds |
| "Variables do not affect complexity" | `first`, filters, and directives can change fan-out and cost |
| "Persisted queries are always an operation allowlist" | APQ/caches may allow registering arbitrary queries |
| "DataLoader makes every query cheap" | Cuts round trips, not total returned entities or output bytes |
| "Disabling introspection stops GraphQL DoS" | Nested lists and aliases can still be sent |
| "GraphQL cost scores replace DB timeouts" | Actual workload can diverge from estimates |
| "An HTTP timeout definitely stops the DB" | Backend work continues unless cancellation propagates |
| "Checking at the federation gateway suffices" | Subgraphs still need local resource and authz limits |
| "Complexity guards prevent SQL injection" | Resolvers must still parameterize queries |
| "Low complexity score grants access" | Authorization is completely independent |
| "Paid users can get unlimited budgets" | Hard platform caps and fairness remain necessary |
| "On analysis error, allow execution for availability" | Fail-open destroys admission control |
| "Testing that the API returns an error proves no DoS" | Must observe side effects and actual resource usage |

## 36. GraphQL Query Complexity Code Review Checklist

Before merging a GraphQL change:

1. Does the endpoint cap HTTP body bytes, document bytes, and variable payload bytes **before parsing**?
2. Are AST nodes, definitions, fragments, aliases, and parse/validation work bounded?
3. Does the complexity analyzer run **before resolvers**?
4. Does it measure the exact **selected operation** without executing or miscounting multiple operations?
5. Does it handle fragments, inline fragments, field merging, aliases, and directives per GraphQL semantics?
6. Are variables coerced by GraphQL before cost calculation?
7. Are omitted, null, and default list arguments handled per resolver contract?
8. Does every nested list enforce a max item count from **server policy**, rather than trusting raw client inputs?
9. Do cost weights distinguish cheap scalars from expensive DB, remote, and aggregation resolvers?
10. Do list multipliers propagate across parent levels and branches?
11. Are max query depth, max aliases/breadth, and max complexity score enforced?
12. Are per-principal/tenant cost rate limits, concurrency limits, and job quotas in place?
13. If batching is supported, are max batch size and summed total cost enforced?
14. If subscriptions or incremental delivery are supported, are time/event/patch budgets enforced?
15. In federation, do both the gateway and every subgraph enforce limits?
16. Are persisted queries a true safelist, or merely an APQ cache accepting arbitrary source?
17. Are variables to persisted operations still subject to pagination and cost policies?
18. Do resolvers enforce SQL parameterization, indexes, scoped filters, and query timeouts?
19. Are N+1 queries mitigated via DataLoader/batching with request-scoped caches?
20. Is authentication and object/field/tenant authorization enforced independently?
21. Are result rows, captures, response bytes, and serialization memory bounded?
22. Do deadlines and cancellations propagate to databases and upstreams?
23. When the complexity analyzer errors out, does the code **fail closed**?
24. Are metrics emitted for estimated vs. actual work, errors, timeouts, DB calls, and response bytes?
25. Do tests cover worst-case nested lists, aliases, fragments, variable limits, unauthorized tenants, and output encoding?
26. Are cost weights reviewed whenever schemas, dependencies, or resolver behavior change?
27. Are cache stampedes, retry storms, and out-of-band report jobs mitigated?
28. Do client errors and logs avoid leaking raw query variables, secrets, and stack traces?
29. Are safelisted operations restricted by role where needed?
30. Can overly heavy synchronous queries be moved to **report/export jobs** with dedicated quotas?

## 37. Key Takeaways

**GraphQL Query Complexity** estimates and bounds **the work an operation can trigger**, rather than merely counting characters or depth. A schema-valid query can still amplify work via **nested lists, aliases, fragments, expensive resolvers, variables, and remote federation calls**.

Defense requires multiple layers: **HTTP/AST limits → schema validation and variable coercion → complexity weights + list multipliers + depth/alias caps → per-tenant admission/rate/concurrency budgets → resolver/DB/upstream timeouts and resource limits → bounded output and telemetry**. Persisted operation safelisting, DataLoader, and sound schema design shrink the surface, but do not replace controls against expensive workloads.

Never equate query complexity with SQL injection or authorization. Even with a low score, resolvers must **parameterize SQL/NoSQL**, enforce **tenant/object/field authorization**, apply sink-appropriate output encoding, and prevent cache leakage. Even when a query is admitted, runtime execution still requires **cancellation and hard limits** because estimated cost can diverge from actual work.

The ultimate goal is letting clients choose **reasonable data shapes within authorized boundaries**, without turning GraphQL's flexibility into **unbounded consumption of CPU, RAM, DB, network, or another tenant's data**.
